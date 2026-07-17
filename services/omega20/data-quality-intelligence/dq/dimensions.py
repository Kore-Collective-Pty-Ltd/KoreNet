"""Per-dataset data-quality dimension scoring (freshness, completeness,
uniqueness, validity/schema-drift, null-spike) with exact Decimal arithmetic.

All fractions are 0..1. A dataset is HEALTHY only when it is FRESH, has no
schema-drift/null-spike findings, and its overall score is at/above the fail
threshold. Findings are emitted per column for the most severe issue.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ColumnFinding,
    ColumnIssue,
    ColumnProfile,
    DatasetProfile,
    DatasetReport,
    FreshnessState,
)

_R6 = Decimal("0.000001")
_ONE = Decimal("1")
_ZERO = Decimal("0")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_R6, rounding=ROUND_HALF_UP)


def _fraction(num: int, den: int) -> Decimal:
    if den <= 0:
        return _ZERO
    return _q(Decimal(num) / Decimal(den))


def _mean(values: List[Decimal]) -> Decimal:
    if not values:
        return _ONE
    total = sum(values, _ZERO)
    return _q(total / Decimal(len(values)))


def _classify_column(
    col: ColumnProfile, settings: Settings
) -> tuple[ColumnIssue, Decimal, Decimal, str]:
    null_frac = _fraction(col.null_count, col.row_count)
    dup_frac = _fraction(col.duplicate_count, col.row_count)
    completeness_floor = Decimal(str(settings.completeness_floor))
    duplicate_ceiling = Decimal(str(settings.duplicate_ceiling))
    null_spike_delta = Decimal(str(settings.null_spike_delta))

    # Severity order: SCHEMA_DRIFT > NULL_SPIKE > DUPLICATE > INCOMPLETE > OK.
    if col.expected_dtype and col.dtype and col.dtype != col.expected_dtype:
        return (
            ColumnIssue.SCHEMA_DRIFT,
            null_frac,
            dup_frac,
            f"Column '{col.name}' dtype '{col.dtype}' drifted from expected "
            f"'{col.expected_dtype}'.",
        )
    if col.baseline_null_fraction is not None:
        delta = null_frac - Decimal(str(col.baseline_null_fraction))
        if delta >= null_spike_delta:
            return (
                ColumnIssue.NULL_SPIKE,
                null_frac,
                dup_frac,
                f"Column '{col.name}' null rate {null_frac:.2%} rose "
                f"{delta:.2%} over baseline (threshold {null_spike_delta:.2%}).",
            )
    if dup_frac >= duplicate_ceiling:
        return (
            ColumnIssue.DUPLICATE,
            null_frac,
            dup_frac,
            f"Column '{col.name}' duplicate rate {dup_frac:.2%} at/above the "
            f"ceiling {duplicate_ceiling:.2%}.",
        )
    if (_ONE - null_frac) < completeness_floor:
        return (
            ColumnIssue.INCOMPLETE,
            null_frac,
            dup_frac,
            f"Column '{col.name}' completeness {(_ONE - null_frac):.2%} below the "
            f"floor {completeness_floor:.2%}.",
        )
    return (ColumnIssue.OK, null_frac, dup_frac, "")


def analyze_dataset(dataset: DatasetProfile, settings: Settings) -> DatasetReport:
    breach_ratio = Decimal(str(settings.freshness_sla_breach_ratio))
    age = Decimal(str(dataset.age_hours))
    sla = Decimal(str(dataset.freshness_sla_hours))
    stale = sla > 0 and age >= (sla * breach_ratio)
    freshness = FreshnessState.STALE if stale else FreshnessState.FRESH

    completeness_vals: List[Decimal] = []
    uniqueness_vals: List[Decimal] = []
    valid_columns = 0
    findings: List[ColumnFinding] = []

    for col in dataset.columns:
        issue, null_frac, dup_frac, rationale = _classify_column(col, settings)
        completeness_vals.append(_ONE - null_frac)
        uniqueness_vals.append(_ONE - dup_frac)
        if issue not in (ColumnIssue.SCHEMA_DRIFT, ColumnIssue.NULL_SPIKE):
            valid_columns += 1
        if issue != ColumnIssue.OK:
            findings.append(
                ColumnFinding(
                    column=col.name,
                    issue=issue,
                    nullFraction=null_frac,
                    duplicateFraction=dup_frac,
                    rationale=rationale,
                )
            )

    completeness_score = _mean(completeness_vals)
    uniqueness_score = _mean(uniqueness_vals)
    validity_score = (
        _q(Decimal(valid_columns) / Decimal(len(dataset.columns)))
        if dataset.columns
        else _ONE
    )
    overall_score = _q(
        completeness_score * Decimal("0.4")
        + uniqueness_score * Decimal("0.3")
        + validity_score * Decimal("0.3")
    )

    fail_score = Decimal(str(settings.dataset_fail_score))
    has_hard_issue = any(
        f.issue in (ColumnIssue.SCHEMA_DRIFT, ColumnIssue.NULL_SPIKE) for f in findings
    )
    healthy = (
        freshness == FreshnessState.FRESH
        and overall_score >= fail_score
        and not has_hard_issue
    )

    findings.sort(key=lambda f: (f.issue == ColumnIssue.OK, f.column))
    return DatasetReport(
        dataset=dataset.name,
        source=dataset.source,
        freshnessState=freshness,
        ageHours=_q(age),
        slaHours=_q(sla),
        completenessScore=completeness_score,
        uniquenessScore=uniqueness_score,
        validityScore=validity_score,
        overallScore=overall_score,
        healthy=healthy,
        findings=findings,
    )


def analyze_datasets(
    datasets: List[DatasetProfile], settings: Settings
) -> List[DatasetReport]:
    reports = [analyze_dataset(d, settings) for d in datasets]
    reports.sort(key=lambda r: r.overall_score)
    return reports
