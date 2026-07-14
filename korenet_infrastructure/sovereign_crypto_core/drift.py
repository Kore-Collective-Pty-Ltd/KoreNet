"""Enhancement #27 — Deterministic reconciliation and drift-proof engine.

Compares balance snapshots across the five immutable ledger layers, produces
layer-pair diffs, a deterministic drift score, an invariant (conservation)
proof, and a **forward-only** corrective plan of compensating entries.

Doctrine: append-only, no shadow ledger. The corrective plan never mutates a
sealed entry — it emits compensating movements that net the drift to zero
through the canonical path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Union

from .errors import SovereignCoreError


class DriftProofError(SovereignCoreError):
    code = "DRIFT_PROOF_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class LayerSnapshot:
    """Balances (integer minor units) per account for one ledger layer."""

    layer: str
    currency: str
    balances: Dict[str, int]

    def total(self) -> int:
        return sum(self.balances.values())


@dataclass(frozen=True)
class LayerPairDiff:
    account: str
    layer_a: str
    layer_b: str
    amount_a: int
    amount_b: int

    @property
    def delta(self) -> int:
        return self.amount_a - self.amount_b

    def to_dict(self) -> dict:
        return {
            "account": self.account,
            "layerA": self.layer_a,
            "layerB": self.layer_b,
            "amountA": self.amount_a,
            "amountB": self.amount_b,
            "delta": self.delta,
        }


@dataclass(frozen=True)
class CompensatingEntry:
    """A forward-only correction (never edits a sealed entry)."""

    account: str
    currency: str
    amount_minor: int  # signed: + credits the lagging layer, - debits
    target_layer: str
    reason: str

    def to_dict(self) -> dict:
        return {
            "account": self.account,
            "currency": self.currency,
            "amountMinor": self.amount_minor,
            "targetLayer": self.target_layer,
            "reason": self.reason,
        }


@dataclass
class DriftReport:
    layer_a: str
    layer_b: str
    currency: str
    diffs: List[LayerPairDiff] = field(default_factory=list)

    @property
    def drift_score(self) -> int:
        """Sum of absolute per-account deltas (0 == perfectly reconciled)."""
        return sum(abs(d.delta) for d in self.diffs)

    @property
    def reconciled(self) -> bool:
        return self.drift_score == 0

    def to_dict(self) -> dict:
        return {
            "layerA": self.layer_a,
            "layerB": self.layer_b,
            "currency": self.currency,
            "driftScore": self.drift_score,
            "reconciled": self.reconciled,
            "diffs": [d.to_dict() for d in self.diffs],
        }


class DriftProofEngine:
    """Layer-pair diffing, conservation proofs and corrective-plan generation."""

    def diff_layers(self, a: LayerSnapshot, b: LayerSnapshot) -> DriftReport:
        if a.currency != b.currency:
            raise DriftProofError(
                f"cannot diff layers of differing currency: {a.currency} vs {b.currency}"
            )
        accounts = sorted(set(a.balances) | set(b.balances))
        diffs = [
            LayerPairDiff(
                account=acct,
                layer_a=a.layer,
                layer_b=b.layer,
                amount_a=a.balances.get(acct, 0),
                amount_b=b.balances.get(acct, 0),
            )
            for acct in accounts
        ]
        # Only surface accounts that actually differ.
        diffs = [d for d in diffs if d.delta != 0]
        return DriftReport(
            layer_a=a.layer, layer_b=b.layer, currency=a.currency, diffs=diffs
        )

    def prove_conservation(
        self, snapshots: List[LayerSnapshot], expected_total: int
    ) -> bool:
        """Invariant proof: every layer must sum to the control total.

        Fail-closed: any layer whose total deviates breaks the proof.
        """
        if not snapshots:
            raise DriftProofError("no snapshots supplied for conservation proof")
        return all(s.total() == expected_total for s in snapshots)

    def corrective_plan(
        self, report: DriftReport, *, authoritative_layer: str
    ) -> List[CompensatingEntry]:
        """Generate forward-only compensating entries to null the drift.

        The ``authoritative_layer`` is treated as truth; the other layer is
        corrected toward it via compensating movements.
        """
        if authoritative_layer not in (report.layer_a, report.layer_b):
            raise DriftProofError(
                f"authoritative_layer '{authoritative_layer}' is not one of the "
                f"diffed layers ({report.layer_a}, {report.layer_b})"
            )
        entries: List[CompensatingEntry] = []
        for d in report.diffs:
            if authoritative_layer == d.layer_a:
                target_layer = d.layer_b
                correction = d.amount_a - d.amount_b
            else:
                target_layer = d.layer_a
                correction = d.amount_b - d.amount_a
            if correction == 0:
                continue
            entries.append(
                CompensatingEntry(
                    account=d.account,
                    currency=report.currency,
                    amount_minor=correction,
                    target_layer=target_layer,
                    reason=(
                        f"drift correction toward authoritative layer "
                        f"'{authoritative_layer}' (delta={d.delta})"
                    ),
                )
            )
        return entries


# ── drift gate: watch / halt / sovereign settlement thresholds ──────────
class DriftBand(str, Enum):
    """Escalation band a drift score falls into (ordered by severity)."""

    OK = "OK"  # perfectly reconciled (score == 0)
    WATCH = "WATCH"  # non-zero but tolerated; monitor, settlement still allowed
    HALT = "HALT"  # settlement paused; fail-closed until reconciled
    SOVEREIGN = "SOVEREIGN"  # sovereign authority required to proceed; hard stop


@dataclass(frozen=True)
class DriftThresholds:
    """Ordered minor-unit thresholds for the three escalation bands.

    A score enters WATCH at ``watch_at``, HALT at ``halt_at`` and SOVEREIGN at
    ``sovereign_at``. Set ``watch_at=1`` for the strictest posture where ANY
    non-zero drift is at least WATCH. Fail-closed: thresholds must be a strictly
    sane, non-negative, non-decreasing ladder or construction raises.
    """

    watch_at: int
    halt_at: int
    sovereign_at: int

    def __post_init__(self) -> None:
        for name, value in (
            ("watch_at", self.watch_at),
            ("halt_at", self.halt_at),
            ("sovereign_at", self.sovereign_at),
        ):
            if not isinstance(value, int) or isinstance(value, bool):
                raise DriftProofError(f"{name} must be an int (minor units)")
            if value < 1:
                raise DriftProofError(f"{name} must be >= 1")
        if not (self.watch_at <= self.halt_at <= self.sovereign_at):
            raise DriftProofError(
                "thresholds must satisfy watch_at <= halt_at <= sovereign_at "
                f"(got {self.watch_at}, {self.halt_at}, {self.sovereign_at})"
            )

    @classmethod
    def strict(cls) -> "DriftThresholds":
        """Zero-tolerance ladder: any drift watches, 1-unit-plus halts."""
        return cls(watch_at=1, halt_at=1, sovereign_at=2)

    def to_dict(self) -> dict:
        return {
            "watchAt": self.watch_at,
            "haltAt": self.halt_at,
            "sovereignAt": self.sovereign_at,
        }


@dataclass(frozen=True)
class DriftGateVerdict:
    """Fail-closed, observable settlement verdict for a drift score."""

    score: int
    band: DriftBand
    allow_settlement: bool
    halted: bool
    requires_sovereign_authority: bool
    thresholds: DriftThresholds
    reason: str
    currency: str = ""
    layer_a: str = ""
    layer_b: str = ""

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "band": self.band.value,
            "allowSettlement": self.allow_settlement,
            "halted": self.halted,
            "requiresSovereignAuthority": self.requires_sovereign_authority,
            "thresholds": self.thresholds.to_dict(),
            "reason": self.reason,
            "currency": self.currency,
            "layerA": self.layer_a,
            "layerB": self.layer_b,
        }


class DriftGate:
    """Classifies drift into a fail-closed settlement verdict.

    Doctrine: drift scoring gates settlement. A negative or non-integer score is
    impossible under conservation and is refused (fail-closed) rather than
    silently treated as reconciled. HALT and SOVEREIGN bands block settlement;
    SOVEREIGN additionally requires explicit sovereign authority to proceed.
    """

    def __init__(self, thresholds: DriftThresholds) -> None:
        self._thresholds = thresholds

    @property
    def thresholds(self) -> DriftThresholds:
        return self._thresholds

    def classify(self, score: int) -> DriftBand:
        if not isinstance(score, int) or isinstance(score, bool):
            raise DriftProofError("drift score must be an int (minor units)")
        if score < 0:
            raise DriftProofError(
                f"negative drift score {score} is impossible under conservation; "
                f"refusing to gate (fail-closed)"
            )
        t = self._thresholds
        if score == 0:
            return DriftBand.OK
        if score >= t.sovereign_at:
            return DriftBand.SOVEREIGN
        if score >= t.halt_at:
            return DriftBand.HALT
        if score >= t.watch_at:
            return DriftBand.WATCH
        return DriftBand.OK

    def evaluate(self, subject: Union[int, "DriftReport"]) -> DriftGateVerdict:
        """Evaluate a raw score or a ``DriftReport`` into a settlement verdict."""
        if isinstance(subject, DriftReport):
            score = subject.drift_score
            currency, layer_a, layer_b = (
                subject.currency,
                subject.layer_a,
                subject.layer_b,
            )
        else:
            score = subject
            currency = layer_a = layer_b = ""
        band = self.classify(score)
        halted = band in (DriftBand.HALT, DriftBand.SOVEREIGN)
        sovereign = band is DriftBand.SOVEREIGN
        allow = band in (DriftBand.OK, DriftBand.WATCH)
        reason = {
            DriftBand.OK: "reconciled; settlement permitted",
            DriftBand.WATCH: "non-zero drift within watch tolerance; monitor",
            DriftBand.HALT: "drift breached halt threshold; settlement paused (fail-closed)",
            DriftBand.SOVEREIGN: (
                "drift breached sovereign threshold; hard stop, sovereign authority required"
            ),
        }[band]
        return DriftGateVerdict(
            score=score,
            band=band,
            allow_settlement=allow,
            halted=halted,
            requires_sovereign_authority=sovereign,
            thresholds=self._thresholds,
            reason=reason,
            currency=currency,
            layer_a=layer_a,
            layer_b=layer_b,
        )
