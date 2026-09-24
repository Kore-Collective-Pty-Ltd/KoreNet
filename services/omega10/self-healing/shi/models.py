"""Domain models for the Self-Healing Infrastructure service.

Inputs mirror platform health signals (deployment/replica status, restart
counts, rollout state, resource utilisation, error rate, latency, event-flow
freshness, metric series). Outputs are health scores, anomalies, root-cause
findings, and PROPOSE-ONLY remediation runbooks.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class RolloutStatus(str, Enum):
    COMPLETE = "COMPLETE"
    PROGRESSING = "PROGRESSING"
    STALLED = "STALLED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


class ServiceSignal(_Base):
    name: str
    namespace: str = "default"
    desired_replicas: int = Field(default=1, alias="desiredReplicas")
    ready_replicas: int = Field(default=0, alias="readyReplicas")
    available_replicas: int = Field(default=0, alias="availableReplicas")
    updated_replicas: int = Field(default=0, alias="updatedReplicas")
    restart_count: int = Field(default=0, alias="restartCount")
    rollout_status: RolloutStatus = Field(
        default=RolloutStatus.UNKNOWN, alias="rolloutStatus"
    )
    cpu_utilization: float = Field(default=0.0, alias="cpuUtilization")  # 0..1
    memory_utilization: float = Field(default=0.0, alias="memoryUtilization")  # 0..1
    error_rate: float = Field(default=0.0, alias="errorRate")  # 0..1
    latency_p95_ms: float = Field(default=0.0, alias="latencyP95Ms")
    latency_slo_ms: float = Field(default=0.0, alias="latencySloMs")
    last_probe_ok: bool = Field(default=True, alias="lastProbeOk")
    dependencies: List[str] = Field(default_factory=list)
    node: Optional[str] = None
    image: Optional[str] = None


class EventFlowSignal(_Base):
    topic: str
    last_message_age_seconds: int = Field(default=0, alias="lastMessageAgeSeconds")
    backlog: int = 0
    dead_letter_count: int = Field(default=0, alias="deadLetterCount")
    expected_interval_seconds: int = Field(default=60, alias="expectedIntervalSeconds")


class MetricPoint(_Base):
    ts: datetime
    value: float


class MetricSeries(_Base):
    name: str
    service: str = "platform"
    points: List[MetricPoint] = Field(default_factory=list)


class PlatformSnapshot(_Base):
    services: List[ServiceSignal] = Field(default_factory=list)
    event_flows: List[EventFlowSignal] = Field(default_factory=list, alias="eventFlows")
    metrics: List[MetricSeries] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class HealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class HealthReason(_Base):
    factor: str
    impact: float  # negative = lowers health
    detail: str


class ServiceHealth(_Base):
    name: str
    namespace: str
    score: float  # 0..1
    state: HealthState
    reasons: List[HealthReason] = Field(default_factory=list)
    requires_attention: bool = Field(default=False, alias="requiresAttention")
    crash_looping: bool = Field(default=False, alias="crashLooping")
    rollout_status: RolloutStatus = Field(alias="rolloutStatus")


class AnomalyDirection(str, Enum):
    SPIKE = "SPIKE"
    DROP = "DROP"


class Anomaly(_Base):
    metric: str
    service: str
    value: float
    baseline: float
    z_score: float = Field(alias="zScore")
    direction: AnomalyDirection
    ts: datetime


class EventFlowFinding(_Base):
    topic: str
    silent: bool
    last_message_age_seconds: int = Field(alias="lastMessageAgeSeconds")
    dead_letter_count: int = Field(alias="deadLetterCount")
    detail: str


class RootCauseCategory(str, Enum):
    CRASH_LOOP = "CRASH_LOOP"
    FAILED_ROLLOUT = "FAILED_ROLLOUT"
    RESOURCE_SATURATION = "RESOURCE_SATURATION"
    DEPENDENCY_CASCADE = "DEPENDENCY_CASCADE"
    EVENT_SILENCE = "EVENT_SILENCE"
    LATENCY_REGRESSION = "LATENCY_REGRESSION"
    NODE_PRESSURE = "NODE_PRESSURE"
    UNKNOWN = "UNKNOWN"


class RootCauseFinding(_Base):
    finding_id: str = Field(alias="findingId")
    category: RootCauseCategory
    summary: str
    affected_services: List[str] = Field(default_factory=list, alias="affectedServices")
    confidence: float
    evidence: List[str] = Field(default_factory=list)


class RiskTier(str, Enum):
    TIER0 = "TIER0"  # read-only / no-op
    TIER1 = "TIER1"  # reversible ops (restart, scale)
    TIER2 = "TIER2"  # higher blast radius (rollback, cordon)


class RemediationProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    risk_tier: RiskTier = Field(alias="riskTier")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")
    addresses_finding: Optional[str] = Field(default=None, alias="addressesFinding")


class HealthReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    overall_score: float = Field(alias="overallScore")
    overall_state: HealthState = Field(alias="overallState")
    services: List[ServiceHealth] = Field(default_factory=list)
    anomalies: List[Anomaly] = Field(default_factory=list)
    event_flows: List[EventFlowFinding] = Field(
        default_factory=list, alias="eventFlows"
    )
    root_causes: List[RootCauseFinding] = Field(
        default_factory=list, alias="rootCauses"
    )
    remediations: List[RemediationProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
