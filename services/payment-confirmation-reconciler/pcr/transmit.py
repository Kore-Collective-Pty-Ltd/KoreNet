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
from typing import Any, Dict

from .config import Settings

logger = logging.getLogger("pcr.transmit")


class TransmitUnavailable(RuntimeError):
    """Raised when no live SWIFT channel is configured (fail-closed)."""


class TransmitNotConfirmed(RuntimeError):
    """Raised when the gateway did not confirm a real send."""


async def transmit_mt199_confirmation(
    *,
    receiver_bic: str,
    uetr: str,
    correlation_id: str,
    payload: Dict[str, Any],
    lick_signature: str,
    settings: Settings,
    purpose: str = "PAYMENT_CONFIRMATION",
) -> Dict[str, Any]:
    """Transmit an MT199 via the configured gateway. Fail-closed.

    ``purpose`` distinguishes an outbound PAYMENT_CONFIRMATION from a
    REQUEST_ACKNOWLEDGMENT nudge (both are MT199 free-format messages; the gateway
    routes on the purpose). Raises TransmitUnavailable when SWIFT_GATEWAY_URL /
    KORE_SENDER_BIC are unset, and TransmitNotConfirmed when the gateway is
    unreachable or does not confirm the send. A synthetic reference is NEVER
    returned as proof of transmission.
    """
    if not settings.transmit_configured:
        raise TransmitUnavailable(
            "SWIFT gateway transmission is not configured "
            "(SWIFT_GATEWAY_URL / KORE_SENDER_BIC); refusing to fabricate a "
            "'TRANSMITTED' status (fail-closed)."
        )
    import aiohttp

    body_payload = dict(payload)
    body_payload.setdefault("purpose", purpose)
    request_body = {
        "senderBic": settings.sender_bic,
        "receiverBic": receiver_bic,
        "messageType": "MT199",
        "purpose": purpose,
        "correlationId": correlation_id,
        "uetr": uetr,
        "payload": json.dumps(body_payload, separators=(",", ":"), sort_keys=True),
        "lickSignature": lick_signature,
        "isUrgent": False,
    }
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
                    "source": "pcr.transmit.transmit_mt199_confirmation",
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
                    "source": "pcr.transmit.transmit_mt199_confirmation",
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
