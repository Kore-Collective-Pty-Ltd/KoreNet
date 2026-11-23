"""Incident-pattern detection over computed clusters.

Detects five prevention-relevant patterns and ranks them by severity:

* ``chronic_recurrence``     — a cluster recurs at or above the chronic threshold.
* ``mttr_regression``        — a cluster's MTTR is worsening or exceeds the regression floor.
* ``no_runbook``             — a recurring cluster has no linked runbook.
* ``alert_noise``            — a high-frequency cluster that is overwhelmingly low severity.
* ``single_point_failure``   — one service dominates the estate's incident share.

All comparisons use exact decimal arithmetic. Results are sorted CRITICAL first.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List

from .config import Settings
from .models import (
    ClusterStatus,
    Incident,
    IncidentCluster,
    IncidentPattern,
    PatternType,
    Severity,
    TrendDirection,
)

_ONE = Decimal("1")
_ZERO = Decimal("0")

_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}


def _low_share(cluster: IncidentCluster) -> Decimal:
    total = cluster.occurrence_count
    if total <= 0:
        return _ZERO
    low = cluster.severity_breakdown.get(Severity.LOW.value, 0)
    return Decimal(low) / Decimal(total)


def _detect_chronic(cluster: IncidentCluster, settings: Settings) -> IncidentPattern:
    critical = cluster.occurrence_count >= (2 * settings.chronic_threshold)
    severity = Severity.CRITICAL if critical else Severity.HIGH
    return IncidentPattern(
        target=cluster.cluster_key,
        pattern_type=PatternType.CHRONIC_RECURRENCE,
        severity=severity,
        detail=(
            f"{cluster.cluster_key} recurred {cluster.occurrence_count} times "
            f"(chronic threshold {settings.chronic_threshold})."
        ),
    )


def _detect_regression(cluster: IncidentCluster, settings: Settings) -> IncidentPattern:
    floor = settings.mttr_regression_minutes
    critical = cluster.mean_mttr_minutes >= (floor * Decimal("2"))
    severity = Severity.CRITICAL if critical else Severity.HIGH
    return IncidentPattern(
        target=cluster.cluster_key,
        pattern_type=PatternType.MTTR_REGRESSION,
        severity=severity,
        detail=(
            f"{cluster.cluster_key} MTTR trend {cluster.trend.value} with mean "
            f"{cluster.mean_mttr_minutes} min (regression floor {floor} min)."
        ),
    )


def _detect_no_runbook(cluster: IncidentCluster, settings: Settings) -> IncidentPattern:
    chronic = cluster.occurrence_count >= settings.chronic_threshold
    severity = Severity.CRITICAL if chronic else Severity.HIGH
    return IncidentPattern(
        target=cluster.cluster_key,
        pattern_type=PatternType.NO_RUNBOOK,
        severity=severity,
        detail=(
            f"{cluster.cluster_key} recurred {cluster.occurrence_count} times with no "
            "linked runbook."
        ),
    )


def _detect_alert_noise(cluster: IncidentCluster) -> IncidentPattern:
    return IncidentPattern(
        target=cluster.cluster_key,
        pattern_type=PatternType.ALERT_NOISE,
        severity=Severity.MEDIUM,
        detail=(
            f"{cluster.cluster_key} produced {cluster.occurrence_count} predominantly "
            "low-severity incidents; likely alert noise."
        ),
    )


def _detect_spof(
    incidents: List[Incident], settings: Settings
) -> List[IncidentPattern]:
    total = len(incidents)
    if total <= 0:
        return []
    per_service: Dict[str, int] = defaultdict(int)
    for incident in incidents:
        per_service[incident.service] += 1

    dominance = settings.spof_dominance
    patterns: List[IncidentPattern] = []
    for service, count in sorted(per_service.items()):
        if count < settings.recurring_threshold:
            continue
        share = Decimal(count) / Decimal(total)
        if share < dominance:
            continue
        critical_floor = dominance * Decimal("2")
        if critical_floor > _ONE:
            critical_floor = _ONE
        severity = Severity.CRITICAL if share >= critical_floor else Severity.HIGH
        patterns.append(
            IncidentPattern(
                target=service,
                pattern_type=PatternType.SINGLE_POINT_FAILURE,
                severity=severity,
                detail=(
                    f"{service} accounts for {count} of {total} incidents "
                    f"(share {share.quantize(Decimal('0.0001'))})."
                ),
            )
        )
    return patterns


def detect_patterns(
    clusters: List[IncidentCluster],
    incidents: List[Incident],
    settings: Settings,
) -> List[IncidentPattern]:
    """Return every detected pattern, ranked CRITICAL first."""

    patterns: List[IncidentPattern] = []
    for cluster in clusters:
        if cluster.occurrence_count >= settings.chronic_threshold:
            patterns.append(_detect_chronic(cluster, settings))
        if (
            cluster.trend is TrendDirection.WORSENING
            or cluster.mean_mttr_minutes >= settings.mttr_regression_minutes
        ):
            patterns.append(_detect_regression(cluster, settings))
        if (
            cluster.occurrence_count >= settings.recurring_threshold
            and not cluster.has_runbook
        ):
            patterns.append(_detect_no_runbook(cluster, settings))
        if (
            cluster.occurrence_count >= settings.alert_noise_threshold
            and _low_share(cluster) >= settings.low_noise_share
        ):
            patterns.append(_detect_alert_noise(cluster))

    patterns.extend(_detect_spof(incidents, settings))

    patterns.sort(
        key=lambda pattern: (
            _SEVERITY_ORDER[pattern.severity],
            pattern.pattern_type.value,
            pattern.target,
        )
    )
    return patterns
