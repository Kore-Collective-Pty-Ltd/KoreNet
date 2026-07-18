"""Pydantic v2 domain models for Chaos / Resilience Intelligence.

Counts are integers; fractional ratios use ``Decimal`` for exact arithmetic
(never IEEE-754 float for authoritative scores).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceTier(str, Enum):
    CRITICAL = "CRITICAL"
    STANDARD = "STANDARD"
    BEST_EFFORT = "BEST_EFFORT"


class ResilienceState(str, Enum):
    OK = "OK"
    DRILL_STALE = "DRILL_STALE"
    HIGH_BLAST_RADIUS = "HIGH_BLAST_RADIUS"
    SPOF = "SPOF"


class Severity(str, Enum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
class ServiceNode(BaseModel):
    """A service in the dependency graph with resilience metadata."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=256)
    tier: ServiceTier = ServiceTier.STANDARD
    dependencies: List[str] = Field(
        default_factory=list, description="Names of services this node depends on"
    )
    replicas: int = Field(default=1, ge=0, le=100000)
    has_pdb: bool = Field(default=False, description="PodDisruptionBudget present")
    last_drill_days_ago: Optional[int] = Field(default=None, ge=0)
    drill_sla_days: Optional[int] = Field(default=None, ge=1, le=3650)
    rto_minutes: Optional[int] = Field(default=None, ge=0)

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class ResilienceSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    nodes: List[ServiceNode] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot: ResilienceSnapshot


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class NodeAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    tier: ServiceTier
    state: ResilienceState
    severity: Severity
    blast_radius: int = Field(description="Count of transitively dependent services")
    blast_radius_fraction: Decimal
    redundant: bool
    is_spof: bool
    days_since_drill: Optional[int] = None
    drill_sla_days: int
    drill_stale_ratio: Optional[Decimal] = None
    dependents: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class RunbookProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runbook_id: str
    title: str
    rationale: str
    parameters: Dict[str, str] = Field(default_factory=dict)
    confirmation_phrase: str


class ResilienceReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str
    correlation_id: str
    generated_at: datetime
    node_count: int
    healthy_count: int
    drill_stale_count: int
    high_blast_radius_count: int
    spof_count: int
    worst_severity: Severity
    assessments: List[NodeAssessment] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = None


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadyResponse(BaseModel):
    status: str
    service: str
    version: str
    lick_signing: bool
    persistence: bool
    event_bus: bool
    auth_enforced: bool
