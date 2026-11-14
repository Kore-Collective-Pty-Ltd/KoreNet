"""Rail Termination Node (RTN) evidence contract.

The bank-agent IS the RTN for its bank: it terminates the rail leg and emits
the beneficiary-bank evidence the universal-settlement engine finalises on
(``finalityOn: credit_evidence`` in the runbook contract).

Two emissions per observed event:

1. The existing canonical BANK_API statement to the inward-confirmation
   ingestor — unchanged; that is the authoritative evidence path.
2. A typed RTN evidence envelope to universal-settlement's settlement-callback
   surface, so the settlement leg sees DESTINATION credit evidence correlated
   to the instruction it dispatched.

Doctrine (unchanged): a conduit, never a simulator. Classification is
observational — it names what arrived; it never invents evidence. An
UNCLASSIFIABLE event is forwarded to the ingestor but produces no
universal-settlement callback. A failed callback is surfaced in the response
and in ``/status`` — never reported as delivered.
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
from typing import Any, Dict, Optional, Tuple

import httpx

logger = logging.getLogger("bank-agent.rtn")

# Callback resilience: transient transport failures are retried a bounded
# number of times with jittered backoff; a real HTTP response (incl. 404 for
# an undeployed endpoint) is returned, never retried, never hidden.
_CALLBACK_TIMEOUT_S = float(os.environ.get("RTN_CALLBACK_TIMEOUT_S", "15"))
_CALLBACK_ATTEMPTS = max(1, int(os.environ.get("RTN_CALLBACK_ATTEMPTS", "2")))
_CALLBACK_BACKOFF_S = float(os.environ.get("RTN_CALLBACK_BACKOFF_S", "0.75"))

# RTN observation classes — the universalSettlement contract's evidence types.
CLASS_INSTRUCTION = "INSTRUCTION"          # dispatch leg seen by the RTN
CLASS_STATUS_UPDATE = "STATUS_UPDATE"      # intermediate bank status (PDNG/ACCP)
CLASS_DEBIT_ADVICE = "DEBIT_ADVICE"        # source-side debit evidence (MT900/DBIT)
CLASS_CREDIT_EVIDENCE = "CREDIT_EVIDENCE"  # terminal beneficiary credit (pacs.002 ACCC / MT910 / camt.054 CRDT)
CLASS_REJECTION = "REJECTION"              # bank rejection (pacs.002 RJCT / pain.002 RJCT)
CLASS_UNKNOWN = "UNKNOWN"                  # observed but not classifiable

# Early acknowledgement — NOT a finality evidence class. Emitted when the
# beneficiary-side node reports ACCEPTANCE of the instruction (pacs.002
# accepted-family statuses) before posting executes, so the escrow oracle can
# release against a signed early ACK while CREDIT_EVIDENCE still drives
# settlement finality. Splitting the two removes the circular dependency
# where release waits on posted evidence and posting waits on release.
CLASS_EARLY_ACK = "EARLY_ACK"

EVIDENCE_CLASSES = frozenset(
    {CLASS_CREDIT_EVIDENCE, CLASS_DEBIT_ADVICE, CLASS_REJECTION, CLASS_STATUS_UPDATE}
)

# messageType/type/status tokens observed on the rails, mapped to RTN classes.
_CREDIT_TOKENS = {
    "ACCC", "CRDT_CONFIRMED", "CREDIT_CONFIRMED", "DESTINATION_CREDIT_CONFIRMED",
    "MT910", "PACS002_ACCC", "CAMT054_CRDT",
}
_DEBIT_TOKENS = {"MT900", "DBIT_CONFIRMED", "DEBIT_CONFIRMED", "CAMT054_DBIT"}
_REJECT_TOKENS = {"RJCT", "REJECTED", "NRTG", "PACS002_RJCT", "PAIN002_RJCT"}
_STATUS_TOKENS = {
    "ACCP", "ACSC", "ACSP", "PDNG", "RCVD", "ACWC", "ACWP",
    "PAIN002", "PACS002", "ACK",
}
_INSTRUCTION_TOKENS = {
    "INSTRUCTION", "PAYMENT_INSTRUCTION", "PACS008", "PAIN001", "DISPATCH",
    "INSTRUCTION_DISPATCHED",
}
# ISO 20022 accepted-for-settlement statuses: the destination agent has
# accepted the instruction for settlement but has NOT posted credit yet.
# PDNG/RCVD are deliberately excluded — receipt alone is not acceptance.
_EARLY_ACK_TOKENS = {"ACCP", "ACSC", "ACSP", "ACWC", "ACWP"}


def _event_tokens(event: Dict[str, Any]) -> Dict[str, str]:
    """Pull the classification-bearing fields out of an observation."""
    raw = event.get("raw", event)
    fields: Dict[str, Any] = {}
    if isinstance(raw, dict):
        fields.update(raw)
    canon = event.get("canonical")
    if isinstance(canon, dict):
        fields.update(canon)
    fields.update(event)
    out: Dict[str, str] = {}
    for key in (
        "messageType", "message_type", "type", "status", "ackStatus",
        "documentType", "msgType", "eventType", "groupStatus",
        "transactionStatus", "txStatus", "creditDebit",
    ):
        v = fields.get(key)
        if v is not None:
            out[key] = str(v).strip().upper()
    return out


def classify_event(event: Dict[str, Any]) -> Tuple[str, str]:
    """Classify an observed event. Returns (rtn_class, basis).

    Basis names the field whose value decided the class — evidence of why
    the event was treated as credit/debit/status, never a guess.
    """
    tokens = _event_tokens(event)
    # Credit evidence wins over embedded status tokens: a pacs.002 carrying
    # ACCC is terminal credit, not an intermediate status.
    for key, val in tokens.items():
        if val in _CREDIT_TOKENS:
            return CLASS_CREDIT_EVIDENCE, f"{key}={val}"
    for key, val in tokens.items():
        if val in _REJECT_TOKENS:
            return CLASS_REJECTION, f"{key}={val}"
    for key, val in tokens.items():
        if val in _DEBIT_TOKENS:
            return CLASS_DEBIT_ADVICE, f"{key}={val}"
    # Structured ISO attachments: a pacs.002/pain.002/camt.054 whose inner
    # status field resolved to a terminal token above already returned.
    for key, val in tokens.items():
        if val in _INSTRUCTION_TOKENS:
            return CLASS_INSTRUCTION, f"{key}={val}"
        if val in _STATUS_TOKENS:
            return CLASS_STATUS_UPDATE, f"{key}={val}"
    # camt.054 ledger-entry shape from bank-ledger-ingestion
    entry = event.get("entry")
    if isinstance(entry, dict):
        direction = str(entry.get("direction", "")).strip().upper()
        if direction == "CREDIT":
            return CLASS_CREDIT_EVIDENCE, "entry.direction=CREDIT"
        if direction == "DEBIT":
            return CLASS_DEBIT_ADVICE, "entry.direction=DEBIT"
    return CLASS_UNKNOWN, "no classification-bearing field matched"


def detect_early_ack(event: Dict[str, Any]) -> Tuple[bool, str]:
    """Detect beneficiary-side acceptance-for-settlement — the early-ACK trigger.

    Returns (True, basis) when an observed event carries an accepted-family
    status token (ACCP/ACSC/ACSP/ACWC/ACWP), meaning the destination agent
    accepted the instruction for settlement prior to posting. Credit evidence,
    rejections, instructions and mere receipt (PDNG/RCVD) are not early ACKs.
    An event that ALSO carries a terminal credit or rejection token never
    produces an early ACK — finality evidence always supersedes acceptance.
    """
    tokens = _event_tokens(event)
    for val in tokens.values():
        if val in _CREDIT_TOKENS or val in _REJECT_TOKENS:
            return False, "terminal credit/rejection token present"
    for key, val in tokens.items():
        if val in _EARLY_ACK_TOKENS:
            return True, f"{key}={val}"
    return False, "no acceptance-bearing field matched"


def build_early_ack_envelope(
    event: Dict[str, Any],
    basis: str,
    bank_key: str,
    bank_slug: str,
    bank_bic: str,
    node_id: str,
    correlation_id: str,
    provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Signed early-ACK envelope for the escrow-release path.

    Same provenance/correlation surface as the evidence envelope — including
    ``instructionId`` / ``endToEndId`` / ``uetr`` and ``upstreamDigest`` (the
    sha256 over the observed bytes, usable as the instructionHash the escrow
    contract verifies the release against) — re-typed as EARLY_ACK so the
    consumer cannot mistake acceptance for posted-credit finality.
    """
    envelope = build_evidence_envelope(
        event, CLASS_EARLY_ACK, basis,
        bank_key, bank_slug, bank_bic, node_id, correlation_id,
        provenance=provenance,
    )
    envelope["messageType"] = "RTN_EARLY_ACK"
    envelope["earlyAck"] = True
    return envelope


def _first_present(fields: Dict[str, Any], *keys: str) -> str:
    for k in keys:
        v = fields.get(k)
        if v:
            return str(v)
    return ""


def build_evidence_envelope(
    event: Dict[str, Any],
    rtn_class: str,
    basis: str,
    bank_key: str,
    bank_slug: str,
    bank_bic: str,
    node_id: str,
    correlation_id: str,
    provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Typed evidence envelope for the universal-settlement callback.

    Carries provenance (bank, node, digest of the upstream payload) plus the
    correlation identifiers USETLE needs: instructionId / endToEndId / uetr /
    koreId. The raw payload is NOT echoed — a sha256 digest proves the bytes
    without replicating potentially sensitive bank content.

    ``provenance`` is the pairing-guard stamp. Absent or untrusted, the
    envelope still carries bankId/bankBic as *routing* identity, but
    ``issuance`` lands as INTERNAL_OBSERVATION — never BANK_DELEGATED — so
    downstream cannot mistake an unpaired observation for bank-issued.
    """
    canon = event.get("canonical") if isinstance(event.get("canonical"), dict) else {}
    entry = event.get("entry") if isinstance(event.get("entry"), dict) else {}
    raw = event.get("raw", event)
    merged: Dict[str, Any] = {}
    if isinstance(raw, dict):
        merged.update(raw)
    merged.update(canon)
    merged.update(entry)
    merged.update({k: v for k, v in event.items()
                   if k not in ("canonical", "entry", "raw")})
    raw_bytes = json.dumps(event, separators=(",", ":"), sort_keys=True,
                           default=str).encode("utf-8")
    return {
        "messageType": f"RTN_{rtn_class}",
        "rtnClass": rtn_class,
        "classificationBasis": basis,
        "bankId": bank_key,
        "bankCode": bank_key,
        "bankSlug": bank_slug,
        "bankBic": bank_bic,
        "nodeId": node_id,
        "instructionId": _first_present(
            merged, "instructionId", "instruction_id", "transferId", "transfer_id"
        ),
        "endToEndId": _first_present(merged, "endToEndId", "end_to_end_id", "e2e"),
        "uetr": _first_present(merged, "uetr", "UETR"),
        "koreId": _first_present(merged, "koreId", "kore_id"),
        "providerReference": _first_present(
            merged, "providerReference", "bankReference", "bankTransactionId",
            "accountServicerReference", "reference",
        ),
        "amount": merged.get("amount"),
        "currency": merged.get("currency"),
        "observedAt": merged.get("observedAt")
        or merged.get("valueDate")
        or datetime.now(timezone.utc).isoformat(),
        "upstreamDigest": "sha256:" + hashlib.sha256(raw_bytes).hexdigest(),
        "upstreamBytes": len(raw_bytes),
        "correlationId": correlation_id,
        "provenance": provenance
        or {"trusted": False, "issuance": "INTERNAL_OBSERVATION"},
    }


def post_rtn_evidence(
    universal_settlement_url: str,
    evidence_path: str,
    envelope: Dict[str, Any],
    timeout: Optional[float] = None,
) -> Dict[str, Any]:
    """POST the envelope to universal-settlement. Transient transport errors
    are retried a bounded number of times then raised; a non-2xx is returned,
    not raised, so the caller can surface the real status (a 404 means the
    endpoint is not deployed — that is reported, not hidden)."""
    if timeout is None:
        timeout = _CALLBACK_TIMEOUT_S
    secret = os.environ.get("ICI_WEBHOOK_SECRET", "")
    body = json.dumps(envelope, separators=(",", ":"), sort_keys=True,
                      default=str).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Correlation-Id": envelope["correlationId"],
    }
    if secret:
        headers["X-Kore-Signature"] = "sha256=" + hmac.new(
            secret.encode("utf-8"), body, hashlib.sha256
        ).hexdigest()
    token = os.environ.get("RTN_CALLBACK_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = universal_settlement_url.rstrip("/") + evidence_path
    last_exc: Optional[Exception] = None
    for attempt in range(1, _CALLBACK_ATTEMPTS + 1):
        try:
            resp = httpx.post(url, content=body, headers=headers,
                              timeout=timeout)
            break
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt >= _CALLBACK_ATTEMPTS:
                raise
            delay = _CALLBACK_BACKOFF_S * (2 ** (attempt - 1)) + random.uniform(
                0, _CALLBACK_BACKOFF_S
            )
            logger.warning(
                "rtn callback attempt %d/%d failed (%s); retrying in %.2fs",
                attempt, _CALLBACK_ATTEMPTS, exc, delay,
            )
            time.sleep(delay)
    else:
        raise last_exc  # type: ignore[misc]
    return {
        "httpStatus": resp.status_code,
        "correlationId": envelope["correlationId"],
        "callbackResponse": resp.text[:300],
        "callbackUrl": url,
    }
