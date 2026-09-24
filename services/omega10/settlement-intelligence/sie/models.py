"""Domain models for the Settlement Intelligence Engine.

Two families:
  * Upstream observability inputs — mirror the KoreNet settlement API contracts
    (totals, pending w/ aging buckets, reconciliation, exceptions, SLA).
  * SIE intelligence outputs — certainty scores, outcome predictions,
    reconciliation break intelligence, exception clusters, SLA forecasts,
    liquidity-at-risk.

All monetary amounts are `decimal.Decimal`. Pydantic v2 is configured to
serialise Decimal losslessly as strings.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )


# --------------------------------------------------------------------------
# Upstream observability inputs
# --------------------------------------------------------------------------
class CorridorTotal(_Base):
    corridor: str
    volume: int = 0
    value: Decimal = Decimal("0")
    currency: str = "USD"
    status: str = "UNKNOWN"


class SettlementTotals(_Base):
    window: str
    corridors: List[CorridorTotal] = Field(default_factory=list)
    total_volume: int = Field(default=0, alias="totalVolume")
    total_value: Decimal = Field(default=Decimal("0"), alias="totalValue")


class AgingBucket(_Base):
    label: str  # e.g. "0-15m", "15-60m", "1-4h", ">4h"
    count: int = 0
    value: Decimal = Decimal("0")
    max_age_minutes: int = Field(default=0, alias="maxAgeMinutes")


class PendingSettlement(_Base):
    settlement_id: str = Field(alias="settlementId")
    corridor: str = "UNKNOWN"
    currency: str = "USD"
    amount: Decimal = Decimal("0")
    age_minutes: int = Field(default=0, alias="ageMinutes")
    rail: str = "UNKNOWN"
    status: str = "PENDING"
    counterparty_bic: Optional[str] = Field(default=None, alias="counterpartyBic")
    retries: int = 0


class PendingQueue(_Base):
    window: str
    total_pending: int = Field(default=0, alias="totalPending")
    total_value: Decimal = Field(default=Decimal("0"), alias="totalValue")
    aging_buckets: List[AgingBucket] = Field(default_factory=list, alias="agingBuckets")
    items: List[PendingSettlement] = Field(default_factory=list)


class ReconciliationBreak(_Base):
    break_id: str = Field(alias="breakId")
    corridor: str = "UNKNOWN"
    currency: str = "USD"
    our_amount: Decimal = Field(default=Decimal("0"), alias="ourAmount")
    their_amount: Decimal = Field(default=Decimal("0"), alias="theirAmount")
    age_minutes: int = Field(default=0, alias="ageMinutes")
    nostro_account: Optional[str] = Field(default=None, alias="nostroAccount")
    reference: Optional[str] = None


class ReconciliationSummary(_Base):
    window: str
    matched: int = 0
    unmatched: int = 0
    stp_rate: float = Field(default=0.0, alias="stpRate")
    total_break_value: Decimal = Field(default=Decimal("0"), alias="totalBreakValue")
    breaks: List[ReconciliationBreak] = Field(default_factory=list)


class SettlementException(_Base):
    exception_id: str = Field(alias="exceptionId")
    type: str = "UNKNOWN"
    corridor: str = "UNKNOWN"
    rail: str = "UNKNOWN"
    severity: str = "MEDIUM"
    age_minutes: int = Field(default=0, alias="ageMinutes")
    reason_code: Optional[str] = Field(default=None, alias="reasonCode")
    message: Optional[str] = None


class ExceptionSummary(_Base):
    window: str
    total: int = 0
    by_type: Dict[str, int] = Field(default_factory=dict, alias="byType")
    exceptions: List[SettlementException] = Field(default_factory=list)


class SlaStatus(_Base):
    window: str
    target_minutes: int = Field(default=0, alias="targetMinutes")
    actual_p50_minutes: float = Field(default=0.0, alias="actualP50Minutes")
    actual_p95_minutes: float = Field(default=0.0, alias="actualP95Minutes")
    breached: int = 0
    at_risk: int = Field(default=0, alias="atRisk")
    total: int = 0
    compliance_rate: float = Field(default=1.0, alias="complianceRate")


class ObservabilitySnapshot(_Base):
    """Aggregated upstream state consumed by the engine."""

    window: str
    totals: Optional[SettlementTotals] = None
    pending: Optional[PendingQueue] = None
    reconciliation: Optional[ReconciliationSummary] = None
    exceptions: Optional[ExceptionSummary] = None
    sla: Optional[SlaStatus] = None
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Intelligence outputs
# --------------------------------------------------------------------------
class Outcome(str, Enum):
    COMPLETE = "COMPLETE"
    DELAYED = "DELAYED"
    FAILED = "FAILED"


class Driver(_Base):
    factor: str
    weight: float
    detail: str


class CertaintyScore(_Base):
    settlement_id: str = Field(alias="settlementId")
    corridor: str
    certainty: float  # P(complete on time), 0..1
    band: str  # HIGH / MEDIUM / LOW
    predicted_outcome: Outcome = Field(alias="predictedOutcome")
    predicted_completion_minutes: Optional[float] = Field(
        default=None, alias="predictedCompletionMinutes"
    )
    drivers: List[Driver] = Field(default_factory=list)
    requires_attention: bool = Field(default=False, alias="requiresAttention")


class OutcomePrediction(_Base):
    window: str
    scored: int
    complete: int
    delayed: int
    failed: int
    mean_certainty: float = Field(alias="meanCertainty")
    at_risk_value: Decimal = Field(default=Decimal("0"), alias="atRiskValue")
    scores: List[CertaintyScore] = Field(default_factory=list)


class BreakClassification(str, Enum):
    TIMING = "TIMING"
    AMOUNT = "AMOUNT"
    REFERENCE = "REFERENCE"
    DUPLICATE = "DUPLICATE"
    MISSING = "MISSING"
    UNKNOWN = "UNKNOWN"


class ReconciliationBreakIntelligence(_Base):
    break_id: str = Field(alias="breakId")
    classification: BreakClassification
    corridor: str
    amount_delta: Decimal = Field(alias="amountDelta")
    confidence: float
    root_cause: str = Field(alias="rootCause")
    recommended_runbook: Optional[str] = Field(default=None, alias="recommendedRunbook")


class ReconciliationIntelligence(_Base):
    window: str
    stp_rate: float = Field(alias="stpRate")
    total_break_value: Decimal = Field(alias="totalBreakValue")
    classified: List[ReconciliationBreakIntelligence] = Field(default_factory=list)
    class_counts: Dict[str, int] = Field(default_factory=dict, alias="classCounts")


class ExceptionCluster(_Base):
    cluster_id: int = Field(alias="clusterId")
    label: str
    size: int
    dominant_type: str = Field(alias="dominantType")
    dominant_corridor: str = Field(alias="dominantCorridor")
    dominant_rail: str = Field(alias="dominantRail")
    mean_age_minutes: float = Field(alias="meanAgeMinutes")
    root_cause_hypothesis: str = Field(alias="rootCauseHypothesis")
    member_ids: List[str] = Field(default_factory=list, alias="memberIds")


class ExceptionIntelligence(_Base):
    window: str
    total: int
    clusters: List[ExceptionCluster] = Field(default_factory=list)


class SlaForecast(_Base):
    window: str
    horizon_minutes: int = Field(alias="horizonMinutes")
    current_compliance_rate: float = Field(alias="currentComplianceRate")
    forecast_compliance_rate: float = Field(alias="forecastComplianceRate")
    forecast_breaches: int = Field(alias="forecastBreaches")
    breach_probability: float = Field(alias="breachProbability")
    trend: str  # IMPROVING / STABLE / DEGRADING
    at_risk_settlement_ids: List[str] = Field(
        default_factory=list, alias="atRiskSettlementIds"
    )


class LiquidityAtRisk(_Base):
    window: str
    currency_exposure: Dict[str, Decimal] = Field(
        default_factory=dict, alias="currencyExposure"
    )
    corridor_exposure: Dict[str, Decimal] = Field(
        default_factory=dict, alias="corridorExposure"
    )
    total_at_risk: Decimal = Field(default=Decimal("0"), alias="totalAtRisk")
    expected_shortfall: Decimal = Field(default=Decimal("0"), alias="expectedShortfall")
    confidence_level: float = Field(default=0.95, alias="confidenceLevel")


class IntelligenceReport(_Base):
    """Full SITREP-style intelligence report for a window."""

    window: str
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    outcome: Optional[OutcomePrediction] = None
    reconciliation: Optional[ReconciliationIntelligence] = None
    exceptions: Optional[ExceptionIntelligence] = None
    sla_forecast: Optional[SlaForecast] = Field(default=None, alias="slaForecast")
    liquidity_at_risk: Optional[LiquidityAtRisk] = Field(
        default=None, alias="liquidityAtRisk"
    )
    recommended_runbooks: List[Dict[str, Any]] = Field(
        default_factory=list, alias="recommendedRunbooks"
    )
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    parameters: Dict[str, Any] = Field(default_factory=dict)
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")
