"""Pydantic models for the Customer Journey / CX Intelligence service.

Inputs describe onboarding / activation funnels — ordered stages with entrant /
completion counts, median time-in-stage and friction-event counts. Outputs are
deterministic, LICK-signable scores. All rate / ratio / hour values are exact
``Decimal`` and serialized as strings across the API.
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
class Stage(_Base):
    """A single ordered step in a customer journey funnel."""

    stage_id: str = Field(alias="stageId")
    name: str = ""
    order: int = 0

    entered: int = 0
    completed: int = 0

    # Median time a customer spends in this stage (hours). Used for the
    # cumulative time-to-value calculation up to the activation stage.
    median_time_in_stage_hours: Decimal = Field(
        default=Decimal("0"), alias="medianTimeInStageHours"
    )
    # Observed friction events at this stage (errors, retries, support hits).
    friction_events: int = Field(default=0, alias="frictionEvents")


class Funnel(_Base):
    """A single customer journey funnel over a window."""

    funnel_id: str = Field(alias="funnelId")
    segment: str = ""
    channel: str = ""
    cohort: str = ""

    # Stage at which the customer is considered "activated" (first value).
    # When unset, the last stage is treated as the activation stage.
    activation_stage_id: str = Field(default="", alias="activationStageId")
    stages: List[Stage] = Field(default_factory=list)

    # Optional per-funnel SLA overrides.
    sla_min_activation_rate: Optional[Decimal] = Field(
        default=None, alias="slaMinActivationRate"
    )
    sla_max_dropoff_rate: Optional[Decimal] = Field(
        default=None, alias="slaMaxDropoffRate"
    )


class JourneySnapshot(_Base):
    funnels: List[Funnel] = Field(default_factory=list)
    captured_at: Optional[datetime] = Field(default=None, alias="capturedAt")


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class JourneyStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class FunnelScore(_Base):
    funnel_id: str = Field(alias="funnelId")
    segment: str
    channel: str
    cohort: str
    journey_key: str = Field(alias="journeyKey")

    status: JourneyStatus

    stage_count: int = Field(alias="stageCount")
    entrants: int
    conversion_rate: Decimal = Field(alias="conversionRate")
    min_conversion_rate: Decimal = Field(alias="minConversionRate")
    conversion_weak: bool = Field(alias="conversionWeak")

    activation_stage_id: str = Field(alias="activationStageId")
    activation_rate: Decimal = Field(alias="activationRate")
    min_activation_rate: Decimal = Field(alias="minActivationRate")
    activation_breach: bool = Field(alias="activationBreach")

    worst_dropoff_stage_id: str = Field(alias="worstDropoffStageId")
    worst_dropoff_rate: Decimal = Field(alias="worstDropoffRate")
    max_dropoff_rate: Decimal = Field(alias="maxDropoffRate")
    dropoff_breach: bool = Field(alias="dropoffBreach")
    dropoff_warn: bool = Field(alias="dropoffWarn")

    time_to_value_hours: Decimal = Field(alias="timeToValueHours")
    max_time_to_value_hours: Decimal = Field(alias="maxTimeToValueHours")
    ttv_breach: bool = Field(alias="ttvBreach")

    friction_density: Decimal = Field(alias="frictionDensity")
    friction_ceiling: Decimal = Field(alias="frictionCeiling")
    friction_breach: bool = Field(alias="frictionBreach")
    total_friction_events: int = Field(alias="totalFrictionEvents")

    score: Decimal
    rationale: str


class StageDropoff(_Base):
    stage_id: str = Field(alias="stageId")
    name: str
    order: int
    entered: int
    completed: int
    dropoff_rate: Decimal = Field(alias="dropoffRate")


class FunnelView(_Base):
    funnel_id: str = Field(alias="funnelId")
    journey_key: str = Field(alias="journeyKey")
    stage_count: int = Field(alias="stageCount")
    conversion_rate: Decimal = Field(alias="conversionRate")
    activation_rate: Decimal = Field(alias="activationRate")
    time_to_value_hours: Decimal = Field(alias="timeToValueHours")
    worst_dropoff_stage_id: str = Field(alias="worstDropoffStageId")
    worst_dropoff_rate: Decimal = Field(alias="worstDropoffRate")
    dropoff_breach: bool = Field(alias="dropoffBreach")
    stages: List[StageDropoff] = Field(default_factory=list)


class StageFriction(_Base):
    stage_id: str = Field(alias="stageId")
    name: str
    order: int
    entered: int
    friction_events: int = Field(alias="frictionEvents")
    friction_rate: Decimal = Field(alias="frictionRate")


class FrictionView(_Base):
    funnel_id: str = Field(alias="funnelId")
    journey_key: str = Field(alias="journeyKey")
    friction_density: Decimal = Field(alias="frictionDensity")
    friction_ceiling: Decimal = Field(alias="frictionCeiling")
    friction_breach: bool = Field(alias="frictionBreach")
    total_friction_events: int = Field(alias="totalFrictionEvents")
    entrants: int
    top_friction_stage_id: str = Field(alias="topFrictionStageId")
    top_friction_stage_events: int = Field(alias="topFrictionStageEvents")
    stages: List[StageFriction] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class JourneyReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), alias="generatedAt"
    )
    funnel_count: int = Field(alias="funnelCount")
    all_healthy: bool = Field(alias="allHealthy")
    degraded_count: int = Field(alias="degradedCount")
    failing_count: int = Field(alias="failingCount")
    breach_count: int = Field(alias="breachCount")
    funnels: List[FunnelScore] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
