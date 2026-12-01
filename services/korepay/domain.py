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
import hashlib
import json
import os
import sys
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


# ---------------------------------------------------------------------------
# payment-truth contract (PY-ADOPT) — delegates to the canonical
# services/shared/payment_truth.py when importable (copied flat into the
# service image), with a local equivalent fallback for dev/test layouts.
# Rules: the beneficiary destination is immutable once the instruction
# exists; a settled/credited/finalised outcome needs a durable decision;
# transport/rail/posting/credit are separate facts; payment id + instruction
# hash dedup makes retries and failover safe.
# ---------------------------------------------------------------------------
try:  # shared module copied flat into the image (services/shared/*.py -> /app)
    import payment_truth as _ptshared  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - dev checkout layout
    _ptshared = None
    _shared_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "shared")
    )
    if os.path.isfile(os.path.join(_shared_dir, "payment_truth.py")):
        if _shared_dir not in sys.path:
            sys.path.insert(0, _shared_dir)
        try:
            import payment_truth as _ptshared  # type: ignore[import-not-found,no-redef]
        except ImportError:
            _ptshared = None

PT_FAIL_CLOSED = "fail_closed"
PT_ACCEPT_FOR_PURPOSE = "accept_for_purpose"
_PT_DECISION_VERDICTS = {PT_FAIL_CLOSED, PT_ACCEPT_FOR_PURPOSE}


def _pt_canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def pt_instruction_hash(payload: Any) -> str:
    """SHA-256 over the canonical instruction — the dedup anchor for retries."""
    if _ptshared is not None:
        body = payload if isinstance(payload, Mapping) else {"payload": payload}
        return _ptshared.instruction_digest(body)
    return hashlib.sha256(_pt_canon(payload).encode("utf-8")).hexdigest()


def pt_beneficiary_fingerprint(destination: Mapping[str, Any]) -> str:
    """Fingerprint of the beneficiary-destination fields of an instruction."""
    fields = {
        k: destination.get(k)
        for k in ("name", "iban", "bic", "account", "accountId", "address", "koreId")
        if destination.get(k) is not None
    }
    return pt_instruction_hash({"beneficiaryDestination": fields})


def pt_assert_beneficiary_unchanged(
    authenticated_fingerprint: str, current_fingerprint: str, *, subject: str
) -> None:
    """Reject beneficiary-destination drift after instruction authentication."""
    if (
        authenticated_fingerprint
        and current_fingerprint
        and authenticated_fingerprint != current_fingerprint
    ):
        raise PayError(
            f"beneficiary destination mutated after authentication for {subject}; "
            "identity must be preserved across retries and alternate routes"
        )


def pt_require_durable_decision(
    decision: Any, *, context: str
) -> Dict[str, Any]:
    """Validate a durable decision required to mark settled/submitted/finalised.

    Returns the normalised record. ``fail_closed`` raises — the payment must
    NOT be marked and reconciliation continues. Anything ambiguous raises.
    """
    if not isinstance(decision, Mapping):
        raise PayError(
            f"{context}: a durable decision record is required before a "
            "settled/credited/finalised outcome may be recorded"
        )
    verdict = str(
        decision.get("verdict") or decision.get("decision") or ""
    ).strip()
    if _ptshared is not None:
        # Delegate field enforcement to the canonical shared contract. It
        # accepts both vocabularies: verdict/rule/evidence/nextAction (local)
        # and decision/rule_id/evidence_ref/next_authorised_action (shared).
        def _pick(*names: str) -> str:
            for name in names:
                value = str(decision.get(name) or "").strip()
                if value:
                    return value
            return ""

        try:
            rec = _ptshared.OutcomeDecisionLog().record(
                decision=verdict,
                scope=_pick("scope"),
                rule_id=_pick("rule", "rule_id"),
                rule_version=_pick("ruleVersion", "rule_version") or "1",
                decider=_pick("decider"),
                next_authorised_action=_pick(
                    "nextAction", "next_authorised_action"
                ),
                evidence_ref=_pick("evidence", "evidence_ref"),
            )
        except _ptshared.PaymentTruthError as exc:
            raise PayError(f"{context}: {exc} — ambiguous outcomes fail closed") from exc
        if rec.decision == PT_FAIL_CLOSED:
            raise PayError(
                f"{context}: durable decision is fail_closed — refusing to mark "
                "this outcome; continue reconciliation"
            )
        return {
            "verdict": rec.decision,
            "scope": rec.scope,
            "rule": rec.rule_id,
            "evidence": rec.evidence_ref,
            "decider": rec.decider,
            "nextAction": rec.next_authorised_action,
            "decisionId": rec.decision_id,
        }
    if verdict == PT_FAIL_CLOSED:
        raise PayError(
            f"{context}: durable decision is fail_closed — refusing to mark "
            "this outcome; continue reconciliation"
        )
    if verdict != PT_ACCEPT_FOR_PURPOSE:
        raise PayError(
            f"{context}: decision verdict must be one of "
            "fail_closed|accept_for_purpose — ambiguous outcomes fail closed"
        )
    out: Dict[str, Any] = {"verdict": verdict}
    missing = []
    for key in ("scope", "rule", "evidence", "decider", "nextAction"):
        value = str(decision.get(key) or "").strip()
        if not value:
            missing.append(key)
        else:
            out[key] = value
    if missing:
        raise PayError(
            f"{context}: accept_for_purpose decision missing "
            f"{', '.join(missing)} — ambiguous outcomes fail closed"
        )
    return out


def pt_outcome_facts(payment: "PaymentInstruction") -> Dict[str, Any]:
    """Transport/rail/posting/credit as separate facts.

    This service never transmits, so transport is NOT_PERFORMED and
    beneficiary credit is NEVER inferred from the internal settled state —
    it is only reported when counterparty evidence was attached to the
    durable decision.
    """
    settled = payment.state == InstructionState.SETTLED
    decision = payment.settlement_decision or {}
    evidence = str(decision.get("evidence") or "")
    return {
        "instruction": {"status": payment.state.value},
        "transport": {"status": "NOT_PERFORMED_BY_THIS_SERVICE"},
        "rail": {
            "status": "SETTLEMENT_PROPOSED" if not settled else "SETTLED_RECORDED",
            "rail": payment.rail,
        },
        "posting": {
            "status": "RECORDED" if settled else "NOT_EVIDENCED",
            "settlementReference": payment.settlement_reference or None,
        },
        "credit": {
            # A credit is a statement BY the beneficiary bank. An internal
            # settled mark is not that statement and is never converted.
            "status": "EVIDENCED" if evidence else "NOT_EVIDENCED",
            "evidence": evidence or None,
        },
    }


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
    instruction_hash: str = ""
    beneficiary_fingerprint: str = ""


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
    decision: Dict[str, Any] = field(default_factory=dict)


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
    decision: Dict[str, Any] = field(default_factory=dict)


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
    instruction_hash: str = ""
    beneficiary_fingerprint: str = ""
    settlement_decision: Dict[str, Any] = field(default_factory=dict)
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
        beneficiary_fp = pt_beneficiary_fingerprint(creditor.to_dict())
        evt = PaymentInitiated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            debtor=debtor.to_dict(),
            creditor=creditor.to_dict(),
            amount=amount.to_dict(),
            rail=rail,
            end_to_end_id=end_to_end_id or agg_id,
            remittance_info=remittance_info,
            instruction_hash=pt_instruction_hash(
                {
                    "debtor": debtor.to_dict(),
                    "creditor": creditor.to_dict(),
                    "amount": amount.to_dict(),
                    "rail": rail,
                    "endToEndId": end_to_end_id or agg_id,
                    "remittanceInfo": remittance_info,
                }
            ),
            beneficiary_fingerprint=beneficiary_fp,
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
        # The destination authenticated at initiation is the only destination a
        # proposal may carry — a tampered stream fails closed here.
        pt_assert_beneficiary_unchanged(
            self.beneficiary_fingerprint,
            pt_beneficiary_fingerprint(
                self.creditor.to_dict() if self.creditor else {}
            ),
            subject=self.aggregate_id,
        )
        evt = PaymentSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_settled(
        self,
        *,
        settlement_reference: str,
        decision: Mapping[str, Any],
        correlation_id: str,
    ) -> PaymentSettled:
        """Mark a proposed instruction settled.

        Requires a durable decision (accept_for_purpose with
        scope/rule/evidence/decider/nextAction). A fail_closed or ambiguous
        decision raises — reconciliation continues instead. The settled mark
        records the settlement reference and the decision; it is an internal
        record and is NEVER a beneficiary credit.
        """
        if self.state != InstructionState.SETTLEMENT_PROPOSED:
            raise PayError("only a proposed instruction can be marked settled")
        if not settlement_reference:
            raise PayError("settlement_reference is required")
        durable = pt_require_durable_decision(
            decision, context="payment.mark_settled"
        )
        pt_assert_beneficiary_unchanged(
            self.beneficiary_fingerprint,
            pt_beneficiary_fingerprint(
                self.creditor.to_dict() if self.creditor else {}
            ),
            subject=self.aggregate_id,
        )
        evt = PaymentSettled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            settlement_reference=settlement_reference,
            decision=durable,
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
        self.instruction_hash = e.instruction_hash or pt_instruction_hash(
            {
                "debtor": e.debtor,
                "creditor": e.creditor,
                "amount": e.amount,
                "rail": e.rail,
                "endToEndId": e.end_to_end_id,
                "remittanceInfo": e.remittance_info,
            }
        )
        self.beneficiary_fingerprint = (
            e.beneficiary_fingerprint
            or pt_beneficiary_fingerprint(e.creditor)
        )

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
        self.settlement_decision = dict(e.decision or {})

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
            "settlementDecision": self.settlement_decision or None,
            "instructionHash": self.instruction_hash or None,
            "beneficiaryFingerprint": self.beneficiary_fingerprint or None,
            "outcomeFacts": pt_outcome_facts(self),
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
    submission_decision: Dict[str, Any] = field(default_factory=dict)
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
        self,
        *,
        submission_reference: str,
        decision: Mapping[str, Any],
        correlation_id: str,
    ) -> BatchSubmitted:
        """Mark a proposed batch submitted.

        Requires a durable decision — submission to a rail is a recorded
        fact only when decided with scope/rule/evidence/decider/nextAction.
        The rail's own acceptance remains a separate fact.
        """
        if self.state != BatchState.SUBMISSION_PROPOSED:
            raise PayError("only a proposed batch can be marked submitted")
        if not submission_reference:
            raise PayError("submission_reference is required")
        durable = pt_require_durable_decision(
            decision, context="batch.mark_submitted"
        )
        evt = BatchSubmitted(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            submission_reference=submission_reference,
            decision=durable,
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
        self.submission_decision = dict(e.decision or {})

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
            "submissionDecision": self.submission_decision or None,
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
