"""Security primitives: LICK signing/verification and inbound JWT verification.

Fail-closed by construction. When signing is not provisioned or JWT
enforcement is on without a valid token, operations raise SecurityError rather
than degrading silently.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import jwt

from .config import Settings

_ALGORITHM = "HMAC-SHA256"

# Deterministic development key. Only usable when lick_allow_dev_key is True and
# no real key is provisioned. Never valid in production.
_DEV_LICK_KEY = "sanc-dev-lick-key-not-for-production-use-0000000000000000"


class SecurityError(Exception):
    """Raised when a security control cannot be satisfied (fail-closed)."""

    def __init__(self, code: str, message: str, http_status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def new_correlation_id() -> str:
    """Generate a fresh correlation id."""

    return str(uuid.uuid4())


@dataclass(frozen=True)
class LickSignature:
    """A LICK signature envelope over a canonical payload."""

    signature: str
    timestamp: str
    nonce: str
    key_id: str
    algorithm: str = _ALGORITHM

    def to_dict(self) -> Dict[str, str]:
        return {
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
            "keyId": self.key_id,
            "algorithm": self.algorithm,
        }


class LickSigner:
    """Signs authoritative outputs with an HMAC-SHA256 LICK signature."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if settings.lick_key:
            self._key = settings.lick_key
            self._key_id = "sanc-lick-primary"
        elif settings.lick_allow_dev_key:
            self._key = _DEV_LICK_KEY
            self._key_id = "sanc-lick-dev"
        else:
            self._key = ""
            self._key_id = "sanc-lick-unprovisioned"

    @property
    def enabled(self) -> bool:
        return bool(self._key)

    @staticmethod
    def _canonical(payload: Any) -> str:
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        )

    def sign(self, payload: Any) -> LickSignature:
        if not self._key:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "LICK signing key is not provisioned; refusing to emit unsigned output.",
                http_status=503,
            )
        timestamp = datetime.now(timezone.utc).isoformat()
        nonce = secrets.token_hex(16)
        canonical = self._canonical(payload)
        message = f"{timestamp}.{nonce}.{canonical}"
        digest = hmac.new(
            self._key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return LickSignature(
            signature=digest,
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def verify(self, payload: Any, signature: LickSignature) -> bool:
        if not self._key:
            return False
        message = f"{signature.timestamp}.{signature.nonce}.{self._canonical(payload)}"
        expected = hmac.new(
            self._key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature.signature)


class JwtVerifier:
    """Verifies inbound RS256 bearer tokens when enforcement is enabled."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self._settings.auth_enforce:
            return {"sub": "anonymous", "verified": False}
        if not token:
            raise SecurityError(
                "JWT_MISSING",
                "Authorization bearer token is required.",
                http_status=401,
            )
        if not self._settings.jwt_public_key:
            raise SecurityError(
                "JWT_PUBLIC_KEY_NOT_PROVISIONED",
                "Inbound JWT verification is enforced but no public key is provisioned.",
                http_status=503,
            )
        try:
            claims = jwt.decode(
                token,
                self._settings.jwt_public_key,
                algorithms=["RS256"],
                audience=self._settings.auth_audience,
                issuer=self._settings.auth_issuer,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise SecurityError(
                "JWT_INVALID",
                f"Bearer token verification failed: {exc}",
                http_status=401,
            ) from exc
        claims["verified"] = True
        return claims
