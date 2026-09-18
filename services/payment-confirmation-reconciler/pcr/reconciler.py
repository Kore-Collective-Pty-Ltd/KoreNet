"""Core reconciliation engine — pure and unit-testable.

Given the pending payments and the evidence source, it classifies each payment as
CONFIRMED (real bank evidence captured), SELF_ASSERTED (the only reference we hold is
one we wrote ourselves), PENDING (still within the ACK window), or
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


def classify(
    payment: PendingPayment,
    evidence: Optional[ConfirmationEvidence],
    *,
    escalate_after_minutes: int,
) -> ConfirmationStatus:
    """Decide the honest status of one payment. No fabrication."""
    if evidence is not None and evidence.bank_reference:
        if not evidence.bank_sourced:
            return ConfirmationStatus.SELF_ASSERTED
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
        "senderBic": payment.sender_bic,
        "amount": payment.amount,
        "currency": payment.currency,
        "ageMinutes": payment.age_minutes,
        "sourceQueue": payment.source,
    }
    data = {k: v for k, v in data.items() if v is not None}
    outcome = RequestOutcome(
        request_type=RequestType.CONFIRMATION,
        uetr=payment.uetr,
        status=status,
        correlation_id=correlation_id,
        detail=detail,
        bank_reference=evidence.bank_reference if evidence else None,
        evidence_source=evidence.source if evidence else None,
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
        elif status == ConfirmationStatus.SELF_ASSERTED:
            result.self_asserted += 1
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
            (
                ConfirmationStatus.CONFIRMED
                if evidence.bank_sourced
                else ConfirmationStatus.SELF_ASSERTED
            ),
            correlation_id=correlation_id,
            evidence=evidence,
            lick_key=settings.lick_key,
            detail=(
                None
                if evidence.bank_sourced
                else "reference is our own record, not a bank confirmation"
            ),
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
