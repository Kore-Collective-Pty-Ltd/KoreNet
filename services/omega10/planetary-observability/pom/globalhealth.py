"""Capacity-weighted global-health rollup.

Each region signal yields an effective health score in [0, 1] — taken directly
from `healthScore` when supplied, otherwise derived deterministically from the
error rate and saturation. Per service, region health is rolled up into a
capacity-weighted global health using each region's `capacityWeight`.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .config import Settings
from .models import GlobalHealth, ObservabilitySnapshot, RegionProfile, RegionSignal


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def effective_health(signal: RegionSignal) -> float:
    """Return the region-service health in [0, 1].

    Uses the reported `healthScore` when present; otherwise derives a health
    penalised by error rate (weight 0.6) and saturation (weight 0.4).
    """

    if signal.health_score is not None:
        return _clamp01(signal.health_score)
    penalty = 0.6 * _clamp01(signal.error_rate) + 0.4 * _clamp01(signal.saturation)
    return _clamp01(1.0 - penalty)


def _profile_map(
    snapshot: ObservabilitySnapshot,
) -> Dict[str, RegionProfile]:
    return {p.region_id: p for p in snapshot.regions}


def _weight_for(
    region_id: str,
    profiles: Dict[str, RegionProfile],
    settings: Settings,
) -> float:
    profile = profiles.get(region_id)
    if profile is None:
        return settings.default_capacity_weight
    if not profile.active:
        return 0.0
    weight = profile.capacity_weight
    return weight if weight > 0.0 else settings.default_capacity_weight


def compute_global_health(
    snapshot: ObservabilitySnapshot, settings: Settings
) -> List[GlobalHealth]:
    profiles = _profile_map(snapshot)
    by_service: Dict[str, List[RegionSignal]] = {}
    for signal in snapshot.signals:
        by_service.setdefault(signal.service, []).append(signal)

    results: List[GlobalHealth] = []
    for service in sorted(by_service):
        signals = by_service[service]
        total_weight = 0.0
        weighted_sum = 0.0
        worst_region: Optional[str] = None
        worst_health: Optional[float] = None
        degraded: List[str] = []
        healthy = 0
        for signal in signals:
            health = effective_health(signal)
            weight = _weight_for(signal.region_id, profiles, settings)
            total_weight += weight
            weighted_sum += health * weight
            if worst_health is None or health < worst_health:
                worst_health = health
                worst_region = signal.region_id
            if health <= settings.degraded_health_floor:
                degraded.append(signal.region_id)
            else:
                healthy += 1

        weighted_health = (
            weighted_sum / total_weight if total_weight > 0.0 else 0.0
        )
        results.append(
            GlobalHealth(
                service=service,
                weighted_health=round(weighted_health, 6),
                worst_region=worst_region,
                worst_region_health=(
                    round(worst_health, 6) if worst_health is not None else None
                ),
                degraded_regions=sorted(set(degraded)),
                region_count=len(signals),
                healthy_region_count=healthy,
                status=_status_for(weighted_health, settings),
            )
        )
    return results


def _status_for(health: float, settings: Settings) -> str:
    if health <= settings.critical_health_floor:
        return "critical"
    if health <= settings.degraded_health_floor:
        return "degraded"
    return "healthy"
