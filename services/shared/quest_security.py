"""Q.U.E.S.T. request validation — the KoreNet security enforcement primitive.

Doctrine: SECURITY_MODEL = Q.U.E.S.T. (mTLS + JWT + KoreID), with the request
middleware performing three checks in order:

    1. identity  — a valid RS256 JWT (issuer/audience/exp), key from Key Vault.
    2. signature — a valid per-agent LICK HMAC-SHA256 over (timestamp.nonce.body),
                   fresh + non-replayed. NO_SIGNATURE_NO_TRUST.
    3. koreid    — the request carries a structurally-valid KoreID. NO_KOREID_NO_DATA.

Keys are never hardcoded: the JWT verification key and per-agent LICK keys are
sourced from Azure Key Vault (via Workload Identity), surfaced to this process as
env/CSI-mounted material. If a required key is not provisioned the validator fails
closed (HTTP 503) rather than trusting the request (NO_SILENT_FAILURES).

JWT verification uses PyJWT (RS256 per doctrine; HS256 supported for dev/test).
LICK + KoreID checks use the standard library only.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional

import jwt  # PyJWT
import koreid

__all__ = [
    "QuestError",
    "QuestConfig",
    "NonceCache",
    "QuestValidator",
    "env_lick_resolver",
]


class QuestError(Exception):
    """A failed Q.U.E.S.T. check. Carries the HTTP status and which check failed."""

    def __init__(
        self, message: str, *, status: int = 401, check: str = "identity"
    ) -> None:
        super().__init__(message)
        self.status = status
        self.check = check


def env_lick_resolver(agent_id: str) -> Optional[str]:
    """Default per-agent LICK key resolver: env material (populated from Key Vault).

    Looks up ``LICK_KEY_<AGENT_ID>`` (agent id upper-cased, non-alnum -> ``_``),
    then falls back to ``KORENET_LICK_HMAC_KEY``. Returns None if unprovisioned.
    """
    if agent_id:
        safe = "".join(c if c.isalnum() else "_" for c in agent_id).upper()
        v = os.getenv(f"LICK_KEY_{safe}")
        if v:
            return v
    return os.getenv("KORENET_LICK_HMAC_KEY") or None


@dataclass
class QuestConfig:
    issuer: str
    audience: str
    jwt_algorithm: str = "RS256"
    jwt_key: Optional[str] = None  # RS256 public PEM or HS256 secret (from Key Vault)
    jwks_url: Optional[str] = None  # OIDC JWKS endpoint (preferred for RS256)
    lick_key_resolver: Callable[[str], Optional[str]] = env_lick_resolver
    max_skew_seconds: int = 300
    authorization_header: str = "authorization"
    koreid_header: str = "x-kore-id"
    agent_header: str = "x-kore-agent-id"
    signature_header: str = "x-kore-lick-signature"
    timestamp_header: str = "x-kore-lick-timestamp"
    nonce_header: str = "x-kore-lick-nonce"

    @classmethod
    def from_env(cls) -> "QuestConfig":
        issuer = os.getenv("KORENET_JWT_ISSUER", "https://auth.korenet.cloud")
        # JWKS is used only when an explicit, real endpoint is provided. We do NOT
        # auto-derive it from the issuer, because many KoreNet hosts return a
        # catch-all login redirect for unknown paths (no public JWKS). When unset,
        # the static Key Vault public key is used; if neither is provisioned, JWT
        # verification fails closed (503).
        jwks_url = os.getenv("KORENET_JWKS_URL") or None
        return cls(
            issuer=issuer,
            audience=os.getenv("KORENET_JWT_AUDIENCE", "korenet-fleet"),
            jwt_algorithm=os.getenv("KORENET_JWT_ALGORITHM", "RS256"),
            # Static PEM (RS256) or secret (HS256) from Key Vault, if JWKS is unused.
            jwt_key=os.getenv("KORENET_JWT_PUBLIC_KEY")
            or os.getenv("KORENET_JWT_SECRET"),
            jwks_url=jwks_url,
        )


class NonceCache:
    """In-memory sliding-window replay guard. Production: back with Redis/Cosmos."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._seen: Dict[str, float] = {}

    def _evict(self) -> None:
        now = self._clock()
        for n, exp in list(self._seen.items()):
            if exp <= now:
                del self._seen[n]

    def seen(self, nonce: str) -> bool:
        self._evict()
        return nonce in self._seen

    def add(self, nonce: str, expires_at: float) -> None:
        self._seen[nonce] = expires_at


class QuestValidator:
    """Runs the three ordered Q.U.E.S.T. checks; fail-closed on every violation."""

    def __init__(
        self,
        config: QuestConfig,
        *,
        clock: Callable[[], float] = time.time,
        nonce_cache: Optional[NonceCache] = None,
    ) -> None:
        self.config = config
        self._clock = clock
        self._nonces = nonce_cache or NonceCache(clock)
        self._jwk_client = None

    def _jwks(self):
        if self._jwk_client is None:
            self._jwk_client = jwt.PyJWKClient(self.config.jwks_url)
        return self._jwk_client

    # ---- 1. identity -----------------------------------------------------
    def verify_jwt(self, token: str) -> Dict[str, Any]:
        if not token:
            raise QuestError("missing bearer token", status=401, check="identity")
        if self.config.jwks_url:
            # Production path: resolve the signing key from the issuer's live JWKS.
            try:
                key = self._jwks().get_signing_key_from_jwt(token).key
            except Exception as exc:  # unreachable JWKS or unknown kid
                raise QuestError(
                    f"invalid JWT (jwks): {exc}", status=401, check="identity"
                ) from exc
        elif self.config.jwt_key:
            key = self.config.jwt_key
        else:
            raise QuestError(
                "JWT verification key not provisioned (Key Vault/JWKS)",
                status=503,
                check="identity",
            )
        try:
            return jwt.decode(
                token,
                key,
                algorithms=[self.config.jwt_algorithm],
                audience=self.config.audience,
                issuer=self.config.issuer,
                options={"require": ["exp", "iat"]},
            )
        except jwt.PyJWTError as exc:
            raise QuestError(
                f"invalid JWT: {exc}", status=401, check="identity"
            ) from exc

    # ---- 2. signature (LICK) --------------------------------------------
    @staticmethod
    def _lick_message(timestamp: str, nonce: str, body: bytes) -> bytes:
        body_hash = hashlib.sha256(body or b"").hexdigest()
        return f"{timestamp}.{nonce}.{body_hash}".encode("utf-8")

    def sign_lick(self, key: str, timestamp: str, nonce: str, body: bytes) -> str:
        """Helper to compute a LICK signature (used by clients and tests)."""
        return hmac.new(
            key.encode("utf-8"),
            self._lick_message(timestamp, nonce, body),
            hashlib.sha256,
        ).hexdigest()

    def verify_lick(
        self, agent_id: str, timestamp: str, nonce: str, body: bytes, signature: str
    ) -> bool:
        # NO_SIGNATURE_NO_TRUST: all material must be present.
        if not (agent_id and timestamp and nonce and signature):
            raise QuestError(
                "missing LICK signature material", status=403, check="signature"
            )
        try:
            ts = int(timestamp)
        except (TypeError, ValueError):
            raise QuestError("invalid LICK timestamp", status=403, check="signature")
        if abs(self._clock() - ts) > self.config.max_skew_seconds:
            raise QuestError("stale LICK timestamp", status=403, check="signature")
        if self._nonces.seen(nonce):
            raise QuestError("replayed LICK nonce", status=403, check="signature")
        key = self.config.lick_key_resolver(agent_id)
        if not key:
            raise QuestError(
                f"LICK key not provisioned for agent {agent_id!r}",
                status=503,
                check="signature",
            )
        expected = self.sign_lick(key, timestamp, nonce, body)
        if not hmac.compare_digest(expected, signature):
            raise QuestError("LICK signature mismatch", status=403, check="signature")
        self._nonces.add(nonce, ts + self.config.max_skew_seconds)
        return True

    # ---- 3. koreid -------------------------------------------------------
    def verify_koreid(self, value: Optional[str]) -> str:
        if not value:
            raise QuestError(
                "missing KoreID (NO_KOREID_NO_DATA)", status=400, check="koreid"
            )
        if not koreid.is_valid(value):
            raise QuestError(f"invalid KoreID: {value!r}", status=400, check="koreid")
        return value

    # ---- orchestration ---------------------------------------------------
    def validate(self, headers: Mapping[str, str], body: bytes = b"") -> Dict[str, Any]:
        """Run all three checks in order and return the request security context."""
        h = {str(k).lower(): v for k, v in dict(headers).items()}

        auth = h.get(self.config.authorization_header, "")
        token = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
        claims = self.verify_jwt(token)

        self.verify_lick(
            h.get(self.config.agent_header, ""),
            h.get(self.config.timestamp_header, ""),
            h.get(self.config.nonce_header, ""),
            body,
            h.get(self.config.signature_header, ""),
        )

        kid = self.verify_koreid(h.get(self.config.koreid_header))
        return {
            "claims": claims,
            "agent_id": h.get(self.config.agent_header),
            "kore_id": kid,
        }
