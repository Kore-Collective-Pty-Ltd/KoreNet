"""Sovereign Identity & Trust Layer (foundation capability #3).

Server-side trust primitives for humans, agents, and devices:

  * KoreID auth tokens  — HMAC-SHA256 signed, expiring, anti-replay nonce.
  * Verifiable credentials (VC) — signed issuer→subject claims with expiry.
  * LICK request signing — the `X-Kore-LICK-Signature/Timestamp/Nonce` contract
    from AGENTS.md (per-call HMAC, verified on inbound, signed on outbound).
  * Adaptive/risk-based access — combines signals (device attestation, passkey,
    behavioural, geo/velocity) into a score → allow / step-up / deny.

Doctrine: keys come from env (Key Vault via Workload Identity in-cluster) and are
NEVER hardcoded. Verification is fail-closed — any tampering, expiry, missing key,
or replay raises ``TrustError``. WebAuthn passkey ceremony + hardware attestation
require the client/authenticator; here they are consumed as trust *signals* that
the risk engine weighs. All secrets are handled as bytes and never logged.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

_KID_PREFIX = "kid"
_VC_TYPE = "KoreVerifiableCredential"


class TrustError(ValueError):
    """Raised on any verification failure (fail-closed)."""


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _canonical(obj: Any) -> bytes:
    """Deterministic JSON encoding for signing (sorted keys, no whitespace)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


class _NonceCache:
    """In-memory anti-replay nonce store with TTL eviction."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: Dict[str, float] = {}

    def check_and_add(self, nonce: str, ttl: int) -> bool:
        now = time.time()
        with self._lock:
            # Evict expired entries opportunistically.
            expired = [n for n, exp in self._seen.items() if exp <= now]
            for n in expired:
                del self._seen[n]
            if nonce in self._seen:
                return False
            self._seen[nonce] = now + ttl
            return True


class TrustEngine:
    """Holds signing material and implements the trust primitives."""

    def __init__(
        self,
        signing_key: bytes,
        lick_key: bytes,
        default_ttl: int = 3600,
        lick_skew: int = 300,
    ) -> None:
        if not signing_key or not lick_key:
            raise TrustError("signing material is required (fail-closed)")
        self._sk = signing_key
        self._lk = lick_key
        self._default_ttl = default_ttl
        self._lick_skew = lick_skew
        self._nonces = _NonceCache()

    # -- KoreID auth tokens --------------------------------------------------
    def mint_koreid(
        self, subject: str, tier: int, scope: List[str], ttl: Optional[int] = None
    ) -> str:
        if not subject:
            raise TrustError("subject is required")
        if tier not in (0, 1, 2):
            raise TrustError("tier must be 0, 1, or 2")
        now = int(time.time())
        claims = {
            "sub": subject,
            "tier": tier,
            "scope": sorted(scope or []),
            "iat": now,
            "exp": now + (ttl or self._default_ttl),
            "nonce": secrets.token_hex(8),
            "iss": "korenet-prime",
        }
        payload = _b64u(_canonical(claims))
        sig = _b64u(
            hmac.new(self._sk, payload.encode("ascii"), hashlib.sha256).digest()
        )
        return f"{_KID_PREFIX}.{payload}.{sig}"

    def verify_koreid(self, token: str) -> Dict[str, Any]:
        try:
            prefix, payload, sig = token.split(".")
        except ValueError as exc:
            raise TrustError("malformed KoreID token") from exc
        if prefix != _KID_PREFIX:
            raise TrustError("unknown token prefix")
        expected = _b64u(
            hmac.new(self._sk, payload.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(expected, sig):
            raise TrustError("invalid KoreID signature")
        claims = json.loads(_b64u_decode(payload))
        if int(claims.get("exp", 0)) < int(time.time()):
            raise TrustError("KoreID token expired")
        return claims

    # -- Verifiable credentials ---------------------------------------------
    def issue_credential(
        self,
        issuer: str,
        subject: str,
        claims: Dict[str, Any],
        ttl: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not issuer or not subject:
            raise TrustError("issuer and subject are required")
        now = int(time.time())
        body = {
            "type": _VC_TYPE,
            "issuer": issuer,
            "subject": subject,
            "claims": claims or {},
            "issuedAt": now,
            "expiresAt": now + (ttl or self._default_ttl),
            "id": secrets.token_hex(16),
        }
        sig = _b64u(hmac.new(self._sk, _canonical(body), hashlib.sha256).digest())
        return {"credential": body, "proof": {"alg": "HS256", "signature": sig}}

    def verify_credential(self, vc: Dict[str, Any]) -> Dict[str, Any]:
        try:
            body = vc["credential"]
            sig = vc["proof"]["signature"]
        except (KeyError, TypeError) as exc:
            raise TrustError("malformed verifiable credential") from exc
        expected = _b64u(hmac.new(self._sk, _canonical(body), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, sig):
            raise TrustError("invalid credential signature")
        if int(body.get("expiresAt", 0)) < int(time.time()):
            raise TrustError("credential expired")
        return body

    # -- LICK request signing (AGENTS.md contract) --------------------------
    def lick_sign(
        self,
        method: str,
        path: str,
        body: str,
        timestamp: Optional[int] = None,
        nonce: Optional[str] = None,
    ) -> Dict[str, str]:
        ts = timestamp if timestamp is not None else int(time.time())
        nc = nonce or secrets.token_hex(16)
        message = f"{method.upper()}\n{path}\n{ts}\n{nc}\n{body}".encode("utf-8")
        sig = _b64u(hmac.new(self._lk, message, hashlib.sha256).digest())
        return {
            "X-Kore-LICK-Signature": sig,
            "X-Kore-LICK-Timestamp": str(ts),
            "X-Kore-LICK-Nonce": nc,
        }

    def lick_verify(
        self,
        method: str,
        path: str,
        body: str,
        signature: str,
        timestamp: str,
        nonce: str,
    ) -> bool:
        try:
            ts = int(timestamp)
        except (TypeError, ValueError) as exc:
            raise TrustError("invalid LICK timestamp") from exc
        if abs(int(time.time()) - ts) > self._lick_skew:
            raise TrustError("LICK timestamp outside allowed skew")
        if not self._nonces.check_and_add(nonce, ttl=self._lick_skew * 2):
            raise TrustError("LICK nonce replay detected")
        message = f"{method.upper()}\n{path}\n{ts}\n{nonce}\n{body}".encode("utf-8")
        expected = _b64u(hmac.new(self._lk, message, hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature):
            raise TrustError("invalid LICK signature")
        return True

    # -- Adaptive / risk-based access ---------------------------------------
    def risk_score(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        """Combine trust signals into a risk score in [0, 100] and a decision.

        Higher score = higher risk. Signals (all optional):
          deviceAttested (bool), passkeyPresent (bool), knownDevice (bool),
          impossibleTravel (bool), newGeo (bool), failedAttempts (int),
          behavioralAnomaly (float 0-1).
        """
        score = 0.0
        reasons: List[str] = []

        if not signals.get("deviceAttested", False):
            score += 25
            reasons.append("device-not-attested")
        if not signals.get("passkeyPresent", False):
            score += 20
            reasons.append("no-passkey")
        if not signals.get("knownDevice", False):
            score += 15
            reasons.append("unknown-device")
        if signals.get("impossibleTravel", False):
            score += 40
            reasons.append("impossible-travel")
        if signals.get("newGeo", False):
            score += 10
            reasons.append("new-geo")
        failed = int(signals.get("failedAttempts", 0) or 0)
        if failed > 0:
            score += min(failed * 10, 30)
            reasons.append(f"failed-attempts:{failed}")
        anomaly = float(signals.get("behavioralAnomaly", 0.0) or 0.0)
        if anomaly > 0:
            score += min(anomaly * 30, 30)
            reasons.append(f"behavioral-anomaly:{anomaly:.2f}")

        score = max(0.0, min(100.0, score))
        if score < 30:
            decision = "allow"
        elif score < 70:
            decision = "step-up"
        else:
            decision = "deny"
        return {"score": round(score, 2), "decision": decision, "reasons": reasons}


# ------------------------------------------------------------------ factory
_engine_lock = threading.Lock()
_engine: Optional[TrustEngine] = None
_ephemeral = False


def _load_key(env_name: str) -> Tuple[bytes, bool]:
    """Load a key from env, or generate an ephemeral one for local/dev.

    Returns (key, ephemeral). Ephemeral keys are per-process: tokens/credentials
    minted with them do not verify across restarts or replicas — a configured
    Key Vault key is required for production."""
    raw = os.getenv(env_name, "").strip()
    if raw:
        return raw.encode("utf-8"), False
    if os.getenv("KORENET_TRUST_REQUIRE_CONFIGURED", "").strip().lower() == "true":
        raise TrustError(f"{env_name} is required by the production trust policy")
    return secrets.token_bytes(32), True


def get_engine() -> Tuple[TrustEngine, bool]:
    """Return the process TrustEngine and whether it uses ephemeral keys."""
    global _engine, _ephemeral
    if (
        _engine is not None
        and _ephemeral
        and os.getenv("KORENET_TRUST_REQUIRE_CONFIGURED", "").strip().lower() == "true"
    ):
        raise TrustError("Cached ephemeral trust keys are forbidden in production")
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                lk, lk_eph = _load_key("KORENET_LICK_KEY")
                derivation = os.getenv("KORENET_SIGNING_KEY_DERIVATION", "").strip()
                if derivation:
                    if derivation != "lick-domain-v1" or lk_eph or len(lk) < 32:
                        raise TrustError(
                            "Configured trust derivation requires the approved mode and a stable 256-bit master"
                        )
                    sk = hmac.new(
                        lk, b"korenet-prime:koreid-signing:v1", hashlib.sha256
                    ).digest()
                    sk_eph = False
                else:
                    sk, sk_eph = _load_key("KORENET_SIGNING_KEY")
                _ephemeral = sk_eph or lk_eph
                _engine = TrustEngine(signing_key=sk, lick_key=lk)
    return _engine, _ephemeral
