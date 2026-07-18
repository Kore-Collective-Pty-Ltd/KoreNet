"""Deterministic data-quality checks (exact Decimal ratios).

For each dataset profile the checker computes:
  * freshness  — age (now - lastUpdated) vs the dataset's freshness SLA.
  * completeness — non-null cells / total cells across profiled columns.
  * null anomaly — max per-column null ratio vs the null ceiling.
  * duplicate anomaly — duplicateCount / rowCount vs the duplicate ceiling.
  * schema drift — expected schema vs observed columns (added/removed/type-changed).
The dataset state is FAILING if any HIGH finding exists, DEGRADED for MEDIUM,
else HEALTHY.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    DatasetProfile,
    DatasetQuality,
    FindingKind,
    FreshnessState,
    QualityFinding,
    QualityState,
    SchemaDrift,
)

_R6 = Decimal("0.000001")
_R2 = Decimal("0.01")


def _ratio(num: int, den: int) -> Decimal:
    if den <= 0:
        return Decimal("0")
    return (Decimal(num) / Decimal(den)).quantize(_R6, rounding=ROUND_HALF_UP)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _freshness(
    profile: DatasetProfile, settings: Settings, now: datetime
) -> Tuple[FreshnessState, Decimal | None, int]:
    sla = profile.freshness_sla_minutes or settings.default_freshness_sla_minutes
    if profile.last_updated is None:
        return FreshnessState.UNKNOWN, None, sla
    age_seconds = (now - _as_utc(profile.last_updated)).total_seconds()
    age_minutes = (Decimal(str(age_seconds)) / Decimal(60)).quantize(
        _R2, rounding=ROUND_HALF_UP
    )
    if sla <= 0:
        return FreshnessState.UNKNOWN, age_minutes, sla
    warn_at = Decimal(str(settings.freshness_warn_ratio)) * Decimal(sla)
    if age_minutes > Decimal(sla):
        return FreshnessState.STALE, age_minutes, sla
    if age_minutes >= warn_at:
        return FreshnessState.AT_RISK, age_minutes, sla
    return FreshnessState.FRESH, age_minutes, sla


def _completeness_and_null(profile: DatasetProfile) -> Tuple[Decimal, Decimal]:
    if not profile.columns or profile.row_count <= 0:
        return Decimal("1.000000"), Decimal("0")
    total_cells = profile.row_count * len(profile.columns)
    total_nulls = sum(max(0, c.null_count) for c in profile.columns)
    completeness = _ratio(total_cells - total_nulls, total_cells)
    max_null_ratio = max(
        (_ratio(c.null_count, profile.row_count) for c in profile.columns),
        default=Decimal("0"),
    )
    return completeness, max_null_ratio


def _schema_drift(profile: DatasetProfile) -> SchemaDrift:
    if not profile.expected_schema:
        return SchemaDrift()
    observed = {c.name: (c.data_type or "") for c in profile.columns}
    expected = profile.expected_schema
    added = sorted(set(observed) - set(expected))
    removed = sorted(set(expected) - set(observed))
    type_changed = {
        name: f"{expected[name]}->{observed[name]}"
        for name in sorted(set(expected) & set(observed))
        if observed[name] and expected[name] and observed[name] != expected[name]
    }
    return SchemaDrift(
        addedColumns=added, removedColumns=removed, typeChanged=type_changed
    )


def analyze_dataset(profile: DatasetProfile, settings: Settings) -> DatasetQuality:
    now = datetime.now(timezone.utc)
    freshness_state, age_minutes, sla = _freshness(profile, settings, now)
    completeness, max_null_ratio = _completeness_and_null(profile)
    dup_ratio = _ratio(profile.duplicate_count, profile.row_count)
    drift = _schema_drift(profile)

    findings: List[QualityFinding] = []

    def _add(kind: FindingKind, severity: str, rationale: str) -> None:
        findings.append(
            QualityFinding(
                dataset=profile.name,
                domain=profile.domain,
                kind=kind,
                severity=severity,
                rationale=rationale,
            )
        )

    if freshness_state == FreshnessState.STALE:
        _add(
            FindingKind.FRESHNESS,
            "HIGH",
            f"Dataset age {age_minutes} min exceeds the freshness SLA {sla} min.",
        )
    elif freshness_state == FreshnessState.AT_RISK:
        _add(
            FindingKind.FRESHNESS,
            "MEDIUM",
            f"Dataset age {age_minutes} min is within "
            f"{settings.freshness_warn_ratio:.0%} of the SLA {sla} min.",
        )

    if completeness < Decimal(str(settings.completeness_floor)):
        _add(
            FindingKind.COMPLETENESS,
            "HIGH",
            f"Completeness {completeness:.2%} below the floor "
            f"{settings.completeness_floor:.2%}.",
        )

    if max_null_ratio >= Decimal(str(settings.null_ratio_ceiling)):
        # Escalate to HIGH once nulls reach twice the ceiling; otherwise MEDIUM.
        null_severity = (
            "HIGH"
            if max_null_ratio >= Decimal(str(settings.null_ratio_ceiling)) * 2
            else "MEDIUM"
        )
        _add(
            FindingKind.NULL_ANOMALY,
            null_severity,
            f"Max column null ratio {max_null_ratio:.2%} at/above the ceiling "
            f"{settings.null_ratio_ceiling:.2%}.",
        )

    if dup_ratio >= Decimal(str(settings.dup_ratio_ceiling)):
        _add(
            FindingKind.DUPLICATE_ANOMALY,
            "HIGH",
            f"Duplicate ratio {dup_ratio:.2%} at/above the ceiling "
            f"{settings.dup_ratio_ceiling:.2%}.",
        )

    if drift.has_drift:
        _add(
            FindingKind.SCHEMA_DRIFT,
            "HIGH",
            "Schema drift: "
            f"+{len(drift.added_columns)} / -{len(drift.removed_columns)} columns, "
            f"{len(drift.type_changed)} type change(s).",
        )

    if any(f.severity == "HIGH" for f in findings):
        state = QualityState.FAILING
    elif findings:
        state = QualityState.DEGRADED
    else:
        state = QualityState.HEALTHY

    return DatasetQuality(
        dataset=profile.name,
        domain=profile.domain,
        rowCount=profile.row_count,
        freshnessState=freshness_state,
        ageMinutes=age_minutes,
        freshnessSlaMinutes=sla,
        completeness=completeness,
        nullRatio=max_null_ratio,
        duplicateRatio=dup_ratio,
        schemaDrift=drift,
        state=state,
        findings=findings,
    )


def analyze_datasets(
    profiles: List[DatasetProfile], settings: Settings
) -> List[DatasetQuality]:
    results = [analyze_dataset(p, settings) for p in profiles]
    order = {QualityState.FAILING: 0, QualityState.DEGRADED: 1, QualityState.HEALTHY: 2}
    results.sort(key=lambda d: (order[d.state], d.dataset))
    return results
