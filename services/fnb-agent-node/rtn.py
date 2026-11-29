"""Rail Termination Node (RTN) evidence contract.

The FNB agent node IS the RTN for the FNB rail: it terminates the rail leg and
emits the beneficiary-bank evidence the universal-settlement engine finalises
on (``finalityOn: credit_evidence`` in the runbook contract). Ported from
``services/bank-agent-node/bank_agent/rtn.py`` — the contract, token tables and
envelope shape are intentionally identical across bank agents; only the
transport differs (stdlib ``urllib`` here to match this node's dependency
profile — no httpx).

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
and in the node descriptor — never reported as delivered.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("fnb-agent.rtn")

# RTN observation classes — the universalSettlement contract's evidence types.
CLASS_INSTRUCTION = "INSTRUCTION"  # dispatch leg seen by the RTN
CLASS_STATUS_UPDATE = "STATUS_UPDATE"  # intermediate bank status (PDNG/ACCP)
CLASS_DEBIT_ADVICE = "DEBIT_ADVICE"  # source-side debit evidence (MT900/DBIT)
CLASS_CREDIT_EVIDENCE = "CREDIT_EVIDENCE"  # terminal beneficiary credit (pacs.002 ACCC / MT910 / camt.054 CRDT)
CLASS_REJECTION = "REJECTION"  # bank rejection (pacs.002 RJCT / pain.002 RJCT)
CLASS_UNKNOWN = "UNKNOWN"  # observed but not classifiable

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

# Canonical payment_truth EvidenceClass per RTN class. The label names the
# class of evidence the envelope CLAIMS to carry — it never upgrades:
#   CREDIT_EVIDENCE -> beneficiary_credit (terminal beneficiary credit)
#   DEBIT_ADVICE    -> rail_settlement (debit leg executed on the rail)
# Every other class (acceptance, status, rejection, instruction, unknown,
# EARLY_ACK) maps to None — explicitly NOT settlement or credit evidence.
_CANONICAL_CLASS = {
    CLASS_CREDIT_EVIDENCE: "beneficiary_credit",
    CLASS_DEBIT_ADVICE: "rail_settlement",
}

# messageType/type/status tokens observed on the rails, mapped to RTN classes.
_CREDIT_TOKENS = {
    "ACCC",
    "CRDT_CONFIRMED",
    "CREDIT_CONFIRMED",
    "DESTINATION_CREDIT_CONFIRMED",
    "MT910",
    "PACS002_ACCC",
    "CAMT054_CRDT",
}
_DEBIT_TOKENS = {"MT900", "DBIT_CONFIRMED", "DEBIT_CONFIRMED", "CAMT054_DBIT"}
_REJECT_TOKENS = {"RJCT", "REJECTED", "NRTG", "PACS002_RJCT", "PAIN002_RJCT"}
_STATUS_TOKENS = {
    "ACCP",
    "ACSC",
    "ACSP",
    "PDNG",
    "RCVD",
    "ACWC",
    "ACWP",
    "PAIN002",
    "PACS002",
    "ACK",
}
_INSTRUCTION_TOKENS = {
    "INSTRUCTION",
    "PAYMENT_INSTRUCTION",
    "PACS008",
    "PAIN001",
    "DISPATCH",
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
        "messageType",
        "message_type",
        "type",
        "status",
        "ackStatus",
        "documentType",
        "msgType",
        "eventType",
        "groupStatus",
        "transactionStatus",
        "txStatus",
        "creditDebit",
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
    # Ledger-entry shape: an FNB canonical observation carries its direction at
    # the entry level (CREDIT = beneficiary credited = terminal credit evidence;
    # DEBIT = source-side debit advice).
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
) -> Dict[str, Any]:
    """Signed early-ACK envelope for the escrow-release path.

    Same provenance/correlation surface as the evidence envelope — including
    ``instructionId`` / ``endToEndId`` / ``uetr`` and ``upstreamDigest`` (the
    sha256 over the observed bytes, usable as the instructionHash the escrow
    contract verifies the release against) — re-typed as EARLY_ACK so the
    consumer cannot mistake acceptance for posted-credit finality.
    """
    envelope = build_evidence_envelope(
        event,
        CLASS_EARLY_ACK,
        basis,
        bank_key,
        bank_slug,
        bank_bic,
        node_id,
        correlation_id,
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
) -> Dict[str, Any]:
    """Typed evidence envelope for the universal-settlement callback.

    Carries provenance (bank, node, digest of the upstream payload) plus the
    correlation identifiers USETLE needs: instructionId / endToEndId / uetr /
    koreId. The raw payload is NOT echoed — a sha256 digest proves the bytes
    without replicating potentially sensitive bank content.
    """
    canon = event.get("canonical") if isinstance(event.get("canonical"), dict) else {}
    entry = event.get("entry") if isinstance(event.get("entry"), dict) else {}
    raw = event.get("raw", event)
    merged: Dict[str, Any] = {}
    if isinstance(raw, dict):
        merged.update(raw)
    merged.update(canon)
    merged.update(entry)
    merged.update(
        {k: v for k, v in event.items() if k not in ("canonical", "entry", "raw")}
    )
    raw_bytes = json.dumps(
        event, separators=(",", ":"), sort_keys=True, default=str
    ).encode("utf-8")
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
            merged,
            "providerReference",
            "bankReference",
            "bankTransactionId",
            "accountServicerReference",
            "reference",
        ),
        "amount": merged.get("amount"),
        "currency": merged.get("currency"),
        "observedAt": merged.get("observedAt")
        or merged.get("valueDate")
        or merged.get("eventTimestamp")
        or datetime.now(timezone.utc).isoformat(),
        "upstreamDigest": "sha256:" + hashlib.sha256(raw_bytes).hexdigest(),
        "upstreamBytes": len(raw_bytes),
        "correlationId": correlation_id,
        # Canonical payment_truth EvidenceClass this envelope claims (None
        # for non-terminal classes — never an upgrade).
        "canonicalEvidenceClass": _CANONICAL_CLASS.get(rtn_class),
        # Beneficiary-destination preservation: the account the instruction
        # names, carried verbatim when the upstream event supplied one.
        "beneficiaryDestination": _first_present(
            merged,
            "beneficiaryAccount",
            "beneficiary_account",
            "creditorAccount",
            "creditor_account",
            "destinationAccount",
            "destination_account",
        ),
    }


def post_rtn_evidence(
    universal_settlement_url: str,
    evidence_path: str,
    envelope: Dict[str, Any],
    timeout: float = 30.0,
    secret: Optional[str] = None,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    """POST the envelope to universal-settlement.

    A non-2xx is returned, not raised, so the caller can surface the real
    status (a 404 means the endpoint is not deployed — that is reported, not
    hidden). Transport failures raise so the caller marks the callback FAILED;
    a returned httpStatus is always the true wire status.
    """
    secret = secret or os.environ.get("ICI_WEBHOOK_SECRET", "")
    token = token or os.environ.get("RTN_CALLBACK_TOKEN", "")
    body = json.dumps(
        envelope, separators=(",", ":"), sort_keys=True, default=str
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Correlation-Id": envelope["correlationId"],
    }
    if secret:
        headers["X-Kore-Signature"] = (
            "sha256="
            + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = universal_settlement_url.rstrip("/") + evidence_path
    request = urllib.request.Request(url, data=body, method="POST", headers=headers)
    try:
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            raise urllib.error.URLError("universal settlement URL must be http(s)")
        # Scheme checked above; only http(s) reaches urlopen.
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # nosec B310
            return {
                "httpStatus": resp.status,
                "correlationId": envelope["correlationId"],
                "callbackResponse": resp.read(300).decode("utf-8", "replace"),
                "callbackUrl": url,
            }
    except urllib.error.HTTPError as exc:
        # An HTTP refusal is a wire answer, not a transport failure — return it
        # verbatim so the caller reports the real status.
        return {
            "httpStatus": exc.code,
            "correlationId": envelope["correlationId"],
            "callbackResponse": exc.read(300).decode("utf-8", "replace"),
            "callbackUrl": url,
        }
