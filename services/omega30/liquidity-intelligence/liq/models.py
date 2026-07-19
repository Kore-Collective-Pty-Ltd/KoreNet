"""Domain models for Liquidity Risk Intelligence (Omega 30 #34).

SHADOW-MODE / read-only. Given a snapshot of per-entity/currency liquidity
positions, the service derives Basel-style liquidity ratios (LCR / NSFR proxy),
an intraday-liquidity headroom, and a funding gap, classifies each position, and
PROPOSES (never executes) remediation runbooks. It moves no money, raises no
funding, and posts no ledger entry. Amounts and ratios use exact Decimal.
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
class LiquidityPosition(_Base):
    """A single liquidity position for one entity/currency.

    All monetary inputs are exact Decimal in the position's own currency.
    * ``hqla`` / ``net_outflows_30d``            -> LCR (30-day coverage)
    * ``available_stable_funding`` / ``required_stable_funding`` -> NSFR
    * intraday fields + ``buffer_floor``         -> intraday headroom
    """

    entity: str
    currency: str = "USD"
    hqla: Decimal = Decimal("0")
    net_outflows_30d: Decimal = Field(default=Decimal("0"), alias="netOutflows30d")
    available_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="availableStableFunding"
    )
    required_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="requiredStableFunding"
    )
    intraday_opening_balance: Decimal = Field(
        default=Decimal("0"), alias="intradayOpeningBalance"
    )
    intraday_expected_inflows: Decimal = Field(
        default=Decimal("0"), alias="intradayExpectedInflows"
    )
    intraday_expected_outflows: Decimal = Field(
        default=Decimal("0"), alias="intradayExpectedOutflows"
    )
    intraday_peak_usage: Decimal = Field(
        default=Decimal("0"), alias="intradayPeakUsage"
    )
    buffer_floor: Decimal = Field(default=Decimal("0"), alias="bufferFloor")


class LiquiditySnapshot(_Base):
    positions: List[LiquidityPosition] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class PositionStatus(str, Enum):
    HEALTHY = "HEALTHY"
    WATCH = "WATCH"
    BREACH = "BREACH"


class PositionFinding(_Base):
    entity: str
    currency: str
    status: PositionStatus
    # Ratios serialized as decimal strings (exact); "n/a" when the denominator
    # is zero (no outflows / no required funding -> not a liquidity risk).
    lcr: str
    nsfr: str
    intraday_headroom: str = Field(alias="intradayHeadroom")
    hqla_shortfall: str = Field(alias="hqlaShortfall")
    funding_gap: str = Field(alias="fundingGap")
    breaches: List[str] = Field(default_factory=list)
    watches: List[str] = Field(default_factory=list)
    rationale: str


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
    all_healthy: bool = Field(alias="allHealthy")
    breach_count: int = Field(alias="breachCount")
    watch_count: int = Field(alias="watchCount")
    worst_lcr: str = Field(alias="worstLcr")
    worst_nsfr: str = Field(alias="worstNsfr")
    findings: List[PositionFinding] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
