"""Security primitives: LICK sovereign signing and inbound JWT verification.

The service is fail-closed. When LICK signing is requested without a provisioned key
the signer raises :class:`SecurityError` with ``LICK_KEY_NOT_PROVISIONED`` (503) — no
signature, no trust. When authentication enforcement is enabled a valid RS256 bearer
token is mandatory.
"""

from __future__ import annotations

import base64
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

_LICK_ALGORITHM = "HMAC-SHA256"


class SecurityError(Exception):
    """Raised for any authentication or signing failure. Carries an HTTP status."""

    def __init__(self, code: str, message: str, http_status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def new_correlation_id() -> str:
    """Return a fresh RFC 4122 v4 correlation identifier."""

    return str(uuid.uuid4())


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass(frozen=True)
class LickSignature:
    """A LICK HMAC-SHA256 signature envelope."""

    signature: str
    timestamp: str
    nonce: str
    key_id: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "algorithm": _LICK_ALGORITHM,
            "keyId": self.key_id,
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
        }


class LickSigner:
    """Signs canonical JSON payloads with a Key Vault-provisioned LICK key.

    Falls back to a clearly-marked development key only when
    ``DR_LICK_ALLOW_DEV_KEY`` is enabled.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if settings.lick_key:
            self._key = settings.lick_key
            self._key_id = "dr-lick-primary"
        elif settings.lick_allow_dev_key:
            self._key = settings.dev_lick_key
            self._key_id = "dr-lick-dev"
        else:
            self._key = ""
            self._key_id = ""

    @property
    def enabled(self) -> bool:
        return bool(self._key)

    @property
    def key_id(self) -> str:
        return self._key_id

    @staticmethod
    def _canonical(payload: Dict[str, Any]) -> str:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)

    def sign(self, payload: Dict[str, Any]) -> LickSignature:
        if not self.enabled:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "LICK signing key is not provisioned; refusing to emit an unsigned "
                "authoritative artifact (NO_SIGNATURE_NO_TRUST).",
                http_status=503,
            )
        timestamp = datetime.now(timezone.utc).isoformat()
        nonce = secrets.token_hex(16)
        canonical = self._canonical(payload)
        message = f"{timestamp}.{nonce}.{canonical}".encode("utf-8")
        digest = hmac.new(self._key.encode("utf-8"), message, hashlib.sha256).digest()
        return LickSignature(
            signature=_b64url(digest),
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def verify(self, payload: Dict[str, Any], signature: LickSignature) -> bool:
        if not self.enabled:
            return False
        canonical = self._canonical(payload)
        message = f"{signature.timestamp}.{signature.nonce}.{canonical}".encode("utf-8")
        expected = hmac.new(self._key.encode("utf-8"), message, hashlib.sha256).digest()
        try:
            provided = _b64url_decode(signature.signature)
        except (ValueError, base64.binascii.Error):  # type: ignore[attr-defined]
            return False
        return hmac.compare_digest(expected, provided)


class JwtVerifier:
    """Verifies inbound RS256 bearer tokens when enforcement is enabled."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    @staticmethod
    def _unverified_claims(token: str) -> Dict[str, Any]:
        try:
            return jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError:
            return {}

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self.enforced:
            claims = self._unverified_claims(token) if token else {}
            claims.setdefault("sub", "anonymous")
            claims["_verified"] = False
            return claims

        if not token:
            raise SecurityError(
                "JWT_MISSING",
                "Authentication is enforced but no bearer token was supplied.",
                http_status=401,
            )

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
                    claims["_verified"] = True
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
                "Authentication is enforced but no verification key is provisioned.",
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
                f"Bearer token rejected: {exc}",
                http_status=401,
            ) from exc
        claims["_verified"] = True
        return claims
