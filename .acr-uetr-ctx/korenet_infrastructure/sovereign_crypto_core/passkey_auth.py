"""Enhancement #2 — passkey / WebAuthn-style assertion verification.

Models the *server side* of a WebAuthn assertion flow in a fail-closed,
offline-testable way. The actual signature check is delegated to an injected
``AssertionVerifier`` (so this module never fabricates or fakes a signature —
matching the compliance-proof pattern), while this module owns the security
state machine that WebAuthn relies on:

  * **challenge single-use + expiry** — a freshly issued challenge may be
    consumed by exactly one successful assertion, and only before it expires;
  * **signature-counter monotonicity** — the authenticator's signature counter
    MUST strictly increase across assertions. A non-increasing counter is the
    canonical WebAuthn *cloned-authenticator* signal, so we refuse it.
    (Authenticators that never increment their counter are unsupported here by
    design — we fail closed rather than accept an unprovable device.)

Fail-closed:
  * unknown credential / unknown challenge → refuse;
  * challenge for a different user, expired, or already used → refuse;
  * verifier is ``None``, returns falsey, or raises → refuse;
  * new signature counter <= stored counter → refuse (clone/replay).
"""

from __future__ import annotations

import secrets
import threading
from dataclasses import dataclass
from typing import Callable, Dict, Optional

from .errors import SovereignCoreError

# (credential, challenge, signature) -> bool
AssertionVerifier = Callable[["PasskeyCredential", str, bytes], bool]


class PasskeyError(SovereignCoreError):
    code = "PASSKEY_ERROR"
    category = "vault"


@dataclass(frozen=True)
class PasskeyCredential:
    credential_id: str
    user_handle: str
    public_key_ref: str  # opaque reference (e.g. Key Vault key id) — never the raw key

    def __post_init__(self) -> None:
        if not self.credential_id or not self.user_handle or not self.public_key_ref:
            raise PasskeyError(
                "credential_id, user_handle and public_key_ref are required"
            )


@dataclass(frozen=True)
class _Challenge:
    value: str
    user_handle: str
    issued_at_epoch: int
    expires_epoch: int


@dataclass(frozen=True)
class AssertionResult:
    credential_id: str
    verified: bool
    new_sign_count: int
    reason: str

    def to_dict(self) -> dict:
        return {
            "credential_id": self.credential_id,
            "verified": self.verified,
            "new_sign_count": self.new_sign_count,
            "reason": self.reason,
        }


class PasskeyRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._creds: Dict[str, PasskeyCredential] = {}
        self._sign_count: Dict[str, int] = {}
        self._challenges: Dict[str, _Challenge] = {}

    def register_credential(
        self, credential_id: str, user_handle: str, public_key_ref: str
    ) -> PasskeyCredential:
        cred = PasskeyCredential(credential_id, user_handle, public_key_ref)
        with self._lock:
            if credential_id in self._creds:
                raise PasskeyError(f"credential '{credential_id}' already registered")
            self._creds[credential_id] = cred
            # -1 sentinel so a first assertion with counter 0 is accepted.
            self._sign_count[credential_id] = -1
        return cred

    def issue_challenge(
        self, user_handle: str, now_epoch: int, ttl_seconds: int = 300
    ) -> str:
        if not user_handle:
            raise PasskeyError("user_handle is required")
        if ttl_seconds <= 0:
            raise PasskeyError("ttl_seconds must be positive")
        value = secrets.token_hex(32)
        with self._lock:
            self._challenges[value] = _Challenge(
                value=value,
                user_handle=user_handle,
                issued_at_epoch=int(now_epoch),
                expires_epoch=int(now_epoch) + int(ttl_seconds),
            )
        return value

    def verify_assertion(
        self,
        credential_id: str,
        challenge: str,
        signature: bytes,
        sign_count: int,
        now_epoch: int,
        verifier: Optional[AssertionVerifier],
    ) -> AssertionResult:
        if verifier is None:
            raise PasskeyError("an assertion verifier must be provided (fail-closed)")
        with self._lock:
            cred = self._creds.get(credential_id)
            if cred is None:
                raise PasskeyError(f"unknown credential '{credential_id}'")
            ch = self._challenges.get(challenge)
            if ch is None:
                return AssertionResult(
                    credential_id,
                    False,
                    self._sign_count[credential_id],
                    "unknown or already-used challenge",
                )
            if ch.user_handle != cred.user_handle:
                return AssertionResult(
                    credential_id,
                    False,
                    self._sign_count[credential_id],
                    "challenge issued for a different user",
                )
            if now_epoch > ch.expires_epoch:
                # Expired challenge is burned so it can never be retried.
                del self._challenges[challenge]
                return AssertionResult(
                    credential_id,
                    False,
                    self._sign_count[credential_id],
                    "challenge expired",
                )
            stored = self._sign_count[credential_id]
            if sign_count <= stored:
                return AssertionResult(
                    credential_id,
                    False,
                    stored,
                    "signature counter did not increase (possible cloned "
                    "authenticator)",
                )
            try:
                ok = bool(verifier(cred, challenge, signature))
            except Exception as exc:  # fail-closed on verifier failure
                raise PasskeyError(f"assertion verifier raised: {exc}") from exc
            if not ok:
                return AssertionResult(
                    credential_id, False, stored, "signature verification failed"
                )
            # Success: consume the challenge and advance the counter atomically.
            del self._challenges[challenge]
            self._sign_count[credential_id] = sign_count
            return AssertionResult(credential_id, True, sign_count, "verified")

    def sign_count(self, credential_id: str) -> int:
        with self._lock:
            if credential_id not in self._sign_count:
                raise PasskeyError(f"unknown credential '{credential_id}'")
            return self._sign_count[credential_id]
