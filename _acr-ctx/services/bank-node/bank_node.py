"""
Multi-bank node — terminates bank-originated callbacks for any registered bank.

``services/fnb-bank-node`` proved the shape but its routes and headers are FNB's
(``/api/v1/fnb/bank-node/...``, ``X-FNB-Signature``). Repeating that 54 times
would be 54 deployments to operate and 54 places for the authenticity gate to
drift. This resolves the bank from the path instead, so adding a bank is adding
a profile and a secret.

The refusals are inherited deliberately, because they are the reason the FNB
node is safe:

- No callback secret for a bank means that bank's channel is NOT live. The node
  answers 503, never 200. Accepting an unauthenticated "bank event" would let
  anyone who can reach this pod inject a movement into the ledger.
- Signature verification is constant-time HMAC-SHA256 over the raw body, and
  there is no bypass flag. A body that does not verify is refused.
- An unregistered BIC is refused rather than served generically.

The node terminates and authenticates. It does not decide whether money moved —
that is the posting adapter's job, and it enforces its own evidence rules.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

_SECRET_ENV_TEMPLATE = "BANK_NODE_CALLBACK_SECRET_{bic}"


class InboundAuthError(RuntimeError):
    """Raised when a callback cannot be authenticated. Never downgraded."""


@dataclass(frozen=True)
class BankChannel:
    """Inbound channel state for one bank."""

    bic: str
    callback_secret: str = ""
    enabled: bool = True

    @property
    def inbound_ready(self) -> bool:
        """Live only when a shared secret exists to authenticate the bank."""
        return bool(self.callback_secret) and self.enabled

    def unmet_requirements(self) -> List[str]:
        unmet: List[str] = []
        if not self.callback_secret:
            unmet.append(
                f"{_SECRET_ENV_TEMPLATE.format(bic=self.bic)} is unset; caller "
                "authenticity cannot be established"
            )
        if not self.enabled:
            unmet.append(f"channel for {self.bic} is disabled")
        return unmet

    def state(self) -> str:
        return "READY" if self.inbound_ready else "NOT_PROVISIONED"


def channel_for(bic: str, environ: Optional[Dict[str, str]] = None) -> BankChannel:
    """Resolve a bank's channel from the environment.

    The secret is read per call rather than cached, so rotating it does not
    require a restart and a revoked secret stops working immediately.
    """
    env = environ if environ is not None else os.environ
    normalised = (bic or "").upper()
    secret = env.get(_SECRET_ENV_TEMPLATE.format(bic=normalised), "").strip()
    disabled = env.get(f"BANK_NODE_DISABLED_{normalised}", "").strip().lower()
    return BankChannel(
        bic=normalised,
        callback_secret=secret,
        enabled=disabled not in ("1", "true", "yes"),
    )


def verify_signature(body: bytes, signature: Optional[str], secret: str) -> None:
    """Constant-time HMAC-SHA256 verification over the raw body."""
    if not signature:
        raise InboundAuthError("callback signature header absent")
    if not secret:
        raise InboundAuthError("no callback secret provisioned")
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    presented = signature.strip().lower().removeprefix("sha256=")
    if not hmac.compare_digest(expected, presented):
        raise InboundAuthError("callback signature does not match")


@dataclass
class CallbackOutcome:
    """What the node decided, and why."""

    status_code: int
    accepted: bool
    reason: str = ""
    bic: str = ""
    correlation_id: str = ""
    body_sha256: str = ""
    unmet: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "accepted": self.accepted,
            "bic": self.bic,
            "correlationId": self.correlation_id,
        }
        if self.reason:
            payload["reason"] = self.reason
        if self.body_sha256:
            payload["bodySha256"] = self.body_sha256
        if self.unmet:
            payload["unmetRequirements"] = self.unmet
        return payload


class BankNode:
    """Authenticates bank callbacks for every registered bank.

    ``registered_bics`` is injected so the node and the ledger share one registry
    rather than drifting apart.
    """

    def __init__(
        self,
        registered_bics: tuple,
        environ: Optional[Dict[str, str]] = None,
        clock=time.time,
    ) -> None:
        self._registered = {b.upper() for b in registered_bics}
        self._environ = environ
        self._clock = clock
        self.accepted = 0
        self.refused = 0

    def channel(self, bic: str) -> BankChannel:
        return channel_for(bic, self._environ)

    def is_registered(self, bic: str) -> bool:
        return (bic or "").upper() in self._registered

    def handle_callback(
        self,
        bic: str,
        body: bytes,
        signature: Optional[str],
        correlation_id: str = "",
    ) -> CallbackOutcome:
        """Terminate one callback. Returns the outcome; never raises upward."""
        normalised = (bic or "").upper()

        if not self.is_registered(normalised):
            self.refused += 1
            return CallbackOutcome(
                status_code=404,
                accepted=False,
                bic=normalised,
                correlation_id=correlation_id,
                reason=(
                    f"no profile registered for {normalised!r}; register the bank "
                    "rather than accepting callbacks for an unidentified account"
                ),
            )

        channel = self.channel(normalised)
        if not channel.inbound_ready:
            self.refused += 1
            return CallbackOutcome(
                status_code=503,
                accepted=False,
                bic=normalised,
                correlation_id=correlation_id,
                reason=(
                    f"inbound channel for {normalised} is not provisioned; no "
                    "callback secret has been issued, so caller authenticity "
                    "cannot be established"
                ),
                unmet=channel.unmet_requirements(),
            )

        try:
            verify_signature(body, signature, channel.callback_secret)
        except InboundAuthError as exc:
            self.refused += 1
            return CallbackOutcome(
                status_code=401,
                accepted=False,
                bic=normalised,
                correlation_id=correlation_id,
                reason=str(exc),
            )

        try:
            json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            # Authentic but unparseable: report it rather than guessing a shape.
            self.refused += 1
            return CallbackOutcome(
                status_code=400,
                accepted=False,
                bic=normalised,
                correlation_id=correlation_id,
                reason=f"callback body is not valid JSON: {exc}",
            )

        self.accepted += 1
        return CallbackOutcome(
            status_code=202,
            accepted=True,
            bic=normalised,
            correlation_id=correlation_id,
            body_sha256=hashlib.sha256(body).hexdigest(),
        )

    def readiness(self) -> Dict[str, Any]:
        """Per-bank channel state. A bank with no secret reports NOT_PROVISIONED
        rather than being omitted, so an unprovisioned rail stays visible."""
        banks = {}
        for bic in sorted(self._registered):
            channel = self.channel(bic)
            banks[bic] = {
                "state": channel.state(),
                "inboundReady": channel.inbound_ready,
                "unmetRequirements": channel.unmet_requirements(),
            }
        ready = [b for b, s in banks.items() if s["inboundReady"]]
        return {
            "registeredBanks": len(self._registered),
            "inboundReadyBanks": len(ready),
            "banks": banks,
            "accepted": self.accepted,
            "refused": self.refused,
        }
