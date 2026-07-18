"""Pydantic v2 domain models for the Planetary Observability Mesh.

Inputs describe the fleet observability snapshot (region profiles, per-region
service signals, SLO targets). Outputs describe the LICK-signed planetary
report (global health, SLO burn, region anomalies, correlated incidents,
latency rollups, recommendations, and PROPOSE-ONLY runbooks).

Output fields carry camelCase aliases; models accept either casing on input.
POM handles no money, so all numeric fields are plain floats/ints.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class RegionSignal(_Base):
    region_id: str = Field(alias="regionId")
    service: str = Field(alias="service")
    health_score: Optional[float] = Field(default=None, alias="healthScore")
    latency_p50_ms: float = Field(default=0.0, alias="latencyP50Ms")
    latency_p95_ms: float = Field(default=0.0, alias="latencyP95Ms")
    latency_p99_ms: float = Field(default=0.0, alias="latencyP99Ms")
    error_rate: float = Field(default=0.0, alias="errorRate")
    saturation: float = Field(default=0.0, alias="saturation")
    request_rate: float = Field(default=0.0, alias="requestRate")
    ts: Optional[str] = Field(default=None, alias="ts")


class RegionProfile(_Base):
    region_id: str = Field(alias="regionId")
    display_name: Optional[str] = Field(default=None, alias="displayName")
    tier: str = Field(default="secondary", alias="tier")
    capacity_weight: float = Field(default=1.0, alias="capacityWeight")
    active: bool = Field(default=True, alias="active")


class SloTarget(_Base):
    service: str = Field(alias="service")
    availability_target: float = Field(default=0.999, alias="availabilityTarget")
    latency_p95_budget_ms: float = Field(default=500.0, alias="latencyP95BudgetMs")
    window_hours: float = Field(default=24.0, alias="windowHours")


class ObservabilitySnapshot(_Base):
    regions: List[RegionProfile] = Field(default_factory=list, alias="regions")
    signals: List[RegionSignal] = Field(default_factory=list, alias="signals")
    slos: List[SloTarget] = Field(default_factory=list, alias="slos")
    captured_at: Optional[str] = Field(default=None, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class GlobalHealth(_Base):
    service: str = Field(alias="service")
    weighted_health: float = Field(alias="weightedHealth")
    worst_region: Optional[str] = Field(default=None, alias="worstRegion")
    worst_region_health: Optional[float] = Field(
        default=None, alias="worstRegionHealth"
    )
    degraded_regions: List[str] = Field(default_factory=list, alias="degradedRegions")
    region_count: int = Field(default=0, alias="regionCount")
    healthy_region_count: int = Field(default=0, alias="healthyRegionCount")
    status: str = Field(default="healthy", alias="status")


class SloBurn(_Base):
    service: str = Field(alias="service")
    availability_target: float = Field(alias="availabilityTarget")
    window_hours: float = Field(alias="windowHours")
    observed_error_rate: float = Field(alias="observedErrorRate")
    error_budget: float = Field(alias="errorBudget")
    burn_rate: float = Field(alias="burnRate")
    budget_remaining: float = Field(alias="budgetRemaining")
    projected_exhaustion_hours: Optional[float] = Field(
        default=None, alias="projectedExhaustionHours"
    )
    breaching: bool = Field(default=False, alias="breaching")


class RegionAnomaly(_Base):
    region_id: str = Field(alias="regionId")
    service: str = Field(alias="service")
    metric: str = Field(alias="metric")
    value: float = Field(alias="value")
    median: float = Field(alias="median")
    mad: float = Field(alias="mad")
    modified_z: float = Field(alias="modifiedZ")
    threshold: float = Field(alias="threshold")
    direction: str = Field(alias="direction")
    severity: str = Field(default="MEDIUM", alias="severity")


class CorrelatedIncident(_Base):
    service: str = Field(alias="service")
    affected_regions: List[str] = Field(
        default_factory=list, alias="affectedRegions"
    )
    region_count: int = Field(default=0, alias="regionCount")
    severity: str = Field(default="MEDIUM", alias="severity")
    window_minutes: int = Field(alias="windowMinutes")
    earliest: Optional[str] = Field(default=None, alias="earliest")
    latest: Optional[str] = Field(default=None, alias="latest")
    mean_health: float = Field(alias="meanHealth")


class LatencyRollup(_Base):
    service: str = Field(alias="service")
    weighted_p50_ms: float = Field(alias="weightedP50Ms")
    weighted_p95_ms: float = Field(alias="weightedP95Ms")
    weighted_p99_ms: float = Field(alias="weightedP99Ms")
    region_count: int = Field(default=0, alias="regionCount")
    request_rate_total: float = Field(default=0.0, alias="requestRateTotal")


class Recommendation(_Base):
    service: str = Field(alias="service")
    recommendation: str = Field(alias="recommendation")
    severity: str = Field(default="MEDIUM", alias="severity")
    affected_regions: List[str] = Field(
        default_factory=list, alias="affectedRegions"
    )
    confidence: float = Field(default=0.5, alias="confidence")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str = Field(alias="target")
    rationale: str = Field(alias="rationale")
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class PlanetaryReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: str = Field(alias="generatedAt")
    overall_health: float = Field(alias="overallHealth")
    overall_status: str = Field(default="healthy", alias="overallStatus")
    region_count: int = Field(default=0, alias="regionCount")
    service_count: int = Field(default=0, alias="serviceCount")
    global_health: List[GlobalHealth] = Field(
        default_factory=list, alias="globalHealth"
    )
    slo_burn: List[SloBurn] = Field(default_factory=list, alias="sloBurn")
    anomalies: List[RegionAnomaly] = Field(default_factory=list, alias="anomalies")
    incidents: List[CorrelatedIncident] = Field(
        default_factory=list, alias="incidents"
    )
    latency_rollups: List[LatencyRollup] = Field(
        default_factory=list, alias="latencyRollups"
    )
    recommendations: List[Recommendation] = Field(
        default_factory=list, alias="recommendations"
    )
    proposals: List[RunbookProposal] = Field(default_factory=list, alias="proposals")
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
