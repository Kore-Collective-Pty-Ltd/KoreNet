"""Deterministic data-quality checks (exact Decimal scoring).

Each dataset is scored across five dimensions — freshness, completeness,
volume, dedupe, schema — each producing a score in [0,1] and a PASS/WARN/FAIL
status. The overall quality score is the mean of the five dimension scores; the
dataset status is derived from that overall score AND any hard schema failure
(a removed required column always fails the dataset).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ColumnStat,
    Dataset,
    DatasetQuality,
    DatasetStatus,
    DimensionResult,
    DimensionStatus,
    ExpectedColumn,
    SchemaDrift,
)

_R4 = Decimal("0.0001")
_ONE = Decimal("1")
_ZERO = Decimal("0")


def _clamp01(value: Decimal) -> Decimal:
    if value < _ZERO:
        return _ZERO
    if value > _ONE:
        return _ONE
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _pct(value: Decimal) -> str:
    return f"{(value * 100).quantize(Decimal('0.1'))}%"


def _freshness(d: Dataset, settings: Settings) -> DimensionResult:
    sla = d.freshness_sla_minutes or settings.default_freshness_sla_minutes
    age = Decimal(max(0, d.last_updated_minutes_ago))
    if sla <= 0:
        score = _ONE
    elif age <= sla:
        score = _ONE
    else:
        # Linear decay: at 2x the SLA the score reaches 0.
        overrun = age - Decimal(sla)
        score = _clamp01(_ONE - overrun / Decimal(sla))
    if score >= _ONE:
        status = DimensionStatus.PASS
        rationale = f"Updated {age} min ago, within the {sla} min SLA."
    elif score > Decimal("0.5"):
        status = DimensionStatus.WARN
        rationale = f"Updated {age} min ago, past the {sla} min SLA."
    else:
        status = DimensionStatus.FAIL
        rationale = f"Stale: updated {age} min ago vs a {sla} min SLA."
    return DimensionResult(
        dimension="freshness", score=score, status=status, rationale=rationale
    )


def _completeness(d: Dataset, settings: Settings) -> DimensionResult:
    rows = d.row_count
    cols = len(d.columns)
    if rows <= 0 or cols <= 0:
        return DimensionResult(
            dimension="completeness",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No rows/columns observed; completeness not assessable.",
        )
    total_nulls = sum(max(0, c.null_count) for c in d.columns)
    null_ratio = (Decimal(total_nulls) / Decimal(rows * cols)).quantize(
        _R4, rounding=ROUND_HALF_UP
    )
    score = _clamp01(_ONE - null_ratio)
    ceiling = Decimal(str(settings.null_ratio_ceiling))
    warn = Decimal(str(settings.null_ratio_warn))
    if null_ratio >= ceiling:
        status = DimensionStatus.FAIL
        rationale = (
            f"Null ratio {_pct(null_ratio)} at/above the ceiling {_pct(ceiling)}."
        )
    elif null_ratio >= warn:
        status = DimensionStatus.WARN
        rationale = f"Null ratio {_pct(null_ratio)} above the warn line {_pct(warn)}."
    else:
        status = DimensionStatus.PASS
        rationale = f"Null ratio {_pct(null_ratio)} within healthy bounds."
    return DimensionResult(
        dimension="completeness", score=score, status=status, rationale=rationale
    )


def _volume(d: Dataset, settings: Settings) -> DimensionResult:
    expected = d.expected_row_count
    if expected <= 0:
        return DimensionResult(
            dimension="volume",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No expected row count declared; volume not assessable.",
        )
    deviation = (
        abs(Decimal(d.row_count) - Decimal(expected)) / Decimal(expected)
    ).quantize(_R4, rounding=ROUND_HALF_UP)
    score = _clamp01(_ONE - deviation)
    tolerance = Decimal(str(settings.volume_tolerance))
    direction = "below" if d.row_count < expected else "above"
    if deviation >= tolerance:
        status = DimensionStatus.FAIL
        rationale = (
            f"Row count {d.row_count} is {_pct(deviation)} {direction} the expected "
            f"{expected} (tolerance {_pct(tolerance)})."
        )
    elif deviation >= tolerance / Decimal("2"):
        status = DimensionStatus.WARN
        rationale = (
            f"Row count {d.row_count} deviates {_pct(deviation)} {direction} expected."
        )
    else:
        status = DimensionStatus.PASS
        rationale = f"Row count {d.row_count} within {_pct(tolerance)} of expected."
    return DimensionResult(
        dimension="volume", score=score, status=status, rationale=rationale
    )


def _dedupe(d: Dataset, settings: Settings) -> DimensionResult:
    rows = d.row_count
    if rows <= 0:
        return DimensionResult(
            dimension="dedupe",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No rows observed; duplication not assessable.",
        )
    dup_ratio = (Decimal(max(0, d.duplicate_count)) / Decimal(rows)).quantize(
        _R4, rounding=ROUND_HALF_UP
    )
    score = _clamp01(_ONE - dup_ratio)
    ceiling = Decimal(str(settings.duplicate_ceiling))
    if dup_ratio >= ceiling:
        status = DimensionStatus.FAIL
        rationale = (
            f"Duplicate ratio {_pct(dup_ratio)} at/above the ceiling {_pct(ceiling)}."
        )
    elif dup_ratio > _ZERO:
        status = DimensionStatus.WARN
        rationale = f"Duplicate ratio {_pct(dup_ratio)} present but under the ceiling."
    else:
        status = DimensionStatus.PASS
        rationale = "No duplicates observed."
    return DimensionResult(
        dimension="dedupe", score=score, status=status, rationale=rationale
    )


def detect_schema_drift(
    columns: List[ColumnStat], expected: List[ExpectedColumn]
) -> SchemaDrift:
    actual = {c.name: c.type for c in columns}
    want = {e.name: e for e in expected}
    added = sorted(name for name in actual if name not in want)
    removed_required = sorted(
        name for name, e in want.items() if e.required and name not in actual
    )
    type_changed = sorted(
        f"{name}:{want[name].type}->{actual[name]}"
        for name in actual
        if name in want
        and want[name].type != "unknown"
        and want[name].type != actual[name]
    )
    return SchemaDrift(
        added=added, removedRequired=removed_required, typeChanged=type_changed
    )


def _schema(d: Dataset) -> tuple[DimensionResult, SchemaDrift]:
    drift = detect_schema_drift(d.columns, d.expected_columns)
    if not d.expected_columns:
        result = DimensionResult(
            dimension="schema",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No expected schema declared; drift not assessable.",
        )
        return result, drift
    if drift.removed_required:
        result = DimensionResult(
            dimension="schema",
            score=_ZERO,
            status=DimensionStatus.FAIL,
            rationale=(
                "Required column(s) missing: " + ", ".join(drift.removed_required)
            ),
        )
    elif drift.type_changed:
        result = DimensionResult(
            dimension="schema",
            score=Decimal("0.5"),
            status=DimensionStatus.FAIL,
            rationale="Column type change(s): " + ", ".join(drift.type_changed),
        )
    elif drift.added:
        result = DimensionResult(
            dimension="schema",
            score=Decimal("0.8"),
            status=DimensionStatus.WARN,
            rationale="Unexpected column(s) added: " + ", ".join(drift.added),
        )
    else:
        result = DimensionResult(
            dimension="schema",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="Schema matches the declared contract.",
        )
    return result, drift


def score_dataset(d: Dataset, settings: Settings) -> DatasetQuality:
    freshness = _freshness(d, settings)
    completeness = _completeness(d, settings)
    volume = _volume(d, settings)
    dedupe = _dedupe(d, settings)
    schema_result, drift = _schema(d)

    dims = [freshness, completeness, volume, dedupe, schema_result]
    overall = (sum((r.score for r in dims), _ZERO) / Decimal(len(dims))).quantize(
        _R4, rounding=ROUND_HALF_UP
    )

    fail_score = Decimal(str(settings.quality_fail_score))
    warn_score = Decimal(str(settings.quality_warn_score))
    hard_fail = any(r.status == DimensionStatus.FAIL for r in dims)
    if overall <= fail_score or drift.removed_required:
        status = DatasetStatus.FAILING
    elif overall <= warn_score or hard_fail:
        status = DatasetStatus.DEGRADED
    else:
        status = DatasetStatus.HEALTHY

    return DatasetQuality(
        name=d.name,
        namespace=d.namespace,
        qualityScore=overall,
        status=status,
        freshness=freshness,
        completeness=completeness,
        volume=volume,
        dedupe=dedupe,
        schema=schema_result,
        schemaDrift=drift,
    )


def score_datasets(datasets: List[Dataset], settings: Settings) -> List[DatasetQuality]:
    out = [score_dataset(d, settings) for d in datasets]
    out.sort(key=lambda q: q.quality_score)
    return out
