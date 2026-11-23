"""Q.U.E.S.T. security primitives for the Settlement Intelligence Engine.

Provides:
  * `new_correlation_id()` — RFC 4122 v4 correlation id.
  * `LickSigner` — per-service HMAC-SHA256 LICK signatures on every
    authoritative output (NO_SIGNATURE_NO_TRUST). Fails closed when no key
    is provisioned (unless an explicit dev key is allowed).
  * `JwtVerifier` — inbound RS256 JWT verification (issuer + audience +
    expiry). Fails closed when enforcement is on and no public key exists.

No secret is ever hardcoded; keys are read from `Settings` (populated from
Key Vault in production).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .config import Settings


class SecurityError(Exception):
    """Raised on any fail-closed security condition."""

    def __init__(self, code: str, message: str, http_status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


# Development-only LICK key. Only usable when `lick_allow_dev_key` is set,
# which never happens in production configuration.
_DEV_LICK_KEY = "sie-dev-lick-key-not-for-production-use-0000000000000000"


@dataclass
class LickSignature:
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

    def to_dict(self) -> Dict[str, str]:
        return {
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
            "keyId": self.key_id,
            "algorithm": "HMAC-SHA256",
        }


class LickSigner:
    """Signs canonical JSON payloads with a per-service HMAC-SHA256 key."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        key = settings.lick_key
        if key is None and settings.lick_allow_dev_key:
            key = _DEV_LICK_KEY
        self._key = key.encode("utf-8") if key else None
        self._key_id = "sie-lick-dev" if key == _DEV_LICK_KEY else "sie-lick-primary"

    @property
    def enabled(self) -> bool:
        return self._key is not None

    def sign(self, payload: Dict[str, Any]) -> LickSignature:
        """Return a LICK signature over the canonical form of `payload`.

        Fails closed (SecurityError) when no LICK key is provisioned.
        """
        if self._key is None:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "SIE LICK signing key is not provisioned; refusing to emit "
                "an unsigned authoritative output (NO_SIGNATURE_NO_TRUST).",
                http_status=503,
            )
        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        )
        message = f"{timestamp}.{nonce}.{canonical}".encode("utf-8")
        digest = hmac.new(self._key, message, hashlib.sha256).digest()
        return LickSignature(
            signature=_b64url(digest),
            timestamp=timestamp,
            nonce=nonce,
            key_id=self._key_id,
        )

    def verify(self, payload: Dict[str, Any], sig: LickSignature) -> bool:
        if self._key is None:
            return False
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        )
        message = f"{sig.timestamp}.{sig.nonce}.{canonical}".encode("utf-8")
        expected = hmac.new(self._key, message, hashlib.sha256).digest()
        try:
            provided = _b64url_decode(sig.signature)
        except Exception:
            return False
        return hmac.compare_digest(expected, provided)


class JwtVerifier:
    """Verifies inbound RS256 JWTs against issuer/audience/expiry.

    Uses PyJWT when a public key is provisioned. When enforcement is enabled
    but no key exists, verification fails closed.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self._settings.auth_enforce:
            # Report-only mode: attempt best-effort decode without verification.
            if not token:
                return {"sub": "anonymous", "verified": False}
            try:
                payload = self._unverified_claims(token)
                payload["verified"] = False
                return payload
            except Exception:
                return {"sub": "anonymous", "verified": False}

        if not token:
            raise SecurityError(
                "JWT_MISSING", "Authorization bearer token required.", http_status=401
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
                "Inbound JWT verification key is not provisioned; failing closed.",
                http_status=503,
            )
        try:
            import jwt  # PyJWT

            claims = jwt.decode(
                token,
                self._settings.jwt_public_key,
                algorithms=["RS256"],
                audience=self._settings.auth_audience,
                issuer=self._settings.auth_issuer,
                options={"require": ["exp", "iat", "iss", "aud"]},
            )
            claims["verified"] = True
            return claims
        except SecurityError:
            raise
        except Exception as exc:  # invalid signature / expired / wrong aud
            raise SecurityError(
                "JWT_INVALID", f"JWT verification failed: {exc}", http_status=401
            ) from exc

    @staticmethod
    def _unverified_claims(token: str) -> Dict[str, Any]:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("malformed JWT")
        return json.loads(_b64url_decode(parts[1]).decode("utf-8"))
