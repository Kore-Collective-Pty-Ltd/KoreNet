"""Pydantic models for the Churn & Retention Intelligence service.

Inputs describe per-customer engagement/monetary behaviour and per-cohort
retention. Outputs are deterministic, LICK-signable churn-risk scores. All
ratio/score/monetary values are exact ``Decimal`` and serialized as strings
across the API.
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
class Customer(_Base):
    """A single customer's observed engagement/monetary behaviour."""

    customer_id: str = Field(alias="customerId")
    segment: str = ""

    # Loyalty / tenure (days since acquisition).
    tenure_days: int = Field(default=0, alias="tenureDays")
    # Current customer value (lifetime or period value, for VIP triage).
    monetary_value: Decimal = Field(default=Decimal("0"), alias="monetaryValue")

    # Recency: days since the customer's last activity.
    days_since_last_activity: int = Field(default=0, alias="daysSinceLastActivity")

    # Frequency: activity counts prior period vs recent period.
    prior_frequency: int = Field(default=0, alias="priorFrequency")
    recent_frequency: int = Field(default=0, alias="recentFrequency")

    # Monetary trend: spend prior period vs recent period.
    prior_monetary: Decimal = Field(default=Decimal("0"), alias="priorMonetary")
    recent_monetary: Decimal = Field(default=Decimal("0"), alias="recentMonetary")

    # Engagement score (0..1); 1.0 = fully engaged.
    engagement_score: Decimal = Field(default=Decimal("1"), alias="engagementScore")

    # Optional per-customer overrides.
    sla_dormancy_days: Optional[int] = Field(default=None, alias="slaDormancyDays")
    sla_risk_ceiling: Optional[Decimal] = Field(default=None, alias="slaRiskCeiling")


class Cohort(_Base):
    """A single cohort's retention prior period vs recent period."""

    cohort_id: str = Field(alias="cohortId")
    label: str = ""
    prior_retained: int = Field(default=0, alias="priorRetained")
    prior_total: int = Field(default=0, alias="priorTotal")
    recent_retained: int = Field(default=0, alias="recentRetained")
    recent_total: int = Field(default=0, alias="recentTotal")


class ChurnSnapshot(_Base):
    customers: List[Customer] = Field(default_factory=list)
    cohorts: List[Cohort] = Field(default_factory=list)
    captured_at: Optional[datetime] = Field(default=None, alias="capturedAt")


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class ChurnStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class CustomerChurnRisk(_Base):
    customer_id: str = Field(alias="customerId")
    segment: str

    status: ChurnStatus

    tenure_days: int = Field(alias="tenureDays")
    monetary_value: Decimal = Field(alias="monetaryValue")
    is_vip: bool = Field(alias="isVip")

    days_since_last_activity: int = Field(alias="daysSinceLastActivity")
    dormancy_threshold_days: int = Field(alias="dormancyThresholdDays")
    dormancy_breach: bool = Field(alias="dormancyBreach")
    dormancy_headroom_days: int = Field(alias="dormancyHeadroomDays")
    recency_ratio: Decimal = Field(alias="recencyRatio")

    prior_frequency: int = Field(alias="priorFrequency")
    recent_frequency: int = Field(alias="recentFrequency")
    frequency_decline: Decimal = Field(alias="frequencyDecline")
    frequency_breach: bool = Field(alias="frequencyBreach")

    monetary_decline: Decimal = Field(alias="monetaryDecline")
    monetary_breach: bool = Field(alias="monetaryBreach")

    engagement_score: Decimal = Field(alias="engagementScore")
    engagement_low: bool = Field(alias="engagementLow")

    churn_risk: Decimal = Field(alias="churnRisk")
    score: Decimal
    rationale: str


class DormancySignal(_Base):
    customer_id: str = Field(alias="customerId")
    segment: str
    days_since_last_activity: int = Field(alias="daysSinceLastActivity")
    dormancy_threshold_days: int = Field(alias="dormancyThresholdDays")
    dormant: bool
    headroom_days: int = Field(alias="headroomDays")
    recency_ratio: Decimal = Field(alias="recencyRatio")
    is_vip: bool = Field(alias="isVip")


class CohortDrift(_Base):
    cohort_id: str = Field(alias="cohortId")
    label: str
    prior_retention: Decimal = Field(alias="priorRetention")
    recent_retention: Decimal = Field(alias="recentRetention")
    retention_drift: Decimal = Field(alias="retentionDrift")
    drift_breach: bool = Field(alias="driftBreach")
    status: ChurnStatus
    review_advised: bool = Field(alias="reviewAdvised")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ChurnReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), alias="generatedAt"
    )
    customer_count: int = Field(alias="customerCount")
    all_healthy: bool = Field(alias="allHealthy")
    degraded_count: int = Field(alias="degradedCount")
    failing_count: int = Field(alias="failingCount")
    breach_count: int = Field(alias="breachCount")
    customers: List[CustomerChurnRisk] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
