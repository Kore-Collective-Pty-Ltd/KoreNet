"""Pydantic models for the Backup & DR Readiness Intelligence service.

Inputs describe a DR inventory (a set of protected resources each carrying backup,
replication, restore-drill and retention facts). Outputs describe per-resource
readiness across five dimensions, detected gaps, and propose-only runbook
recommendations. Readiness scores are exact :class:`decimal.Decimal` values quantized
to four decimal places.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ReadinessStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class GapType(str, Enum):
    STALE_BACKUP = "stale_backup"
    RPO_BREACH = "rpo_breach"
    RTO_GAP = "rto_gap"
    NO_DRILL = "no_drill"
    STALE_DRILL = "stale_drill"
    NO_REPLICA = "no_replica"
    RETENTION_SHORT = "retention_short"


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
class ProtectedResource(_Base):
    """A single protected resource and its backup / DR posture facts."""

    resource_name: str = Field(alias="resourceName")
    tier: str = Field(default="tier3")
    last_backup_at: datetime = Field(alias="lastBackupAt")
    backup_frequency_hours: int = Field(alias="backupFrequencyHours")
    rpo_target_minutes: int = Field(alias="rpoTargetMinutes")
    rto_target_minutes: int = Field(alias="rtoTargetMinutes")
    last_restore_drill_at: Optional[datetime] = Field(
        default=None, alias="lastRestoreDrillAt"
    )
    replica_region: Optional[str] = Field(default=None, alias="replicaRegion")
    retention_days: int = Field(default=0, alias="retentionDays")
    retention_required_days: int = Field(default=0, alias="retentionRequiredDays")


class DrInventory(_Base):
    """A snapshot of the protected-resource estate."""

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    resources: List[ProtectedResource] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
class DimensionScores(_Base):
    """Per-dimension readiness scores for one resource (each in [0, 1])."""

    backup_freshness: Decimal = Field(alias="backupFreshness")
    rpo_compliance: Decimal = Field(alias="rpoCompliance")
    rto_readiness: Decimal = Field(alias="rtoReadiness")
    drill_recency: Decimal = Field(alias="drillRecency")
    retention_compliance: Decimal = Field(alias="retentionCompliance")


class ResourceReadiness(_Base):
    """Computed DR readiness for a single resource."""

    resource_name: str = Field(alias="resourceName")
    tier: str
    readiness_score: Decimal = Field(alias="readinessScore")
    status: ReadinessStatus
    dimensions: DimensionScores
    backup_age_hours: Decimal = Field(alias="backupAgeHours")
    implied_rpo_minutes: Decimal = Field(alias="impliedRpoMinutes")
    drill_age_days: Optional[Decimal] = Field(default=None, alias="drillAgeDays")
    has_replica: bool = Field(alias="hasReplica")
    has_drill: bool = Field(alias="hasDrill")
    replica_region: Optional[str] = Field(default=None, alias="replicaRegion")
    rto_target_minutes: int = Field(alias="rtoTargetMinutes")
    retention_days: int = Field(alias="retentionDays")
    retention_required_days: int = Field(alias="retentionRequiredDays")


class ReadinessGap(_Base):
    """A single detected DR readiness gap."""

    resource_name: str = Field(alias="resourceName")
    gap_type: GapType = Field(alias="gapType")
    dimension: Optional[str] = Field(default=None)
    severity: Severity
    detail: str


class RunbookProposal(_Base):
    """A propose-only remediation runbook. Never executed by this service."""

    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ReadinessReport(_Base):
    """The authoritative, LICK-signed DR readiness report."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: str = Field(alias="generatedAt")
    resource_count: int = Field(alias="resourceCount")
    all_resources_ready: bool = Field(alias="allResourcesReady")
    failing_count: int = Field(alias="failingCount")
    resources: List[ResourceReadiness] = Field(default_factory=list)
    gaps: List[ReadinessGap] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
