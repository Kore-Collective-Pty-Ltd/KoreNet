"""Recurring-incident clustering and exact MTTR analytics.

Incidents are grouped into clusters keyed by ``service::category``. For each cluster the
engine computes occurrence count, recurrence rate, mean and median MTTR (exact
:class:`decimal.Decimal` minutes derived from each incident's start / resolve
timestamps), an MTTR-driver score (mean MTTR x occurrences = cumulative
incident-minutes), an MTTR trend (comparing the earlier half of occurrences to the
later half), and a HEALTHY / DEGRADED / FAILING status. Chronic recurring clusters are
FAILING. All arithmetic is exact decimal; nothing uses IEEE-754 floats.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional

from .config import Settings
from .models import (
    ClusterStatus,
    Incident,
    IncidentCluster,
    Severity,
    TrendDirection,
)

_R4 = Decimal("0.0001")
_ZERO = Decimal("0")
_SECONDS_PER_MINUTE = Decimal("60")


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def cluster_key(incident: Incident) -> str:
    """Return the deterministic cluster key for an incident."""

    return f"{incident.service}::{incident.category}"


def _parse_ts(value: str) -> Optional[datetime]:
    raw = value.strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def mttr_minutes(incident: Incident) -> Optional[Decimal]:
    """Return the incident's MTTR in exact decimal minutes, or None if unresolved."""

    if not incident.resolved_at:
        return None
    started = _parse_ts(incident.started_at)
    resolved = _parse_ts(incident.resolved_at)
    if started is None or resolved is None:
        return None
    delta = resolved - started
    if delta.total_seconds() < 0:
        return None
    seconds = Decimal(str(delta.total_seconds()))
    return _q4(seconds / _SECONDS_PER_MINUTE)


def _mean(values: List[Decimal]) -> Decimal:
    if not values:
        return _ZERO
    return _q4(sum(values, _ZERO) / Decimal(len(values)))


def _median(values: List[Decimal]) -> Decimal:
    if not values:
        return _ZERO
    ordered = sorted(values)
    count = len(ordered)
    mid = count // 2
    if count % 2 == 1:
        return _q4(ordered[mid])
    return _q4((ordered[mid - 1] + ordered[mid]) / Decimal(2))


def _trend(chronological: List[Decimal], settings: Settings) -> TrendDirection:
    if len(chronological) < 2:
        return TrendDirection.STABLE
    mid = len(chronological) // 2
    earlier = _mean(chronological[:mid])
    later = _mean(chronological[mid:])
    if earlier == _ZERO and later == _ZERO:
        return TrendDirection.STABLE
    tolerance = settings.trend_tolerance
    upper = earlier * (Decimal("1") + tolerance)
    lower = earlier * (Decimal("1") - tolerance)
    if later > upper:
        return TrendDirection.WORSENING
    if later < lower:
        return TrendDirection.IMPROVING
    return TrendDirection.STABLE


def _classify(
    occurrence_count: int, mean_mttr: Decimal, settings: Settings
) -> ClusterStatus:
    if occurrence_count >= settings.chronic_threshold:
        return ClusterStatus.FAILING
    if (
        occurrence_count >= settings.recurring_threshold
        or mean_mttr >= settings.mttr_regression_minutes
    ):
        return ClusterStatus.DEGRADED
    return ClusterStatus.HEALTHY


def _recurrence_rate(occurrence_count: int) -> Decimal:
    if occurrence_count <= 0:
        return _ZERO
    repeats = Decimal(occurrence_count - 1)
    return _q4(repeats / Decimal(occurrence_count))


def _build_cluster(
    key: str, incidents: List[Incident], settings: Settings
) -> IncidentCluster:
    ordered = sorted(incidents, key=lambda inc: (inc.started_at, inc.incident_id))
    occurrence_count = len(ordered)

    resolved_mttrs: List[Decimal] = []
    chronological_mttrs: List[Decimal] = []
    open_count = 0
    for incident in ordered:
        value = mttr_minutes(incident)
        if value is None:
            open_count += 1
        else:
            resolved_mttrs.append(value)
            chronological_mttrs.append(value)

    mean_mttr = _mean(resolved_mttrs)
    median_mttr = _median(resolved_mttrs)
    driver_score = _q4(mean_mttr * Decimal(occurrence_count))
    trend = _trend(chronological_mttrs, settings)

    breakdown: Dict[str, int] = {s.value: 0 for s in Severity}
    for incident in ordered:
        breakdown[incident.severity.value] += 1

    has_runbook = any(incident.runbook_linked for incident in ordered)
    status = _classify(occurrence_count, mean_mttr, settings)

    first = ordered[0]
    return IncidentCluster(
        cluster_key=key,
        service=first.service,
        category=first.category,
        occurrence_count=occurrence_count,
        resolved_count=len(resolved_mttrs),
        open_count=open_count,
        recurrence_rate=_recurrence_rate(occurrence_count),
        mean_mttr_minutes=mean_mttr,
        median_mttr_minutes=median_mttr,
        mttr_driver_score=driver_score,
        trend=trend,
        has_runbook=has_runbook,
        severity_breakdown=breakdown,
        status=status,
    )


def build_clusters(
    incidents: List[Incident], settings: Settings
) -> List[IncidentCluster]:
    """Cluster incidents by ``service::category``, ordered by driver score desc."""

    grouped: Dict[str, List[Incident]] = defaultdict(list)
    for incident in incidents:
        grouped[cluster_key(incident)].append(incident)

    clusters = [_build_cluster(key, group, settings) for key, group in grouped.items()]
    clusters.sort(key=lambda cluster: (-cluster.mttr_driver_score, cluster.cluster_key))
    return clusters
