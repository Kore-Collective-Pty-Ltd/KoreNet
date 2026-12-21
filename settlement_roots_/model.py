"""Settlement-root domain model.

A settlement root groups a jurisdiction+currency settlement capability with
independently controlled rail routes (ZAR: EFT/RTGS; USD: ACH/FEDWIRE).

Hard invariants carried by this model:
  * roots and routes are DRAFT/disabled until bank evidence verifies them;
  * platform-reported rail availability is never bank-route verification;
  * bank account data is carried ONLY as vault tokens — never raw numbers;
  * no route may be marked VERIFIED/BANK_ACCEPTED/SETTLED/RECONCILED without
    authenticated external bank evidence.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Bank verification lifecycle (spec.bankVerification.allowedBankStatuses)
BANK_STATUSES = [
    "UNIDENTIFIED", "IDENTIFIED", "DUE_DILIGENCE_PENDING",
    "ACCOUNT_VERIFICATION_PENDING", "ROUTE_VERIFICATION_PENDING",
    "VERIFIED", "SUSPENDED", "REJECTED",
]

# Payment workflow states (spec.workflow.states)
WORKFLOW_STATES = [
    "DRAFT", "KYC_PENDING", "KYC_VERIFIED", "BANK_ACCOUNT_VERIFICATION_PENDING",
    "BANK_ACCOUNT_VERIFIED", "ROUTING_VERIFICATION_PENDING", "RAIL_ELIGIBLE",
    "BANK_ROUTE_VERIFIED", "AUTHORIZATION_PENDING", "AUTHORIZED", "SUBMITTED",
    "BANK_ACCEPTED", "PROCESSING", "SETTLED", "RECONCILIATION_PENDING",
    "RECONCILED", "RETURNED", "FAILED", "SUSPENDED", "CANCELLED",
]
TERMINAL_STATES = ["RECONCILED", "RETURNED", "FAILED", "CANCELLED"]

# Evidence types required before a bank route can verify (spec order)
REQUIRED_EVIDENCE = [
    "BANK_LEGAL_IDENTITY",
    "BANK_REGULATORY_IDENTITY",
    "ACCOUNT_OWNERSHIP_CONFIRMATION",
    "AUTHORIZED_SIGNER_CONFIRMATION",
    "SETTLEMENT_ACCOUNT_CONFIRMATION",
    "RAIL_PARTICIPATION_OR_SPONSOR_CONFIRMATION",
    "ROUTING_IDENTIFIER_CONFIRMATION",
    "BANK_CONNECTIVITY_TEST",
    "BANK_ACCEPTANCE_CONFIRMATION",
]

EVIDENCE_FOR_BANK_ACCEPTED = [
    "EXTERNAL_SUBMISSION_REFERENCE",
    "BANK_ACCEPTANCE_REFERENCE",
    "BANK_ACCEPTANCE_TIMESTAMP",
]
EVIDENCE_FOR_SETTLED = [
    "BANK_TRANSACTION_REFERENCE",
    "VALUE_DATE",
    "CURRENCY",
    "AMOUNT",
    "ORIGINATOR_DEBIT_CONFIRMATION",
    "SETTLEMENT_CONFIRMATION",
]
EVIDENCE_FOR_RECONCILED = [
    "BANK_STATEMENT_OR_AUTHENTICATED_POSTING",
    "KORELEDGER_DEBIT",
    "BENEFICIARY_OR_RECEIVING_BANK_CONFIRMATION",
    "REFERENCE_MATCH",
    "AMOUNT_MATCH",
    "CURRENCY_MATCH",
    "VALUE_DATE_MATCH",
    "APPROVED_RECONCILIATION_RECORD",
]

RAILS_BY_ROOT = {
    "SETTLEMENT_ROOT_ZAR_SOUTH_AFRICA": ["EFT", "RTGS"],
    "SETTLEMENT_ROOT_USD_US": ["ACH", "FEDWIRE"],
}


@dataclass
class BankEvidence:
    """A piece of authenticated external bank evidence.

    artifact_hash anchors the evidence; the artifact itself lives in the
    evidence vault, never inline. source must be an authenticated external
    bank channel — platform/dashboard reports are not evidence.
    """
    evidence_type: str
    source: str
    artifact_hash: str
    recorded_by: str
    recorded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    evidence_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    detail: str = ""


@dataclass
class RailRoute:
    """One rail route under a settlement root (EFT | RTGS | ACH | FEDWIRE)."""
    rail: str
    root_id: str
    enabled: bool = False
    status: str = "PENDING_BANK_VERIFICATION"
    bank_status: str = "UNIDENTIFIED"
    bank_route_verified: bool = False
    # Route descriptors — tokenized references only, populated from verified
    # evidence. Keys differ per rail (sponsoringBankId, odfiId, ...).
    attributes: Dict[str, Any] = field(default_factory=dict)
    evidence: List[BankEvidence] = field(default_factory=list)
    reviewer_approvals: List[str] = field(default_factory=list)

    def missing_evidence(self, required: Optional[List[str]] = None) -> List[str]:
        have = {e.evidence_type for e in self.evidence}
        return [r for r in (required or REQUIRED_EVIDENCE) if r not in have]


@dataclass
class Party:
    legal_name: str = ""
    legal_entity_id: str = ""
    registration_number: str = ""
    tax_identifier_token: str = ""
    bank_name: str = ""
    bank_identifier: str = ""
    branch_code: str = ""
    account_token: str = ""
    account_type: str = ""
    account_currency: str = ""
    routing_number_token: str = ""
    kyc_status: str = "PENDING"
    account_ownership_status: str = "PENDING_VERIFICATION"
    authorized_signer_ids: List[str] = field(default_factory=list)
    treasury_desk: str = ""


@dataclass
class SettlementRoot:
    root_id: str
    name: str
    jurisdiction: str
    currency: str
    root_type: str = "FIAT_BANK_SETTLEMENT"
    status: str = "DRAFT"
    enabled: bool = False
    originator: Party = field(default_factory=Party)
    beneficiary: Party = field(default_factory=Party)
    routes: Dict[str, RailRoute] = field(default_factory=dict)
    activation_conditions_met: List[str] = field(default_factory=list)

    def route(self, rail: str) -> Optional[RailRoute]:
        return self.routes.get(rail)


@dataclass
class PaymentInstruction:
    """A payment instruction against a settlement root."""
    payment_id: str
    correlation_id: str
    settlement_root_id: str
    rail: str
    originator_id: str
    beneficiary_id: str
    currency: str
    amount: str
    payment_purpose: str
    effective_date: str
    authorization_id: str = ""
    compliance_case_id: str = ""
    # resolved tokens (never raw account numbers)
    originator_account_token: str = ""
    beneficiary_account_token: str = ""
    idempotency_key: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PreparedSubmission:
    """A rail-specific submission artifact produced by a route adapter.

    The adapter PREPARES the artifact; a bank gateway (external boundary,
    injected) is required to actually submit. Without a gateway the engine
    fails closed — a prepared artifact is never a submission.
    """
    rail: str
    root_id: str
    payment_id: str
    payload: Dict[str, Any]
    format_version: str = ""
    idempotency_key: str = ""


@dataclass
class Payment:
    instruction: PaymentInstruction
    state: str = "DRAFT"
    route: Optional[RailRoute] = None
    external_reference: str = ""
    blocked_reason: str = ""
    history: List[Dict[str, Any]] = field(default_factory=list)
