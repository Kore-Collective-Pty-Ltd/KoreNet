"""Pydantic models for the Corridor Performance Intelligence service.

Inputs describe per-corridor payment performance (counts, latency, cost, FX
spread). Outputs are deterministic, LICK-signable scores. All money/ratio/bps
values are exact ``Decimal`` and serialized as strings across the API.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
class Corridor(_Base):
    """A single payment corridor's observed performance over a window."""

    corridor_id: str = Field(alias="corridorId")
    source: str = ""
    destination: str = ""
    currency_pair: str = Field(default="", alias="currencyPair")
    rail: str = ""

    total: int = 0
    successes: int = 0
    failures: int = 0

    # Latency: either explicit percentiles or raw samples (ms). Explicit
    # percentiles win; otherwise they are computed from the samples.
    latency_samples_ms: List[int] = Field(
        default_factory=list, alias="latencySamplesMs"
    )
    p50_ms: Optional[int] = Field(default=None, alias="p50Ms")
    p95_ms: Optional[int] = Field(default=None, alias="p95Ms")
    p99_ms: Optional[int] = Field(default=None, alias="p99Ms")

    # Economics.
    avg_cost_ratio: Decimal = Field(default=Decimal("0"), alias="avgCostRatio")
    fx_spread_bps: Decimal = Field(default=Decimal("0"), alias="fxSpreadBps")

    # Optional per-corridor SLA overrides.
    sla_min_success_rate: Optional[Decimal] = Field(
        default=None, alias="slaMinSuccessRate"
    )
    sla_max_p95_ms: Optional[int] = Field(default=None, alias="slaMaxP95Ms")


class CorridorSnapshot(_Base):
    corridors: List[Corridor] = Field(default_factory=list)
    captured_at: Optional[datetime] = Field(default=None, alias="capturedAt")


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class CorridorStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class CorridorScore(_Base):
    corridor_id: str = Field(alias="corridorId")
    source: str
    destination: str
    currency_pair: str = Field(alias="currencyPair")
    rail: str
    route_key: str = Field(alias="routeKey")

    status: CorridorStatus

    total: int
    successes: int
    failures: int
    success_rate: Decimal = Field(alias="successRate")

    p50_ms: int = Field(alias="p50Ms")
    p95_ms: int = Field(alias="p95Ms")
    p99_ms: int = Field(alias="p99Ms")
    target_p95_ms: int = Field(alias="targetP95Ms")
    latency_breach: bool = Field(alias="latencyBreach")
    latency_headroom_ms: int = Field(alias="latencyHeadroomMs")
    tail_ratio: Decimal = Field(alias="tailRatio")

    cost_ratio: Decimal = Field(alias="costRatio")
    cost_breach: bool = Field(alias="costBreach")
    fx_spread_bps: Decimal = Field(alias="fxSpreadBps")
    spread_breach: bool = Field(alias="spreadBreach")

    score: Decimal
    rationale: str


class CorridorLatency(_Base):
    corridor_id: str = Field(alias="corridorId")
    route_key: str = Field(alias="routeKey")
    p50_ms: int = Field(alias="p50Ms")
    p95_ms: int = Field(alias="p95Ms")
    p99_ms: int = Field(alias="p99Ms")
    target_p95_ms: int = Field(alias="targetP95Ms")
    breach: bool
    headroom_ms: int = Field(alias="headroomMs")
    tail_ratio: Decimal = Field(alias="tailRatio")


class RouteRecommendation(_Base):
    route_key: str = Field(alias="routeKey")
    source: str
    destination: str
    currency_pair: str = Field(alias="currencyPair")
    candidates: List[str]
    preferred_corridor_id: str = Field(alias="preferredCorridorId")
    preferred_rail: str = Field(alias="preferredRail")
    preferred_status: CorridorStatus = Field(alias="preferredStatus")
    preferred_score: Decimal = Field(alias="preferredScore")
    reroute_advised: bool = Field(alias="rerouteAdvised")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class CorridorReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), alias="generatedAt"
    )
    corridor_count: int = Field(alias="corridorCount")
    all_healthy: bool = Field(alias="allHealthy")
    degraded_count: int = Field(alias="degradedCount")
    failing_count: int = Field(alias="failingCount")
    breach_count: int = Field(alias="breachCount")
    corridors: List[CorridorScore] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
