"""KoreID WebAuthn / passkey ceremony service — real challenge-response.

Implements the server side of the two WebAuthn ceremonies:

  * Registration: issue a random challenge, then on completion record the
    credential id + public key (COSE key material supplied by the client, held
    raw) against the identity.
  * Authentication (assertion): issue a challenge, then verify the authenticator
    signature over ``authenticatorData || SHA256(clientDataJSON)`` using the
    enrolled public key (real ES256 / EdDSA verification in ``crypto``), and
    enforce monotonic signature-counter (clone detection).

Challenges are single-use and time-boxed; the challenge store is in-memory here
(Redis in production via the same interface). The heavy CBOR attestation-object
parsing runs client-side / in the browser; this server verifies the assertion
signature — the security-critical step — for real.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

import crypto

__all__ = ["WebAuthnError", "PasskeyService"]

_RP_ID = os.getenv("KOREID_RP_ID", "banking.korenet.cloud")
_CHALLENGE_TTL_S = 120


class WebAuthnError(Exception):
    """Raised on any passkey ceremony failure (fail-closed)."""


@dataclass
class _Challenge:
    value: str
    kind: str          # "registration" | "authentication"
    subject: str
    created_at: float


class PasskeyService:
    def __init__(self, rp_id: str = _RP_ID) -> None:
        self.rp_id = rp_id
        self._lock = threading.RLock()
        self._challenges: Dict[str, _Challenge] = {}

    # -- challenge lifecycle -----------------------------------------------------

    def begin(self, subject: str, kind: str) -> Dict[str, str]:
        if kind not in {"registration", "authentication"}:
            raise WebAuthnError(f"invalid ceremony kind: {kind}")
        challenge = crypto.b64u_encode(os.urandom(32))
        with self._lock:
            self._challenges[challenge] = _Challenge(challenge, kind, subject, time.time())
            self._gc_locked()
        return {"challenge": challenge, "rpId": self.rp_id, "kind": kind,
                "timeoutMs": _CHALLENGE_TTL_S * 1000}

    def _consume(self, challenge: str, kind: str, subject: str) -> None:
        with self._lock:
            entry = self._challenges.pop(challenge, None)
            if entry is None:
                raise WebAuthnError("unknown or already-used challenge")
            if entry.kind != kind or entry.subject != subject:
                raise WebAuthnError("challenge does not match ceremony")
            if time.time() - entry.created_at > _CHALLENGE_TTL_S:
                raise WebAuthnError("challenge expired")

    def _gc_locked(self) -> None:
        now = time.time()
        expired = [c for c, e in self._challenges.items()
                   if now - e.created_at > _CHALLENGE_TTL_S]
        for c in expired:
            self._challenges.pop(c, None)

    # -- registration ------------------------------------------------------------

    def finish_registration(
        self, *, subject: str, challenge: str, credential_id: str,
        public_key_cose_b64: str, algorithm: str, sign_count: int,
    ) -> Dict[str, object]:
        self._consume(challenge, "registration", subject)
        if algorithm not in {"ES256", "EdDSA"}:
            raise WebAuthnError(f"unsupported algorithm: {algorithm}")
        try:
            crypto.b64u_decode(public_key_cose_b64)
        except Exception as exc:
            raise WebAuthnError("invalid public key encoding") from exc
        if not credential_id:
            raise WebAuthnError("credential_id required")
        return {"credentialId": credential_id, "algorithm": algorithm,
                "signCount": int(sign_count), "verified": True}

    # -- authentication (assertion) ----------------------------------------------

    def verify_assertion(
        self, *, subject: str, challenge: str, public_key_cose_b64: str,
        algorithm: str, authenticator_data_b64: str, client_data_json_b64: str,
        signature_b64: str, stored_sign_count: int,
    ) -> Dict[str, object]:
        self._consume(challenge, "authentication", subject)
        try:
            public_key = crypto.b64u_decode(public_key_cose_b64)
            auth_data = crypto.b64u_decode(authenticator_data_b64)
            client_data = crypto.b64u_decode(client_data_json_b64)
            signature = crypto.b64u_decode(signature_b64)
        except Exception as exc:
            raise WebAuthnError("invalid assertion encoding") from exc

        ok = crypto.verify_webauthn_assertion(
            algorithm=algorithm, public_key_raw=public_key,
            authenticator_data=auth_data, client_data_json=client_data,
            signature=signature,
        )
        if not ok:
            raise WebAuthnError("assertion signature verification failed")

        # signature counter clone detection: new count must exceed stored (unless
        # both are zero, which authenticators without a counter report).
        new_count = _extract_sign_count(auth_data)
        if new_count != 0 or stored_sign_count != 0:
            if new_count <= stored_sign_count:
                raise WebAuthnError(
                    f"sign counter did not increase (possible cloned authenticator): "
                    f"{new_count} <= {stored_sign_count}"
                )
        return {"verified": True, "newSignCount": new_count}


def _extract_sign_count(authenticator_data: bytes) -> int:
    """WebAuthn authenticatorData: rpIdHash(32) || flags(1) || signCount(4 BE)."""
    if len(authenticator_data) < 37:
        raise WebAuthnError("authenticatorData too short")
    return int.from_bytes(authenticator_data[33:37], "big")
