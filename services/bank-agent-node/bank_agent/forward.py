"""Forward accepted bank observations to the inward-confirmation-ingestor.

Mirrors the fnb-agent-node contract: a BANK_API statement document signed with
ICI_WEBHOOK_SECRET (sha256 HMAC over the exact raw body), posted to
``/api/v1/inward/bank-api/statement``. The bank-stated amount is forwarded
verbatim — the ingestor refuses to round, and the bank's literal value is the
better provenance.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import random
import re
import time
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger("bank-agent.forward")

STATEMENT_ROUTE = "/api/v1/inward/bank-api/statement"

# Forward resilience: a transient transport failure (timeout, connection
# reset/refused, protocol drop) is retried with jittered exponential backoff
# before the failure is surfaced. A real HTTP response — even a rejection —
# is never retried and never hidden; the ingestor's answer stands.
_TIMEOUT_S = float(os.environ.get("ICI_FORWARD_TIMEOUT_S", "15"))
_ATTEMPTS = max(1, int(os.environ.get("ICI_FORWARD_ATTEMPTS", "3")))
_BACKOFF_BASE_S = float(os.environ.get("ICI_FORWARD_BACKOFF_S", "0.75"))
_BACKOFF_MAX_S = float(os.environ.get("ICI_FORWARD_BACKOFF_MAX_S", "8"))


def _post_with_retry(
    url: str, body: bytes, headers: Dict[str, str]
) -> "httpx.Response":
    """POST with bounded retry on transient transport errors only."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            return httpx.post(url, content=body, headers=headers, timeout=_TIMEOUT_S)
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt >= _ATTEMPTS:
                raise
            delay = min(
                _BACKOFF_BASE_S * (2 ** (attempt - 1))
                + random.uniform(0, _BACKOFF_BASE_S),
                _BACKOFF_MAX_S,
            )
            logger.warning(
                "forward attempt %d/%d failed (%s); retrying in %.2fs",
                attempt,
                _ATTEMPTS,
                exc,
                delay,
            )
            time.sleep(delay)
    # Unreachable — the loop returns or raises — but keeps type-checkers honest.
    raise last_exc  # type: ignore[misc]


INSTRUCTION_ECHO_TRANSACTION_TYPE = "INSTRUCTION_ECHO"

# Event/message types which describe the instruction mesh echo, not a bank
# posting. Keep aligned with bank_agent.rtn._INSTRUCTION_TOKENS; duplicated
# here so the evidence shape is decided at serialisation time even when the
# RTN classifier is not imported.
_INSTRUCTION_EVENT_TYPES = frozenset(
    {
        "INSTRUCTION",
        "PAYMENT_INSTRUCTION",
        "PACS008",
        "PAIN001",
        "DISPATCH",
        "INSTRUCTION_DISPATCHED",
    }
)

_SAFE_REF_COMPONENT = re.compile(r"^[A-Za-z0-9_.:-]+$")


def _merged_event_fields(event: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten the envelope shapes this node accepts for identity extraction.

    Precedence mirrors ``rtn.build_evidence_envelope``: raw first, then
    canonical/entry, then the transport envelope itself. This is used only to
    derive references/types; the untouched upstream payload remains authoritative.
    """
    merged: Dict[str, Any] = {}
    raw = event.get("raw", event)
    if isinstance(raw, dict):
        merged.update(raw)
    canonical = event.get("canonical")
    if isinstance(canonical, dict):
        merged.update(canonical)
    entry = event.get("entry")
    if isinstance(entry, dict):
        merged.update(entry)
    # Replay/fan-out envelopes wrap the original event under "payload"
    # (Scripts/fanout_rail_events.py, publish_rail_events.py). Merge it at low
    # precedence so account/amount/reference fields buried one level down are
    # still visible to identity extraction — the untouched wrapper remains the
    # upstreamPayload either way.
    payload = event.get("payload")
    if isinstance(payload, dict):
        merged.update(payload)
    merged.update(
        {k: v for k, v in event.items() if k not in ("raw", "canonical", "entry")}
    )
    return merged


def _first_text(fields: Dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = fields.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _exact_decimal_amount(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, (int, float, Decimal)):
        decimal_value = Decimal(str(value))
        if decimal_value.is_finite():
            return format(decimal_value, "f")
    return value


def _event_type(fields: Dict[str, Any]) -> str:
    return _first_text(
        fields,
        "eventType",
        "messageType",
        "message_type",
        "type",
        "documentType",
        "msgType",
    ).upper()


def _stable_date(fields: Dict[str, Any]) -> str:
    """Date component derived only from stable event content.

    ``datetime.now()`` made a replay after midnight a different statement. A
    reference must be stable for the life of the instruction, so undated events
    use a constant rather than wall-clock time.
    """
    value = _first_text(
        fields,
        "valueDate",
        "value_date",
        "settlementDate",
        "observedAt",
        "createdAt",
        "timestamp",
    )
    if len(value) >= 10 and value[4:5] == "-" and value[7:8] == "-":
        return value[:10].replace("-", "")
    digits = "".join(ch for ch in value[:8] if ch.isdigit())
    return digits if len(digits) == 8 else "undated"


def _reference_component(value: str, max_len: int) -> str:
    """Safe, deterministic reference component with a collision-resistant
    digest fallback. Short identifiers are carried verbatim; long or unsafe
    identifiers use enough SHA-256 bits that distinct instructions cannot
    reasonably collide inside the database's 128-character reference column.
    """
    text = str(value or "").strip()
    if text and len(text) <= max_len and _SAFE_REF_COMPONENT.fullmatch(text):
        return text
    digest_len = min(32, max_len)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:digest_len]


def _instruction_identity(event: Dict[str, Any], fields: Dict[str, Any]) -> str:
    """Stable per-instruction/per-observation identity for the fallback reference.

    Prefer the payment's own idempotency identifiers in priority order, then
    bind the complete canonical event content with a digest suffix. Exact
    replays therefore keep the same reference and remain idempotent; a changed
    payload never reuses that reference with a different content hash, so the
    ingestor's append-only conflict guard cannot wrongly reject it. Distinct
    instructions remain separated by their own UETR/instruction identifier.
    """
    digest = hashlib.sha256(
        json.dumps(event, separators=(",", ":"), sort_keys=True, default=str).encode(
            "utf-8"
        )
    ).hexdigest()
    for keys, namespace in (
        (("uetr", "UETR"), "uetr"),
        (("instructionId", "instruction_id", "instrId"), "instruction"),
        (("endToEndId", "end_to_end_id", "e2e"), "endtoend"),
        (("idempotencyKey", "idempotency_key"), "idempotency"),
        (("bankTransactionId", "transactionId"), "banktx"),
        (("providerReference", "bankReference", "reference"), "reference"),
    ):
        value = _first_text(fields, *keys)
        if value:
            if namespace == "uetr":
                value = value.lower()
            return f"{namespace}:{value}:{digest[:12]}"
    return f"event:{digest[:32]}"


def _fallback_statement_reference(
    bank_key: str, event: Dict[str, Any], fields: Dict[str, Any]
) -> str:
    """Unique deterministic reference for one observed instruction/event.

    The pre-fix reference was only ``bank-YYYYMMDD``; every instruction on the
    same account/day therefore shared one key while carrying different content,
    causing the ingestor's append-only conflict guard to reject all but the
    first. This reference is stable for a replay but unique across instructions
    and event classes, and is capped to fit ``nvarchar(128)``.
    """
    event_type = _event_type(fields) or "EVENT"
    identity = _instruction_identity(event, fields)
    parts = (
        _reference_component(bank_key, 32),
        _reference_component(_stable_date(fields), 8),
        _reference_component(event_type, 24),
        _reference_component(identity, 56),
    )
    return "-".join(parts)


def build_statement_doc(
    bank_key: str, node_id: str, event: Dict[str, Any]
) -> Dict[str, Any]:
    """Canonicalise an observed bank event into the ingestor's statement doc."""
    raw = event.get("raw", event)
    canonical = event.get("canonical", event)
    # Ledger-entry payloads (from bank-ledger-ingestion) arrive flat under
    # "entry" with accountId/endToEndId naming; canonicalize onto the same
    # keys the ingestor's statement doc expects.
    entry = event.get("entry") if isinstance(event.get("entry"), dict) else {}
    fields = _merged_event_fields(event)
    event_type = _event_type(fields)
    instruction_echo = event_type in _INSTRUCTION_EVENT_TYPES
    direction = (
        canonical.get("direction")
        or entry.get("direction")
        or fields.get("direction")
        or "CREDIT"
    )
    amount = raw.get("amount") if isinstance(raw, dict) else None
    if amount is None:
        amount = canonical.get("amount") or entry.get("amount")
    if amount is None:
        # Last resort: the merged field view — covers replay envelopes whose
        # amount lives under "payload" and flat events that carry it at top
        # level alongside account/direction.
        amount = fields.get("amount")
    amount = _exact_decimal_amount(amount)
    account = (
        canonical.get("account")
        or (raw.get("account") if isinstance(raw, dict) else None)
        or entry.get("accountId")
        or entry.get("account")
        or fields.get("account")
        or ""
    )
    reference = (
        canonical.get("reference")
        or canonical.get("uetr")
        or entry.get("endToEndId")
        or entry.get("uetr")
        or entry.get("bankTransactionId")
        or fields.get("instructionId")
        or fields.get("uetr")
        or fields.get("endToEndId")
        or ""
    )
    entry_doc: Dict[str, Any] = {
        "amount": amount,
        "valueDate": canonical.get("valueDate") or entry.get("valueDate", ""),
        "accountServicerReference": reference,
        "narrative": entry.get("narrative") or reference or None,
    }
    if instruction_echo:
        # An instruction echo is not a bank-booked movement. It must never be
        # indistinguishable from beneficiary credit by CRDT/DBIT alone: carry a
        # dedicated transaction type and no movement direction at all. The
        # original event (including any intended direction) remains verbatim in
        # upstreamPayload for provenance.
        entry_doc["transactionType"] = INSTRUCTION_ECHO_TRANSACTION_TYPE
    else:
        entry_doc["creditDebit"] = "CRDT" if direction == "CREDIT" else "DBIT"
    return {
        "account": account,
        "statementReference": canonical.get("statementId")
        or canonical.get("statementReference")
        or entry.get("externalReference")
        or _fallback_statement_reference(bank_key, event, fields),
        "bankName": bank_key,
        "nodeId": node_id,
        "currency": (
            canonical.get("currency")
            or entry.get("currency")
            or fields.get("currency")
            or ""
        ),
        "entries": [entry_doc],
        "upstreamPayload": (
            raw
            if isinstance(raw, str)
            else json.dumps(raw, separators=(",", ":"), sort_keys=True)
        ),
    }


def sign(secret: str, body: bytes) -> str:
    return (
        "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    )


# Mirrors the ingestor's mandatory bank-api contract
# (ici.parsers.parse_bank_api_statement / _api_amount) closely enough to predict
# a guaranteed 422 without spending the POST. The ingestor stays the authority —
# this only decides whether a rail-events message is even a bank-api statement
# observation worth forwarding.
_DOC_MONEY_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_DOC_INSTRUCTION_ECHO = "INSTRUCTION_ECHO"


def statement_doc_error(doc: Dict[str, Any]) -> Optional[str]:
    """Reason the ingestor would reject this statement doc, or None if valid.

    rail-events is a broadcast firehose: per-bank subscriptions see payment
    instructions, replay envelopes, statement summaries and alert events — most
    of which are NOT bank-api statement observations and can never satisfy the
    ingestor's strict contract (account + per-entry amount + CRDT/DBIT-or-echo
    typing). Forwarding them only burns the delivery budget into the DLQ.
    """
    if not str(doc.get("account") or "").strip():
        return "bank-api statement has no account"
    if not str(doc.get("statementReference") or "").strip():
        return "bank-api statement has no statementReference"
    if not str(doc.get("bankName") or "").strip():
        return "bank-api statement has no bankName"
    entries = doc.get("entries")
    if not isinstance(entries, list) or not entries:
        return "bank-api statement has no entries"
    for i, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            return f"bank-api entry {i} is not an object"
        amount = entry.get("amount")
        if amount is None or isinstance(amount, bool):
            return f"bank-api entry {i} has no usable amount"
        if isinstance(amount, float):
            return (
                f"bank-api entry {i} amount is a float; send the exact "
                "decimal as a string"
            )
        if not _DOC_MONEY_RE.fullmatch(str(amount).strip().replace(",", "")):
            return f"bank-api entry {i} has no usable amount"
        cd = str(entry.get("creditDebit") or "").strip().upper()
        is_echo = (
            str(entry.get("transactionType") or "").strip().upper()
            == _DOC_INSTRUCTION_ECHO
        )
        if is_echo:
            if cd:
                return (
                    f"bank-api entry {i} instruction echo must not carry " "creditDebit"
                )
        elif cd not in ("CRDT", "DBIT"):
            return (
                f"bank-api entry {i} creditDebit must be CRDT or DBIT, " f"got {cd!r}"
            )
    return None


def post_statement(
    ingestor_url: str,
    event: Dict[str, Any],
    cfg_bank_key: str,
    node_id: str,
    doc: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Serialise + sign + POST. Raises on transport or ingestor error.

    ``doc`` may carry a pre-built statement document (e.g. one already
    validated by :func:`statement_doc_error`); when omitted it is built from
    ``event`` exactly as before.
    """
    secret = os.environ.get("ICI_WEBHOOK_SECRET", "")
    if not secret:
        raise RuntimeError("ICI_WEBHOOK_SECRET not configured")
    if doc is None:
        doc = build_statement_doc(cfg_bank_key, node_id, event)
    body = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("utf-8")
    correlation_id = str(uuid.uuid4())
    resp = _post_with_retry(
        ingestor_url + STATEMENT_ROUTE,
        body,
        {
            "Content-Type": "application/json; charset=utf-8",
            "X-Kore-Signature": sign(secret, body),
            "X-Correlation-Id": correlation_id,
        },
    )
    return {
        "httpStatus": resp.status_code,
        "correlationId": correlation_id,
        "ingestorResponse": resp.text[:300],
    }
