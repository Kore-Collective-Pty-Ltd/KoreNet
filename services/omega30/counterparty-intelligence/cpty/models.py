"""Domain models for Counterparty & Credit Risk Intelligence.

SHADOW-MODE / read-only surveillance. Scores per-counterparty credit-line risk
(limit utilisation, rating downgrades, watch status) and portfolio-level
concentration, then PROPOSES (never executes) exposure/limit/diversification
runbooks. Issues no limit change, no exposure reduction, no trade. Monetary
amounts use exact Decimal. PII is minimised — only the counterparty identifiers
supplied by the caller are echoed.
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
class Counterparty(_Base):
    """A counterparty credit line: current exposure, approved limit, rating."""

    name: str
    exposure: Decimal = Decimal("0")  # current gross exposure
    limit: Decimal = Decimal("0")  # approved credit limit
    rating: str = "NR"  # current external/internal rating (e.g. "A", "BBB")
    prior_rating: Optional[str] = Field(default=None, alias="priorRating")
    sector: str = "unknown"
    country: str = "ZA"
    on_watch: bool = Field(default=False, alias="onWatch")


class ExposureSnapshot(_Base):
    counterparties: List[Counterparty] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class CounterpartyStatus(str, Enum):
    CLEAR = "CLEAR"
    MONITOR = "MONITOR"
    ALERT = "ALERT"


class RiskSignal(_Base):
    signal: str
    weight: int
    detail: str


class CounterpartyRisk(_Base):
    name: str
    status: CounterpartyStatus
    score: int
    signals: List[RiskSignal] = Field(default_factory=list)
    exposure: Decimal
    limit: Decimal
    utilisation: Decimal
    rating: str
    prior_rating: Optional[str] = Field(default=None, alias="priorRating")
    exposure_share: Decimal = Field(alias="exposureShare")
    rationale: str


class ConcentrationMetric(_Base):
    total_exposure: Decimal = Field(alias="totalExposure")
    hhi: Decimal
    single_name_share: Decimal = Field(alias="singleNameShare")
    single_name_counterparty: str = Field(alias="singleNameCounterparty")
    top_n: int = Field(alias="topN")
    top_n_share: Decimal = Field(alias="topNShare")
    hhi_breach: bool = Field(alias="hhiBreach")
    single_name_breach: bool = Field(alias="singleNameBreach")
    top_n_breach: bool = Field(alias="topNBreach")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class CounterpartyReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    counterparty_count: int = Field(alias="counterpartyCount")
    clear: bool
    alert_count: int = Field(alias="alertCount")
    monitor_count: int = Field(alias="monitorCount")
    total_exposure: Decimal = Field(alias="totalExposure")
    concentration: ConcentrationMetric
    counterparties: List[CounterpartyRisk] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
