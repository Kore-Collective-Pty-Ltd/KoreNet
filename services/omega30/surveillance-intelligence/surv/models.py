"""Domain models for Market Abuse Surveillance Intelligence (Omega 30 #38).

SHADOW-MODE / read-only surveillance. Detects market-abuse patterns
(wash trading, spoofing, layering, momentum ignition) over KoreExchange / DEX
order-and-trade flow and PROPOSES (never files, never halts) an escalation or a
Suspicious Transaction & Order Report (STOR). Issues no trading halt, cancel, or
filing. Quantities and prices use exact Decimal. Only participant identifiers
supplied by the caller are echoed; no PII is stored.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderAction(str, Enum):
    NEW = "new"
    CANCEL = "cancel"
    MODIFY = "modify"
    FILL = "fill"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Order(_Base):
    id: str
    account: str = "unknown"
    symbol: str = "UNKNOWN"
    side: Side = Side.BUY
    price: Decimal = Decimal("0")
    qty: Decimal = Decimal("0")
    action: OrderAction = OrderAction.NEW
    seq: int = 0  # monotonic sequence / event index within the window


class TradePrint(_Base):
    id: str
    symbol: str = "UNKNOWN"
    price: Decimal = Decimal("0")
    qty: Decimal = Decimal("0")
    buy_account: str = Field(default="unknown", alias="buyAccount")
    sell_account: str = Field(default="unknown", alias="sellAccount")
    seq: int = 0


class Participant(_Base):
    """A trading participant with its order events and trade prints in the window."""

    account: str
    linked_accounts: List[str] = Field(default_factory=list, alias="linkedAccounts")
    orders: List[Order] = Field(default_factory=list)
    trades: List[TradePrint] = Field(default_factory=list)


class OrderFlowSnapshot(_Base):
    participants: List[Participant] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ParticipantStatus(str, Enum):
    CLEAR = "CLEAR"
    MONITOR = "MONITOR"
    ALERT = "ALERT"


class PatternHit(_Base):
    pattern: str
    weight: int
    detail: str


class ParticipantAlert(_Base):
    account: str
    status: ParticipantStatus
    score: int
    patterns: List[PatternHit] = Field(default_factory=list)
    order_count: int = Field(alias="orderCount")
    cancel_count: int = Field(alias="cancelCount")
    trade_count: int = Field(alias="tradeCount")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class SurvReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    participant_count: int = Field(alias="participantCount")
    clear: bool
    alert_count: int = Field(alias="alertCount")
    monitor_count: int = Field(alias="monitorCount")
    participants: List[ParticipantAlert] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
