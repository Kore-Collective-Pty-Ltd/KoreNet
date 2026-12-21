"""
KoreNet Auth Middleware

JWT authentication enforcement for FastAPI endpoints.

Features:
- Extracts Bearer token from Authorization header
- Validates JWT signature and expiration
- Enforces permission checks per endpoint
- Configurable public paths (no auth required)
- API key authentication support (X-API-Key header)
- LICK HMAC-SHA256 authentication support (x-lick-sig header)

Public paths (no auth required):
- /api/v1/health
- /api/v1/auth/login
- /api/v1/auth/refresh
- /api/docs, /api/redoc, /openapi.json

The /dashboard and /dashboard/data paths are PROTECTED by default (they serve
real-time transaction data). Set KORENET_DASHBOARD_PUBLIC=true to restore the
legacy unauthenticated behaviour in dev environments.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any, Callable, Dict, Optional, Set

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger("KoreNet.AuthMiddleware")

# Security scheme for Swagger UI
_bearer_scheme = HTTPBearer(auto_error=False)

# Paths that do not require authentication
PUBLIC_PATHS: Set[str] = {
    "/api/v1/health",
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
    "/api/docs",
    "/api/redoc",
    "/openapi.json",
    "/docs",
    "/redoc",
    "/",
}

# Dashboard paths serve real-time transaction data — authenticated by default.
# KORENET_DASHBOARD_PUBLIC=true restores the legacy open behaviour (dev only).
if os.environ.get("KORENET_DASHBOARD_PUBLIC", "").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
):
    PUBLIC_PATHS.update({"/dashboard", "/dashboard/data"})

# Paths that start with these prefixes are also public
PUBLIC_PREFIXES = (
    "/api/docs",
    "/api/redoc",
    "/openapi",
    "/api/onboard",
    "/api/intake",
    "/api/open-banking",
    "/api/v1/open-banking",
    "/api/VaultPairing",
    "/api/v1/sovereign/stack",
    "/api/v1/sovereign/ecosystem",
    "/api/v1/vault-ecosystem",
    "/api/v1/sa-topology",
    "/api/v1/certification",
    "/api/payments/v1",
    "/api/bank-documentation",
    "/api/bankconnector",
    "/api/v1/admin/treasury",
    "/api/treasury/journal",
    "/api/v1/treasury",
    "/api/v1/bofa",
    "/api/BankRegistration",
    # L.I.F.E. Bridge liveness — parity with the .NET LifeBridgeController's
    # [AllowAnonymous] health shim it replaces on this ingress path. Only the
    # /health suffix is public; quote/transfer/sovereign routes stay authed.
    "/api/v1/LifeBridge/health",
)


# Maximum clock skew for LICK timestamp validation (5 minutes)
_LICK_MAX_SKEW_SECONDS = 300

_OPS_PERMISSIONS = [
    "payment:create",
    "payment:read",
    "settlement:execute",
    "settlement:read",
    "onboard:create",
    "onboard:read",
    "topology:manage",
    "swift:read",
    "swift:rma:write",
    "swift:rma:read",
    "monitor:read",
    "alert:acknowledge",
    "alert:resolve",
    "audit:read",
    "audit:export",
    "user:manage",
    "sentinel.admin",
]


def _resolve_sentinel_bearer() -> str:
    """Resolve SENTINEL_BEARER from env (matches PnrSentinelAuthAttribute)."""
    for env_name in ("SENTINEL_BEARER", "SENTINEL-BEARER"):
        value = (os.environ.get(env_name) or "").strip()
        if not value:
            continue
        if value.startswith("${") or value.startswith("#{"):
            continue
        if value.lower() == "placeholder":
            continue
        return value
    return ""


def _sentinel_bearer_auth(bearer: str, api_key: str) -> Optional[Dict[str, Any]]:
    expected = _resolve_sentinel_bearer()
    if not expected:
        return None
    token = (bearer or "").strip()
    if token and hmac.compare_digest(expected, token):
        return {
            "user_id": "pnr-ops",
            "username": "pnr-ops",
            "role": "admin",
            "permissions": list(_OPS_PERMISSIONS),
            "auth_method": "sentinel_bearer",
        }
    key = (api_key or "").strip()
    if key and hmac.compare_digest(expected, key):
        return {
            "user_id": "pnr-ops",
            "username": "pnr-ops",
            "role": "admin",
            "permissions": list(_OPS_PERMISSIONS),
            "auth_method": "sentinel_bearer",
        }
    return None


def _get_lick_key_bytes() -> bytes:
    """Get LICK HMAC key bytes from environment.

    Checks the fleet LICK key aliases (KORE/KORENET/UNIVERSAL/LICK) env vars.
    Attempts base64 decode first, falls back to UTF-8 encoding.
    """
    secret = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("KORE-LICK-HMAC-KEY")
        or os.environ.get("KORENET_LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
        or os.environ.get("LICK__HmacKey")
    )
    if not secret:
        return b""
    try:
        return base64.b64decode(secret, validate=True)
    except Exception:
        return secret.encode("utf-8")


# --- RS256 dual-verify (HMAC-SHA256 -> RS256 HSM-backed signing migration) ---
# LICK_ACCEPT_RS256 gates whether RS256 signatures are attempted; LICK_RS256_PUBLIC_KEY_PEM
# carries the (non-secret) RSA public key. When the flag is off OR no key is configured, the
# RS256 path is never reached and validation behavior is identical to the HMAC-only path.
_RS256_KEY_CACHE: Dict[str, Any] = {}


def _rs256_accept_enabled() -> bool:
    return (os.environ.get("LICK_ACCEPT_RS256") or "").strip().lower() == "true"


def _get_rs256_public_key() -> Any:
    """Load and cache the RSA public key from LICK_RS256_PUBLIC_KEY_PEM.

    Cached keyed on the PEM string so the key is parsed only when it changes. Returns a
    cryptography RSAPublicKey or None. Fail-closed on any error (missing lib, bad PEM).
    """
    pem = os.environ.get("LICK_RS256_PUBLIC_KEY_PEM")
    if not pem:
        return None
    if _RS256_KEY_CACHE.get("pem") == pem:
        return _RS256_KEY_CACHE.get("key")
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key

        key = load_pem_public_key(pem.encode("utf-8"))
    except Exception:
        key = None
    _RS256_KEY_CACHE["pem"] = pem
    _RS256_KEY_CACHE["key"] = key
    return key


def _verify_rs256(message: str, sig: str, public_key: Any) -> bool:
    """Verify an RS256 (RSASSA-PKCS1-v1_5 / SHA-256) signature over ``message``.

    Accepts a base64 or hex encoded signature. Hex is a subset of the base64 alphabet, so
    a clean even-length hex string is tried as hex first, then base64. Fail-closed.
    """
    if public_key is None or not sig:
        return False
    s = sig.strip()
    candidates = []
    if len(s) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in s):
        try:
            candidates.append(bytes.fromhex(s))
        except ValueError:
            pass
    try:
        candidates.append(base64.b64decode(s, validate=True))
    except Exception:
        pass
    if not candidates:
        return False
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
    except Exception:
        return False
    data = message.encode("utf-8")
    for sig_bytes in candidates:
        try:
            public_key.verify(sig_bytes, data, padding.PKCS1v15(), hashes.SHA256())
            return True
        except InvalidSignature:
            continue
        except Exception:
            continue
    return False


def _validate_lick_signature(
    body_bytes: bytes,
    sig: str,
    timestamp: str,
    key_bytes: bytes,
) -> bool:
    """Validate LICK HMAC-SHA256 signature.

    The message format is: canonical_json(body) + newline + timestamp.
    This matches the client-side generate_lick_headers implementation.
    """
    if not sig or not timestamp:
        return False

    # Validate timestamp freshness
    try:
        ts_int = int(timestamp)
        now = int(time.time())
        if abs(now - ts_int) > _LICK_MAX_SKEW_SECONDS:
            logger.warning("LICK timestamp too old/future: %s (now=%s)", timestamp, now)
            return False
    except (ValueError, TypeError):
        return False

    # Reconstruct canonical JSON from body — match Common.Fabric.Security.LickHmac
    # (compact JSON, camelCase keys as sent, no sort_keys).
    try:
        if not body_bytes:
            canonical = ""
        else:
            body_dict = json.loads(body_bytes)
            canonical = json.dumps(
                body_dict, separators=(",", ":"), ensure_ascii=False, default=str
            )
    except (json.JSONDecodeError, TypeError):
        canonical = body_bytes.decode("utf-8", errors="replace").strip() if body_bytes else ""

    message = f"{canonical}\n{timestamp}"

    if key_bytes:
        expected_sig = hmac.new(
            key_bytes, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if hmac.compare_digest(expected_sig, sig):
            return True

    # RS256 dual-verify fallback (feature-flagged, additive). Only attempted after the HMAC
    # comparison fails AND LICK_ACCEPT_RS256=true AND an RSA public key is configured. Uses
    # the SAME canonical||ts message, so an RS256 signature over the identical input verifies.
    if _rs256_accept_enabled():
        public_key = _get_rs256_public_key()
        if public_key is not None and _verify_rs256(message, sig, public_key):
            logger.info("LICK auth accepted via RS256 dual-verify")
            return True

    return False


# --- Entra (Azure AD) workload-identity federation -> AUDITOR (read-only) ---
# Optional. Lets an Azure Workload Identity authenticate as a read-only AUDITOR
# WITHOUT any static KoreNet JWT. Active only when all three env vars are set:
#   KORENET_ENTRA_TENANT_ID         - the Entra tenant GUID
#   KORENET_ENTRA_AUDIENCE          - expected token audience (api app-id URI / GUID)
#   KORENET_ENTRA_AUDITOR_CLIENT_IDS- comma-separated app-id/object-id allowlist
# The mapped role is AUDITOR only (read + compliance:read; NO payment/execute).
_ENTRA_AUDITOR_PERMISSIONS = [
    "payment:read", "monitor:read", "onboard:read", "topology:read",
    "swift:read", "settlement:read", "audit:read", "audit:export",
    "compliance:read", "dashboard:read",
]

_entra_jwks_client = None


def _entra_config() -> Optional[Dict[str, str]]:
    tenant = (os.environ.get("KORENET_ENTRA_TENANT_ID") or "").strip()
    audience = (os.environ.get("KORENET_ENTRA_AUDIENCE") or "").strip()
    allowed = (os.environ.get("KORENET_ENTRA_AUDITOR_CLIENT_IDS") or "").strip()
    if not (tenant and audience and allowed):
        return None
    return {
        "tenant": tenant,
        "audience": audience,
        "allowed": {a.strip() for a in allowed.split(",") if a.strip()},
    }


def _entra_federated_auth(bearer_token: str) -> Optional[Dict[str, Any]]:
    """Validate an Entra (Azure AD) workload-identity token and map it to AUDITOR.

    Returns a read-only auth payload on success, or None when not configured,
    the token is not a valid Entra token, or the identity is not allowlisted.
    Never raises — a None return falls through to normal KoreNet auth handling.
    """
    cfg = _entra_config()
    if not cfg or not bearer_token:
        return None
    try:
        import jwt  # PyJWT
        from jwt import PyJWKClient
    except Exception:
        logger.debug("Entra federation configured but PyJWT unavailable; skipping")
        return None

    global _entra_jwks_client
    try:
        if _entra_jwks_client is None:
            jwks_url = (
                f"https://login.microsoftonline.com/{cfg['tenant']}/discovery/v2.0/keys"
            )
            _entra_jwks_client = PyJWKClient(jwks_url)
        signing_key = _entra_jwks_client.get_signing_key_from_jwt(bearer_token)
        # Accept a comma-separated audience list so either the API client-id or
        # the App ID URI form of `aud` validates without reconfiguration.
        audiences = [a.strip() for a in cfg["audience"].split(",") if a.strip()]
        claims = jwt.decode(
            bearer_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audiences if len(audiences) > 1 else audiences[0],
            options={"verify_iss": False},  # issuer validated manually (v1.0/v2.0)
        )
    except Exception as exc:
        logger.debug("Entra token validation failed: %s", exc)
        return None

    valid_issuers = {
        f"https://login.microsoftonline.com/{cfg['tenant']}/v2.0",
        f"https://sts.windows.net/{cfg['tenant']}/",
    }
    if (claims.get("iss") or "") not in valid_issuers:
        logger.warning("Entra token issuer mismatch: %s", claims.get("iss"))
        return None

    identity = (
        claims.get("azp")
        or claims.get("appid")
        or claims.get("oid")
        or claims.get("sub")
        or ""
    )
    if identity not in cfg["allowed"]:
        logger.warning("Entra identity %s not in AUDITOR allowlist", identity)
        return None

    logger.info("Entra-federated AUDITOR auth accepted: identity=%s", identity)
    return {
        "user_id": f"entra:{identity}",
        "username": claims.get("app_displayname") or f"entra-auditor:{identity}",
        "role": "AUDITOR",
        "permissions": list(_ENTRA_AUDITOR_PERMISSIONS),
        "auth_method": "entra_federated",
    }


class AuthMiddleware:
    """
    JWT authentication middleware for KoreNet API.

    Supports three authentication methods (checked in order):
    1. API Key (X-API-Key header)
    2. LICK HMAC-SHA256 (x-lick-sig + x-lick-ts headers)
    3. JWT Bearer token (Authorization: Bearer <token>)

    Usage:
        auth_mw = AuthMiddleware(auth_engine=auth_engine)

        # Apply to specific endpoints:
        @app.get("/api/v1/payments", dependencies=[Depends(auth_mw.require_auth)])
        def list_payments(): ...

        # With permission check:
        @app.post("/api/v1/payments", dependencies=[Depends(auth_mw.require_permission("payment:create"))])
        def create_payment(): ...
    """

    def __init__(self, auth_engine: Any) -> None:
        self._auth = auth_engine

    async def require_agent_plugin_auth(
        self,
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
    ) -> Dict[str, Any]:
        """Authenticate the M365 API plugin or fall back to standard auth.

        ApiKeyPluginVault sends its registered key as a Bearer credential. The
        key is accepted only when it matches ``KORENET_AGENT_AUTH_KEY`` and is
        mapped to a narrowly described plugin principal. Missing or invalid
        configuration falls through to the existing JWT/API-key/LICK checks.
        """
        configured_keys = [
            value.strip()
            for value in (os.environ.get("KORENET_AGENT_AUTH_KEY") or "").split(",")
            if value.strip()
        ]
        presented = credentials.credentials.strip() if credentials else ""
        if not presented:
            for header in ("X-Api-Key", "Api-Key", "X-Agent-Auth-Key"):
                value = (request.headers.get(header) or "").strip()
                if value:
                    presented = value
                    break

        matched = False
        if presented:
            for candidate in configured_keys:
                matched |= hmac.compare_digest(presented, candidate)
        if matched:
            logger.info("M365 agent plugin auth accepted: path=%s", request.url.path)
            return {
                "user_id": "m365-agent-plugin",
                "username": "m365-agent-plugin",
                "role": "agent-plugin",
                "permissions": [
                    "hub.read",
                    "eventbus.publish",
                    "teams.message.write",
                    "callback.process",
                    "fabric.read",
                    "postgres.read",
                    "approval.request",
                    "signature.request",
                    "sharepoint.write",
                ],
                "auth_method": "agent_plugin_key",
            }

        return await self.require_auth(request, credentials)

    async def require_auth(
        self,
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
    ) -> Dict[str, Any]:
        """
        Dependency that enforces JWT authentication.

        Extracts token from Authorization header or X-API-Key header.
        Returns the validated token payload as a dict.
        """
        from ..services.auth import AuthenticationError

        api_key = request.headers.get("X-API-Key", "")
        bearer_token = credentials.credentials if credentials else ""
        sentinel_auth = _sentinel_bearer_auth(bearer_token, api_key)
        if sentinel_auth:
            logger.info(
                "SENTINEL_BEARER auth accepted: path=%s",
                request.url.path,
            )
            return sentinel_auth

        # Check for API key first
        if api_key:
            try:
                user = self._auth.authenticate_api_key(api_key)
                return {
                    "user_id": user.user_id,
                    "username": user.username,
                    "role": user.role.value,
                    "auth_method": "api_key",
                }
            except AuthenticationError as e:
                raise HTTPException(status_code=401, detail=str(e))

        # Check LICK HMAC-SHA256 signature (x-lick-sig and legacy x-lick-signature)
        lick_sig = request.headers.get("x-lick-sig", "") or request.headers.get(
            "x-lick-signature", ""
        )
        lick_ts = request.headers.get("x-lick-ts", "")
        if lick_sig and lick_ts:
            lick_key = _get_lick_key_bytes()
            if not lick_key:
                logger.debug(
                    "LICK headers present but no HMAC key configured; "
                    "falling through to JWT auth: path=%s",
                    request.url.path,
                )
            if lick_key:
                body_bytes = await request.body()
                if _validate_lick_signature(body_bytes, lick_sig, lick_ts, lick_key):
                    # Replay protection: the fleet signature covers only
                    # canonical_json(body) + timestamp — the x-lick-nonce
                    # header is unsigned, so it cannot be trusted as a
                    # replay key. The signature itself is the only value an
                    # attacker cannot vary, so it is single-use: exact
                    # re-presentation of an already-accepted signature is
                    # rejected for the lifetime of the timestamp window.
                    consume = getattr(
                        self._auth, "consume_fleet_lick_signature", None
                    )
                    if callable(consume) and not consume(lick_sig):
                        logger.warning(
                            "LICK replay rejected (signature already consumed): path=%s",
                            request.url.path,
                        )
                        raise HTTPException(
                            status_code=401,
                            detail="LICK signature replay detected",
                        )
                    lick_variant = request.headers.get("x-lick-variant", "unknown")
                    logger.info(
                        "LICK auth accepted: variant=%s path=%s",
                        lick_variant, request.url.path,
                    )
                    return {
                        "user_id": "lick-service-account",
                        "username": "lick-hmac",
                        "role": "admin",
                        "permissions": [
                            "payment:create", "payment:read",
                            "settlement:execute", "settlement:read",
                            "onboard:create", "onboard:read",
                            "topology:manage",
                            "swift:read",
                            "swift:rma:write", "swift:rma:read",
                            "monitor:read",
                            "alert:acknowledge", "alert:resolve",
                            "audit:read", "audit:export",
                            "user:manage",
                            "nexus:admin",
                        ],
                        "auth_method": "lick",
                        "lick_variant": lick_variant,
                    }
                else:
                    logger.warning(
                        "LICK signature validation failed: path=%s",
                        request.url.path,
                    )
                    raise HTTPException(
                        status_code=401,
                        detail="LICK HMAC signature validation failed",
                    )

        # Check Bearer token
        if not credentials:
            raise HTTPException(
                status_code=401,
                detail="Authentication required. Provide Authorization: Bearer <token>, X-API-Key, or LICK HMAC headers.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = self._auth.validate_token(credentials.credentials)
            # Device-bound LICK signature (mobile clients). Distinct from the
            # fleet LICK auth headers (x-lick-sig): X-Kore-LICK-* is a
            # signature layer over an already-authenticated JWT principal,
            # verified against the caller's enrolled-device key.
            device_sig = request.headers.get("x-kore-lick-signature", "")
            if device_sig:
                sign_path = request.url.path.lstrip("/")
                if sign_path.startswith("api/v1/"):
                    sign_path = sign_path[len("api/v1/"):]
                if not self._auth.verify_device_signature(
                    payload.sub,
                    request.method,
                    sign_path,
                    request.headers.get("x-correlation-id", ""),
                    request.headers.get("x-kore-lick-timestamp", ""),
                    request.headers.get("x-kore-lick-nonce", ""),
                    device_sig,
                ):
                    self._auth._log_event(
                        "DEVICE_LICK_DENIED", payload.sub, payload.username,
                        False, f"path={sign_path}",
                    )
                    raise HTTPException(
                        status_code=401,
                        detail="Invalid device LICK signature",
                    )
            return {
                "user_id": payload.sub,
                "username": payload.username,
                "role": payload.role,
                "permissions": payload.permissions,
                "auth_method": "jwt",
            }
        except AuthenticationError as e:
            # Fall back to Entra workload-identity federation (read-only AUDITOR).
            # Only active when KORENET_ENTRA_* env vars are configured; otherwise
            # returns None and the original KoreNet auth error is raised.
            entra_auth = _entra_federated_auth(credentials.credentials)
            if entra_auth:
                return entra_auth
            raise HTTPException(
                status_code=401,
                detail=str(e),
                headers={"WWW-Authenticate": "Bearer"},
            )

    def require_permission(self, permission: str) -> Callable:
        """
        Create a dependency that enforces a specific permission.

        Usage:
            @app.post("/api/v1/payments",
                       dependencies=[Depends(auth_mw.require_permission("payment:create"))])
        """
        from ..services.auth import AuthorizationError, Permission

        async def _check_permission(
            request: Request,
            credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
        ) -> Dict[str, Any]:
            # First authenticate
            auth_result = await self.require_auth(request, credentials)

            # LICK-authenticated requests have full permissions
            if auth_result.get("auth_method") == "lick":
                lick_perms = auth_result.get("permissions", [])
                if permission in lick_perms:
                    return auth_result
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied: {permission}",
                )

            # API key users get permission from their role
            if auth_result.get("auth_method") == "api_key":
                user = self._auth.get_user(auth_result["user_id"])
                if not user:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Permission denied: {permission}",
                    )
                try:
                    perm = Permission(permission)
                    if not user.has_permission(perm):
                        raise HTTPException(
                            status_code=403,
                            detail=f"Permission denied: {permission}",
                        )
                except ValueError:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Unknown permission: {permission}",
                    )
                return auth_result

            # JWT users: check permission from token
            perms = auth_result.get("permissions", [])
            if permission not in perms:
                # Double-check against role permissions
                user = self._auth.get_user(auth_result.get("user_id", ""))
                if user:
                    try:
                        perm = Permission(permission)
                        if not user.has_permission(perm):
                            raise HTTPException(
                                status_code=403,
                                detail=f"Permission denied: {permission}",
                            )
                    except ValueError:
                        raise HTTPException(
                            status_code=403,
                            detail=f"Unknown permission: {permission}",
                        )
                else:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Permission denied: {permission}",
                    )

            return auth_result

        return _check_permission


async def agent_plugin_auth_dependency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
) -> Dict[str, Any]:
    """Resolve the app-scoped M365 plugin authentication dependency."""
    middleware = getattr(request.app.state, "auth_middleware", None)
    if not isinstance(middleware, AuthMiddleware):
        logger.error(
            "M365 plugin auth middleware is unavailable: path=%s", request.url.path
        )
        raise HTTPException(
            status_code=503, detail="Authentication service unavailable"
        )
    return await middleware.require_agent_plugin_auth(request, credentials)


async def bearer_auth_dependency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
) -> Dict[str, Any]:
    """Resolve the app-scoped standard auth dependency.

    Module-level endpoints (outside ``create_app``) cannot capture the
    ``auth_mw`` closure, so this resolves it from ``app.state`` the same way
    ``agent_plugin_auth_dependency`` does.
    """
    middleware = getattr(request.app.state, "auth_middleware", None)
    if not isinstance(middleware, AuthMiddleware):
        logger.error(
            "Auth middleware is unavailable: path=%s", request.url.path
        )
        raise HTTPException(
            status_code=503, detail="Authentication service unavailable"
        )
    return await middleware.require_auth(request, credentials)


def require_auth(auth_engine: Any) -> AuthMiddleware:
    """Factory to create an AuthMiddleware instance."""
    return AuthMiddleware(auth_engine)


def require_permission(auth_engine: Any, permission: str) -> Callable:
    """Factory to create a permission-checking dependency."""
    mw = AuthMiddleware(auth_engine)
    return mw.require_permission(permission)
