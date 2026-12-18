"""Domain models for Fraud Pattern Intelligence.

SHADOW-MODE / read-only surveillance. Detects fraud signals (velocity, amount,
geo/impossible-travel, account-takeover) over an account's recent payment events
and PROPOSES (never blocks) step-up-auth / hold-review / device-block-review /
investigate runbooks. Blocks nothing, holds nothing, moves no money. Amounts use
exact Decimal. PII is minimised — only account/device identifiers supplied by the
caller are echoed; no names/PANs are stored.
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
class PaymentEvent(_Base):
    id: str
    amount: Decimal = Decimal("0")
    minute: int = 0  # minute index within the observation window
    country: str = "ZA"
    device_id: str = Field(default="unknown", alias="deviceId")
    beneficiary_new: bool = Field(default=False, alias="beneficiaryNew")


class FraudSubject(_Base):
    account: str
    baseline_avg_amount: Decimal = Field(
        default=Decimal("0"), alias="baselineAvgAmount"
    )
    home_country: str = Field(default="ZA", alias="homeCountry")
    known_devices: List[str] = Field(default_factory=list, alias="knownDevices")
    events: List[PaymentEvent] = Field(default_factory=list)


class FraudSnapshot(_Base):
    subjects: List[FraudSubject] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class SubjectStatus(str, Enum):
    CLEAR = "CLEAR"
    REVIEW = "REVIEW"
    BLOCK_REVIEW = "BLOCK_REVIEW"


class SignalHit(_Base):
    signal: str
    weight: int
    detail: str


class SubjectFraud(_Base):
    account: str
    status: SubjectStatus
    score: int
    signals: List[SignalHit] = Field(default_factory=list)
    event_count: int = Field(alias="eventCount")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class FraudReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    subject_count: int = Field(alias="subjectCount")
    clear: bool
    block_review_count: int = Field(alias="blockReviewCount")
    review_count: int = Field(alias="reviewCount")
    subjects: List[SubjectFraud] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
