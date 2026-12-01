"""LICK signing + inbound JWT verification for Customer Journey / CX
Intelligence. Fail-closed: no signature -> no trust; enforced-but-unprovisioned
auth -> 503."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import jwt

from .config import Settings

# Dev-only LICK key; usable only when DELIVERY_LICK_ALLOW_DEV_KEY=true. Never prod.
_DEV_LICK_KEY = "delivery-dev-lick-key-not-for-production-use-000000000000000000000000"


class SecurityError(Exception):
    """Raised on any signing/verification failure. Carries an error code and an
    HTTP status so the app can fail closed."""

    def __init__(self, code: str, message: str, http_status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass(frozen=True)
class LickSignature:
    key_id: str
    signature: str
    timestamp: str
    nonce: str
    algorithm: str = "HMAC-SHA256"

    def to_dict(self) -> Dict[str, str]:
        return {
            "algorithm": self.algorithm,
            "keyId": self.key_id,
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
        }


class LickSigner:
    """Signs canonical JSON payloads with a per-service LICK HMAC-SHA256 key."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if settings.lick_key:
            self._key = settings.lick_key
            self._key_id = "delivery-lick-primary"
        elif settings.lick_allow_dev_key:
            self._key = _DEV_LICK_KEY
            self._key_id = "delivery-lick-dev"
        else:
            self._key = None
            self._key_id = "unprovisioned"

    @property
    def enabled(self) -> bool:
        return self._key is not None

    def sign(self, payload: Dict[str, Any]) -> LickSignature:
        if self._key is None:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "LICK signing key is not provisioned (NO_SIGNATURE_NO_TRUST)",
                http_status=503,
            )
        nonce = _b64url(uuid.uuid4().bytes)
        timestamp = datetime.now(timezone.utc).isoformat()
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        message = f"{timestamp}.{nonce}.{canonical}".encode("utf-8")
        digest = hmac.new(self._key.encode("utf-8"), message, hashlib.sha256).digest()
        return LickSignature(
            key_id=self._key_id,
            signature=_b64url(digest),
            timestamp=timestamp,
            nonce=nonce,
        )

    def verify(self, payload: Dict[str, Any], signature: Dict[str, str]) -> bool:
        if self._key is None:
            return False
        try:
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            message = (
                f"{signature['timestamp']}.{signature['nonce']}.{canonical}"
            ).encode("utf-8")
            expected = hmac.new(
                self._key.encode("utf-8"), message, hashlib.sha256
            ).digest()
            return hmac.compare_digest(
                _b64url(expected), signature.get("signature", "")
            )
        except (KeyError, ValueError):
            return False


class JwtVerifier:
    """Verifies inbound RS256 JWTs. When not enforced, requests are anonymous."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self._settings.auth_enforce:
            return {"sub": "anonymous", "enforced": False}
        if not token:
            raise SecurityError("JWT_MISSING", "Bearer token required", http_status=401)

        # Fleet service-token path: MCP intelligence callers authenticate with a
        # shared HS256 JWT (KORENET_JWT_SECRET) under the service-token contract.
        # Signature, exp/iat, iss and aud are all verified; anything else falls
        # through to RS256 fleet verification below.
        if self._settings.korenet_jwt_secret:
            try:
                import jwt as _jwt_svc  # PyJWT

                _svc_alg = _jwt_svc.get_unverified_header(token).get("alg")
            except Exception:
                _svc_alg = None
            if _svc_alg == "HS256":
                try:
                    claims = _jwt_svc.decode(
                        token,
                        self._settings.korenet_jwt_secret,
                        algorithms=["HS256"],
                        options={
                            "verify_aud": False,
                            "verify_iss": False,
                            "require": ["exp", "iat", "iss", "aud"],
                        },
                    )
                    if claims.get("iss") not in {
                        self._settings.korenet_jwt_issuer,
                        self._settings.auth_issuer,
                        "korenet.cloud",
                    } or claims.get("aud") not in {
                        self._settings.korenet_jwt_audience,
                        self._settings.auth_audience,
                        "api.korenet.cloud",
                    }:
                        raise SecurityError(
                            "JWT_CLAIMS_REJECTED",
                            "Service-token issuer/audience not recognised.",
                            http_status=401,
                        )
                    claims["verified"] = True
                    claims["_auth_method"] = "hs256-fleet-service"
                    return claims
                except SecurityError:
                    raise
                except Exception as exc:
                    raise SecurityError(
                        "JWT_INVALID",
                        f"JWT verification failed: {exc}",
                        http_status=401,
                    ) from exc

        if not self._settings.jwt_public_key:
            raise SecurityError(
                "JWT_KEY_NOT_PROVISIONED",
                "Inbound JWT public key not provisioned",
                http_status=503,
            )
        try:
            return jwt.decode(
                token,
                self._settings.jwt_public_key,
                algorithms=["RS256"],
                audience=self._settings.auth_audience,
                issuer=self._settings.auth_issuer,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise SecurityError(
                "JWT_INVALID", f"JWT verification failed: {exc}", http_status=401
            ) from exc
