"""Fail-closed SWIFT gateway transmit adapter (ACTIVE mode only).

Mirrors the contract of SwiftGateway.Module IKoreSwiftNetService.SendMessageAsync.
An MT199 pre-advice/confirmation is NEVER reported as transmitted unless the configured
gateway CONFIRMS a real network send with a genuine messageId. When the gateway is not
configured, this raises TransmitUnavailable — the caller must hold the payment
UNCONFIRMED and escalate, exactly the behaviour that prevents a bank silently dropping
a payment it never got confirmation for.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from .config import Settings, is_banned_bic

logger = logging.getLogger("pcr.transmit")


class TransmitUnavailable(RuntimeError):
    """Raised when no live SWIFT channel is configured (fail-closed)."""


class TransmitNotConfirmed(RuntimeError):
    """Raised when the gateway did not confirm a real send."""


class BannedBicRejected(RuntimeError):
    """Raised when a retired/fabricated BIC would reach the SWIFT network."""


def _sender_fields(
    settings: Settings, sender_bic: Optional[str] = None
) -> Dict[str, Any]:
    """Sender identity for the gateway request.

    A payment leaves exactly one account at exactly one bank, so the sender is the
    bank holding the sending account (resolved per payment by PgSources). A vault
    is not usable as the sender: a treasury vault is held across several
    correspondents at once, so it identifies no single institution.

    Falls back to a configured KORE_SENDER_BIC, then refuses. koreswiftnet does
    NOT backfill an empty SenderBic - BuildMt199StatusRequest pads it to
    'XXXXXXXXXXX' - so an omitted sender would put a malformed header on the wire.
    """
    resolved = (sender_bic or "").strip() or settings.sender_bic
    if not resolved:
        raise TransmitUnavailable(
            "No sender BIC available: the sending account did not resolve to exactly "
            "one holding bank and no KORE_SENDER_BIC is configured. Refusing to "
            "transmit a malformed or ambiguous sender (fail-closed)."
        )
    return {"senderBic": resolved}


def _reject_banned(
    *bics: Any, source: str, correlation_id: str, settings: Settings
) -> None:
    for bic in bics:
        if is_banned_bic(bic):
            logger.error(
                json.dumps(
                    {
                        "severity": "HIGH",
                        "topic": settings.error_topic,
                        "source": source,
                        "correlationId": correlation_id,
                        "error": {
                            "code": "BANNED_BIC_REJECTED",
                            "message": f"refusing to transmit with retired/fabricated BIC {bic}",
                            "category": "payment",
                        },
                    }
                )
            )
            raise BannedBicRejected(
                f"BIC {bic} is retired/fabricated and must never reach the SWIFT network"
            )


async def _post_and_confirm(
    request_body: Dict[str, Any],
    *,
    source: str,
    correlation_id: str,
    settings: Settings,
) -> Dict[str, Any]:
    """POST a message to the SWIFT gateway and require a genuine confirmation.

    Shared by every outbound message type (MT199, pacs.028). Raises
    TransmitNotConfirmed when the gateway is unreachable or does not confirm a
    real send with a genuine messageId. A synthetic reference is NEVER returned
    as proof of transmission.
    """
    import aiohttp

    try:
        timeout = aiohttp.ClientTimeout(total=settings.swift_gateway_timeout_s)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                settings.swift_gateway_url, json=request_body
            ) as resp:
                http_status = resp.status
                data = await resp.json(content_type=None)
    except Exception as exc:
        logger.error(
            json.dumps(
                {
                    "severity": "HIGH",
                    "topic": settings.error_topic,
                    "source": source,
                    "correlationId": correlation_id,
                    "error": {
                        "code": "SWIFT_GATEWAY_UNREACHABLE",
                        "message": str(exc),
                        "category": "payment",
                    },
                }
            )
        )
        raise TransmitNotConfirmed(f"SWIFT gateway unreachable: {exc}") from exc

    data = data or {}
    success = bool(data.get("success") or data.get("Success"))
    message_id = data.get("messageId") or data.get("MessageId")
    reject = data.get("rejectReason") or data.get("RejectReason")
    if not success or not message_id:
        logger.error(
            json.dumps(
                {
                    "severity": "HIGH",
                    "topic": settings.error_topic,
                    "source": source,
                    "correlationId": correlation_id,
                    "error": {
                        "code": "SWIFT_TRANSMISSION_NOT_CONFIRMED",
                        "message": reject
                        or f"gateway did not confirm send (HTTP {http_status})",
                        "category": "payment",
                    },
                }
            )
        )
        raise TransmitNotConfirmed(
            reject or f"gateway did not confirm send (HTTP {http_status})"
        )
    return {
        "messageId": message_id,
        "status": data.get("status") or data.get("Status") or "TRANSMITTED",
        "sentAt": data.get("sentAt") or data.get("SentAt"),
    }


async def transmit_mt199_confirmation(
    *,
    receiver_bic: str,
    uetr: str,
    correlation_id: str,
    payload: Dict[str, Any],
    lick_signature: str,
    lick_timestamp: int | None = None,
    settings: Settings,
    sender_bic: Optional[str] = None,
    purpose: str = "PAYMENT_CONFIRMATION",
) -> Dict[str, Any]:
    """Transmit an MT199 via the configured gateway. Fail-closed.

    ``purpose`` distinguishes an outbound PAYMENT_CONFIRMATION from a
    REQUEST_ACKNOWLEDGMENT nudge (both are MT199 free-format messages; the gateway
    routes on the purpose). Raises TransmitUnavailable when SWIFT_GATEWAY_URL is
    unset, BannedBicRejected for a retired/fabricated BIC, and TransmitNotConfirmed
    when the gateway is unreachable or does not confirm the send. A synthetic
    reference is NEVER returned as proof of transmission.
    """
    if not settings.transmit_configured:
        raise TransmitUnavailable(
            "SWIFT gateway transmission is not configured (SWIFT_GATEWAY_URL); "
            "refusing to fabricate a 'TRANSMITTED' status (fail-closed)."
        )
    _reject_banned(
        sender_bic or settings.sender_bic,
        receiver_bic,
        source="pcr.transmit.transmit_mt199_confirmation",
        correlation_id=correlation_id,
        settings=settings,
    )
    body_payload = dict(payload)
    body_payload.setdefault("purpose", purpose)
    request_body = {
        **_sender_fields(settings, sender_bic),
        "receiverBic": receiver_bic,
        "messageType": "MT199",
        "purpose": purpose,
        "correlationId": correlation_id,
        "uetr": uetr,
        "payload": json.dumps(body_payload, separators=(",", ":"), sort_keys=True),
        "lickSignature": lick_signature,
        "lickTimestamp": lick_timestamp,
        "isUrgent": False,
    }
    return await _post_and_confirm(
        request_body,
        source="pcr.transmit.transmit_mt199_confirmation",
        correlation_id=correlation_id,
        settings=settings,
    )


async def transmit_pacs028_status_request(
    *,
    receiver_bic: str,
    uetr: str,
    correlation_id: str,
    payload: Dict[str, Any],
    lick_signature: str,
    lick_timestamp: int | None = None,
    settings: Settings,
    sender_bic: Optional[str] = None,
) -> Dict[str, Any]:
    """Transmit an ISO 20022 pacs.028 (FIToFIPaymentStatusRequest). Fail-closed.

    This is the MX twin of the MT199 REQUEST_ACKNOWLEDGMENT nudge: it asks the
    receiver agent to (re)send the payment status (pacs.002) for a payment we have
    not been able to confirm, on corridors that speak ISO 20022 rather than FIN
    (SEPA, TARGET2/T2, CBPR+). A pacs.028 is NON-VALUE-BEARING — it carries no
    settlement amount and never moves funds. Raises TransmitUnavailable when
    SWIFT_GATEWAY_URL is unset, BannedBicRejected for a retired/fabricated BIC, and
    TransmitNotConfirmed when the gateway is unreachable or does not confirm the
    send. A synthetic reference is NEVER returned as proof of transmission.
    """
    if not settings.transmit_configured:
        raise TransmitUnavailable(
            "SWIFT gateway transmission is not configured (SWIFT_GATEWAY_URL); "
            "refusing to fabricate a 'TRANSMITTED' status (fail-closed)."
        )
    _reject_banned(
        sender_bic or settings.sender_bic,
        receiver_bic,
        source="pcr.transmit.transmit_pacs028_status_request",
        correlation_id=correlation_id,
        settings=settings,
    )
    body_payload = dict(payload)
    body_payload.setdefault("purpose", "PAYMENT_STATUS_REQUEST")
    request_body = {
        **_sender_fields(settings, sender_bic),
        "receiverBic": receiver_bic,
        "messageType": settings.pacs028_message_type,
        "purpose": "PAYMENT_STATUS_REQUEST",
        "correlationId": correlation_id,
        "uetr": uetr,
        "payload": json.dumps(body_payload, separators=(",", ":"), sort_keys=True),
        "lickSignature": lick_signature,
        "lickTimestamp": lick_timestamp,
        "isUrgent": False,
    }
    return await _post_and_confirm(
        request_body,
        source="pcr.transmit.transmit_pacs028_status_request",
        correlation_id=correlation_id,
        settings=settings,
    )
