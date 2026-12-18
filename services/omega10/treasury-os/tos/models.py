"""Domain models for the Treasury Operating System.

Inputs mirror treasury observability: accounts (nostro/vostro/reserve/
operational) with balances + available + credit lines, pending obligations
(inflow/outflow with a due horizon), and FX rates for cross-currency
aggregation to a base currency. Outputs are per-currency net positions, a
liquidity-coverage assessment, funding-gap forecasts, concentration risk, and
PROPOSE-ONLY funding runbooks.

All monetary amounts are decimal.Decimal (serialised as strings in JSON).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class AccountType(str, Enum):
    NOSTRO = "NOSTRO"
    VOSTRO = "VOSTRO"
    RESERVE = "RESERVE"
    OPERATIONAL = "OPERATIONAL"
    UNKNOWN = "UNKNOWN"


class Direction(str, Enum):
    INFLOW = "INFLOW"
    OUTFLOW = "OUTFLOW"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Account(_Base):
    id: str
    type: AccountType = AccountType.UNKNOWN
    currency: str = "USD"
    balance: Decimal = Decimal("0")
    available: Decimal = Decimal("0")
    credit_line: Decimal = Field(default=Decimal("0"), alias="creditLine")
    institution_bic: Optional[str] = Field(default=None, alias="institutionBic")
    is_hqla: bool = Field(default=True, alias="isHqla")  # high-quality liquid asset


class Obligation(_Base):
    id: str
    currency: str = "USD"
    amount: Decimal = Decimal("0")
    direction: Direction = Direction.OUTFLOW
    due_in_hours: float = Field(default=0.0, alias="dueInHours")
    counterparty: Optional[str] = None


class FxRate(_Base):
    # `pair` in "BASE/QUOTE" form; rate = units of QUOTE per 1 BASE.
    pair: str
    rate: Decimal


class TreasurySnapshot(_Base):
    base_currency: str = Field(default="USD", alias="baseCurrency")
    accounts: List[Account] = Field(default_factory=list)
    obligations: List[Obligation] = Field(default_factory=list)
    fx_rates: List[FxRate] = Field(default_factory=list, alias="fxRates")
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class CurrencyPosition(_Base):
    currency: str
    gross_balance: Decimal = Field(alias="grossBalance")
    available: Decimal
    credit_line: Decimal = Field(alias="creditLine")
    pending_outflow: Decimal = Field(alias="pendingOutflow")
    pending_inflow: Decimal = Field(alias="pendingInflow")
    net_position: Decimal = Field(alias="netPosition")
    net_position_base: Decimal = Field(alias="netPositionBase")
    available_base: Decimal = Field(alias="availableBase")


class LiquidityCoverage(_Base):
    base_currency: str = Field(alias="baseCurrency")
    available_hqla_base: Decimal = Field(alias="availableHqlaBase")
    stressed_outflow_base: Decimal = Field(alias="stressedOutflowBase")
    lcr: float
    floor: float
    compliant: bool


class FundingGap(_Base):
    currency: str
    horizon_hours: int = Field(alias="horizonHours")
    available: Decimal
    projected_outflow: Decimal = Field(alias="projectedOutflow")
    projected_inflow: Decimal = Field(alias="projectedInflow")
    gap: Decimal  # negative gap = shortfall
    gap_base: Decimal = Field(alias="gapBase")
    shortfall: bool


class ConcentrationRisk(_Base):
    dimension: str  # "currency" | "counterparty"
    key: str
    exposure_base: Decimal = Field(alias="exposureBase")
    share: float
    flagged: bool


class FundingProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    currency: str
    amount: Decimal
    amount_base: Decimal = Field(alias="amountBase")
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class TreasuryReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    base_currency: str = Field(alias="baseCurrency")
    total_available_base: Decimal = Field(alias="totalAvailableBase")
    positions: List[CurrencyPosition] = Field(default_factory=list)
    liquidity_coverage: Optional[LiquidityCoverage] = Field(
        default=None, alias="liquidityCoverage"
    )
    funding_gaps: List[FundingGap] = Field(default_factory=list, alias="fundingGaps")
    concentration: List[ConcentrationRisk] = Field(default_factory=list)
    proposals: List[FundingProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
