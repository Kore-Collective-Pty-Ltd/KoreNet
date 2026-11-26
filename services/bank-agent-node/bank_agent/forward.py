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
import time
import uuid
from datetime import datetime, timezone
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


def _post_with_retry(url: str, body: bytes, headers: Dict[str, str]) -> "httpx.Response":
    """POST with bounded retry on transient transport errors only."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            return httpx.post(
                url, content=body, headers=headers, timeout=_TIMEOUT_S
            )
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
                attempt, _ATTEMPTS, exc, delay,
            )
            time.sleep(delay)
    # Unreachable — the loop returns or raises — but keeps type-checkers honest.
    raise last_exc  # type: ignore[misc]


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
    direction = (
        canonical.get("direction") or entry.get("direction") or "CREDIT"
    )
    amount = raw.get("amount") if isinstance(raw, dict) else None
    if amount is None:
        amount = canonical.get("amount") or entry.get("amount")
    account = (
        canonical.get("account")
        or (raw.get("account") if isinstance(raw, dict) else None)
        or entry.get("accountId")
        or entry.get("account")
        or ""
    )
    reference = (
        canonical.get("reference")
        or canonical.get("uetr")
        or entry.get("endToEndId")
        or entry.get("uetr")
        or entry.get("bankTransactionId")
        or ""
    )
    return {
        "account": account,
        "statementReference": canonical.get("statementId")
        or canonical.get("statementReference")
        or entry.get("externalReference")
        or f"{bank_key}-{datetime.now(timezone.utc):%Y%m%d}",
        "bankName": bank_key,
        "nodeId": node_id,
        "currency": canonical.get("currency") or entry.get("currency", ""),
        "entries": [
            {
                "amount": amount,
                "creditDebit": "CRDT" if direction == "CREDIT" else "DBIT",
                "valueDate": canonical.get("valueDate")
                or entry.get("valueDate", ""),
                "accountServicerReference": reference,
                "narrative": entry.get("narrative") or reference or None,
            }
        ],
        "upstreamPayload": raw
        if isinstance(raw, str)
        else json.dumps(raw, separators=(",", ":"), sort_keys=True),
    }


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()


def post_statement(
    ingestor_url: str, event: Dict[str, Any], cfg_bank_key: str, node_id: str
) -> Dict[str, Any]:
    """Serialise + sign + POST. Raises on transport or ingestor error."""
    secret = os.environ.get("ICI_WEBHOOK_SECRET", "")
    if not secret:
        raise RuntimeError("ICI_WEBHOOK_SECRET not configured")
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
