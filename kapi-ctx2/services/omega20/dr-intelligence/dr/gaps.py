"""Gap detection: derives actionable DR readiness gaps from readiness records.

Gaps are derived purely from the already-computed :class:`ResourceReadiness` records,
so no clock or age recomputation is needed here. Severity escalates for top-tier
resources. Gaps are returned ordered from most to least severe.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .models import GapType, ReadinessGap, ResourceReadiness, Severity

_ONE = Decimal("1")
_ZERO = Decimal("0")

_TIER1_VALUES = {"tier1", "tier-1", "critical", "gold"}

_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}


def _is_tier1(tier: str) -> bool:
    return tier.strip().lower() in _TIER1_VALUES


def _sev(tier1: bool, tier1_sev: Severity, standard_sev: Severity) -> Severity:
    return tier1_sev if tier1 else standard_sev


def detect_gaps(
    readiness: List[ResourceReadiness], settings: Settings
) -> List[ReadinessGap]:
    """Return every detected gap across the estate, most severe first."""

    gaps: List[ReadinessGap] = []

    for record in readiness:
        tier1 = _is_tier1(record.tier)
        dims = record.dimensions

        if dims.backup_freshness < _ONE:
            severe = dims.backup_freshness == _ZERO
            if severe:
                severity = _sev(tier1, Severity.CRITICAL, Severity.HIGH)
                detail = (
                    f"Backup is critically stale (age {record.backup_age_hours}h "
                    "exceeds twice the configured frequency)."
                )
            else:
                severity = _sev(tier1, Severity.HIGH, Severity.MEDIUM)
                detail = (
                    f"Backup is aging (age {record.backup_age_hours}h exceeds the "
                    "configured frequency)."
                )
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.STALE_BACKUP,
                    dimension="backupFreshness",
                    severity=severity,
                    detail=detail,
                )
            )

        if dims.rpo_compliance < _ONE:
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.RPO_BREACH,
                    dimension="rpoCompliance",
                    severity=_sev(tier1, Severity.CRITICAL, Severity.HIGH),
                    detail=(
                        f"Implied RPO {record.implied_rpo_minutes} minutes exceeds "
                        "the configured target window."
                    ),
                )
            )

        if not record.has_drill:
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.NO_DRILL,
                    dimension="drillRecency",
                    severity=_sev(tier1, Severity.HIGH, Severity.MEDIUM),
                    detail="No restore drill has ever been recorded for this resource.",
                )
            )
        elif dims.drill_recency < _ONE:
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.STALE_DRILL,
                    dimension="drillRecency",
                    severity=_sev(tier1, Severity.MEDIUM, Severity.LOW),
                    detail=(
                        f"Last restore drill was {record.drill_age_days} days ago, "
                        f"beyond the {settings.drill_max_age_days}-day policy."
                    ),
                )
            )

        if not record.has_replica:
            tight = (
                record.rto_target_minutes <= settings.rto_replica_required_below_minutes
            )
            if tight:
                severity = _sev(tier1, Severity.CRITICAL, Severity.HIGH)
                detail = (
                    "No replica region configured for a resource with a tight RTO "
                    f"target ({record.rto_target_minutes} minutes)."
                )
            else:
                severity = _sev(tier1, Severity.MEDIUM, Severity.LOW)
                detail = "No replica region configured for cross-region failover."
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.NO_REPLICA,
                    dimension="rtoReadiness",
                    severity=severity,
                    detail=detail,
                )
            )

        if dims.rto_readiness < settings.rto_ready_floor:
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.RTO_GAP,
                    dimension="rtoReadiness",
                    severity=_sev(tier1, Severity.HIGH, Severity.MEDIUM),
                    detail=(
                        f"RTO readiness {dims.rto_readiness} is below the required "
                        f"floor of {settings.rto_ready_floor}."
                    ),
                )
            )

        if (
            record.retention_required_days > 0
            and record.retention_days < record.retention_required_days
        ):
            gaps.append(
                ReadinessGap(
                    resource_name=record.resource_name,
                    gap_type=GapType.RETENTION_SHORT,
                    dimension="retentionCompliance",
                    severity=_sev(tier1, Severity.HIGH, Severity.MEDIUM),
                    detail=(
                        f"Retention {record.retention_days} days is below the "
                        f"required {record.retention_required_days} days."
                    ),
                )
            )

    gaps.sort(key=lambda gap: (_SEVERITY_ORDER[gap.severity], gap.resource_name))
    return gaps
