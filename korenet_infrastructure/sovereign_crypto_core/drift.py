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
from typing import Dict, List, Optional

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
