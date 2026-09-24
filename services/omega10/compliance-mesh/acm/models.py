"""Domain models for the AI Compliance Mesh.

Inputs mirror compliance observability: parties (with KYC field presence + PEP
flag), a sanctions/PEP watchlist, transactions (for monitoring), and regulatory
obligations. Outputs are screening hits, KYC gaps, transaction-monitoring
alerts, obligation status, and PROPOSE-ONLY remediation runbooks.

Transaction amounts are decimal.Decimal (serialised as strings).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class PartyType(str, Enum):
    INDIVIDUAL = "INDIVIDUAL"
    ORGANIZATION = "ORGANIZATION"
    UNKNOWN = "UNKNOWN"


class ListType(str, Enum):
    OFAC_SDN = "OFAC_SDN"
    EU_CONSOLIDATED = "EU_CONSOLIDATED"
    UN = "UN"
    PEP = "PEP"
    INTERNAL = "INTERNAL"


class Direction(str, Enum):
    INBOUND = "INBOUND"
    OUTBOUND = "OUTBOUND"


class ObligationState(str, Enum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    OVERDUE = "OVERDUE"


# Canonical KYC fields expected for completeness scoring.
REQUIRED_KYC_FIELDS = [
    "legal_name",
    "date_of_birth_or_incorporation",
    "address",
    "identification_document",
    "beneficial_ownership",
    "source_of_funds",
    "tax_id",
]


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Party(_Base):
    id: str
    name: str = ""
    type: PartyType = PartyType.UNKNOWN
    country: str = ""
    pep: bool = False
    risk_rating: str = Field(default="UNRATED", alias="riskRating")
    # Map of KYC field -> present (bool).
    kyc_fields: Dict[str, bool] = Field(default_factory=dict, alias="kycFields")


class WatchlistEntry(_Base):
    id: str
    name: str
    list_type: ListType = Field(default=ListType.OFAC_SDN, alias="listType")
    aliases: List[str] = Field(default_factory=list)
    country: str = ""


class Transaction(_Base):
    id: str
    party_id: str = Field(alias="partyId")
    amount: Decimal = Decimal("0")
    currency: str = "USD"
    corridor: str = ""
    counterparty_country: str = Field(default="", alias="counterpartyCountry")
    direction: Direction = Direction.OUTBOUND
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class RegulatoryObligation(_Base):
    id: str
    name: str
    regulator: str = ""
    due_date: datetime = Field(alias="dueDate")
    state: ObligationState = ObligationState.PENDING


class ComplianceSnapshot(_Base):
    parties: List[Party] = Field(default_factory=list)
    watchlist: List[WatchlistEntry] = Field(default_factory=list)
    transactions: List[Transaction] = Field(default_factory=list)
    obligations: List[RegulatoryObligation] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ScreeningHit(_Base):
    party_id: str = Field(alias="partyId")
    party_name: str = Field(alias="partyName")
    watchlist_id: str = Field(alias="watchlistId")
    watchlist_name: str = Field(alias="watchlistName")
    list_type: ListType = Field(alias="listType")
    score: float
    matched_on: str = Field(alias="matchedOn")


class KycGap(_Base):
    party_id: str = Field(alias="partyId")
    party_name: str = Field(alias="partyName")
    completeness: float
    missing_fields: List[str] = Field(default_factory=list, alias="missingFields")
    flagged: bool


class MonitoringRule(str, Enum):
    STRUCTURING = "STRUCTURING"
    VELOCITY = "VELOCITY"
    THRESHOLD = "THRESHOLD"
    HIGH_RISK_JURISDICTION = "HIGH_RISK_JURISDICTION"
    ROUND_AMOUNT = "ROUND_AMOUNT"


class MonitoringAlert(_Base):
    alert_id: str = Field(alias="alertId")
    rule: MonitoringRule
    party_id: str = Field(alias="partyId")
    risk_score: float = Field(alias="riskScore")
    detail: str
    transaction_ids: List[str] = Field(default_factory=list, alias="transactionIds")


class ObligationStatus(_Base):
    id: str
    name: str
    regulator: str
    due_date: datetime = Field(alias="dueDate")
    state: ObligationState
    days_to_due: float = Field(alias="daysToDue")
    overdue: bool


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RemediationProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")
    addresses: Optional[str] = None


class ComplianceReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    overall_risk: RiskLevel = Field(alias="overallRisk")
    screening_hits: List[ScreeningHit] = Field(
        default_factory=list, alias="screeningHits"
    )
    kyc_gaps: List[KycGap] = Field(default_factory=list, alias="kycGaps")
    monitoring_alerts: List[MonitoringAlert] = Field(
        default_factory=list, alias="monitoringAlerts"
    )
    obligations: List[ObligationStatus] = Field(default_factory=list)
    proposals: List[RemediationProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
