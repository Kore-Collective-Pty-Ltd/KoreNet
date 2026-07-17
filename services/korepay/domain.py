"""KorePay domain — event-sourced payment orchestration, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``PaymentInstruction`` — a single credit-transfer instruction. Debtor and
    creditor IBANs are validated (ISO 13616 mod-97) and BICs (ISO 9362) at
    creation; an invalid party RAISES. Lifecycle DRAFT -> VALIDATED -> APPROVED
    -> SETTLEMENT_PROPOSED (gated) -> (SETTLED | RETURNED). CANCELLED is
    reachable before settlement is proposed. Settlement is NEVER executed here —
    an approved instruction reaches SETTLEMENT_PROPOSED and STOPS; the money
    movement is a gated runbook.

  * ``PaymentBatch`` — a single-currency batch of instruction references with
    control totals (count + summed amount). Lifecycle OPEN -> SEALED ->
    SUBMISSION_PROPOSED (gated) -> SUBMITTED. Instructions can only be added
    while OPEN; sealing freezes the control total.

  * ``Mandate`` — a direct-debit authorisation. The debtor IBAN is validated at
    creation. Lifecycle ACTIVE <-> SUSPENDED, terminal REVOKED. A collection can
    only be proposed against an ACTIVE mandate.

Money is exact ``Money``. Invalid transitions RAISE (``PayError``). Nothing moves
value; every value-moving action is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from iban import IbanError, validate_bic, validate_iban
from money import Money

__all__ = [
    "PayError",
    "InstructionState",
    "BatchState",
    "MandateState",
    "Party",
    "DomainEvent",
    "PaymentInitiated",
    "PaymentValidated",
    "PaymentApproved",
    "PaymentSettlementProposed",
    "PaymentSettled",
    "PaymentReturned",
    "PaymentCancelled",
    "BatchOpened",
    "InstructionAdded",
    "BatchSealed",
    "BatchSubmissionProposed",
    "BatchSubmitted",
    "MandateCreated",
    "MandateSuspended",
    "MandateReactivated",
    "MandateRevoked",
    "CollectionProposed",
    "PaymentInstruction",
    "PaymentBatch",
    "Mandate",
]

SOURCE = "korepay"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PayError(Exception):
    """Raised on any invalid payment transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class InstructionState(str, enum.Enum):
    DRAFT = "draft"
    VALIDATED = "validated"
    APPROVED = "approved"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # gated
    SETTLED = "settled"
    RETURNED = "returned"
    CANCELLED = "cancelled"


class BatchState(str, enum.Enum):
    OPEN = "open"
    SEALED = "sealed"
    SUBMISSION_PROPOSED = "submission_proposed"  # gated
    SUBMITTED = "submitted"


class MandateState(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


# --------------------------------------------------------------------------- Party


@dataclass(frozen=True)
class Party:
    """A payment party — name plus validated IBAN and optional BIC."""

    name: str
    iban: str
    bic: str = ""

    @classmethod
    def build(cls, *, name: str, iban: str, bic: str = "") -> "Party":
        if not name or not name.strip():
            raise PayError("party name is required")
        try:
            norm_iban = validate_iban(iban)
            norm_bic = validate_bic(bic) if bic else ""
        except IbanError as exc:
            raise PayError(str(exc)) from exc
        return cls(name=name.strip(), iban=norm_iban, bic=norm_bic)

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "iban": self.iban, "bic": self.bic}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Party":
        return cls(name=d["name"], iban=d["iban"], bic=d.get("bic", ""))


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.pay.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- PaymentInstruction events


@dataclass(frozen=True)
class PaymentInitiated(DomainEvent):
    debtor: Dict[str, Any] = field(default_factory=dict)
    creditor: Dict[str, Any] = field(default_factory=dict)
    amount: Dict[str, Any] = field(default_factory=dict)
    rail: str = "SEPA"
    end_to_end_id: str = ""
    remittance_info: str = ""


@dataclass(frozen=True)
class PaymentValidated(DomainEvent):
    pass


@dataclass(frozen=True)
class PaymentApproved(DomainEvent):
    approver: str = ""


@dataclass(frozen=True)
class PaymentSettlementProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class PaymentSettled(DomainEvent):
    settlement_reference: str = ""


@dataclass(frozen=True)
class PaymentReturned(DomainEvent):
    reason_code: str = ""
    reason: str = ""


@dataclass(frozen=True)
class PaymentCancelled(DomainEvent):
    reason: str = ""


# -- PaymentBatch events


@dataclass(frozen=True)
class BatchOpened(DomainEvent):
    currency: str = ""
    name: str = ""


@dataclass(frozen=True)
class InstructionAdded(DomainEvent):
    instruction_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BatchSealed(DomainEvent):
    count: int = 0
    control_total: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BatchSubmissionProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class BatchSubmitted(DomainEvent):
    submission_reference: str = ""


# -- Mandate events


@dataclass(frozen=True)
class MandateCreated(DomainEvent):
    mandate_reference: str = ""
    debtor: Dict[str, Any] = field(default_factory=dict)
    creditor_id: str = ""
    scheme: str = "CORE"


@dataclass(frozen=True)
class MandateSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class MandateReactivated(DomainEvent):
    pass


@dataclass(frozen=True)
class MandateRevoked(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class CollectionProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- PaymentInstruction


@dataclass
class PaymentInstruction:
    aggregate_id: str
    state: InstructionState = InstructionState.DRAFT
    debtor: Optional[Party] = None
    creditor: Optional[Party] = None
    amount: Optional[Money] = None
    rail: str = "SEPA"
    end_to_end_id: str = ""
    remittance_info: str = ""
    approver: str = ""
    settlement_reference: str = ""
    reason_code: str = ""
    version: int = 0

    @classmethod
    def initiate(
        cls,
        *,
        debtor: Party,
        creditor: Party,
        amount: Money,
        rail: str = "SEPA",
        end_to_end_id: str = "",
        remittance_info: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[PaymentInstruction, PaymentInitiated]":
        if not isinstance(debtor, Party) or not isinstance(creditor, Party):
            raise PayError("debtor and creditor must be validated Party objects")
        if debtor.iban == creditor.iban:
            raise PayError("debtor and creditor IBAN must differ")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise PayError("amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PaymentInitiated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            debtor=debtor.to_dict(),
            creditor=creditor.to_dict(),
            amount=amount.to_dict(),
            rail=rail,
            end_to_end_id=end_to_end_id or agg_id,
            remittance_info=remittance_info,
        )
        pi = cls(aggregate_id=agg_id)
        pi.apply(evt)
        return pi, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "PaymentInstruction":
        pi = cls(aggregate_id=aggregate_id)
        for e in events:
            pi.apply(e)
        return pi

    def validate(self, *, correlation_id: str) -> PaymentValidated:
        if self.state != InstructionState.DRAFT:
            raise PayError("only a DRAFT instruction can be validated")
        # Re-run the structural checks; malformed stored data fails closed.
        try:
            validate_iban(self.debtor.iban)  # type: ignore[union-attr]
            validate_iban(self.creditor.iban)  # type: ignore[union-attr]
        except IbanError as exc:
            raise PayError(str(exc)) from exc
        evt = PaymentValidated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def approve(self, *, approver: str, correlation_id: str) -> PaymentApproved:
        if self.state != InstructionState.VALIDATED:
            raise PayError("only a VALIDATED instruction can be approved")
        if not approver:
            raise PayError("approver is required")
        evt = PaymentApproved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approver=approver,
        )
        self.apply(evt)
        return evt

    def propose_settlement(
        self, *, runbook_id: str, correlation_id: str
    ) -> PaymentSettlementProposed:
        """Approved instruction -> PROPOSE settlement. Never moves money here."""
        if self.state != InstructionState.APPROVED:
            raise PayError(
                "settlement can only be proposed for an APPROVED instruction"
            )
        evt = PaymentSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_settled(
        self, *, settlement_reference: str, correlation_id: str
    ) -> PaymentSettled:
        if self.state != InstructionState.SETTLEMENT_PROPOSED:
            raise PayError("only a proposed instruction can be marked settled")
        if not settlement_reference:
            raise PayError("settlement_reference is required")
        evt = PaymentSettled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            settlement_reference=settlement_reference,
        )
        self.apply(evt)
        return evt

    def return_payment(
        self, *, reason_code: str, reason: str = "", correlation_id: str
    ) -> PaymentReturned:
        if self.state != InstructionState.SETTLED:
            raise PayError("only a SETTLED instruction can be returned")
        if not reason_code:
            raise PayError("reason_code is required (ISO 20022 return reason)")
        evt = PaymentReturned(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason_code=reason_code,
            reason=reason,
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> PaymentCancelled:
        if self.state in (
            InstructionState.SETTLED,
            InstructionState.RETURNED,
            InstructionState.CANCELLED,
            InstructionState.SETTLEMENT_PROPOSED,
        ):
            raise PayError(f"cannot cancel from {self.state.value}")
        evt = PaymentCancelled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason=reason,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PayError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PaymentInitiated(self, e: PaymentInitiated) -> None:
        self.state = InstructionState.DRAFT
        self.debtor = Party.from_dict(e.debtor)
        self.creditor = Party.from_dict(e.creditor)
        self.amount = Money.from_dict(e.amount)
        self.rail = e.rail
        self.end_to_end_id = e.end_to_end_id
        self.remittance_info = e.remittance_info

    def _apply_PaymentValidated(self, e: PaymentValidated) -> None:
        self.state = InstructionState.VALIDATED

    def _apply_PaymentApproved(self, e: PaymentApproved) -> None:
        self.state = InstructionState.APPROVED
        self.approver = e.approver

    def _apply_PaymentSettlementProposed(self, e: PaymentSettlementProposed) -> None:
        self.state = InstructionState.SETTLEMENT_PROPOSED

    def _apply_PaymentSettled(self, e: PaymentSettled) -> None:
        self.state = InstructionState.SETTLED
        self.settlement_reference = e.settlement_reference

    def _apply_PaymentReturned(self, e: PaymentReturned) -> None:
        self.state = InstructionState.RETURNED
        self.reason_code = e.reason_code

    def _apply_PaymentCancelled(self, e: PaymentCancelled) -> None:
        self.state = InstructionState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "instructionId": self.aggregate_id,
            "state": self.state.value,
            "debtor": self.debtor.to_dict() if self.debtor else None,
            "creditor": self.creditor.to_dict() if self.creditor else None,
            "amount": self.amount.to_dict() if self.amount else None,
            "rail": self.rail,
            "endToEndId": self.end_to_end_id,
            "remittanceInfo": self.remittance_info,
            "approver": self.approver,
            "settlementReference": self.settlement_reference,
            "reasonCode": self.reason_code,
            "version": self.version,
        }


# --------------------------------------------------------------------------- PaymentBatch


@dataclass
class PaymentBatch:
    aggregate_id: str
    state: BatchState = BatchState.OPEN
    name: str = ""
    currency: str = ""
    instruction_ids: List[str] = field(default_factory=list)
    control_total: Optional[Money] = None
    count: int = 0
    submission_reference: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[PaymentBatch, BatchOpened]":
        if not name:
            raise PayError("batch name is required")
        try:
            Money.zero(currency)  # currency guard
        except Exception as exc:
            raise PayError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = BatchOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            currency=currency.upper(),
            name=name,
        )
        b = cls(aggregate_id=agg_id)
        b.apply(evt)
        return b, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "PaymentBatch":
        b = cls(aggregate_id=aggregate_id)
        for e in events:
            b.apply(e)
        return b

    def add_instruction(
        self, *, instruction_id: str, amount: Money, correlation_id: str
    ) -> InstructionAdded:
        if self.state != BatchState.OPEN:
            raise PayError("instructions can only be added to an OPEN batch")
        if not instruction_id:
            raise PayError("instruction_id is required")
        if instruction_id in self.instruction_ids:
            raise PayError("instruction already in batch")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise PayError("amount currency must match the batch currency")
        if not amount.is_positive:
            raise PayError("amount must be positive")
        evt = InstructionAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            instruction_id=instruction_id,
            amount=amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def seal(self, *, correlation_id: str) -> BatchSealed:
        if self.state != BatchState.OPEN:
            raise PayError("only an OPEN batch can be sealed")
        if not self.instruction_ids:
            raise PayError("cannot seal an empty batch")
        evt = BatchSealed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            count=self.count,
            control_total=self.control_total.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def propose_submission(
        self, *, runbook_id: str, correlation_id: str
    ) -> BatchSubmissionProposed:
        """Sealed batch -> PROPOSE submission. Never submits to a rail here."""
        if self.state != BatchState.SEALED:
            raise PayError("submission can only be proposed for a SEALED batch")
        evt = BatchSubmissionProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_submitted(
        self, *, submission_reference: str, correlation_id: str
    ) -> BatchSubmitted:
        if self.state != BatchState.SUBMISSION_PROPOSED:
            raise PayError("only a proposed batch can be marked submitted")
        if not submission_reference:
            raise PayError("submission_reference is required")
        evt = BatchSubmitted(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            submission_reference=submission_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PayError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_BatchOpened(self, e: BatchOpened) -> None:
        self.state = BatchState.OPEN
        self.name = e.name
        self.currency = e.currency
        self.control_total = Money.zero(e.currency)
        self.count = 0

    def _apply_InstructionAdded(self, e: InstructionAdded) -> None:
        self.instruction_ids.append(e.instruction_id)
        self.control_total = self.control_total.add(  # type: ignore[union-attr]
            Money.from_dict(e.amount)
        )
        self.count += 1

    def _apply_BatchSealed(self, e: BatchSealed) -> None:
        self.state = BatchState.SEALED

    def _apply_BatchSubmissionProposed(self, e: BatchSubmissionProposed) -> None:
        self.state = BatchState.SUBMISSION_PROPOSED

    def _apply_BatchSubmitted(self, e: BatchSubmitted) -> None:
        self.state = BatchState.SUBMITTED
        self.submission_reference = e.submission_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "batchId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "instructionIds": list(self.instruction_ids),
            "count": self.count,
            "controlTotal": (
                self.control_total.to_dict() if self.control_total else None
            ),
            "submissionReference": self.submission_reference,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Mandate


@dataclass
class Mandate:
    aggregate_id: str
    state: MandateState = MandateState.ACTIVE
    mandate_reference: str = ""
    debtor: Optional[Party] = None
    creditor_id: str = ""
    scheme: str = "CORE"
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        mandate_reference: str,
        debtor: Party,
        creditor_id: str,
        scheme: str = "CORE",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Mandate, MandateCreated]":
        if not mandate_reference:
            raise PayError("mandate_reference is required")
        if not isinstance(debtor, Party):
            raise PayError("debtor must be a validated Party")
        if not creditor_id:
            raise PayError("creditor_id is required")
        if scheme not in ("CORE", "B2B"):
            raise PayError("scheme must be CORE or B2B")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = MandateCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            mandate_reference=mandate_reference,
            debtor=debtor.to_dict(),
            creditor_id=creditor_id,
            scheme=scheme,
        )
        m = cls(aggregate_id=agg_id)
        m.apply(evt)
        return m, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Mandate":
        m = cls(aggregate_id=aggregate_id)
        for e in events:
            m.apply(e)
        return m

    def suspend(self, *, reason: str, correlation_id: str) -> MandateSuspended:
        if self.state != MandateState.ACTIVE:
            raise PayError("only an ACTIVE mandate can be suspended")
        evt = MandateSuspended(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason=reason,
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> MandateReactivated:
        if self.state != MandateState.SUSPENDED:
            raise PayError("only a SUSPENDED mandate can be reactivated")
        evt = MandateReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def revoke(self, *, reason: str, correlation_id: str) -> MandateRevoked:
        if self.state == MandateState.REVOKED:
            raise PayError("mandate is already revoked")
        evt = MandateRevoked(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason=reason,
        )
        self.apply(evt)
        return evt

    def propose_collection(
        self, amount: Money, *, runbook_id: str, correlation_id: str
    ) -> CollectionProposed:
        """PROPOSE a direct-debit collection. Never pulls funds here."""
        if self.state != MandateState.ACTIVE:
            raise PayError("collection can only be proposed against an ACTIVE mandate")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise PayError("amount must be a positive Money")
        evt = CollectionProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            amount=amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PayError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_MandateCreated(self, e: MandateCreated) -> None:
        self.state = MandateState.ACTIVE
        self.mandate_reference = e.mandate_reference
        self.debtor = Party.from_dict(e.debtor)
        self.creditor_id = e.creditor_id
        self.scheme = e.scheme

    def _apply_MandateSuspended(self, e: MandateSuspended) -> None:
        self.state = MandateState.SUSPENDED

    def _apply_MandateReactivated(self, e: MandateReactivated) -> None:
        self.state = MandateState.ACTIVE

    def _apply_MandateRevoked(self, e: MandateRevoked) -> None:
        self.state = MandateState.REVOKED

    def _apply_CollectionProposed(self, e: CollectionProposed) -> None:
        # proposing a collection does not change mandate lifecycle state
        pass

    def snapshot(self) -> Dict[str, Any]:
        return {
            "mandateId": self.aggregate_id,
            "state": self.state.value,
            "mandateReference": self.mandate_reference,
            "debtor": self.debtor.to_dict() if self.debtor else None,
            "creditorId": self.creditor_id,
            "scheme": self.scheme,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
