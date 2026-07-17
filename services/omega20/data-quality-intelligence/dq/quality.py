"""Completeness, column-quality (null/dup anomaly), and schema-drift analysis.

All ratios are exact Decimal. Completeness compares observed vs expected row
count. Column quality flags null-ratio and (for key columns) duplicate-ratio
anomalies. Schema drift flags columns whose observed dtype differs from the
declared expected dtype.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ColumnProfile,
    ColumnQuality,
    ColumnQualityState,
    CompletenessStatus,
    DatasetProfile,
    SchemaDrift,
    SchemaDriftType,
    Severity,
)

_R6 = Decimal("0.000001")


def _ratio(num: int, den: int) -> Decimal:
    if den <= 0:
        return Decimal("0")
    return (Decimal(num) / Decimal(den)).quantize(_R6, rounding=ROUND_HALF_UP)


def analyze_completeness(
    datasets: List[DatasetProfile], settings: Settings
) -> List[CompletenessStatus]:
    floor = Decimal(str(settings.completeness_floor))
    out: List[CompletenessStatus] = []
    for d in datasets:
        if d.expected_row_count and d.expected_row_count > 0:
            ratio = _ratio(d.row_count, d.expected_row_count)
            incomplete = ratio < floor
        else:
            ratio = Decimal("1")
            incomplete = False
        out.append(
            CompletenessStatus(
                dataset=d.dataset,
                rowCount=d.row_count,
                expectedRowCount=d.expected_row_count,
                completenessRatio=ratio,
                incomplete=incomplete,
            )
        )
    out.sort(key=lambda c: c.completeness_ratio)
    return out


def _severity(ratio: Decimal, ceiling: Decimal) -> Severity:
    if ceiling <= 0:
        return Severity.MEDIUM
    over = ratio / ceiling
    if over >= Decimal("5"):
        return Severity.CRITICAL
    if over >= Decimal("2"):
        return Severity.HIGH
    return Severity.MEDIUM


def _column_quality(
    dataset: str, col: ColumnProfile, settings: Settings
) -> ColumnQuality:
    null_ratio = _ratio(col.null_count, col.total_count)
    distinct_ratio = _ratio(col.distinct_count, col.total_count)
    dup_ratio = (
        (Decimal("1") - distinct_ratio).quantize(_R6, rounding=ROUND_HALF_UP)
        if col.is_key and col.total_count > 0
        else Decimal("0")
    )
    null_ceiling = Decimal(str(settings.null_ratio_ceiling))
    dup_ceiling = Decimal(str(settings.dup_ratio_ceiling))

    if col.is_key and dup_ratio > dup_ceiling:
        state = ColumnQualityState.DUP_ANOMALY
        severity = _severity(dup_ratio, dup_ceiling)
        rationale = (
            f"Key column '{col.name}' has {dup_ratio:.2%} duplicate values "
            f"(> {settings.dup_ratio_ceiling:.2%} ceiling)."
        )
    elif null_ratio > null_ceiling:
        state = ColumnQualityState.NULL_ANOMALY
        severity = _severity(null_ratio, null_ceiling)
        rationale = (
            f"Column '{col.name}' is {null_ratio:.2%} null "
            f"(> {settings.null_ratio_ceiling:.2%} ceiling)."
        )
    else:
        state = ColumnQualityState.HEALTHY
        severity = Severity.LOW
        rationale = f"Column '{col.name}' null/dup ratios within bounds."

    return ColumnQuality(
        dataset=dataset,
        column=col.name,
        nullRatio=null_ratio,
        distinctRatio=distinct_ratio,
        dupRatio=dup_ratio,
        state=state,
        severity=severity,
        rationale=rationale,
    )


def analyze_columns(
    datasets: List[DatasetProfile], settings: Settings
) -> List[ColumnQuality]:
    out: List[ColumnQuality] = []
    for d in datasets:
        for col in d.columns:
            out.append(_column_quality(d.dataset, col, settings))
    # Anomalies first (by severity), then healthy.
    _order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
    }
    out.sort(key=lambda c: _order[c.severity])
    return out


def analyze_schema_drift(datasets: List[DatasetProfile]) -> List[SchemaDrift]:
    out: List[SchemaDrift] = []
    for d in datasets:
        for col in d.columns:
            if col.expected_dtype and col.dtype and col.expected_dtype != col.dtype:
                out.append(
                    SchemaDrift(
                        dataset=d.dataset,
                        column=col.name,
                        expectedDtype=col.expected_dtype,
                        actualDtype=col.dtype,
                        driftType=SchemaDriftType.TYPE_CHANGED,
                        severity=Severity.HIGH,
                    )
                )
    return out
