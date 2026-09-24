"""Domain models for Release Train Intelligence.

Readiness scores and ratios use Decimal for exact arithmetic (never float
drift). Every authoritative report is LICK-signed downstream.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Dependency(_Base):
    """A dependency a service release requires to be satisfied."""

    name: str
    satisfied: bool = True


class ServiceRelease(_Base):
    """A service's pending release: test posture, dependency satisfaction,
    freeze status, open blockers, approvals and the shared interfaces/deps it
    touches in this train (for change-collision detection).
    """

    name: str
    team: str = "platform"
    current_version: str = Field(default="", alias="currentVersion")
    candidate_version: str = Field(default="", alias="candidateVersion")
    tests_total: int = Field(default=0, alias="testsTotal")
    tests_passing: int = Field(default=0, alias="testsPassing")
    dependencies: List[Dependency] = Field(default_factory=list)
    shared_interfaces: List[str] = Field(default_factory=list, alias="sharedInterfaces")
    in_freeze_window: bool = Field(default=False, alias="inFreezeWindow")
    open_blockers: int = Field(default=0, alias="openBlockers")
    approvals_required: int = Field(default=0, alias="approvalsRequired")
    approvals_received: int = Field(default=0, alias="approvalsReceived")


class ReleaseTrain(_Base):
    """A scheduled batch of service releases shipping together."""

    name: str = "unscheduled"
    scheduled_at: str = Field(default="", alias="scheduledAt")
    platform_freeze: bool = Field(default=False, alias="platformFreeze")
    services: List[ServiceRelease] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class DimensionStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class ServiceStatus(str, Enum):
    READY = "READY"
    AT_RISK = "AT_RISK"
    BLOCKED = "BLOCKED"


class DimensionResult(_Base):
    dimension: str
    score: Decimal
    status: DimensionStatus
    rationale: str


class ChangeCollision(_Base):
    """Two or more services touching the same shared interface/dependency in
    the same train.
    """

    interface: str
    services: List[str] = Field(default_factory=list)
    severity: str


class ServiceReadiness(_Base):
    name: str
    team: str
    candidate_version: str = Field(alias="candidateVersion")
    readiness_score: Decimal = Field(alias="readinessScore")
    status: ServiceStatus
    tests: DimensionResult
    dependencies: DimensionResult
    freeze: DimensionResult
    blockers: DimensionResult
    approvals: DimensionResult


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ReleaseTrainReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    train: str
    scheduled_at: str = Field(alias="scheduledAt")
    service_count: int = Field(alias="serviceCount")
    all_services_ready: bool = Field(alias="allServicesReady")
    blocked_count: int = Field(alias="blockedCount")
    collision_count: int = Field(alias="collisionCount")
    services: List[ServiceReadiness] = Field(default_factory=list)
    collisions: List[ChangeCollision] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
