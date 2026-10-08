"""Security primitives: LICK sovereign signing and inbound RS256 JWT verification.

The service signs every lineage report with a LICK HMAC-SHA256 signature over
the canonical JSON of the report body. Inbound requests are optionally verified
against an RS256 JWT (issuer/audience pinned). Both primitives fail closed: a
missing signing key or verification key raises rather than silently degrading.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .config import Settings

try:  # pragma: no cover - import guard exercised only when PyJWT is absent
    import jwt as _pyjwt

    _JWT_AVAILABLE = True
except Exception:  # pragma: no cover
    _pyjwt = None  # type: ignore[assignment]
    _JWT_AVAILABLE = False

_LICK_ALGORITHM = "HMAC-SHA256"
_KEY_ID_PRIMARY = "lin-lick-primary"
_KEY_ID_DEV = "lin-lick-dev"
_REQUIRED_CLAIMS = ["exp", "iat", "iss", "aud"]


class SecurityError(Exception):
    """Raised on any signing or verification failure. Carries an HTTP status."""

    def __init__(self, code: str, message: str, http_status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def new_correlation_id() -> str:
    """Generate a fresh correlation identifier."""

    return str(uuid.uuid4())


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass(frozen=True)
class LickSignature:
    """A LICK signature envelope."""

    signature: str
    timestamp: str
    nonce: str
    key_id: str
    algorithm: str = _LICK_ALGORITHM

    def to_dict(self) -> Dict[str, str]:
        return {
            "algorithm": self.algorithm,
            "keyId": self.key_id,
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
        }


class LickSigner:
    """HMAC-SHA256 signer over canonical JSON payloads."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._key = settings.effective_lick_key
        if self._key and settings.lick_key:
            self._key_id = _KEY_ID_PRIMARY
        else:
            self._key_id = _KEY_ID_DEV

    @property
    def enabled(self) -> bool:
        return self._key is not None

    @property
    def key_id(self) -> str:
        return self._key_id

    @staticmethod
    def _canonical(payload: Any) -> str:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)

    def _digest(self, timestamp: str, nonce: str, canonical: str) -> str:
        message = f"{timestamp}.{nonce}.{canonical}".encode("utf-8")
        mac = hmac.new(self._key.encode("utf-8"), message, hashlib.sha256)
        return _b64url(mac.digest())

    def sign(self, payload: Any) -> LickSignature:
        if self._key is None:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "LICK signing key is not provisioned; refusing to sign.",
                http_status=503,
            )
        timestamp = str(int(time.time()))
        nonce = secrets.token_hex(16)
        canonical = self._canonical(payload)
        signature = self._digest(timestamp, nonce, canonical)
        return LickSignature(
            signature=signature,
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def verify(self, payload: Any, signature: LickSignature) -> bool:
        if self._key is None:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "LICK signing key is not provisioned; cannot verify.",
                http_status=503,
            )
        canonical = self._canonical(payload)
        expected = self._digest(signature.timestamp, signature.nonce, canonical)
        return hmac.compare_digest(expected, signature.signature)


class JwtVerifier:
    """Inbound RS256 JWT verifier with pinned issuer and audience."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    @staticmethod
    def _unverified_claims(token: str) -> Dict[str, Any]:
        try:
            _, payload_b64, _ = token.split(".")
        except ValueError:
            return {}
        try:
            decoded = _b64url_decode(payload_b64)
            claims = json.loads(decoded)
        except Exception:
            return {}
        if not isinstance(claims, dict):
            return {}
        return claims

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self._settings.auth_enforce:
            claims: Dict[str, Any] = {}
            if token:
                claims = dict(self._unverified_claims(token))
            claims["_verified"] = False
            claims.setdefault("sub", "anonymous")
            return claims

        if not token:
            raise SecurityError(
                "JWT_MISSING",
                "Authorization bearer token is required.",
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

        public_key = self._settings.jwt_public_key
        if not public_key:
            raise SecurityError(
                "JWT_KEY_NOT_PROVISIONED",
                "JWT verification key is not provisioned; refusing to verify.",
                http_status=503,
            )

        if not _JWT_AVAILABLE:  # pragma: no cover - depends on runtime deps
            raise SecurityError(
                "JWT_KEY_NOT_PROVISIONED",
                "JWT library is not available; cannot verify token.",
                http_status=503,
            )

        try:
            claims = _pyjwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
                audience=self._settings.auth_audience,
                issuer=self._settings.auth_issuer,
                options={"require": _REQUIRED_CLAIMS},
            )
        except Exception as exc:  # pragma: no cover - exercised via integration
            raise SecurityError(
                "JWT_INVALID",
                f"JWT verification failed: {exc}",
                http_status=401,
            ) from exc

        result = dict(claims)
        result["_verified"] = True
        return result
