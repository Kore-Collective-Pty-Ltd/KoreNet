"""Domain models for Liquidity Risk Intelligence.

SHADOW-MODE / read-only. Computes Basel-style liquidity proxies (LCR, NSFR),
intraday-buffer utilisation, and funding gaps over supplied liquidity positions,
and PROPOSES (never executes) raise-HQLA / term-funding / intraday-buffer
runbooks. Moves no money, reprioritises no queues. All monetary values and ratios
use exact ``Decimal``.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class LiquidityPosition(_Base):
    """A liquidity position for one entity/currency (metadata only, no PII)."""

    entity: str = Field(description="Legal entity / book reference")
    currency: str = Field(default="ZAR", max_length=8)
    # LCR = HQLA / net expected cash outflows over 30 days.
    hqla: Decimal = Field(default=Decimal("0"), alias="hqla")
    net_outflows_30d: Decimal = Field(default=Decimal("0"), alias="netOutflows30d")
    # NSFR = available stable funding / required stable funding.
    available_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="availableStableFunding"
    )
    required_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="requiredStableFunding"
    )
    # Intraday buffer vs projected peak usage.
    intraday_buffer: Decimal = Field(default=Decimal("0"), alias="intradayBuffer")
    intraday_projected_peak: Decimal = Field(
        default=Decimal("0"), alias="intradayProjectedPeak"
    )


class LiquiditySnapshot(_Base):
    positions: List[LiquidityPosition] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class PositionStatus(str, Enum):
    OK = "OK"
    AT_RISK = "AT_RISK"
    BREACH = "BREACH"


class Severity(str, Enum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class SignalHit(_Base):
    signal: str
    detail: str


class PositionAssessment(_Base):
    entity: str
    currency: str
    status: PositionStatus
    severity: Severity
    lcr: Optional[Decimal] = None
    nsfr: Optional[Decimal] = None
    intraday_utilisation: Optional[Decimal] = Field(
        default=None, alias="intradayUtilisation"
    )
    funding_gap: Decimal = Field(default=Decimal("0"), alias="fundingGap")
    signals: List[SignalHit] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class LiquidityReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    position_count: int = Field(alias="positionCount")
    clear: bool
    breach_count: int = Field(alias="breachCount")
    at_risk_count: int = Field(alias="atRiskCount")
    worst_severity: Severity = Field(alias="worstSeverity")
    positions: List[PositionAssessment] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadyResponse(BaseModel):
    status: str
    service: str
    version: str
    lick_signing: bool
    persistence: bool
    event_bus: bool
    auth_enforced: bool
