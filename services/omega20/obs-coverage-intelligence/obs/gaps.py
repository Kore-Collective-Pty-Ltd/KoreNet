"""Gap and alerting-blindspot detection.

Given the raw entity inventory this module derives concrete, deterministic coverage
gaps: missing core pillars, alerting blindspots (telemetry present but nothing pages),
dashboard gaps, health-probe gaps and orphan signals (an alert rule or dashboard wired
to an entity that emits no telemetry). Detection is pure and ordered by severity.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import CoverageGap, GapType, ObservabilityEntity, Severity

_CORE = (("traces", "traces"), ("metrics", "metrics"), ("logs", "logs"))

_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}

_TIER1_VALUES = {"tier1", "tier-1", "critical", "gold"}


def _is_tier1(entity: ObservabilityEntity) -> bool:
    return entity.tier.strip().lower() in _TIER1_VALUES


def _pillars_present(entity: ObservabilityEntity) -> int:
    return sum((entity.has_traces, entity.has_metrics, entity.has_logs))


def detect_gaps(
    entities: List[ObservabilityEntity], settings: Settings
) -> List[CoverageGap]:
    """Return every detected coverage gap, ordered CRITICAL → LOW."""

    gaps: List[CoverageGap] = []
    for entity in entities:
        tier1 = _is_tier1(entity)
        present = _pillars_present(entity)
        blind = present == 0

        # --- missing core pillars ---------------------------------------
        pillar_flags = {
            "traces": entity.has_traces,
            "metrics": entity.has_metrics,
            "logs": entity.has_logs,
        }
        for pillar, _label in _CORE:
            if not pillar_flags[pillar]:
                if blind:
                    severity = Severity.CRITICAL if tier1 else Severity.HIGH
                else:
                    severity = Severity.HIGH if tier1 else Severity.MEDIUM
                gaps.append(
                    CoverageGap(
                        entity_name=entity.entity_name,
                        gap_type=GapType.MISSING_PILLAR,
                        pillar=pillar,
                        severity=severity,
                        detail=(
                            f"Entity '{entity.entity_name}' has no {pillar} signal; "
                            "the pillar is not being collected."
                        ),
                    )
                )

        # --- alerting blindspot: telemetry present, no alert rule --------
        if present >= 1 and not entity.has_alert_rule:
            if tier1 or entity.slo_linked:
                severity = Severity.CRITICAL
            else:
                severity = Severity.HIGH
            gaps.append(
                CoverageGap(
                    entity_name=entity.entity_name,
                    gap_type=GapType.ALERTING_BLINDSPOT,
                    pillar=None,
                    severity=severity,
                    detail=(
                        f"Entity '{entity.entity_name}' emits telemetry but has no alert "
                        "rule; failures will not page anyone."
                    ),
                )
            )

        # --- dashboard gap: telemetry present, no dashboard --------------
        if present >= 1 and not entity.has_dashboard:
            severity = Severity.MEDIUM if tier1 else Severity.LOW
            gaps.append(
                CoverageGap(
                    entity_name=entity.entity_name,
                    gap_type=GapType.DASHBOARD_GAP,
                    pillar=None,
                    severity=severity,
                    detail=(
                        f"Entity '{entity.entity_name}' emits telemetry but has no "
                        "dashboard; there is no at-a-glance human visibility."
                    ),
                )
            )

        # --- health-probe gap -------------------------------------------
        if not entity.has_health_probe:
            severity = Severity.MEDIUM if tier1 else Severity.LOW
            gaps.append(
                CoverageGap(
                    entity_name=entity.entity_name,
                    gap_type=GapType.PROBE_GAP,
                    pillar=None,
                    severity=severity,
                    detail=(
                        f"Entity '{entity.entity_name}' exposes no health probe; "
                        "liveness/readiness cannot be verified."
                    ),
                )
            )

        # --- orphan signal: alert/dashboard configured with no telemetry -
        if blind and (entity.has_alert_rule or entity.has_dashboard):
            configured = []
            if entity.has_alert_rule:
                configured.append("alert rule")
            if entity.has_dashboard:
                configured.append("dashboard")
            gaps.append(
                CoverageGap(
                    entity_name=entity.entity_name,
                    gap_type=GapType.ORPHAN_SIGNAL,
                    pillar=None,
                    severity=Severity.MEDIUM,
                    detail=(
                        f"Entity '{entity.entity_name}' has a "
                        f"{' and '.join(configured)} configured but emits no telemetry; "
                        "the signal is orphaned."
                    ),
                )
            )

    gaps.sort(
        key=lambda gap: (_SEVERITY_ORDER[gap.severity], gap.entity_name, gap.gap_type.value)
    )
    return gaps
