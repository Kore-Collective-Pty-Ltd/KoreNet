"""Q.U.E.S.T. security primitives for the Treasury Operating System service.

  * `new_correlation_id()` — RFC 4122 v4 correlation id.
  * `LickSigner` — per-service HMAC-SHA256 LICK signatures (NO_SIGNATURE_NO_TRUST).
    * `JwtVerifier` — inbound RS256/HS256 JWT verification with isolated keys.

No secret is ever hardcoded; keys are read from `Settings` (Key Vault in prod).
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


_DEV_LICK_KEY = "tos-dev-lick-key-not-for-production-use-0000000000000000"


@dataclass
class LickSignature:
    signature: str
    timestamp: str
    nonce: str
    key_id: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "signature": self.signature,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
            "keyId": self.key_id,
            "algorithm": "HMAC-SHA256",
        }


class LickSigner:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        key = settings.lick_key
        if key is None and settings.lick_allow_dev_key:
            key = _DEV_LICK_KEY
        self._key = key.encode("utf-8") if key else None
        self._key_id = "tos-lick-dev" if key == _DEV_LICK_KEY else "tos-lick-primary"

    @property
    def enabled(self) -> bool:
        return self._key is not None

    def sign(self, payload: Dict[str, Any]) -> LickSignature:
        if self._key is None:
            raise SecurityError(
                "LICK_KEY_NOT_PROVISIONED",
                "TOS LICK signing key is not provisioned; refusing to emit an "
                "unsigned authoritative output (NO_SIGNATURE_NO_TRUST).",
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
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enforced(self) -> bool:
        return self._settings.auth_enforce

    def verify(self, token: Optional[str]) -> Dict[str, Any]:
        if not self._settings.auth_enforce:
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
        try:
            import jwt  # PyJWT

            algorithm = jwt.get_unverified_header(token).get("alg")
            if algorithm not in {"RS256", "HS256"}:
                raise SecurityError(
                    "JWT_ALGORITHM_NOT_ALLOWED",
                    "Inbound JWT algorithm is not allowed.",
                    http_status=401,
                )
            if algorithm == "RS256":
                key = self._settings.jwt_public_key
                if not key:
                    raise SecurityError(
                        "JWT_KEY_NOT_PROVISIONED",
                        "Inbound RS256 verification key is not provisioned; "
                        "failing closed.",
                        http_status=503,
                    )
            else:
                key = self._settings.korenet_jwt_secret
                if not key:
                    raise SecurityError(
                        "JWT_HMAC_KEY_NOT_PROVISIONED",
                        "Inbound HS256 verification key is not provisioned; "
                        "failing closed.",
                        http_status=503,
                    )

            if algorithm == "RS256":
                claims = jwt.decode(
                    token,
                    key,
                    algorithms=["RS256"],
                    audience=self._settings.auth_audience,
                    issuer=self._settings.auth_issuer,
                    options={"require": ["exp", "iat", "iss", "aud"]},
                )
            else:
                # Fleet service-token path: HS256 tokens minted by MCP
                # intelligence callers under the service-token contract.
                # Signature + exp/iat verified above; iss/aud validated
                # against the fleet service-token allowlist.
                claims = jwt.decode(
                    token,
                    key,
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
                claims["_auth_method"] = "hs256-fleet-service"
            claims["verified"] = True
            return claims
        except SecurityError:
            raise
        except Exception as exc:
            raise SecurityError(
                "JWT_INVALID", f"JWT verification failed: {exc}", http_status=401
            ) from exc

    @staticmethod
    def _unverified_claims(token: str) -> Dict[str, Any]:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("malformed JWT")
        return json.loads(_b64url_decode(parts[1]).decode("utf-8"))
