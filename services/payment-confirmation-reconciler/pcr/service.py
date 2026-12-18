"""Shared async service layer: request dispatch, active-mode transmit, reconcile cycle.

Used by the webhook (pcr.app), the Service Bus consumer (pcr.consumer), and the
background loop (pcr.loop) so all three entry points behave identically. Fully
implemented — no stubs. Fail-closed throughout; never fabricates a bank reference.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

from .config import Settings
from .decision_log import record_verdict_decision
from .events import emit_error, emit_event
from .models import ConfirmationStatus, ReconcileResult, RequestOutcome, RequestType
from .reconciler import reconcile, resolve_confirmation_request
from .security import lick_sign, lick_sign_timestamped
from .sources import Sources, query_credit_line, query_m1_tokens
from .transmit import (
    TransmitNotConfirmed,
    TransmitUnavailable,
    transmit_mt199_confirmation,
    transmit_pacs028_status_request,
)

logger = logging.getLogger("pcr.service")

_BIC_PATTERN = re.compile(r"^[A-Z0-9]{6}[A-Z2-9][A-NP-Z0-9](?:[A-Z0-9]{3})?$")


def _valid_uetr(value: str) -> bool:
    try:
        return str(UUID(value)) == value.lower()
    except (ValueError, AttributeError):
        return False


async def _maybe_transmit_confirmation(
    *,
    uetr: str,
    receiver_bic: Optional[str],
    correlation_id: str,
    settings: Settings,
) -> Dict[str, Any]:
    """In ACTIVE mode with a live gateway, (re)transmit an MT199 confirmation.

    Returns a dict describing the transmit outcome. Never raises: transmit failures
    are captured and routed to the error topic so the caller can still return an
    honest status to the bank.
    """
    if not settings.is_active:
        return {"transmit": "skipped", "reason": "observe mode"}
    if not receiver_bic:
        return {"transmit": "skipped", "reason": "no receiver BIC"}
    purpose = "PAYMENT_CONFIRMATION"
    sig, lick_timestamp = lick_sign_timestamped(
        {
            "uetr": uetr,
            "correlationId": correlation_id,
            "purpose": purpose,
        },
        key=settings.lick_key,
    )
    try:
        result = await transmit_mt199_confirmation(
            receiver_bic=receiver_bic,
            uetr=uetr,
            correlation_id=correlation_id,
            payload={"uetr": uetr, "purpose": purpose},
            lick_signature=sig or "",
            lick_timestamp=lick_timestamp,
            settings=settings,
        )
        emit_event(
            settings,
            event_type="ConfirmationTransmitted",
            correlation_id=correlation_id,
            payload={"uetr": uetr, "receiverBic": receiver_bic, **result},
        )
        return {"transmit": "confirmed", **result}
    except TransmitUnavailable as exc:
        emit_error(
            settings,
            code="TRANSMIT_UNAVAILABLE",
            message=str(exc),
            correlation_id=correlation_id,
            severity="MEDIUM",
        )
        return {"transmit": "unavailable", "reason": str(exc)}
    except TransmitNotConfirmed as exc:
        emit_error(
            settings,
            code="TRANSMIT_NOT_CONFIRMED",
            message=str(exc),
            correlation_id=correlation_id,
        )
        return {"transmit": "failed", "reason": str(exc)}


async def _request_bank_ack(
    *,
    uetr: str,
    receiver_bic: Optional[str],
    correlation_id: str,
    settings: Settings,
) -> Dict[str, Any]:
    """In ACTIVE mode with a live gateway, send a status-request nudge to the
    receiver bank for a payment we have not been able to confirm.

    This is the outbound half of escalation: rather than only recording that a
    confirmation is missing, we actively ask the bank to acknowledge the payment.
    The message format is chosen per receiver via ``settings.ack_format_for``: an
    MT199 REQUEST_ACKNOWLEDGMENT on FIN corridors, or an ISO 20022 pacs.028
    FIToFIPaymentStatusRequest on MX corridors (SEPA, TARGET2/T2, CBPR+). Both are
    NON-VALUE-BEARING. Fail-closed and never raises — without a live SWIFT gateway
    it returns "unavailable" and transmits nothing.
    """
    if not settings.is_active:
        return {"transmit": "skipped", "reason": "observe mode"}
    if not receiver_bic:
        return {"transmit": "skipped", "reason": "no receiver BIC"}
    fmt = settings.ack_format_for(receiver_bic)
    purpose = "PAYMENT_STATUS_REQUEST" if fmt == "pacs028" else "REQUEST_ACKNOWLEDGMENT"
    sig, lick_timestamp = lick_sign_timestamped(
        {
            "uetr": uetr,
            "correlationId": correlation_id,
            "purpose": purpose,
        },
        key=settings.lick_key,
    )
    try:
        if fmt == "pacs028":
            result = await transmit_pacs028_status_request(
                receiver_bic=receiver_bic,
                uetr=uetr,
                correlation_id=correlation_id,
                payload={"uetr": uetr, "purpose": purpose},
                lick_signature=sig or "",
                lick_timestamp=lick_timestamp,
                settings=settings,
            )
        else:
            result = await transmit_mt199_confirmation(
                receiver_bic=receiver_bic,
                uetr=uetr,
                correlation_id=correlation_id,
                payload={"uetr": uetr, "purpose": purpose},
                lick_signature=sig or "",
                lick_timestamp=lick_timestamp,
                settings=settings,
                purpose=purpose,
            )
        emit_event(
            settings,
            event_type="BankAckRequested",
            correlation_id=correlation_id,
            payload={
                "uetr": uetr,
                "receiverBic": receiver_bic,
                "messageFormat": fmt,
                "purpose": purpose,
                **result,
            },
        )
        return {"transmit": "requested", "messageFormat": fmt, **result}
    except TransmitUnavailable as exc:
        emit_error(
            settings,
            code="ACK_REQUEST_UNAVAILABLE",
            message=str(exc),
            correlation_id=correlation_id,
            severity="MEDIUM",
        )
        return {"transmit": "unavailable", "reason": str(exc)}
    except TransmitNotConfirmed as exc:
        emit_error(
            settings,
            code="ACK_REQUEST_NOT_SENT",
            message=str(exc),
            correlation_id=correlation_id,
        )
        return {"transmit": "failed", "reason": str(exc)}


async def request_historical_pacs028(
    *,
    bank_bics: List[str],
    max_batch: int,
    correlation_id: str,
    sources: Sources,
    settings: Settings,
) -> Dict[str, Any]:
    """Send bounded pacs.028 nudges for historical, unconfirmed target payments."""
    normalized = sorted({bic.strip().upper() for bic in bank_bics if bic.strip()})
    invalid = [bic for bic in normalized if not _BIC_PATTERN.fullmatch(bic)]
    if invalid:
        raise ValueError(f"invalid BICs: {', '.join(invalid)}")
    if (
        not settings.is_active
        or not settings.transmit_configured
        or not settings.lick_key
    ):
        raise TransmitUnavailable(
            "historical pacs.028 requires ACTIVE mode, SWIFT gateway, sender BIC, and LICK key"
        )
    limit = min(max(1, max_batch), settings.max_batch, settings.escalate_max_per_cycle)
    payments = sources.get_historical_unconfirmed_payments(
        normalized, limit, correlation_id=correlation_id
    )
    receipts: List[Dict[str, Any]] = []
    skipped_confirmed = 0
    skipped_invalid_uetr = 0
    for payment in payments:
        if not _valid_uetr(payment.uetr):
            skipped_invalid_uetr += 1
            emit_error(
                settings,
                code="HISTORICAL_PACS028_INVALID_UETR",
                message=f"historical payment has invalid UETR: {payment.uetr}",
                correlation_id=correlation_id,
                category="payment",
            )
            continue
        evidence = sources.get_evidence(payment.uetr, correlation_id=correlation_id)
        if evidence is not None:
            skipped_confirmed += 1
            continue
        purpose = "PAYMENT_STATUS_REQUEST"
        signature, lick_timestamp = lick_sign_timestamped(
            {
                "uetr": payment.uetr,
                "correlationId": correlation_id,
                "purpose": purpose,
            },
            key=settings.lick_key,
        )
        result = await transmit_pacs028_status_request(
            receiver_bic=payment.beneficiary_bic or "",
            uetr=payment.uetr,
            correlation_id=correlation_id,
            payload={"uetr": payment.uetr, "purpose": purpose},
            lick_signature=signature or "",
            lick_timestamp=lick_timestamp,
            settings=settings,
        )
        receipt = {
            "uetr": payment.uetr,
            "receiverBic": payment.beneficiary_bic,
            "source": payment.source,
            **result,
        }
        receipts.append(receipt)
        emit_event(
            settings,
            event_type="HistoricalPacs028Transmitted",
            correlation_id=correlation_id,
            payload=receipt,
        )
    return {
        "selected": len(payments),
        "skippedConfirmed": skipped_confirmed,
        "skippedInvalidUetr": skipped_invalid_uetr,
        "transmitted": len(receipts),
        "receipts": receipts,
    }


async def handle_request(
    *,
    request_type: RequestType,
    uetr: str,
    requesting_bic: Optional[str],
    correlation_id: str,
    sources: Sources,
    settings: Settings,
) -> RequestOutcome:
    """Dispatch a bank request (confirmation / credit line / M1 tokens). Fail-closed."""
    if request_type == RequestType.CONFIRMATION:
        outcome = resolve_confirmation_request(
            uetr, sources, settings, correlation_id=correlation_id
        )
        # If not yet confirmed, ACTIVE mode (re)transmits our confirmation to the
        # requesting bank so it actually receives it.
        if outcome.status != ConfirmationStatus.CONFIRMED and settings.is_active:
            transmit = await _maybe_transmit_confirmation(
                uetr=uetr,
                receiver_bic=requesting_bic,
                correlation_id=correlation_id,
                settings=settings,
            )
            data = dict(outcome.data)
            data["transmit"] = transmit
            outcome = RequestOutcome(
                request_type=outcome.request_type,
                uetr=outcome.uetr,
                status=outcome.status,
                correlation_id=outcome.correlation_id,
                detail=outcome.detail,
                bank_reference=outcome.bank_reference,
                evidence_source=outcome.evidence_source,
                canonical_evidence_class=outcome.canonical_evidence_class,
                data=data,
                lick_signature=outcome.lick_signature,
                timestamp=outcome.timestamp,
            )
        # Same durable-decision audit as the sweep path: a resolved verdict
        # returned to a bank is an internal outcome on record.
        if outcome.status in (
            ConfirmationStatus.CONFIRMED,
            ConfirmationStatus.UNCONFIRMED,
        ):
            record_verdict_decision(
                settings=settings,
                uetr=uetr,
                status=outcome.status.value,
                correlation_id=correlation_id,
                evidence_ref=outcome.bank_reference or "",
                detail=outcome.detail or "",
            )
        return outcome

    # CREDIT_LINE / M1_TOKENS — READ-ONLY backend lookups, fail-closed.
    if request_type == RequestType.CREDIT_LINE:
        res = await query_credit_line(uetr, settings)
        backend = "credit-line"
    else:
        res = await query_m1_tokens(uetr, settings)
        backend = "m1-tokens"

    if res.get("available"):
        out = RequestOutcome(
            request_type=request_type,
            uetr=uetr,
            status=ConfirmationStatus.CONFIRMED,
            correlation_id=correlation_id,
            bank_reference=res.get("reference"),
            evidence_source=backend,
            data=res.get("data", {}),
        )
        sig = lick_sign(out.to_dict(), key=settings.lick_key)
        if sig:
            out = RequestOutcome(
                request_type=out.request_type,
                uetr=out.uetr,
                status=out.status,
                correlation_id=out.correlation_id,
                bank_reference=out.bank_reference,
                evidence_source=out.evidence_source,
                data=out.data,
                lick_signature=sig,
                timestamp=out.timestamp,
            )
        return out

    reason = res.get("reason", "not available")
    emit_error(
        settings,
        code=f"{request_type.value.upper()}_UNAVAILABLE",
        message=f"{backend} lookup for UETR {uetr} unavailable: {reason}",
        correlation_id=correlation_id,
        causation_id=uetr,
        severity="MEDIUM",
    )
    return RequestOutcome(
        request_type=request_type,
        uetr=uetr,
        status=ConfirmationStatus.UNAVAILABLE,
        correlation_id=correlation_id,
        detail=reason,
    )


async def run_reconcile_cycle(
    *, sources: Sources, settings: Settings, correlation_id: str
) -> ReconcileResult:
    """One reconciliation sweep. In ACTIVE mode, (re)transmits for unconfirmed items."""
    transmitted = 0
    escalated_emitted = 0

    def _on_escalate(outcome: RequestOutcome) -> None:
        # Defence-in-depth: cap escalation events per cycle so a mis-sized scan
        # window can never flood the settlement error bus (which can auto-arm the
        # PNR kill-switch). The count is still reflected in the result totals.
        nonlocal escalated_emitted
        if escalated_emitted >= settings.escalate_max_per_cycle:
            return
        escalated_emitted += 1
        emit_error(
            settings,
            code="PAYMENT_CONFIRMATION_MISSING",
            message=(
                f"UETR {outcome.uetr} dispatched but no bank confirmation captured "
                f"past the {settings.escalate_after_minutes}m window — likely dropped."
            ),
            correlation_id=outcome.correlation_id,
            category="settlement",
        )

    def _on_confirmed(outcome: RequestOutcome) -> None:
        emit_event(
            settings,
            event_type="ConfirmationCaptured",
            correlation_id=outcome.correlation_id,
            payload=outcome.to_dict(),
        )

    result = await asyncio.to_thread(
        reconcile,
        sources,
        settings,
        correlation_id=correlation_id,
        on_escalate=_on_escalate,
        on_confirmed=_on_confirmed,
    )

    # Durable internal-outcome decisions for verdicts that can advance
    # workflow (CONFIRMED fan-out / UNCONFIRMED escalation + ACK chase).
    # Decisions are internal opinions — never settlement evidence.
    for outcome in result.outcomes:
        if outcome.status in (
            ConfirmationStatus.CONFIRMED,
            ConfirmationStatus.UNCONFIRMED,
        ):
            record_verdict_decision(
                settings=settings,
                uetr=outcome.uetr,
                status=outcome.status.value,
                correlation_id=correlation_id,
                evidence_ref=outcome.bank_reference or "",
                detail=outcome.detail or "",
            )

    if settings.is_active and settings.transmit_configured:
        ack_requests = 0
        for outcome in result.outcomes:
            # Chase only payments past the ACK window with no captured confirmation
            # (UNCONFIRMED). CONFIRMED needs nothing; PENDING is still within the
            # window, so we wait rather than nag the bank prematurely. Each cycle's
            # outbound ACK requests are capped for the same flood-protection reason
            # as escalation events.
            if outcome.status != ConfirmationStatus.UNCONFIRMED:
                continue
            receiver = outcome.data.get("beneficiaryBic")
            if not receiver:
                continue
            if ack_requests >= settings.escalate_max_per_cycle:
                break
            res = await _request_bank_ack(
                uetr=outcome.uetr,
                receiver_bic=receiver,
                correlation_id=correlation_id,
                settings=settings,
            )
            ack_requests += 1
            if res.get("transmit") == "requested":
                transmitted += 1
    result.transmitted = transmitted
    return result
