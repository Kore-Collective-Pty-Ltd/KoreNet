"""RTN callback for Postman — same settlement-callback contract as bank-agent.

Postman reports ONLY ``STATUS_UPDATE`` (``DELIVERED_TO_POSTBOX``): the drop
into the postbox is KoreNet-side delivery evidence, never bank posting
acceptance and never beneficiary credit. Bank-origin evidence still arrives
via the bank's own RTN path when the bank picks up and posts the instruction.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import httpx

logger = logging.getLogger("postman.rtn")

DELIVERY_STATUS = "DELIVERED_TO_POSTBOX"

# Early acknowledgement — NOT a finality evidence class. Mirrors the
# bank-agent-node/fnb-agent-node contract: when the delivered envelope carries
# a beneficiary-side accepted-for-settlement status (ACCP/ACSC/ACSP/ACWC/ACWP),
# a distinctly-typed RTN_EARLY_ACK is emitted alongside the delivery evidence
# so the escrow oracle can release ahead of bank posting. A bare postbox
# delivery is never itself an early ACK — postman must not fabricate bank
# acceptance.
CLASS_EARLY_ACK = "EARLY_ACK"
_EARLY_ACK_TOKENS = {"ACCP", "ACSC", "ACSP", "ACWC", "ACWP"}
_TERMINAL_TOKENS = {
    "ACCC", "CRDT_CONFIRMED", "CREDIT_CONFIRMED", "DESTINATION_CREDIT_CONFIRMED",
    "MT910", "PACS002_ACCC", "CAMT054_CRDT",
    "RJCT", "REJECTED", "NRTG", "PACS002_RJCT", "PAIN002_RJCT",
}


def detect_early_ack(envelope: Dict[str, Any]) -> tuple:
    """Detect an acceptance-for-settlement token on the delivered envelope.

    Returns (True, basis) only when a real accepted-family status is present
    on the upstream envelope; DELIVERED_TO_POSTBOX, terminal credit/rejection
    tokens and receipt-only statuses (PDNG/RCVD) never produce one.
    """
    fields = envelope if isinstance(envelope, dict) else {}
    tokens: Dict[str, str] = {}
    for key in (
        "status", "ackStatus", "transactionStatus", "txStatus",
        "groupStatus", "bankStatus", "acceptanceStatus",
    ):
        v = fields.get(key)
        if v is not None:
            tokens[key] = str(v).strip().upper()
    for val in tokens.values():
        if val in _TERMINAL_TOKENS:
            return False, "terminal credit/rejection token present"
    for key, val in tokens.items():
        if val in _EARLY_ACK_TOKENS:
            return True, f"{key}={val}"
    return False, "no acceptance-bearing field matched"


def build_early_ack_envelope(
    envelope: Dict[str, Any],
    basis: str,
    vault_name: str,
    secret_name: str,
    digest: str,
    correlation_id: str,
) -> Dict[str, Any]:
    """Signed early-ACK envelope for the escrow-release path.

    Same provenance/correlation surface as the delivery envelope, re-typed as
    RTN_EARLY_ACK — postman forwards the bank-side acceptance signal, it does
    not originate credit evidence.
    """
    env = build_delivery_envelope(
        envelope, vault_name, secret_name, digest, correlation_id)
    env["messageType"] = "RTN_EARLY_ACK"
    env["rtnClass"] = CLASS_EARLY_ACK
    env["status"] = basis.split("=", 1)[-1]
    env["classificationBasis"] = basis
    env["earlyAck"] = True
    return env


def build_delivery_envelope(
    envelope: Dict[str, Any],
    vault_name: str,
    secret_name: str,
    digest: str,
    correlation_id: str,
) -> Dict[str, Any]:
    merged = envelope if isinstance(envelope, dict) else {}
    creditor = merged.get("creditor") if isinstance(merged.get("creditor"), dict) else {}

    def first(*keys: str) -> str:
        for k in keys:
            v = merged.get(k)
            if v:
                return str(v)
        return ""

    return {
        "messageType": "RTN_STATUS_UPDATE",
        "rtnClass": "STATUS_UPDATE",
        "status": DELIVERY_STATUS,
        "classificationBasis": "postman.postbox_write",
        "bankId": first("bankId", "bankCode"),
        "bankCode": first("bankCode", "bankId"),
        "bankSlug": first("bankSlug", "bankId").lower(),
        "bankBic": first("bankBic") or creditor.get("bic", ""),
        "nodeId": "postman",
        "postbox": {
            "vault": vault_name,
            "secretName": secret_name,
            "digest": digest,
        },
        "instructionId": first("instructionId", "instruction_id", "transferId"),
        "endToEndId": first("endToEndId", "end_to_end_id", "instructionId"),
        "uetr": first("uetr", "UETR"),
        "koreId": first("koreId", "kore_id"),
        "providerReference": f"postbox:{vault_name}/{secret_name}",
        "amount": merged.get("amount"),
        "currency": merged.get("currency"),
        "observedAt": datetime.now(timezone.utc).isoformat(),
        "upstreamDigest": digest,
        "correlationId": correlation_id,
        # Postbox delivery is KoreNet-internal transport evidence — it maps
        # to NO canonical payment_truth EvidenceClass (never rail settlement,
        # never beneficiary credit). Explicit null so consumers cannot
        # mistake the drop for bank-side posting.
        "canonicalEvidenceClass": None,
        # Beneficiary-destination preservation: the creditor account/BIC the
        # instruction names, carried verbatim from the delivered envelope.
        "beneficiaryDestination": (
            creditor.get("account")
            or first("beneficiaryAccount", "beneficiary_account",
                     "creditorAccount", "creditor_account",
                     "destinationAccount", "destination_account")
            or ""
        ),
        "creditorBic": creditor.get("bic", "") or first("creditorBic", "beneficiaryBic"),
    }


def post_rtn_evidence(
    universal_settlement_url: str,
    evidence_path: str,
    envelope: Dict[str, Any],
    timeout: float = 30.0,
) -> Dict[str, Any]:
    """POST to universal-settlement. Transport errors raise; non-2xx is
    returned so the caller can surface the real status."""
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
    resp = httpx.post(url, content=body, headers=headers, timeout=timeout)
    return {
        "httpStatus": resp.status_code,
        "correlationId": envelope["correlationId"],
        "callbackResponse": resp.text[:300],
        "callbackUrl": url,
    }
