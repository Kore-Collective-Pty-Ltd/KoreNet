"""Domain models for Settlement & Payment Risk Intelligence.

SHADOW-MODE / read-only. Given a book of pending settlement obligations
(FX/payment legs), the service measures Herstatt (principal) settlement risk on
non-PvP legs, detects CLS-eligibility gaps, and forecasts failed trades from
confirmation state vs time-to-cutoff. It PROPOSES (never executes) mitigation
runbooks. Posts no payment, moves no money. Amounts use exact Decimal.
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
class SettlementMethod(str, Enum):
    CLS = "CLS"  # payment-vs-payment; no principal (Herstatt) risk
    CORRESPONDENT = "correspondent"  # non-PvP; principal at risk during the gap
    ONUS = "onus"  # both legs same institution; no principal risk


class Obligation(_Base):
    """A single pending settlement obligation (an FX/payment leg pair)."""

    reference: str
    pay_currency: str = Field(default="USD", alias="payCurrency")
    receive_currency: str = Field(default="EUR", alias="receiveCurrency")
    pay_amount: Decimal = Field(default=Decimal("0"), alias="payAmount")
    receive_amount: Decimal = Field(default=Decimal("0"), alias="receiveAmount")
    counterparty: str = "unknown"
    method: SettlementMethod = Field(
        default=SettlementMethod.CORRESPONDENT, alias="method"
    )
    # Whether the currency pair is eligible for CLS settlement.
    cls_eligible_pair: bool = Field(default=False, alias="clsEligiblePair")
    # Whether the counterparty is a CLS settlement member (direct/third-party).
    counterparty_cls_member: bool = Field(default=False, alias="counterpartyClsMember")
    # Trade confirmation / affirmation state.
    confirmed: bool = False
    affirmed: bool = False
    # Hours remaining until the pay-leg (nostro) cutoff.
    hours_to_pay_cutoff: float = Field(default=24.0, alias="hoursToPayCutoff")
    # Hours between paying the sold currency and receiving the bought currency
    # (the Herstatt window; timezone/settlement-lag driven).
    timing_gap_hours: float = Field(default=0.0, alias="timingGapHours")


class RiskSnapshot(_Base):
    obligations: List[Obligation] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ObligationStatus(str, Enum):
    OK = "OK"
    AT_RISK = "AT_RISK"
    CRITICAL = "CRITICAL"


class FailBucket(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ObligationRisk(_Base):
    reference: str
    pay_currency: str = Field(alias="payCurrency")
    receive_currency: str = Field(alias="receiveCurrency")
    counterparty: str
    method: SettlementMethod
    status: ObligationStatus
    # Principal amount (in the sold currency) exposed to Herstatt risk; "0" when
    # PvP/on-us settled or when there is no settlement-timing gap.
    herstatt_exposure: str = Field(alias="herstattExposure")
    herstatt_risk: bool = Field(alias="herstattRisk")
    cls_gap: bool = Field(alias="clsGap")
    fail_bucket: FailBucket = Field(alias="failBucket")
    risk_factors: List[str] = Field(default_factory=list, alias="riskFactors")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class RiskReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    obligation_count: int = Field(alias="obligationCount")
    all_clear: bool = Field(alias="allClear")
    herstatt_count: int = Field(alias="herstattCount")
    cls_gap_count: int = Field(alias="clsGapCount")
    at_risk_count: int = Field(alias="atRiskCount")
    critical_count: int = Field(alias="criticalCount")
    total_herstatt_exposure: str = Field(alias="totalHerstattExposure")
    obligations: List[ObligationRisk] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
