"""Domain models for KYC / CDD Lifecycle Intelligence.

SHADOW-MODE / read-only. Tracks re-KYC review cadence, identity-document expiry,
risk-rating drift, and enhanced-due-diligence (EDD) triggers across customer
CDD cases, and PROPOSES (never performs) schedule-review / request-document /
initiate-EDD runbooks. Onboards nothing, offboards nothing, moves no money.

PII MINIMISATION: only a caller-supplied opaque customer reference, risk rating,
day-count metadata, document types (not document contents), and EDD trigger
labels are processed. No names, ID numbers, addresses, or document images are
received or stored.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class RiskRating(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class KycDocument(_Base):
    doc_type: str = Field(alias="docType")
    # Days until expiry; negative => already expired; None => no expiry.
    expires_in_days: Optional[int] = Field(default=None, alias="expiresInDays")


class KycCase(_Base):
    customer: str = Field(description="Opaque customer reference (no PII)")
    risk_rating: RiskRating = Field(default=RiskRating.MEDIUM, alias="riskRating")
    prior_risk_rating: Optional[RiskRating] = Field(
        default=None, alias="priorRiskRating"
    )
    last_reviewed_days_ago: Optional[int] = Field(
        default=None, alias="lastReviewedDaysAgo"
    )
    documents: List[KycDocument] = Field(default_factory=list)
    edd_triggers: List[str] = Field(default_factory=list, alias="eddTriggers")
    edd_completed: bool = Field(default=False, alias="eddCompleted")


class KycSnapshot(_Base):
    cases: List[KycCase] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class CaseStatus(str, Enum):
    OK = "OK"
    REVIEW_DUE = "REVIEW_DUE"
    REVIEW_OVERDUE = "REVIEW_OVERDUE"
    DOC_EXPIRING = "DOC_EXPIRING"
    DOC_EXPIRED = "DOC_EXPIRED"
    EDD_REQUIRED = "EDD_REQUIRED"


class Severity(str, Enum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class CaseAssessment(_Base):
    customer: str
    status: CaseStatus
    severity: Severity
    risk_rating: RiskRating = Field(alias="riskRating")
    risk_elevated: bool = Field(alias="riskElevated")
    review_cycle_days: int = Field(alias="reviewCycleDays")
    days_to_review: Optional[int] = Field(default=None, alias="daysToReview")
    review_progress: Optional[Decimal] = Field(default=None, alias="reviewProgress")
    min_doc_days_to_expiry: Optional[int] = Field(
        default=None, alias="minDocDaysToExpiry"
    )
    edd_triggers: List[str] = Field(default_factory=list, alias="eddTriggers")
    reasons: List[str] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class KycReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    case_count: int = Field(alias="caseCount")
    clear: bool
    review_due_count: int = Field(alias="reviewDueCount")
    review_overdue_count: int = Field(alias="reviewOverdueCount")
    doc_expiring_count: int = Field(alias="docExpiringCount")
    doc_expired_count: int = Field(alias="docExpiredCount")
    edd_required_count: int = Field(alias="eddRequiredCount")
    worst_severity: Severity = Field(alias="worstSeverity")
    cases: List[CaseAssessment] = Field(default_factory=list)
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
