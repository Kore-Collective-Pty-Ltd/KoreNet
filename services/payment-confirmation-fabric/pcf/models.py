"""Payment Confirmation Fabric — dimensioned confirmation model.

Spec: OMEGAFINAL end-to-end payment confirmation fabric, sections 2/40/74/80.
No dimension collapses to a single Boolean; no dimension is confirmed without
dimension-specific evidence. Internal ledger rows are never external proof.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SourceState(str, Enum):
    CREATED = "CREATED"
    AUTHORIZED = "AUTHORIZED"
    SOURCE_DEBIT_REQUESTED = "SOURCE_DEBIT_REQUESTED"
    SOURCE_DEBIT_ACCEPTED = "SOURCE_DEBIT_ACCEPTED"
    SOURCE_DEBIT_POSTED = "SOURCE_DEBIT_POSTED"
    SOURCE_DEBIT_CONFIRMED = "SOURCE_DEBIT_CONFIRMED"
    SOURCE_DEBIT_FAILED = "SOURCE_DEBIT_FAILED"
    UNKNOWN = "UNKNOWN"


class NostroState(str, Enum):
    NOSTRO_EXPECTED = "NOSTRO_EXPECTED"
    NOSTRO_DEBIT_OBSERVED = "NOSTRO_DEBIT_OBSERVED"
    NOSTRO_CREDIT_OBSERVED = "NOSTRO_CREDIT_OBSERVED"
    NOSTRO_MATCHED = "NOSTRO_MATCHED"
    NOSTRO_NOT_SEEN = "NOSTRO_NOT_SEEN"
    NOSTRO_BREAK = "NOSTRO_BREAK"
    UNKNOWN = "UNKNOWN"


class SettlementState(str, Enum):
    SETTLEMENT_SUBMITTED = "SETTLEMENT_SUBMITTED"
    RAIL_ACCEPTED = "RAIL_ACCEPTED"
    IN_TRANSIT = "IN_TRANSIT"
    SETTLEMENT_FAILED = "SETTLEMENT_FAILED"
    UNKNOWN = "UNKNOWN"


class DestinationState(str, Enum):
    DESTINATION_BANK_RECEIVED = "DESTINATION_BANK_RECEIVED"
    DESTINATION_BANK_ACCEPTED = "DESTINATION_BANK_ACCEPTED"
    DESTINATION_POSTING_PENDING = "DESTINATION_POSTING_PENDING"
    DESTINATION_SUSPENSE = "DESTINATION_SUSPENSE"
    DESTINATION_REJECTED = "DESTINATION_REJECTED"
    UNKNOWN = "UNKNOWN"


class BeneficiaryState(str, Enum):
    BENEFICIARY_CREDIT_POSTED = "BENEFICIARY_CREDIT_POSTED"
    BENEFICIARY_CREDIT_CONFIRMED = "BENEFICIARY_CREDIT_CONFIRMED"
    RETURNED = "RETURNED"
    REVERSED = "REVERSED"
    UNKNOWN = "UNKNOWN"


class ReconciliationState(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    PARTIAL = "PARTIAL"
    STATEMENT_MATCHED = "STATEMENT_MATCHED"
    NOSTRO_RECONCILED = "NOSTRO_RECONCILED"
    END_TO_END_RECONCILED = "END_TO_END_RECONCILED"
    BREAK = "BREAK"
    CONFLICT = "CONFLICT"
    UNKNOWN = "UNKNOWN"


class OverallState(str, Enum):
    END_TO_END_RECONCILED = "END_TO_END_RECONCILED"
    CONFIRMED = "CONFIRMED"                      # all proof dims confirmed
    PARTIALLY_CONFIRMED = "PARTIALLY_CONFIRMED"  # some dims proven
    INSTRUCTION_RECORDED = "INSTRUCTION_RECORDED"
    PENDING = "PENDING"
    BREAK = "BREAK"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class EvidenceRef:
    """One piece of external evidence — always source-linked."""

    evidence_id: str
    source: str          # e.g. "settlement.bank_ack"
    authority: str       # AUTHORITATIVE_BANK_LEDGER / RAIL_EVIDENCE / ...
    proves: str          # dimension it evidences
    captured_at: Optional[str]
    reference: Optional[str] = None


@dataclass
class DimensionReport:
    state: str
    evidence: List[EvidenceRef] = field(default_factory=list)
    exceptions: List[str] = field(default_factory=list)


@dataclass
class ConfirmationReport:
    """Section 74 response shape — dimensioned, evidence-linked."""

    payment_id: str
    uetr: Optional[str]
    kore_id: Optional[str]
    source_state: str
    nostro_state: str
    settlement_state: str
    destination_state: str
    beneficiary_state: str
    reconciliation_state: str
    overall_state: str
    evidence_ids: List[str]
    exceptions: List[str]
    dimensions: Dict[str, DimensionReport] = field(default_factory=dict)
