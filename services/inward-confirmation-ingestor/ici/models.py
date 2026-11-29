"""Domain models for the Inward Confirmation Ingestor.

Pure dataclasses / enums — no I/O, fully unit-testable. Money is represented as
a string to preserve the exact decimal the bank sent (never float).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Tuple

from .provenance import (
    ProvenanceError,
    exact_money,
    require_genuine_statement_source,
    statement_channel,
)
from .truth_labels import (
    confirmation_evidence_class,
    statement_evidence_class,
    system_ack_evidence_class,
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AckSource(str, Enum):
    """Where a captured confirmation came from. Never fabricated.

    Values are constrained to 16 chars by ``settlement.inward_confirmations.source``.
    """

    # --- credit/debit confirmations (carry a UETR) ---
    MT900 = "MT900"  # SWIFT Confirmation of Debit
    MT910 = "MT910"  # SWIFT Confirmation of Credit
    MT199 = "MT199"  # Free-format customer message (gpi status)
    MT299 = "MT299"  # Free-format treasury message
    CAMT_054 = "camt.054"  # ISO 20022 Debit/Credit Notification
    GPI = "gpi"  # SWIFT gpi Tracker pull

    # --- payment status / exception reports (carry an original UETR) ---
    PACS_002 = "pacs.002"  # FI-to-FI Payment Status Report
    PAIN_002 = "pain.002"  # Customer Payment Status Report
    CAMT_029 = "camt.029"  # Resolution of Investigation
    CAMT_056 = "camt.056"  # FI-to-FI Payment Cancellation Request

    # --- account statements (multi-entry; no per-message UETR) ---
    MT940 = "MT940"  # Customer Statement Message
    MT942 = "MT942"  # Interim Transaction Report
    MT950 = "MT950"  # Statement Message (bank-to-bank)
    CAMT_052 = "camt.052"
    CAMT_053 = "camt.053"  # Bank-to-Customer Statement

    # --- pulled from a bank's own API, NOT a delivered bank message ---
    # Kept distinct so a record can never be mistaken for SWIFT/ISO traffic the
    # bank actually sent us. The data is bank-sourced; the format is the bank's
    # JSON, and no message is synthesised from it.
    BANK_API = "bank.api"

    # --- SWIFT network system messages (keyed by MIR, not UETR) ---
    MT012 = "MT012"  # Sender Notification (delivery ack)
    MT019 = "MT019"  # Abort Notification (NAK)


class BankRole(str, Enum):
    BENEFICIARY = "beneficiary"
    CORRESPONDENT = "correspondent"
    ACCOUNT_SERVICER = "account_servicer"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class InwardConfirmation:
    """A REAL inbound bank confirmation, correlated to our payment by UETR.

    ``bank_reference`` is the inward / account-servicer reference assigned BY the
    beneficiary or correspondent bank — the value that is missing on our
    unreconciled payments. It is never synthesised.
    """

    uetr: str
    bank_reference: str
    source: AckSource
    swift: Optional[str] = None
    bank_name: Optional[str] = None
    bank_role: BankRole = BankRole.UNKNOWN
    amount: Optional[str] = None  # exact decimal string
    currency: Optional[str] = None
    ack_status: Optional[str] = None  # e.g. gpi ACCC / ACSC, or CREDITED
    value_date: Optional[str] = None
    related_reference: Optional[str] = None  # MT910 field 21 / EndToEndId
    raw_payload_hash: Optional[str] = None
    raw_payload: Optional[str] = None  # the message exactly as received
    captured_at: str = field(default_factory=_utcnow)
    evidence_ref: Optional[str] = None

    def evidence_dict(self) -> Dict[str, Any]:
        """Serialise in the shape the PCR ``EVIDENCE_SOURCE_URL`` consumes.

        PCR maps ``bankReference``/``reference`` -> bank_reference, plus
        ``source`` / ``evidenceRef`` / ``capturedAt``.
        """
        out: Dict[str, Any] = {
            "uetr": self.uetr,
            "bankReference": self.bank_reference,
            "source": self.source.value,
            "capturedAt": self.captured_at,
        }
        if self.evidence_ref:
            out["evidenceRef"] = self.evidence_ref
        if self.swift:
            out["swift"] = self.swift
        if self.bank_name:
            out["bankName"] = self.bank_name
        if self.ack_status:
            out["ackStatus"] = self.ack_status
        # Canonical payment_truth EvidenceClass label — what class of evidence
        # this capture IS. Never beneficiary_credit/end_to_end: this service
        # holds no registered instruction to match against.
        evidence_class = confirmation_evidence_class(self.source, self.ack_status)
        if evidence_class:
            out["evidenceClass"] = evidence_class
        if self.amount:
            out["amount"] = self.amount
        if self.currency:
            out["currency"] = self.currency
        if self.raw_payload:
            out["rawPayload"] = self.raw_payload
        if self.raw_payload_hash:
            out["rawPayloadSha256"] = self.raw_payload_hash
        return out


@dataclass(frozen=True)
class StatementEntry:
    """One booked line of a bank statement (MT940 ``:61:`` / camt.053 ``Ntry``).

    A statement line carries no UETR of its own. ``account_owner_reference`` is
    the reference WE gave the payment; ``account_servicer_reference`` is the one
    the BANK assigned. Either may be absent, and neither is ever synthesised.
    ``uetr`` is populated only when the bank actually stated one.
    """

    value_date: Optional[str] = None
    entry_date: Optional[str] = None
    credit_debit: Optional[str] = None  # CRDT | DBIT
    is_reversal: bool = False
    amount: Optional[str] = None  # exact decimal string
    currency: Optional[str] = None
    transaction_type: Optional[str] = None  # MT940 4-char type id, e.g. NTRF
    account_owner_reference: Optional[str] = None
    account_servicer_reference: Optional[str] = None
    supplementary: Optional[str] = None
    narrative: Optional[str] = None  # :86: / AddtlNtryInf
    uetr: Optional[str] = None  # only when the bank stated one

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount", exact_money(self.amount, field="entry amount"))
        if self.credit_debit is not None:
            side = str(self.credit_debit).strip().upper()
            if side not in ("CRDT", "DBIT"):
                raise ProvenanceError(
                    f"entry creditDebit must be CRDT or DBIT, got {self.credit_debit!r}"
                )
            object.__setattr__(self, "credit_debit", side)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for key, val in (
            ("valueDate", self.value_date),
            ("entryDate", self.entry_date),
            ("creditDebit", self.credit_debit),
            ("amount", self.amount),
            ("currency", self.currency),
            ("transactionType", self.transaction_type),
            ("accountOwnerReference", self.account_owner_reference),
            ("accountServicerReference", self.account_servicer_reference),
            ("supplementary", self.supplementary),
            ("narrative", self.narrative),
            ("uetr", self.uetr),
        ):
            if val:
                out[key] = val
        if self.is_reversal:
            out["isReversal"] = True
        return out


@dataclass(frozen=True)
class InwardStatement:
    """A bank account statement (MT940 / MT942 / MT950 / camt.053).

    Statements are evidence of what the bank actually booked. Entries and
    balances are captured verbatim — never derived, netted or inferred here.
    """

    statement_reference: str  # MT :20: / camt Stmt/Id
    account: str  # MT :25: / camt Acct/Id
    source: AckSource
    statement_number: Optional[str] = None  # :28C: first component
    sequence_number: Optional[str] = None  # :28C: second component
    opening_balance: Optional[str] = None
    opening_balance_date: Optional[str] = None
    closing_balance: Optional[str] = None
    closing_balance_date: Optional[str] = None
    currency: Optional[str] = None
    swift: Optional[str] = None
    bank_name: Optional[str] = None
    entries: Tuple["StatementEntry", ...] = ()
    raw_payload_hash: Optional[str] = None
    raw_payload: Optional[str] = None  # the statement exactly as received
    captured_at: str = field(default_factory=_utcnow)
    evidence_ref: Optional[str] = None

    def __post_init__(self) -> None:
        # Chokepoint: a statement may only ever be constructed from a source a
        # bank actually produced. Refused here, so no store or caller can bypass.
        require_genuine_statement_source(self.source)
        if not str(self.statement_reference or "").strip():
            raise ProvenanceError("statement_reference is required (never synthesised)")
        if not str(self.account or "").strip():
            raise ProvenanceError("account is required (never synthesised)")
        object.__setattr__(
            self, "opening_balance", exact_money(self.opening_balance, field="openingBalance")
        )
        object.__setattr__(
            self, "closing_balance", exact_money(self.closing_balance, field="closingBalance")
        )

    @property
    def channel(self) -> str:
        """How this statement reached us — delivered bank message or API pull."""
        return statement_channel(self.source)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "statementReference": self.statement_reference,
            "account": self.account,
            "source": self.source.value,
            "messageType": self.source.value,
            "channel": self.channel,
            "capturedAt": self.captured_at,
            "entryCount": len(self.entries),
            "entries": [e.to_dict() for e in self.entries],
        }
        evidence_class = statement_evidence_class(self.source, self.entries)
        if evidence_class:
            out["evidenceClass"] = evidence_class
        for key, val in (
            ("statementNumber", self.statement_number),
            ("sequenceNumber", self.sequence_number),
            ("openingBalance", self.opening_balance),
            ("openingBalanceDate", self.opening_balance_date),
            ("closingBalance", self.closing_balance),
            ("closingBalanceDate", self.closing_balance_date),
            ("currency", self.currency),
            ("swift", self.swift),
            ("bankName", self.bank_name),
            ("evidenceRef", self.evidence_ref),
            ("rawPayload", self.raw_payload),
            ("rawPayloadSha256", self.raw_payload_hash),
        ):
            if val:
                out[key] = val
        return out


@dataclass(frozen=True)
class SystemAck:
    """A SWIFT network system message (MT012 delivery / MT019 abort).

    These correlate to the original message by its MIR (Message Input Reference)
    and/or MUR — not by UETR. An MT019 is a NEGATIVE acknowledgement: the original
    message was NOT delivered. The abort reason code is passed through verbatim;
    it is never translated into an outcome the network did not state.
    """

    source: AckSource
    mir: Optional[str] = None  # tag 106 — Message Input Reference
    mur: Optional[str] = None  # tag 108 — Message User Reference
    reason_code: Optional[str] = None  # tag 432 — MT019 abort reason
    receiver: Optional[str] = None  # tag 102
    delivered: bool = False
    raw_payload_hash: Optional[str] = None
    raw_payload: Optional[str] = None  # the message exactly as received
    captured_at: str = field(default_factory=_utcnow)
    evidence_ref: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "source": self.source.value,
            "delivered": self.delivered,
            "capturedAt": self.captured_at,
        }
        evidence_class = system_ack_evidence_class(self.source)
        if evidence_class:
            out["evidenceClass"] = evidence_class
        for key, val in (
            ("mir", self.mir),
            ("mur", self.mur),
            ("reasonCode", self.reason_code),
            ("receiver", self.receiver),
            ("evidenceRef", self.evidence_ref),
            ("rawPayload", self.raw_payload),
            ("rawPayloadSha256", self.raw_payload_hash),
        ):
            if val:
                out[key] = val
        return out


def payload_hash(raw: str) -> str:
    """Stable SHA-256 of a raw inbound payload for tamper-evidence / idempotency."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
