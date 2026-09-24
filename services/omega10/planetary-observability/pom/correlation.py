"""Cross-region correlated-incident detection.

A correlated incident is two or more regions of the SAME service degrading
(effective health at/below the degraded floor) with signal timestamps falling
within the correlation window of one another. Timestamps are parsed from the
signal `ts` (ISO-8601); a missing timestamp is treated as coincident with the
snapshot capture instant, so a single-instant snapshot still correlates.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .config import Settings
from .globalhealth import effective_health
from .models import CorrelatedIncident, ObservabilitySnapshot, RegionSignal


def _parse_ts(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _severity(region_count: int, active_regions: int, mean_health: float,
              settings: Settings) -> str:
    majority = max(2, (active_regions + 1) // 2)
    if mean_health <= settings.critical_health_floor or region_count >= majority:
        return "CRITICAL"
    if mean_health < 0.5 or region_count >= 3:
        return "HIGH"
    return "MEDIUM"


def detect_correlated_incidents(
    snapshot: ObservabilitySnapshot, settings: Settings
) -> List[CorrelatedIncident]:
    capture_ts = _parse_ts(snapshot.captured_at)
    active_regions = sum(1 for r in snapshot.regions if r.active) or len(
        {s.region_id for s in snapshot.signals}
    )

    by_service: Dict[str, List[Tuple[RegionSignal, float, Optional[datetime]]]] = {}
    for signal in snapshot.signals:
        health = effective_health(signal)
        if health > settings.degraded_health_floor:
            continue
        ts = _parse_ts(signal.ts) or capture_ts
        by_service.setdefault(signal.service, []).append((signal, health, ts))

    window_seconds = settings.correlation_window_minutes * 60
    incidents: List[CorrelatedIncident] = []

    for service in sorted(by_service):
        degraded = by_service[service]
        # Deduplicate by region, keeping the worst-health signal per region.
        best_by_region: Dict[str, Tuple[RegionSignal, float, Optional[datetime]]] = {}
        for entry in degraded:
            region_id = entry[0].region_id
            existing = best_by_region.get(region_id)
            if existing is None or entry[1] < existing[1]:
                best_by_region[region_id] = entry
        entries = list(best_by_region.values())
        if len(entries) < 2:
            continue

        stamps = [e[2] for e in entries if e[2] is not None]
        if stamps:
            span = (max(stamps) - min(stamps)).total_seconds()
            if span > window_seconds:
                continue
            earliest = min(stamps).strftime("%Y-%m-%dT%H:%M:%SZ")
            latest = max(stamps).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            earliest = latest = None

        mean_health = sum(e[1] for e in entries) / len(entries)
        affected = sorted(best_by_region.keys())
        incidents.append(
            CorrelatedIncident(
                service=service,
                affected_regions=affected,
                region_count=len(affected),
                severity=_severity(
                    len(affected), active_regions, mean_health, settings
                ),
                window_minutes=settings.correlation_window_minutes,
                earliest=earliest,
                latest=latest,
                mean_health=round(mean_health, 6),
            )
        )
    return incidents
