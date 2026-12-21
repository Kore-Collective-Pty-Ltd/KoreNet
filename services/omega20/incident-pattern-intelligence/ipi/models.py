"""Pydantic models for the Incident Pattern Intelligence service.

Inputs describe an incident-history snapshot (a set of resolved / open incidents each
carrying a service, category, severity and start / resolve timestamps). Outputs describe
recurring-incident clusters, per-cluster MTTR metrics, detected patterns and
propose-only runbook recommendations. All MTTR and rate values are exact
:class:`decimal.Decimal` values quantized to four decimal places.
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ClusterStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class TrendDirection(str, Enum):
    IMPROVING = "IMPROVING"
    STABLE = "STABLE"
    WORSENING = "WORSENING"


class PatternType(str, Enum):
    CHRONIC_RECURRENCE = "chronic_recurrence"
    MTTR_REGRESSION = "mttr_regression"
    NO_RUNBOOK = "no_runbook"
    ALERT_NOISE = "alert_noise"
    SINGLE_POINT_FAILURE = "single_point_failure"


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
class Incident(_Base):
    """A single historical incident record."""

    incident_id: str = Field(alias="id")
    service: str
    category: str
    severity: Severity = Field(default=Severity.MEDIUM)
    started_at: str = Field(alias="startedAt")
    resolved_at: Optional[str] = Field(default=None, alias="resolvedAt")
    runbook_linked: bool = Field(default=False, alias="runbookLinked")
    tags: List[str] = Field(default_factory=list)


class IncidentHistory(_Base):
    """A snapshot of the incident history over the analysis window."""

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    incidents: List[Incident] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
class IncidentCluster(_Base):
    """A recurring-incident cluster with its computed MTTR metrics."""

    cluster_key: str = Field(alias="clusterKey")
    service: str
    category: str
    occurrence_count: int = Field(alias="occurrenceCount")
    resolved_count: int = Field(alias="resolvedCount")
    open_count: int = Field(alias="openCount")
    recurrence_rate: Decimal = Field(alias="recurrenceRate")
    mean_mttr_minutes: Decimal = Field(alias="meanMttrMinutes")
    median_mttr_minutes: Decimal = Field(alias="medianMttrMinutes")
    mttr_driver_score: Decimal = Field(alias="mttrDriverScore")
    trend: TrendDirection
    has_runbook: bool = Field(alias="hasRunbook")
    severity_breakdown: Dict[str, int] = Field(alias="severityBreakdown")
    status: ClusterStatus


class IncidentPattern(_Base):
    """A single detected incident pattern / prevention gap."""

    target: str
    pattern_type: PatternType = Field(alias="patternType")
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


class PatternReport(_Base):
    """The authoritative, LICK-signed incident-pattern report."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: str = Field(alias="generatedAt")
    incident_count: int = Field(alias="incidentCount")
    cluster_count: int = Field(alias="clusterCount")
    chronic_count: int = Field(alias="chronicCount")
    failing_count: int = Field(alias="failingCount")
    all_clusters_healthy: bool = Field(alias="allClustersHealthy")
    clusters: List[IncidentCluster] = Field(default_factory=list)
    patterns: List[IncidentPattern] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
