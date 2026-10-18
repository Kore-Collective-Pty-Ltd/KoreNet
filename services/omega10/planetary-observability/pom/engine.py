"""Planetary analysis orchestrator.

Runs every deterministic analyzer over an `ObservabilitySnapshot`, assembles a
`PlanetaryReport`, and LICK-signs the authoritative output. The signature is
computed over the by-alias JSON of the report with the `lickSignature` field
excluded, so a verifier can reconstruct the exact signed payload.
"""

from __future__ import annotations

import time
from typing import Dict, List

from .anomaly import detect_anomalies
from .config import Settings
from .correlation import detect_correlated_incidents
from .globalhealth import compute_global_health
from .models import (
    LatencyRollup,
    ObservabilitySnapshot,
    PlanetaryReport,
    RegionProfile,
    RegionSignal,
)
from .runbooks import (
    build_recommendations,
    propose_failovers,
    propose_traffic_shifts,
)
from .security import LickSigner, new_correlation_id
from .slo import compute_slo_burn


class PlanetaryEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: ObservabilitySnapshot, correlation_id: str | None = None
    ) -> PlanetaryReport:
        correlation_id = correlation_id or new_correlation_id()
        settings = self._settings

        global_health = compute_global_health(snapshot, settings)
        slo_burn = compute_slo_burn(snapshot, settings)
        anomalies = detect_anomalies(snapshot, settings)
        incidents = detect_correlated_incidents(snapshot, settings)
        latency_rollups = _latency_rollups(snapshot, settings)
        recommendations = build_recommendations(global_health, incidents)
        proposals = propose_failovers(
            global_health, correlation_id, settings.critical_health_floor
        ) + propose_traffic_shifts(incidents, correlation_id)

        overall_health = _overall_health(global_health)
        overall_status = _overall_status(overall_health, settings)
        region_ids = {s.region_id for s in snapshot.signals} | {
            r.region_id for r in snapshot.regions
        }
        service_ids = {s.service for s in snapshot.signals}

        report = PlanetaryReport(
            correlation_id=correlation_id,
            generated_at=_now_iso(),
            overall_health=round(overall_health, 6),
            overall_status=overall_status,
            region_count=len(region_ids),
            service_count=len(service_ids),
            global_health=global_health,
            slo_burn=slo_burn,
            anomalies=anomalies,
            incidents=incidents,
            latency_rollups=latency_rollups,
            recommendations=recommendations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report


def _profile_map(snapshot: ObservabilitySnapshot) -> Dict[str, RegionProfile]:
    return {p.region_id: p for p in snapshot.regions}


def _weight_for(
    region_id: str, profiles: Dict[str, RegionProfile], settings: Settings
) -> float:
    profile = profiles.get(region_id)
    if profile is None:
        return settings.default_capacity_weight
    if not profile.active:
        return 0.0
    return (
        profile.capacity_weight
        if profile.capacity_weight > 0.0
        else (settings.default_capacity_weight)
    )


def _latency_rollups(
    snapshot: ObservabilitySnapshot, settings: Settings
) -> List[LatencyRollup]:
    profiles = _profile_map(snapshot)
    by_service: Dict[str, List[RegionSignal]] = {}
    for signal in snapshot.signals:
        by_service.setdefault(signal.service, []).append(signal)

    rollups: List[LatencyRollup] = []
    for service in sorted(by_service):
        signals = by_service[service]
        total_weight = 0.0
        p50 = p95 = p99 = 0.0
        request_total = 0.0
        for signal in signals:
            weight = _weight_for(signal.region_id, profiles, settings)
            total_weight += weight
            p50 += signal.latency_p50_ms * weight
            p95 += signal.latency_p95_ms * weight
            p99 += signal.latency_p99_ms * weight
            request_total += signal.request_rate
        divisor = total_weight if total_weight > 0.0 else 1.0
        rollups.append(
            LatencyRollup(
                service=service,
                weighted_p50_ms=round(p50 / divisor, 6),
                weighted_p95_ms=round(p95 / divisor, 6),
                weighted_p99_ms=round(p99 / divisor, 6),
                region_count=len(signals),
                request_rate_total=round(request_total, 6),
            )
        )
    return rollups


def _overall_health(global_health) -> float:
    if not global_health:
        return 1.0
    return sum(gh.weighted_health for gh in global_health) / len(global_health)


def _overall_status(health: float, settings: Settings) -> str:
    if health <= settings.critical_health_floor:
        return "critical"
    if health <= settings.degraded_health_floor:
        return "degraded"
    return "healthy"


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
