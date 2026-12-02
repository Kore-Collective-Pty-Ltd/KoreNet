"""Institution-bound inward capture and bank-filtered evidence feed."""

import hashlib
import hmac
import json
import re
from uuid import UUID

from .security import SecurityError

_BIC = re.compile(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?")


def authorize(settings, purpose, bank, body, signature):
    keys = (settings.scoped_capture_key, settings.scoped_reader_key)
    if (
        not _BIC.fullmatch(bank)
        or bank != settings.scoped_bank_bic
        or any(not key or len(key.encode()) < 32 for key in keys)
        or keys[0] == keys[1]
        or settings.webhook_secret in keys
        or settings.lick_key in keys
        or not signature
        or not re.fullmatch(r"sha256=[0-9a-f]{64}", signature)
    ):
        raise SecurityError("Institutional evidence authorization failed")
    key = {"capture": keys[0], "read": keys[1]}[purpose]
    expected = hmac.new(key.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature[7:], expected):
        raise SecurityError("Institutional evidence authorization failed")


def signed_context(tenant, purpose, bank, selector, body=b""):
    try:
        scope = str(UUID(tenant or ""))
    except ValueError as exc:
        raise SecurityError("Institutional evidence authorization failed") from exc
    return (
        f"korenet.inward-evidence.v1\n{scope}\n{purpose}\n{bank}\n{selector}\n".encode()
        + body
    )


def build_event(tenant, bank, confirmation, fingerprint):
    identity = [tenant, bank, confirmation.uetr, confirmation.source.value, fingerprint]
    event_id = hashlib.sha256(
        json.dumps(identity, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "schemaVersion": 1,
        "eventId": event_id,
        "eventType": "INWARD_CONFIRMATION_CAPTURED",
        "source": "inward-confirmation-ingestor",
        "provenance": "INSTITUTION_SCOPED_HMAC",
        "tenantId": tenant,
        "reportingBankBic": bank,
        "uetr": confirmation.uetr,
        "messageType": confirmation.source.value,
        "rawPayloadSha256": confirmation.raw_payload_hash,
        "capturedAt": confirmation.captured_at,
    }
