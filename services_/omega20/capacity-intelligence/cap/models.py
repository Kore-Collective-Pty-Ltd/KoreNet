"""Domain models for Capacity & Scaling Intelligence.

Utilisation ratios and saturation quantities use Decimal for exact arithmetic
(never float drift). Resource quantities are CPU millicores and memory MiB.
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
class WorkloadUsage(_Base):
    """A workload's requests, observed P95 usage, and HPA bounds."""

    name: str
    namespace: str = "default"
    replicas: int = 1
    cpu_request_millis: int = Field(default=0, alias="cpuRequestMillis")
    cpu_usage_p95_millis: int = Field(default=0, alias="cpuUsageP95Millis")
    mem_request_mib: int = Field(default=0, alias="memRequestMib")
    mem_usage_p95_mib: int = Field(default=0, alias="memUsageP95Mib")
    hpa_min: int = Field(default=0, alias="hpaMin")
    hpa_max: int = Field(default=0, alias="hpaMax")
    hpa_target_util: Optional[float] = Field(default=None, alias="hpaTargetUtil")


class NodePool(_Base):
    """A node pool's allocatable capacity, requested + used, and growth rate."""

    name: str
    node_count: int = Field(default=1, alias="nodeCount")
    max_nodes: int = Field(default=0, alias="maxNodes")
    allocatable_cpu_millis: int = Field(default=0, alias="allocatableCpuMillis")
    allocatable_mem_mib: int = Field(default=0, alias="allocatableMemMib")
    requested_cpu_millis: int = Field(default=0, alias="requestedCpuMillis")
    requested_mem_mib: int = Field(default=0, alias="requestedMemMib")
    cpu_usage_millis: int = Field(default=0, alias="cpuUsageMillis")
    mem_usage_mib: int = Field(default=0, alias="memUsageMib")
    # Fractional daily growth of requested capacity (e.g. 0.02 == +2%/day).
    growth_rate_daily: float = Field(default=0.0, alias="growthRateDaily")


class CapacitySnapshot(_Base):
    workloads: List[WorkloadUsage] = Field(default_factory=list)
    node_pools: List[NodePool] = Field(default_factory=list, alias="nodePools")
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ProvisioningState(str, Enum):
    HEALTHY = "HEALTHY"
    OVER_PROVISIONED = "OVER_PROVISIONED"
    UNDER_PROVISIONED = "UNDER_PROVISIONED"


class ScaleAction(str, Enum):
    HOLD = "HOLD"
    SCALE_UP = "SCALE_UP"
    SCALE_DOWN = "SCALE_DOWN"


class WorkloadHeadroom(_Base):
    name: str
    namespace: str
    cpu_utilization: Decimal = Field(alias="cpuUtilization")
    mem_utilization: Decimal = Field(alias="memUtilization")
    state: ProvisioningState
    rationale: str


class HpaRecommendation(_Base):
    name: str
    namespace: str
    current_min: int = Field(alias="currentMin")
    current_max: int = Field(alias="currentMax")
    recommended_min: int = Field(alias="recommendedMin")
    recommended_max: int = Field(alias="recommendedMax")
    rationale: str


class SaturationForecast(_Base):
    pool: str
    cpu_saturation: Decimal = Field(alias="cpuSaturation")
    mem_saturation: Decimal = Field(alias="memSaturation")
    growth_rate_daily: float = Field(alias="growthRateDaily")
    days_to_saturation: Optional[Decimal] = Field(
        default=None, alias="daysToSaturation"
    )
    saturation_within_horizon: bool = Field(alias="saturationWithinHorizon")


class NodePoolStatus(_Base):
    pool: str
    node_count: int = Field(alias="nodeCount")
    cpu_saturation: Decimal = Field(alias="cpuSaturation")
    mem_saturation: Decimal = Field(alias="memSaturation")
    headroom_cpu_millis: int = Field(alias="headroomCpuMillis")
    headroom_mem_mib: int = Field(alias="headroomMemMib")
    scale_action: ScaleAction = Field(alias="scaleAction")
    recommended_node_count: int = Field(alias="recommendedNodeCount")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class CapacityReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    workload_count: int = Field(alias="workloadCount")
    node_pool_count: int = Field(alias="nodePoolCount")
    all_pools_healthy: bool = Field(alias="allPoolsHealthy")
    headroom: List[WorkloadHeadroom] = Field(default_factory=list)
    hpa_recommendations: List[HpaRecommendation] = Field(
        default_factory=list, alias="hpaRecommendations"
    )
    node_pools: List[NodePoolStatus] = Field(default_factory=list, alias="nodePools")
    forecasts: List[SaturationForecast] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
