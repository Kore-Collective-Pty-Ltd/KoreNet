"""OmegaPrime — shared models, lifecycle states and validation constants.

Single source of truth for the mission lifecycle state machine and the kernel
work-item states, used identically by the MSSQL backend and the in-memory
dev/test backend. The MSSQL schema (db/azure-sql/110_*) carries the same
rules in missions.AllowedTransitions; this copy keeps local/test mode honest.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# ------------------------------------------------------------------- missions

MISSION_STATUSES = (
    "PROPOSED", "VALIDATED", "APPROVED", "QUEUED", "ASSIGNED", "EXECUTING",
    "TESTING", "VERIFIED", "COMPLETED", "BLOCKED", "FAILED", "PAUSED",
    "CANCELLED", "ROLLED_BACK", "AWAITING_APPROVAL",
    "AWAITING_EXTERNAL_DEPENDENCY",
)

TERMINAL_STATUSES = ("COMPLETED", "CANCELLED", "ROLLED_BACK")

RISK_CLASSES = ("LOW", "MEDIUM", "HIGH", "CRITICAL", "FINANCIAL", "GOVERNANCE")

MISSION_TYPES = (
    "engineering", "infrastructure", "training", "certification",
    "operational", "arena", "life", "discovery",
)

# In-code mirror of missions.AllowedTransitions. (from, to, requires_approval)
ALLOWED_TRANSITIONS = {
    ("PROPOSED", "VALIDATED"): False,
    ("PROPOSED", "CANCELLED"): False,
    ("VALIDATED", "APPROVED"): True,
    ("VALIDATED", "CANCELLED"): False,
    ("APPROVED", "QUEUED"): False,
    ("QUEUED", "ASSIGNED"): False,
    ("ASSIGNED", "EXECUTING"): False,
    ("EXECUTING", "TESTING"): False,
    ("EXECUTING", "BLOCKED"): False,
    ("EXECUTING", "FAILED"): False,
    ("EXECUTING", "PAUSED"): False,
    ("EXECUTING", "AWAITING_EXTERNAL_DEPENDENCY"): False,
    ("TESTING", "VERIFIED"): False,
    ("TESTING", "FAILED"): False,
    ("TESTING", "BLOCKED"): False,
    ("VERIFIED", "COMPLETED"): False,
    ("FAILED", "QUEUED"): False,
    ("FAILED", "ROLLED_BACK"): True,
    ("BLOCKED", "QUEUED"): True,
    ("BLOCKED", "CANCELLED"): True,
    ("PAUSED", "EXECUTING"): False,
    ("PAUSED", "CANCELLED"): False,
    ("AWAITING_EXTERNAL_DEPENDENCY", "EXECUTING"): False,
    ("AWAITING_EXTERNAL_DEPENDENCY", "BLOCKED"): False,
    ("AWAITING_APPROVAL", "APPROVED"): True,
    ("AWAITING_APPROVAL", "CANCELLED"): False,
}

# ---------------------------------------------------------------- work items

WORK_ITEM_STATUSES = (
    "QUEUED", "LEASED", "COMPLETED", "FAILED", "DEAD_LETTERED", "CANCELLED",
)

# ------------------------------------------------------------------- requests


class MissionRegisterRequest(BaseModel):
    missionId: str = Field(min_length=1, max_length=64)
    programId: str = Field(default="OMEGAPRIME", max_length=64)
    parentMissionId: Optional[str] = None
    missionType: str
    missionName: str = Field(min_length=1, max_length=256)
    description: Optional[str] = None
    requestedBy: str = Field(min_length=1, max_length=256)
    accountableOwner: str = Field(min_length=1, max_length=256)
    assignedAgent: Optional[str] = None
    assignedFleet: Optional[str] = None
    priority: int = Field(default=50, ge=0, le=1000)
    riskClassification: str = "LOW"
    jurisdiction: Optional[str] = None
    currentState: Optional[str] = None
    desiredState: Optional[str] = None
    executionPlan: Optional[Dict[str, Any]] = None
    acceptanceCriteria: Optional[Dict[str, Any]] = None
    approvalRequirements: Optional[Dict[str, Any]] = None
    budget: Optional[float] = None
    resourceLimits: Optional[Dict[str, Any]] = None
    certificationRequirements: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None


class TransitionRequest(BaseModel):
    toStatus: str
    actor: str = Field(min_length=1)
    reason: Optional[str] = None
    approvalReference: Optional[str] = None
    approvedBy: Optional[str] = None
    correlationId: Optional[str] = None


class DependencyRequest(BaseModel):
    dependsOnMissionId: str = Field(min_length=1)
    correlationId: Optional[str] = None


class ReferenceRequest(BaseModel):
    referenceKind: str  # EVIDENCE | INCIDENT | CASE
    referenceUri: str = Field(min_length=1)
    description: Optional[str] = None
    correlationId: Optional[str] = None


class EnqueueRequest(BaseModel):
    missionId: str = Field(min_length=1)
    workType: str = Field(min_length=1)
    payload: Dict[str, Any] = Field(default_factory=dict)
    idempotencyKey: str = Field(min_length=1)
    priority: int = Field(default=50, ge=0, le=1000)
    maxAttempts: int = Field(default=5, ge=1, le=100)
    correlationId: Optional[str] = None


class AcquireRequest(BaseModel):
    workerId: str = Field(min_length=1)
    workTypes: Optional[List[str]] = None  # None = any
    leaseSeconds: int = Field(default=120, ge=10, le=3600)


class HeartbeatRequest(BaseModel):
    workerId: str = Field(min_length=1)
    workItemId: str = Field(min_length=1)
    fencingToken: int
    leaseSeconds: int = Field(default=120, ge=10, le=3600)


class CheckpointRequest(BaseModel):
    workerId: str = Field(min_length=1)
    fencingToken: int
    state: Dict[str, Any]


class CompleteRequest(BaseModel):
    workerId: str = Field(min_length=1)
    fencingToken: int
    result: Optional[Dict[str, Any]] = None


class FailRequest(BaseModel):
    workerId: str = Field(min_length=1)
    fencingToken: int
    error: str = Field(min_length=1)
    retryable: bool = True


class WorkerRegisterRequest(BaseModel):
    workerId: str = Field(min_length=1)
    workerKind: str = "engineering"
    host: Optional[str] = None
    version: Optional[str] = None
    capabilityTags: Optional[List[str]] = None


class AssignRequest(BaseModel):
    assignedAgent: Optional[str] = None
    assignedFleet: Optional[str] = None
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class DispatchRequest(BaseModel):
    workType: str = Field(min_length=1)
    payload: Dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(min_length=1)
    idempotencyKey: Optional[str] = None
    priority: int = Field(default=50, ge=0, le=1000)
    maxAttempts: int = Field(default=5, ge=1, le=100)


# ---------------------------------------------------------------- KUAO models
#
# Agent capability registry (directive §4.2) — a versioned, permission-scoped
# inventory of what each fleet agent/worker can execute, used by KUAO for
# capability matching and dynamic task delegation.

AUTONOMY_LEVELS = ("A0", "A1", "A2", "A3", "A4", "A5")


class CapabilityUpsertRequest(BaseModel):
    agentId: str = Field(min_length=1, max_length=128)
    displayName: Optional[str] = None
    agentKind: str = "fleet-agent"  # fleet-agent | worker | fleet | human
    skills: List[str] = Field(default_factory=list)
    workTypes: List[str] = Field(default_factory=list)
    maxAutonomy: str = "A2"          # AUTONOMY_LEVELS — policy ceiling, not a grant
    jurisdiction: Optional[str] = None
    permissions: Optional[Dict[str, Any]] = None
    status: str = "ACTIVE"           # ACTIVE | SUSPENDED | RETIRED
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class OutcomeRecordRequest(BaseModel):
    outcome: str = Field(min_length=1)   # PASS | FAIL | PARTIAL
    score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    metrics: Optional[Dict[str, Any]] = None
    agentId: Optional[str] = None
    recordedBy: str = Field(min_length=1)
    correlationId: Optional[str] = None
