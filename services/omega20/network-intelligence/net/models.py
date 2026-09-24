"""Domain models for Network Path Intelligence.

Latency quantities are integer milliseconds. Every authoritative report is
LICK-signed downstream.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class NetworkPath(_Base):
    """One source→dest path with its allow state and observed latency."""

    source: str
    dest: str
    port: int = 0
    protocol: str = "tcp"
    allowed: bool = False
    required: bool = True
    allowlisted: bool = True
    public: bool = False
    latency_p95_ms: int = Field(default=0, alias="latencyP95Ms")
    latency_sla_ms: int = Field(default=0, alias="latencySlaMs")


class NsgRule(_Base):
    name: str
    access: str = "Allow"
    baseline_access: str = Field(default="", alias="baselineAccess")


class Route(_Base):
    name: str
    next_hop: str = Field(default="", alias="nextHop")
    baseline_next_hop: str = Field(default="", alias="baselineNextHop")


class NetworkSnapshot(_Base):
    paths: List[NetworkPath] = Field(default_factory=list)
    nsg_rules: List[NsgRule] = Field(default_factory=list, alias="nsgRules")
    routes: List[Route] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class PathStatusLevel(str, Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


class PathStatus(_Base):
    source: str
    dest: str
    port: int
    status: PathStatusLevel
    blocked_required: bool = Field(alias="blockedRequired")
    unexpected_allow: bool = Field(alias="unexpectedAllow")
    egress_exposed: bool = Field(alias="egressExposed")
    latency_breach: bool = Field(alias="latencyBreach")
    latency_p95_ms: int = Field(alias="latencyP95Ms")
    latency_sla_ms: int = Field(alias="latencySlaMs")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class NetworkReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    path_count: int = Field(alias="pathCount")
    all_paths_healthy: bool = Field(alias="allPathsHealthy")
    failing_count: int = Field(alias="failingCount")
    paths: List[PathStatus] = Field(default_factory=list)
    nsg_drift: List[str] = Field(default_factory=list, alias="nsgDrift")
    route_drift: List[str] = Field(default_factory=list, alias="routeDrift")
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
