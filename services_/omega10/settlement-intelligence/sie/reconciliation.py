"""Reconciliation break intelligence.

Classifies each nostro reconciliation break into a canonical class (TIMING,
AMOUNT, REFERENCE, DUPLICATE, MISSING) using deterministic domain rules, then
attaches a root-cause hypothesis and a *recommended* (never executed) gated
runbook id. Classification confidence is derived from how cleanly the break
matches its class signature.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .models import (
    BreakClassification,
    ReconciliationBreak,
    ReconciliationBreakIntelligence,
    ReconciliationIntelligence,
    ReconciliationSummary,
)

# Absolute amount delta (in ccy units) below which a break is treated as a
# rounding/timing artefact rather than a genuine amount discrepancy.
_TIMING_AMOUNT_EPSILON = Decimal("0.01")
# Age below which an unmatched entry is most likely a timing difference (the
# counterparty leg has not landed yet).
_TIMING_AGE_MINUTES = 240


def _classify(brk: ReconciliationBreak) -> tuple[BreakClassification, float, str, str]:
    our = brk.our_amount
    their = brk.their_amount
    delta = (our - their).copy_abs()

    # MISSING: one side has no amount at all.
    if (our == 0 and their != 0) or (their == 0 and our != 0):
        return (
            BreakClassification.MISSING,
            0.9,
            "One leg of the settlement is absent from a book — likely an "
            "un-received counterparty confirmation or an unbooked entry.",
            "RB-RECONCILIATION-FORCE-001",
        )

    # DUPLICATE: our side is (approximately) an integer multiple of theirs.
    if their != 0 and our != 0:
        ratio = our / their
        nearest = ratio.to_integral_value()
        if nearest >= 2 and (ratio - nearest).copy_abs() < Decimal("0.001"):
            return (
                BreakClassification.DUPLICATE,
                0.85,
                f"Our booked amount is ~{int(nearest)}x the counterparty amount "
                "— a probable duplicate posting on our ledger.",
                "RB-EXCEPTION-CLEAR-001",
            )

    # AMOUNT: material discrepancy in value.
    if delta > _TIMING_AMOUNT_EPSILON:
        rel = delta / their.copy_abs() if their != 0 else Decimal("1")
        confidence = 0.7 if rel > Decimal("0.02") else 0.55
        return (
            BreakClassification.AMOUNT,
            float(confidence),
            f"Value discrepancy of {delta} {brk.currency} between our books and "
            "the counterparty — possible FX rate, charges (71A), or fee mismatch.",
            "RB-RECONCILIATION-FORCE-001",
        )

    # REFERENCE: amounts agree but reference is missing.
    if not brk.reference:
        return (
            BreakClassification.REFERENCE,
            0.6,
            "Amounts agree but the matching reference (UETR/TRN) is absent — a "
            "reference-mapping break, not a value break.",
            "RB-EXCEPTION-CLEAR-001",
        )

    # TIMING: amounts agree, still young.
    if brk.age_minutes <= _TIMING_AGE_MINUTES:
        return (
            BreakClassification.TIMING,
            0.75,
            "Amounts agree and the break is young — most likely a timing "
            "difference that self-resolves when the counterparty leg lands.",
            None,
        )

    return (
        BreakClassification.UNKNOWN,
        0.4,
        "Break does not match a known signature; requires manual investigation.",
        None,
    )


class ReconciliationAnalyzer:
    def analyze(self, summary: ReconciliationSummary) -> ReconciliationIntelligence:
        classified: List[ReconciliationBreakIntelligence] = []
        class_counts: Dict[str, int] = {}
        for brk in summary.breaks:
            classification, confidence, root_cause, runbook = _classify(brk)
            class_counts[classification.value] = (
                class_counts.get(classification.value, 0) + 1
            )
            classified.append(
                ReconciliationBreakIntelligence(
                    breakId=brk.break_id,
                    classification=classification,
                    corridor=brk.corridor,
                    amountDelta=(brk.our_amount - brk.their_amount),
                    confidence=round(confidence, 3),
                    rootCause=root_cause,
                    recommendedRunbook=runbook,
                )
            )
        return ReconciliationIntelligence(
            window=summary.window,
            stpRate=summary.stp_rate,
            totalBreakValue=summary.total_break_value,
            classified=classified,
            classCounts=class_counts,
        )
