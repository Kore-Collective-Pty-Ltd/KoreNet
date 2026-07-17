"""Pydantic models for the Observability Coverage Intelligence service.

Inputs describe an observability inventory (a set of monitored entities each carrying
signal-presence flags). Outputs describe per-entity coverage, detected gaps and
propose-only runbook recommendations. Coverage scores are exact
:class:`decimal.Decimal` values quantized to four decimal places.
"""

from __future__ import annotations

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


class CoverageStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class GapType(str, Enum):
    MISSING_PILLAR = "missing_pillar"
    ALERTING_BLINDSPOT = "alerting_blindspot"
    DASHBOARD_GAP = "dashboard_gap"
    PROBE_GAP = "probe_gap"
    ORPHAN_SIGNAL = "orphan_signal"


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
class ObservabilityEntity(_Base):
    """A single monitored entity (service / workload) and its signal presence."""

    entity_name: str = Field(alias="entityName")
    entity_type: str = Field(default="service", alias="entityType")
    tier: str = Field(default="standard")
    has_traces: bool = Field(default=False, alias="hasTraces")
    has_metrics: bool = Field(default=False, alias="hasMetrics")
    has_logs: bool = Field(default=False, alias="hasLogs")
    has_health_probe: bool = Field(default=False, alias="hasHealthProbe")
    has_dashboard: bool = Field(default=False, alias="hasDashboard")
    has_alert_rule: bool = Field(default=False, alias="hasAlertRule")
    slo_linked: bool = Field(default=False, alias="sloLinked")


class ObservabilityInventory(_Base):
    """A snapshot of the observability estate."""

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    entities: List[ObservabilityEntity] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
class PillarCoverage(_Base):
    """Per-pillar presence breakdown for one entity."""

    traces: bool
    metrics: bool
    logs: bool
    alerting: bool
    dashboard: bool
    probe: bool
    pillars_present: int = Field(alias="pillarsPresent")


class EntityCoverage(_Base):
    """Computed coverage for a single entity."""

    entity_name: str = Field(alias="entityName")
    entity_type: str = Field(alias="entityType")
    tier: str
    slo_linked: bool = Field(alias="sloLinked")
    pillars: PillarCoverage
    coverage_score: Decimal = Field(alias="coverageScore")
    status: CoverageStatus


class CoverageGap(_Base):
    """A single detected coverage or alerting gap."""

    entity_name: str = Field(alias="entityName")
    gap_type: GapType = Field(alias="gapType")
    pillar: Optional[str] = Field(default=None)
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


class CoverageReport(_Base):
    """The authoritative, LICK-signed coverage report."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: str = Field(alias="generatedAt")
    entity_count: int = Field(alias="entityCount")
    all_entities_covered: bool = Field(alias="allEntitiesCovered")
    failing_count: int = Field(alias="failingCount")
    entities: List[EntityCoverage] = Field(default_factory=list)
    gaps: List[CoverageGap] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
