"""Domain models for AML / Transaction Monitoring Intelligence.

SHADOW-MODE / read-only surveillance. Detects money-laundering typologies over a
subject's transactions and PROPOSES (never files) a SAR. Issues no freeze, block,
or filing. Monetary amounts use exact Decimal. PII is minimised — only account
identifiers supplied by the caller are echoed; no names/addresses are stored.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Direction(str, Enum):
    CREDIT = "credit"  # inbound to the subject
    DEBIT = "debit"  # outbound from the subject


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Transaction(_Base):
    id: str
    counterparty: str = "unknown"
    amount: Decimal = Decimal("0")
    direction: Direction = Direction.CREDIT
    day: int = 0  # day index within the monitoring window
    country: str = "ZA"


class Subject(_Base):
    """An account under monitoring with its window of transactions."""

    account: str
    risk_rating: str = Field(default="low", alias="riskRating")
    mule_links: int = Field(default=0, alias="muleLinks")
    transactions: List[Transaction] = Field(default_factory=list)


class MonitoringSnapshot(_Base):
    subjects: List[Subject] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class SubjectStatus(str, Enum):
    CLEAR = "CLEAR"
    MONITOR = "MONITOR"
    ALERT = "ALERT"


class TypologyHit(_Base):
    typology: str
    weight: int
    detail: str


class SubjectAlert(_Base):
    account: str
    status: SubjectStatus
    score: int
    typologies: List[TypologyHit] = Field(default_factory=list)
    inbound_total: Decimal = Field(alias="inboundTotal")
    outbound_total: Decimal = Field(alias="outboundTotal")
    txn_count: int = Field(alias="txnCount")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class AmlReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    subject_count: int = Field(alias="subjectCount")
    clear: bool
    alert_count: int = Field(alias="alertCount")
    monitor_count: int = Field(alias="monitorCount")
    subjects: List[SubjectAlert] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
