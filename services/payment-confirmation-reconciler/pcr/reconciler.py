"""Core reconciliation engine — pure and unit-testable.

Given the pending payments and the evidence source, it classifies each payment as
CONFIRMED (real evidence captured), PENDING (still within the ACK window), or
UNCONFIRMED (past the window with no evidence → likely dropped by the bank → escalate).
It NEVER fabricates evidence and NEVER moves money.
"""

from __future__ import annotations

from typing import Callable, List, Optional

from .config import Settings
from .models import (
    ConfirmationEvidence,
    ConfirmationStatus,
    PendingPayment,
    ReconcileResult,
    RequestOutcome,
    RequestType,
)
from .security import lick_sign
from .sources import Sources


def is_same_bank_book_transfer(payment: PendingPayment) -> bool:
    """True when sender and beneficiary institution are the same — an intra-
    institution book transfer. No external rail message exists for such a
    movement, so gpi/MT910-style network evidence can never arrive for it."""
    sender = (payment.sender_bic or "").strip().upper()
    beneficiary = (payment.beneficiary_bic or "").strip().upper()
    return bool(sender) and sender == beneficiary


def classify(
    payment: PendingPayment,
    evidence: Optional[ConfirmationEvidence],
    *,
    escalate_after_minutes: int,
) -> ConfirmationStatus:
    """Decide the honest status of one payment. No fabrication."""
    if evidence is not None and evidence.bank_reference:
        return ConfirmationStatus.CONFIRMED
    # Owner-approved rule (2026-12-06): for a same-bank route the internal
    # ledger posting is the authoritative destination-booking evidence — both
    # legs book in the same institution's ledger. Until the posting exists the
    # leg is genuinely incomplete and the payment remains pending/escalating.
    if is_same_bank_book_transfer(payment) and payment.gl_posted:
        return ConfirmationStatus.CONFIRMED
    age = payment.age_minutes
    if age is not None and age >= escalate_after_minutes:
        return ConfirmationStatus.UNCONFIRMED
    return ConfirmationStatus.PENDING


def build_outcome(
    payment: PendingPayment,
    status: ConfirmationStatus,
    *,
    correlation_id: str,
    evidence: Optional[ConfirmationEvidence],
    lick_key: Optional[str],
    detail: Optional[str] = None,
) -> RequestOutcome:
    data = {
        "trn": payment.trn,
        "koreId": payment.kore_id,
        "beneficiaryBic": payment.beneficiary_bic,
        "amount": payment.amount,
        "currency": payment.currency,
        "ageMinutes": payment.age_minutes,
        "sourceQueue": payment.source,
    }
    data = {k: v for k, v in data.items() if v is not None}
    internal_posting = (
        evidence is None
        and status == ConfirmationStatus.CONFIRMED
        and is_same_bank_book_transfer(payment)
        and payment.gl_posted
    )
    if internal_posting:
        data["glPosted"] = True
        if payment.posted_at:
            data["postedAt"] = payment.posted_at
        if payment.settlement_reference:
            data["settlementReference"] = payment.settlement_reference
        detail = detail or (
            "Same-bank book transfer confirmed by internal ledger posting "
            "(owner-approved rule 2026-12-06); no external rail message exists "
            "for an intra-institution movement."
        )
    outcome = RequestOutcome(
        request_type=RequestType.CONFIRMATION,
        uetr=payment.uetr,
        status=status,
        correlation_id=correlation_id,
        detail=detail,
        bank_reference=(
            None
            if internal_posting
            else (evidence.bank_reference if evidence else None)
        ),
        evidence_source=(
            "INTERNAL_LEDGER_POSTING"
            if internal_posting
            else (evidence.source if evidence else None)
        ),
        canonical_evidence_class=(
            "destination_posting"
            if internal_posting
            else (evidence.evidence_class if evidence else None)
        ),
        data=data,
    )
    signature = lick_sign(outcome.to_dict(), key=lick_key)
    if signature is None:
        return outcome
    return RequestOutcome(
        request_type=outcome.request_type,
        uetr=outcome.uetr,
        status=outcome.status,
        correlation_id=outcome.correlation_id,
        detail=outcome.detail,
        bank_reference=outcome.bank_reference,
        evidence_source=outcome.evidence_source,
        canonical_evidence_class=outcome.canonical_evidence_class,
        data=outcome.data,
        lick_signature=signature,
        timestamp=outcome.timestamp,
    )


def reconcile(
    sources: Sources,
    settings: Settings,
    *,
    correlation_id: str,
    on_escalate: Optional[Callable[[RequestOutcome], None]] = None,
    on_confirmed: Optional[Callable[[RequestOutcome], None]] = None,
) -> ReconcileResult:
    """Sweep pending payments and classify each. Escalates likely-dropped ones.

    This is OBSERVE-safe: it only reads and reports. Outbound (re)transmission in
    ACTIVE mode is handled by the caller via ``transmit`` using these outcomes.
    """
    result = ReconcileResult()
    pending = sources.get_pending_payments(
        settings.max_batch,
        correlation_id=correlation_id,
        causation_id=correlation_id,
    )
    result.scanned = len(pending)
    for payment in pending:
        evidence = sources.get_evidence(
            payment.uetr,
            correlation_id=correlation_id,
            causation_id=payment.uetr,
        )
        status = classify(
            payment, evidence, escalate_after_minutes=settings.escalate_after_minutes
        )
        outcome = build_outcome(
            payment,
            status,
            correlation_id=correlation_id,
            evidence=evidence,
            lick_key=settings.lick_key,
        )
        result.outcomes.append(outcome)
        if status == ConfirmationStatus.CONFIRMED:
            result.confirmed += 1
            if on_confirmed:
                on_confirmed(outcome)
        elif status == ConfirmationStatus.UNCONFIRMED:
            result.escalated += 1
            if on_escalate:
                on_escalate(outcome)
        else:
            result.pending += 1
    return result


def resolve_confirmation_request(
    uetr: str,
    sources: Sources,
    settings: Settings,
    *,
    correlation_id: str,
) -> RequestOutcome:
    """Answer a bank's CONFIRMATION request for a single UETR. Honest / fail-closed.

    Returns CONFIRMED only when real evidence exists; otherwise PENDING/UNCONFIRMED/
    NOT_FOUND. Never fabricates a bank reference.
    """
    evidence = sources.get_evidence(
        uetr, correlation_id=correlation_id, causation_id=uetr
    )
    if evidence is not None and evidence.bank_reference:
        return build_outcome(
            PendingPayment(uetr=uetr),
            ConfirmationStatus.CONFIRMED,
            correlation_id=correlation_id,
            evidence=evidence,
            lick_key=settings.lick_key,
        )
    # No evidence: is it a known pending payment, or unknown entirely?
    known: List[PendingPayment] = [
        p
        for p in sources.get_pending_payments(
            settings.max_batch,
            correlation_id=correlation_id,
            causation_id=uetr,
        )
        if p.uetr == uetr
    ]
    if known:
        status = classify(
            known[0], None, escalate_after_minutes=settings.escalate_after_minutes
        )
        return build_outcome(
            known[0],
            status,
            correlation_id=correlation_id,
            evidence=None,
            lick_key=settings.lick_key,
            detail="No bank confirmation captured yet; queued for reconciliation.",
        )
    return build_outcome(
        PendingPayment(uetr=uetr),
        ConfirmationStatus.NOT_FOUND,
        correlation_id=correlation_id,
        evidence=None,
        lick_key=settings.lick_key,
        detail="No transaction with this UETR is known to the reconciler.",
    )
