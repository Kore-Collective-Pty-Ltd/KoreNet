"""Compliance automation: AML/sanctions screening & reconciliation proofs.

Covers KoreNet Genesis Block 07 enhancements E017 / E023 / E087:

  * ``ComplianceScreener`` (E017 / E087) -- deny-by-default AML / sanctions
    screening applied inside the value path. A party on the sanctions set, or a
    transaction breaching an amount threshold without enhanced due diligence, is
    blocked fail-closed and routed to the compliance-error topic. No fabricated
    clears -- an unknown party is treated as unscreened, not as passed.
  * ``Reconciler`` (E023) -- produces signed reconciliation proofs comparing an
    expected ledger figure with an observed one; any non-zero delta is a MISMATCH
    that escalates rather than being silently absorbed (NO_SILENT_FAILURES).

Pure standard library, deterministic, exact ``Decimal`` money, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ComplianceError",
    "ScreeningResult",
    "ComplianceScreener",
    "ReconciliationProof",
    "Reconciler",
]

_DOMAIN = "COMPLIANCE"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ComplianceError(Exception):
    """Raised when compliance screening blocks an action. Fail-closed."""


# ---------------------------------------------------------------------------
# E017 / E087 - AML & sanctions screening
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ScreeningResult:
    """The outcome of screening a transaction."""

    id: str
    cleared: bool
    reasons: Sequence[str]
    correlation_id: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "cleared": self.cleared,
            "reasons": list(self.reasons),
            "correlation_id": self.correlation_id,
            "at": self.at.isoformat(),
        }


class ComplianceScreener:
    """Deny-by-default AML / sanctions screening applied in the value path."""

    def __init__(
        self,
        sanctioned: Sequence[str] = (),
        *,
        edd_threshold: Decimal = Decimal("10000"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._sanctioned: Set[str] = set(sanctioned)
        self._edd_threshold = edd_threshold
        self._clock = clock or _utcnow
        self._sink = event_sink
        # Parties that have completed enhanced due diligence (allow-list for EDD).
        self._edd_cleared: Set[str] = set()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def add_sanctioned(self, party: str) -> None:
        koreid.validate(party)
        self._sanctioned.add(party)

    def mark_edd_cleared(self, party: str) -> None:
        koreid.validate(party)
        self._edd_cleared.add(party)

    def screen(
        self,
        sender: str,
        receiver: str,
        amount: Any,
        correlation_id: str,
    ) -> ScreeningResult:
        """Screen a transaction. Returns a result; ``cleared`` is False if blocked."""
        koreid.validate(sender)
        koreid.validate(receiver)
        if not correlation_id:
            raise ComplianceError("correlation_id is required")
        value = Decimal(str(amount))
        if value <= 0:
            raise ComplianceError("amount must be positive")

        reasons: List[str] = []
        if sender in self._sanctioned:
            reasons.append(f"sender {sender} is sanctioned")
        if receiver in self._sanctioned:
            reasons.append(f"receiver {receiver} is sanctioned")
        if value >= self._edd_threshold:
            # High-value: both parties must have completed EDD (no fabricated clear).
            if sender not in self._edd_cleared:
                reasons.append("sender requires enhanced due diligence")
            if receiver not in self._edd_cleared:
                reasons.append("receiver requires enhanced due diligence")

        cleared = not reasons
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "SCRN",
            _DOMAIN,
            {
                "sender": sender,
                "receiver": receiver,
                "amount": str(value),
                "cleared": cleared,
                "correlation_id": correlation_id,
            },
            when=when,
        )
        result = ScreeningResult(
            id=kid,
            cleared=cleared,
            reasons=tuple(reasons),
            correlation_id=correlation_id,
            at=when,
        )
        self._emit("compliance.screened", result.as_dict())
        if not cleared:
            # Route to the compliance-error topic (subject only; bus wired in prod).
            self._emit(
                "korenet-compliance-errors",
                {
                    "correlationId": correlation_id,
                    "severity": "HIGH",
                    "reasons": reasons,
                    "screeningId": kid,
                },
            )
        return result

    def require_clear(
        self, sender: str, receiver: str, amount: Any, correlation_id: str
    ) -> ScreeningResult:
        """Screen and RAISE if not cleared (fail-closed enforcement point)."""
        result = self.screen(sender, receiver, amount, correlation_id)
        if not result.cleared:
            raise ComplianceError(
                "transaction blocked by compliance: " + "; ".join(result.reasons)
            )
        return result


# ---------------------------------------------------------------------------
# E023 - Reconciliation proofs
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReconciliationProof:
    """A signed reconciliation outcome for one window/figure."""

    id: str
    window: str
    expected: Decimal
    observed: Decimal
    delta: Decimal
    matched: bool
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "window": self.window,
            "expected": str(self.expected),
            "observed": str(self.observed),
            "delta": str(self.delta),
            "matched": self.matched,
            "at": self.at.isoformat(),
        }


class Reconciler:
    """Produces signed reconciliation proofs; non-zero delta escalates."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def reconcile(
        self, window: str, expected: Any, observed: Any
    ) -> ReconciliationProof:
        if not window:
            raise ComplianceError("window is required")
        exp = Decimal(str(expected))
        obs = Decimal(str(observed))
        delta = obs - exp
        matched = delta == 0
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "RECON",
            "SETTLE",
            {
                "window": window,
                "expected": str(exp),
                "observed": str(obs),
                "delta": str(delta),
            },
            when=when,
        )
        proof = ReconciliationProof(
            id=kid,
            window=window,
            expected=exp,
            observed=obs,
            delta=delta,
            matched=matched,
            at=when,
        )
        self._emit(
            "reconciliation.matched" if matched else "reconciliation.mismatch",
            proof.as_dict(),
        )
        if not matched:
            self._emit(
                "korenet-settlement-errors",
                {
                    "correlationId": kid,
                    "severity": "HIGH",
                    "window": window,
                    "delta": str(delta),
                },
            )
        return proof

    def require_matched(
        self, window: str, expected: Any, observed: Any
    ) -> ReconciliationProof:
        """Reconcile and RAISE on mismatch (NO_SILENT_FAILURES)."""
        proof = self.reconcile(window, expected, observed)
        if not proof.matched:
            raise ComplianceError(
                f"reconciliation mismatch on {window}: delta {proof.delta}"
            )
        return proof
