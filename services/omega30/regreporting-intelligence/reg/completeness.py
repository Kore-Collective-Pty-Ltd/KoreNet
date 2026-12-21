"""Deterministic reporting completeness & timeliness detection (exact Decimal).

For each obligation the engine scans its filing window and scores four
deterministic reporting findings:

  * completeness-shortfall — >= N incomplete filings AND the aggregate
                             field-completeness ratio (present/expected) is
                             below the configured floor.
  * coverage-gap          — missing filings across >= M distinct jurisdictions.
  * late-submission       — late/filed ratio >= threshold over a sufficient
                            filing count (reports submitted after their due day).
  * submission-gap        — known submission/coverage gaps >= threshold
                            (obligation-level signal input).

Each hit carries a weight; the obligation score is the capped weighted sum
(0..100). SHADOW-MODE: nothing is submitted or filed — findings feed
PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Tuple

from .config import Settings
from .frameworks import framework_label
from .models import (
    Filing,
    FilingStatus,
    FindingHit,
    Obligation,
    ObligationAlert,
    ObligationStatus,
)

_ZERO = Decimal("0")

# Finding weights (sum can exceed 100; score is capped).
W_COMPLETENESS = 35
W_COVERAGE = 30
W_LATENESS = 25
W_SUBMISSION_GAP = 30


def _totals(filings: List[Filing]) -> Tuple[int, int, Decimal]:
    expected = sum(f.fields_expected for f in filings)
    present = sum(f.fields_present for f in filings)
    reported = sum((f.reported_amount for f in filings), _ZERO)
    return expected, present, reported


def _detect(
    obligation: Obligation, settings: Settings
) -> Tuple[List[FindingHit], int, int, Decimal, int, int]:
    hits: List[FindingHit] = []
    filings = obligation.filings
    expected, present, reported = _totals(filings)

    filed = [
        f for f in filings if f.status == FilingStatus.FILED and f.filed_day is not None
    ]
    late = [f for f in filed if f.filed_day is not None and f.filed_day > f.due_day]
    filed_count = len(filed)
    late_count = len(late)

    incomplete = [
        f
        for f in filings
        if f.fields_expected > 0 and f.fields_present < f.fields_expected
    ]
    ratio = (Decimal(present) / Decimal(expected)) if expected > 0 else Decimal("1")
    if len(incomplete) >= settings.completeness_min_filings and ratio < Decimal(
        str(settings.completeness_min_ratio)
    ):
        material = reported >= settings.materiality_threshold
        hits.append(
            FindingHit(
                finding="completeness-shortfall",
                weight=W_COMPLETENESS,
                detail=(
                    f"{len(incomplete)} filings below full field completeness "
                    f"(present/expected = {ratio.quantize(Decimal('0.01'))}, "
                    f"< {settings.completeness_min_ratio})"
                    + (
                        f"; reported value {reported} is material "
                        f"(>= {settings.materiality_threshold})."
                        if material
                        else "."
                    )
                ),
            )
        )

    missing_jurisdictions = {
        f.jurisdiction for f in filings if f.status == FilingStatus.MISSING
    }
    if len(missing_jurisdictions) >= settings.coverage_min_jurisdictions:
        hits.append(
            FindingHit(
                finding="coverage-gap",
                weight=W_COVERAGE,
                detail=(
                    f"Missing filings across {len(missing_jurisdictions)} distinct "
                    f"jurisdictions (>= {settings.coverage_min_jurisdictions})."
                ),
            )
        )

    if filed_count > 0 and len(filings) >= settings.lateness_min_filings:
        late_ratio = Decimal(late_count) / Decimal(filed_count)
        if late_ratio >= Decimal(str(settings.lateness_ratio)):
            frameworks = sorted({framework_label(f.framework) for f in late})
            hits.append(
                FindingHit(
                    finding="late-submission",
                    weight=W_LATENESS,
                    detail=(
                        f"Late-submission ratio = {late_ratio.quantize(Decimal('0.01'))} "
                        f"({late_count}/{filed_count}) over {len(filings)} filings "
                        f"(>= {settings.lateness_ratio}); frameworks: "
                        + ", ".join(frameworks)
                        + "."
                    ),
                )
            )

    if obligation.coverage_gaps >= settings.submission_gap_threshold:
        hits.append(
            FindingHit(
                finding="submission-gap",
                weight=W_SUBMISSION_GAP,
                detail=(
                    f"{obligation.coverage_gaps} known submission/coverage gaps "
                    f"(>= {settings.submission_gap_threshold})."
                ),
            )
        )

    return hits, expected, present, reported, filed_count, late_count


def assess_obligation(obligation: Obligation, settings: Settings) -> ObligationAlert:
    hits, expected, present, reported, filed_count, late_count = _detect(
        obligation, settings
    )
    score = min(100, sum(h.weight for h in hits))

    if score >= settings.alert_score:
        status = ObligationStatus.ALERT
    elif score >= settings.monitor_score:
        status = ObligationStatus.MONITOR
    else:
        status = ObligationStatus.CLEAR

    completeness_ratio = (
        (Decimal(present) / Decimal(expected)) if expected > 0 else Decimal("1")
    )
    late_ratio = (
        (Decimal(late_count) / Decimal(filed_count)) if filed_count > 0 else _ZERO
    )

    if hits:
        rationale = f"Score {score}: " + ", ".join(h.finding for h in hits) + "."
    else:
        rationale = "No reporting finding matched; obligation within baseline."

    return ObligationAlert(
        obligation=obligation.obligation,
        status=status,
        score=score,
        findings=hits,
        filingCount=len(obligation.filings),
        fieldsExpected=expected,
        fieldsPresent=present,
        completenessRatio=completeness_ratio.quantize(Decimal("0.0001")),
        lateRatio=late_ratio.quantize(Decimal("0.0001")),
        reportedValueTotal=reported,
        rationale=rationale,
    )


_STATUS_ORDER = {
    ObligationStatus.ALERT: 0,
    ObligationStatus.MONITOR: 1,
    ObligationStatus.CLEAR: 2,
}


def assess_obligations(
    obligations: List[Obligation], settings: Settings
) -> List[ObligationAlert]:
    out = [assess_obligation(o, settings) for o in obligations]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.obligation))
    return out


def coverage_report(obligations: List[Obligation]) -> List[dict]:
    """Read-only jurisdiction coverage-gap summary per obligation.

    Reports, per obligation, the distinct jurisdictions with a missing filing
    plus the declared coverage-gap count. Files nothing.
    """

    rows: List[dict] = []
    for o in obligations:
        missing = sorted(
            {f.jurisdiction for f in o.filings if f.status == FilingStatus.MISSING}
        )
        rows.append(
            {
                "obligation": o.obligation,
                "regimePriority": o.regime_priority,
                "missingJurisdictions": missing,
                "missingJurisdictionCount": len(missing),
                "declaredCoverageGaps": o.coverage_gaps,
            }
        )
    rows.sort(
        key=lambda r: (
            -r["missingJurisdictionCount"],
            -r["declaredCoverageGaps"],
            r["obligation"],
        )
    )
    return rows
