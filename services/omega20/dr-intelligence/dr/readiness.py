"""Readiness scoring: turns raw backup / DR facts into per-resource readiness.

Each resource is scored across five dimensions — backup freshness, RPO compliance,
RTO readiness, restore-drill recency and retention compliance — using exact
:class:`decimal.Decimal` arithmetic quantized to four decimal places with
``ROUND_HALF_UP``. Ages are computed relative to an injected ``now`` reference so the
computation is deterministic and testable. Status is classified against the healthy /
degraded floors, with a hard requirement that a HEALTHY resource is perfect across all
five dimensions.
"""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from .config import Settings
from .models import (
    DimensionScores,
    ProtectedResource,
    ReadinessStatus,
    ResourceReadiness,
)

_R4 = Decimal("0.0001")
_ONE = Decimal("1")
_ZERO = Decimal("0")
_TWO = Decimal("2")
_SECONDS_PER_HOUR = Decimal("3600")
_SECONDS_PER_DAY = Decimal("86400")
_MINUTES_PER_HOUR = Decimal("60")

# Internal weighting of the RTO-readiness sub-signals (replica vs proven drill).
_RTO_REPLICA_WEIGHT = Decimal("0.6")
_RTO_DRILL_WEIGHT = Decimal("0.4")

_TIER1_VALUES = {"tier1", "tier-1", "critical", "gold"}


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _clamp01(value: Decimal) -> Decimal:
    if value < _ZERO:
        return _ZERO
    if value > _ONE:
        return _ONE
    return value


def is_tier1(resource: ProtectedResource) -> bool:
    """Return True when the resource is a top-tier (escalating) resource."""

    return resource.tier.strip().lower() in _TIER1_VALUES


def _elapsed_seconds(now: datetime, past: datetime) -> Decimal:
    return Decimal(str((now - past).total_seconds()))


def _backup_freshness(age_hours: Decimal, frequency_hours: int) -> Decimal:
    freq = Decimal(frequency_hours)
    if freq <= _ZERO:
        return _ONE
    return _clamp01((_TWO * freq - age_hours) / freq)


def _rpo_compliance(implied_minutes: Decimal, target_minutes: int) -> Decimal:
    target = Decimal(target_minutes)
    if target <= _ZERO:
        # A zero-tolerance RPO can never be met once any data has accrued.
        return _ONE if implied_minutes <= _ZERO else _ZERO
    return _clamp01((_TWO * target - implied_minutes) / target)


def _drill_recency(age_days: Optional[Decimal], max_age_days: int) -> Decimal:
    if age_days is None:
        return _ZERO
    max_age = Decimal(max_age_days)
    if max_age <= _ZERO:
        return _ONE if age_days <= _ZERO else _ZERO
    return _clamp01((_TWO * max_age - age_days) / max_age)


def _rto_readiness(has_replica: bool, drill_recency: Decimal) -> Decimal:
    replica_component = _RTO_REPLICA_WEIGHT if has_replica else _ZERO
    return _clamp01(replica_component + _RTO_DRILL_WEIGHT * drill_recency)


def _retention_compliance(retention_days: int, required_days: int) -> Decimal:
    if required_days <= 0:
        return _ONE
    return _clamp01(Decimal(retention_days) / Decimal(required_days))


def _classify(
    score: Decimal, dimensions: DimensionScores, settings: Settings
) -> ReadinessStatus:
    perfect = (
        dimensions.backup_freshness == _ONE
        and dimensions.rpo_compliance == _ONE
        and dimensions.rto_readiness == _ONE
        and dimensions.drill_recency == _ONE
        and dimensions.retention_compliance == _ONE
    )
    if score >= settings.healthy_floor and perfect:
        return ReadinessStatus.HEALTHY
    if score < settings.degraded_floor:
        return ReadinessStatus.FAILING
    return ReadinessStatus.DEGRADED


def compute_resource_readiness(
    resource: ProtectedResource, settings: Settings, now: datetime
) -> ResourceReadiness:
    """Compute the readiness record for a single resource."""

    backup_age_hours = _q4(
        _elapsed_seconds(now, resource.last_backup_at) / _SECONDS_PER_HOUR
    )
    implied_rpo_minutes = _q4(backup_age_hours * _MINUTES_PER_HOUR)

    has_drill = resource.last_restore_drill_at is not None
    drill_age_days: Optional[Decimal] = None
    if resource.last_restore_drill_at is not None:
        drill_age_days = _q4(
            _elapsed_seconds(now, resource.last_restore_drill_at) / _SECONDS_PER_DAY
        )

    has_replica = bool(resource.replica_region and resource.replica_region.strip())

    backup_freshness = _q4(
        _backup_freshness(backup_age_hours, resource.backup_frequency_hours)
    )
    rpo_compliance = _q4(
        _rpo_compliance(implied_rpo_minutes, resource.rpo_target_minutes)
    )
    drill_recency = _q4(_drill_recency(drill_age_days, settings.drill_max_age_days))
    rto_readiness = _q4(_rto_readiness(has_replica, drill_recency))
    retention_compliance = _q4(
        _retention_compliance(resource.retention_days, resource.retention_required_days)
    )

    dimensions = DimensionScores(
        backup_freshness=backup_freshness,
        rpo_compliance=rpo_compliance,
        rto_readiness=rto_readiness,
        drill_recency=drill_recency,
        retention_compliance=retention_compliance,
    )

    score = (
        settings.weight_backup_freshness * backup_freshness
        + settings.weight_rpo * rpo_compliance
        + settings.weight_rto * rto_readiness
        + settings.weight_drill * drill_recency
        + settings.weight_retention * retention_compliance
    )
    quantized = _q4(score)
    status = _classify(quantized, dimensions, settings)

    return ResourceReadiness(
        resource_name=resource.resource_name,
        tier=resource.tier,
        readiness_score=quantized,
        status=status,
        dimensions=dimensions,
        backup_age_hours=backup_age_hours,
        implied_rpo_minutes=implied_rpo_minutes,
        drill_age_days=drill_age_days,
        has_replica=has_replica,
        has_drill=has_drill,
        replica_region=resource.replica_region,
        rto_target_minutes=resource.rto_target_minutes,
        retention_days=resource.retention_days,
        retention_required_days=resource.retention_required_days,
    )


def compute_readiness(
    resources: List[ProtectedResource], settings: Settings, now: datetime
) -> List[ResourceReadiness]:
    """Compute readiness for every resource, worst score first."""

    results = [
        compute_resource_readiness(resource, settings, now) for resource in resources
    ]
    results.sort(key=lambda item: (item.readiness_score, item.resource_name))
    return results
