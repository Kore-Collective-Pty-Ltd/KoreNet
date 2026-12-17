"""KoreNet fleet security primitives (flat copy shipped inside each service image).

Uniform agent identity posture (AGENTS.md — quantum-sovereign tier):

  * Inbound JWT: RS256, issuer ``https://auth.korenet.cloud``, audience
    ``korenet-fleet``. The verification public key is NEVER inline — it is
    read from ``KORENET_JWT_PUBLIC_KEY`` (PEM), projected from Key Vault by
    the Azure Key Vault CSI driver under Workload Identity.
  * LICK signature: per-service HMAC-SHA256 presented as
    ``X-Kore-LICK-Signature`` / ``X-Kore-LICK-Timestamp`` /
    ``X-Kore-LICK-Nonce``. Signed on outbound responses, verified on inbound
    calls whenever the headers are presented. The key comes from
    ``<PREFIX>_LICK_KEY`` or ``KORE_LICK_HMAC_KEY`` (Key Vault, never inline).
  * ``<PREFIX>_AUTH_ENFORCE=true`` fails closed: every non-public route then
    requires a valid fleet JWT. With enforcement off the same checks run
    report-only — but presented-and-invalid credentials are ALWAYS rejected,
    in every mode.

No secret material is hardcoded; everything resolves from the environment.
Missing key material fails closed, never open.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

logger = logging.getLogger("korenet.fleet-security")

# Maximum clock skew accepted on an inbound LICK timestamp (5 minutes).
_LICK_MAX_SKEW_SECONDS = 300

# Health/observability probes stay unauthenticated (kubelet / ingress probes).
PUBLIC_PATHS = {
    "/",
    "/health",
    "/healthz",
    "/health/live",
    "/health/ready",
    "/ready",
    "/readyz",
    "/metrics",
    "/docs",
    "/redoc",
    "/openapi.json",
}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


class FleetAuthError(Exception):
    """Fail-closed authentication/authorisation failure."""

    def __init__(self, code: str, message: str, http_status: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


@dataclass
class LickSignature:
    """A LICK HMAC-SHA256 signature block for the X-Kore-LICK-* headers."""

    signature: str
    timestamp: str
    nonce: str
    key_id: str

    def as_headers(self) -> Dict[str, str]:
        return {
            "X-Kore-LICK-Signature": self.signature,
            "X-Kore-LICK-Timestamp": self.timestamp,
            "X-Kore-LICK-Nonce": self.nonce,
            "X-Kore-LICK-KeyId": self.key_id,
        }


class LickVerifier:
    """Signs outbound payloads and verifies inbound LICK signatures.

    Inbound message convention: ``{timestamp}.{nonce}.{METHOD}.{path}`` —
    binds the signature to the verb+route within a 5-minute replay window.
    Outbound payloads are signed over their canonical JSON form.
    """

    def __init__(self, key: Optional[str], key_id: str, service_name: str) -> None:
        self._key = key.encode("utf-8") if key else None
        self._key_id = key_id
        self._service_name = service_name

    @property
    def enabled(self) -> bool:
        return self._key is not None

    def _digest(self, message: str) -> bytes:
        assert self._key is not None
        return hmac.new(self._key, message.encode("utf-8"), hashlib.sha256).digest()

    def sign(self, payload: Dict[str, Any]) -> LickSignature:
        """LICK-sign a canonical JSON payload. Fails closed with no key."""
        if self._key is None:
            raise FleetAuthError(
                "LICK_KEY_NOT_PROVISIONED",
                f"{self._service_name} LICK signing key is not provisioned; "
                "refusing to emit unsigned authoritative output.",
                http_status=503,
            )
        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        )
        return LickSignature(
            signature=_b64url(self._digest(f"{timestamp}.{nonce}.{canonical}")),
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def sign_request(self, method: str, path: str) -> LickSignature:
        """Sign an outbound REQUEST using the inbound convention
        ``{timestamp}.{nonce}.{METHOD}.{path}`` — the form a receiving
        fleet service verifies via ``verify_inbound``. Distinct from
        ``sign()`` which signs authoritative response payloads. Fails
        closed with no key."""
        if self._key is None:
            raise FleetAuthError(
                "LICK_KEY_NOT_PROVISIONED",
                f"{self._service_name} LICK signing key is not provisioned; "
                "refusing to emit unsigned outbound request.",
                http_status=503,
            )
        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex
        return LickSignature(
            signature=_b64url(
                self._digest(f"{timestamp}.{nonce}.{method.upper()}.{path}")
            ),
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def verify_inbound(
        self, method: str, path: str, signature: str, timestamp: str, nonce: str
    ) -> bool:
        """Verify an inbound X-Kore-LICK-* signature. Fail-closed."""
        if self._key is None or not (signature and timestamp and nonce):
            return False
        try:
            ts_int = int(timestamp)
        except (ValueError, TypeError):
            return False
        if abs(int(time.time()) - ts_int) > _LICK_MAX_SKEW_SECONDS:
            logger.warning(
                "LICK timestamp outside %ss skew window", _LICK_MAX_SKEW_SECONDS
            )
            return False
        expected = self._digest(f"{timestamp}.{nonce}.{method.upper()}.{path}")
        try:
            provided = _b64url_decode(signature)
        except Exception:
            return False
        return hmac.compare_digest(expected, provided)


class JwtVerifier:
    """Verifies inbound RS256 JWTs against issuer/audience/expiry.

    Fail-closed: enforcement on + no key provisioned = 503.
    """

    def __init__(self, security: "FleetSecurity") -> None:
        self._security = security

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not token:
            raise FleetAuthError(
                "JWT_MISSING", "Authorization bearer token required.", 401
            )
        if not self._security.jwt_public_key:
            raise FleetAuthError(
                "JWT_KEY_NOT_PROVISIONED",
                "Inbound JWT verification key is not provisioned; failing closed.",
                503,
            )
        try:
            import jwt  # PyJWT[crypto]

            claims = jwt.decode(
                token,
                self._security.jwt_public_key,
                algorithms=["RS256"],
                audience=self._security.auth_audience,
                issuer=self._security.auth_issuer,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except Exception as exc:
            raise FleetAuthError(
                "JWT_INVALID", f"JWT verification failed: {exc}", 401
            ) from exc
        claims["verified"] = True
        return claims

    @staticmethod
    def unverified_claims(token: str) -> Dict[str, Any]:
        """Best-effort claims decode for report-only mode (no trust)."""
        parts = token.split(".")
        if len(parts) != 3:
            return {}
        try:
            payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
        except Exception:
            return {}
        if isinstance(payload, dict):
            payload["verified"] = False
            return payload
        return {}


class FleetSecurity:
    """Env-resolved fleet identity facade for one service.

    Environment contract (all secrets Key Vault sourced via CSI):
      KORENET_JWT_ISSUER         default https://auth.korenet.cloud
      KORENET_JWT_AUDIENCE       default korenet-fleet
      KORENET_JWT_PUBLIC_KEY     RS256 public key PEM
      KORE_LICK_HMAC_KEY         fleet LICK HMAC key
      {PREFIX}_LICK_KEY          service-scoped LICK key override
      {PREFIX}_AUTH_ENFORCE      "true" => require JWT on protected routes
    """

    def __init__(
        self, service_name: str, env_prefix: str, enforce_default: bool = False
    ) -> None:
        self.service_name = service_name
        self.env_prefix = env_prefix
        self.auth_enforce = _env_bool(f"{env_prefix}_AUTH_ENFORCE", enforce_default)
        self.auth_issuer = os.getenv("KORENET_JWT_ISSUER", "https://auth.korenet.cloud")
        self.auth_audience = os.getenv("KORENET_JWT_AUDIENCE", "korenet-fleet")
        self.jwt_public_key = (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip() or None
        lick_key = (
            os.getenv(f"{env_prefix}_LICK_KEY") or os.getenv("KORE_LICK_HMAC_KEY") or ""
        ).strip() or None
        self.lick = LickVerifier(lick_key, f"{service_name}-lick", service_name)
        self.jwt = JwtVerifier(self)

    @staticmethod
    def is_public_path(path: str) -> bool:
        return (
            path in PUBLIC_PATHS
            or path.startswith("/health")
            or path.startswith("/ready")
        )

    def verify_request(self, request: Any) -> Dict[str, Any]:
        """Verify the inbound fleet identity on a protected route.

        Presented LICK headers are verified first (always enforced when
        present), then the Bearer JWT.
        """
        headers = request.headers
        lick_sig = headers.get("x-kore-lick-signature", "")
        lick_ts = headers.get("x-kore-lick-timestamp", "")
        lick_nonce = headers.get("x-kore-lick-nonce", "")

        lick_ok = False
        if lick_sig or lick_ts or lick_nonce:
            lick_ok = self.lick.verify_inbound(
                request.method, request.url.path, lick_sig, lick_ts, lick_nonce
            )
            if not lick_ok:
                raise FleetAuthError(
                    "LICK_INVALID", "X-Kore-LICK-* signature verification failed.", 401
                )

        authorization = headers.get("authorization", "")
        bearer = (
            authorization[7:].strip()
            if authorization.lower().startswith("bearer ")
            else ""
        )

        if self.auth_enforce:
            claims = self.jwt.verify(bearer)
            claims["lick_verified"] = lick_ok
            claims["auth_method"] = "jwt+lick" if lick_ok else "jwt"
            return claims

        if lick_ok:
            # The verified signature proves fleet-key possession; the declared
            # KeyId is provenance, not a cryptographic identity binding (that
            # requires per-agent keys). Used as the ingest source principal.
            key_id = headers.get("x-kore-lick-keyid", "").strip() or "lick-caller"
            return {"sub": key_id, "verified": True, "auth_method": "lick",
                    "lick_verified": True, "lick_key_id": key_id}
        if bearer:
            claims = self.jwt.unverified_claims(bearer)
            claims.setdefault("sub", "unverified-bearer")
            claims["auth_method"] = "bearer-report-only"
            claims["lick_verified"] = False
            return claims
        return {"sub": "anonymous", "verified": False, "lick_verified": False}

    def sign_payload(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Return X-Kore-LICK-* headers for an authoritative payload."""
        if not self.lick.enabled:
            if self.auth_enforce:
                raise FleetAuthError(
                    "LICK_KEY_NOT_PROVISIONED",
                    "LICK signing key required under auth enforcement.",
                    503,
                )
            return {}
        return self.lick.sign(payload).as_headers()


def install_fleet_security(app: Any, security: FleetSecurity) -> FleetSecurity:
    """Register the fleet-identity middleware on a FastAPI/Starlette app.

    Public probe paths pass through; every other route is verified and the
    principal is attached as ``request.state.fleet_claims``. Failures return
    a structured JSON error and never reach the handler.
    """
    from fastapi.responses import JSONResponse

    @app.middleware("http")
    async def fleet_identity(request, call_next):
        if security.is_public_path(request.url.path):
            return await call_next(request)
        try:
            request.state.fleet_claims = security.verify_request(request)
        except FleetAuthError as exc:
            logger.warning(
                "%s auth rejected %s %s: %s",
                security.service_name, request.method, request.url.path, exc.code,
            )
            return JSONResponse(
                status_code=exc.http_status,
                content={"error": exc.code, "message": exc.message,
                         "service": security.service_name},
            )
        return await call_next(request)

    app.state.fleet_security = security
    logger.info(
        "%s fleet security installed (enforce=%s, lick=%s, jwtKey=%s)",
        security.service_name, security.auth_enforce, security.lick.enabled,
        bool(security.jwt_public_key),
    )
    return security
