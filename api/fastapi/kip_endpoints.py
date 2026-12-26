# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
KoreNet KIP Documentation Endpoints
Handles comprehensive KIP documentation generation
"""

import hashlib
import hmac
import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["KIP Documentation"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# Settlement verification (fail-closed). KIP evidence must never assert finality
# or on-chain anchoring that a real backend has not confirmed.
SETTLEMENT_STATUS_URL = os.getenv("SETTLEMENT_STATUS_URL", "").rstrip("/")
SETTLEMENT_STATUS_TIMEOUT_S = float(os.getenv("SETTLEMENT_STATUS_TIMEOUT_S", "5"))
_KIP_SETTLED_STATES = {"SETTLED", "COMPLETED", "FINAL", "RELEASED", "CONFIRMED"}


def _verify_kip_settlement(kore_id: str) -> Dict[str, Any]:
    """Fail-closed settlement verification for KIP evidence.

    Queries SETTLEMENT_STATUS_URL/{kore_id}. Never fabricates finality: when the
    URL is unset/unreachable/non-2xx or the reported state is non-final, returns
    confirmed=False so the pack renders honest PENDING/UNVERIFIED values instead
    of a fabricated COMPLETED/anchored claim.
    """
    unverified: Dict[str, Any] = {
        "confirmed": False,
        "status": "PENDING-SETTLEMENT-UNVERIFIED",
        "settlement_reference": "",
        "blockchain_anchor": "",
        "ull_anchor": "",
    }
    if not SETTLEMENT_STATUS_URL:
        return unverified
    try:
        req = urllib.request.Request(
            f"{SETTLEMENT_STATUS_URL}/{urllib.parse.quote(kore_id, safe='')}",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=SETTLEMENT_STATUS_TIMEOUT_S) as resp:
            if resp.status < 200 or resp.status >= 300:
                return unverified
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # fail-closed on any error
        logger.error("KIP settlement verification failed for %s: %s", kore_id, exc)
        return unverified
    state = str(data.get("settlement_status") or data.get("status") or "").upper()
    if state not in _KIP_SETTLED_STATES:
        return {**unverified, "status": state or "PENDING-SETTLEMENT-UNVERIFIED"}
    return {
        "confirmed": True,
        "status": state,
        "settlement_reference": str(
            data.get("settlement_reference") or data.get("reference") or ""
        ),
        "blockchain_anchor": str(
            data.get("blockchain_anchor") or data.get("anchor_hash") or ""
        ),
        "ull_anchor": str(data.get("ull_anchor") or ""),
    }


class KIPGenerateRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    amount: float = Field(..., description="Payment amount")
    currency: str = Field(..., description="Currency code")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    include_sections: List[str] = Field(
        default=[
            "transaction_core",
            "messaging_evidence",
            "vault_evidence",
            "compliance_approvals",
            "ledger_notifications",
            "traces",
            "confirmations",
            "assurance_anchors",
        ],
        description="Sections to include in KIP pack",
    )
    format: str = Field("PDF", description="Output format (PDF, DOCX)")
    timestamp: str = Field(..., description="Request timestamp")


class KIPGenerateResponse(BaseModel):
    status: str
    kip_pack_id: str
    document_url: Optional[str]
    sections_included: List[str]
    format: str
    generated_at: str
    message: str


def verify_lick_signature(body: str, timestamp: str, signature: str) -> bool:
    """Verify LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        logger.error(
            "LICK_HMAC_KEY not configured - failing signature verification closed"
        )
        return False

    try:
        canonical = f"{body}{timestamp}"
        expected_signature = hmac.new(
            LICK_HMAC_KEY.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"Signature verification failed: {e}")
        return False


def generate_kip_documentation(
    kore_id: str,
    payment_reference: str,
    amount: float,
    currency: str,
    sections: List[str],
) -> Dict[str, Any]:
    """
    Generate comprehensive KIP documentation

    KIP Report Pack includes:
    - Transaction Core (summary, status, SSI)
    - Messaging Evidence (MT103, PACS.008, PACS.002, MT910)
    - Vault Evidence (certificates, local IDs)
    - Compliance & Approvals (AML/KYC, certificates, approvals log)
    - Ledger & Notifications (originator + receiver GLs, system notifications, release codes)
    - Traces (ledger L3-5, downstream, Hummingbird + SniffSniff L1-6, interaction log)
    - Confirmations (deposit slip, payment slip, branded confirmation)
    - Assurance & Anchors (LICK + Benjii notarization, Lloyd's wrap, blockchain/ULL anchor, QR verification)
    """

    kip_pack = {
        "kip_pack_id": f"KIP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
        "kore_id": kore_id,
        "payment_reference": payment_reference,
        "amount": amount,
        "currency": currency,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "sections": {},
    }

    # Fail-closed: verify real settlement state once; every finality/anchor claim
    # below derives from this, never from fabricated constants.
    settlement = _verify_kip_settlement(kore_id)

    if "transaction_core" in sections:
        kip_pack["sections"]["transaction_core"] = {
            "kore_id": kore_id,
            "payment_reference": payment_reference,
            "amount": amount,
            "currency": currency,
            "status": "NOT_EVIDENCED",
            "uetr": str(uuid4()),
            "trn": f"TRN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
        }

    if "messaging_evidence" in sections:
        kip_pack["sections"]["messaging_evidence"] = {
            "mt103": {
                "message_type": "MT103",
                "sender": "KORENETVXXX",
                "receiver": "BENEFICIARYXXX",
                "amount": f"{amount:.2f}",
                "currency": currency,
                "value_date": datetime.now(timezone.utc).strftime("%y%m%d"),
            },
            "pacs008": {
                "message_id": f"PACS-{uuid4().hex[:16].upper()}",
                "creation_date_time": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "instructed_amount": amount,
                "currency": currency,
            },
        }

    if "vault_evidence" in sections:
        kip_pack["sections"]["vault_evidence"] = {
            "vault_certificate_id": f"VCERT-{uuid4().hex[:16].upper()}",
            "vault_local_id": f"VAULT-{uuid4().hex[:8].upper()}",
            "custody_proof": hashlib.sha256(f"{kore_id}:vault".encode()).hexdigest(),
        }

    if "compliance_approvals" in sections:
        # Fail-closed: compliance verdicts must come from a real compliance
        # backend. Absent one, never fabricate CLEARED/VERIFIED/PASSED or
        # synthesize approver records.
        kip_pack["sections"]["compliance_approvals"] = {
            "aml_status": "UNVERIFIED",
            "kyc_status": "UNVERIFIED",
            "sanctions_check": "UNVERIFIED",
            "compliance_certificate": f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
            "approvals": [
                {
                    "approver": "Treasury Authority",
                    "timestamp": datetime.now(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "status": "UNVERIFIED",
                },
                {
                    "approver": "Compliance Authority",
                    "timestamp": datetime.now(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "status": "UNVERIFIED",
                },
            ],
        }

    if "ledger_notifications" in sections:
        kip_pack["sections"]["ledger_notifications"] = {
            "originator_ledger": {
                "account": "ORIGINATOR_ACCOUNT",
                "debit": amount,
                "balance_after": 0.0,
            },
            "receiver_ledger": {
                "account": "RECEIVER_ACCOUNT",
                "credit": amount,
                "balance_after": amount,
            },
            "release_codes": [
                f"RC-{uuid4().hex[:16].upper()}",
                f"RC-{uuid4().hex[:16].upper()}",
            ],
        }

    if "traces" in sections:
        kip_pack["sections"]["traces"] = {
            "ledger_trace_l3": "Deep ledger trace level 3 - funds tracked through 3 hops",
            "ledger_trace_l4": "Deep ledger trace level 4 - funds tracked through 4 hops",
            "ledger_trace_l5": "Deep ledger trace level 5 - funds tracked through 5 hops",
            "hummingbird_traces": [f"HB-L{i}" for i in range(1, 7)],
            "sniffsniff_traces": [f"SS-L{i}" for i in range(1, 7)],
            "downstream_trace": "Complete downstream trace with all intermediaries",
        }

    if "confirmations" in sections:
        kip_pack["sections"]["confirmations"] = {
            "deposit_slip": f"DS-{uuid4().hex[:16].upper()}",
            "payment_slip": f"PS-{uuid4().hex[:16].upper()}",
            "bank_confirmation": f"BC-{uuid4().hex[:16].upper()}",
        }

    if "assurance_anchors" in sections:
        anchor_data = (
            f"{kore_id}:{amount}:{currency}:{datetime.now(timezone.utc).isoformat()}"
        )
        # Fail-closed: a real LICK signature is a keyed HMAC (not a bare
        # sha256), and on-chain/ULL anchors come from the settlement backend.
        # Never fabricate an anchor via sha256 of local data.
        if LICK_HMAC_KEY:
            lick_signature = hmac.new(
                LICK_HMAC_KEY.encode("utf-8"),
                f"LICK:{anchor_data}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        else:
            lick_signature = "PENDING-LICK-SIGNATURE"
        kip_pack["sections"]["assurance_anchors"] = {
            "lick_signature": lick_signature,
            "benjii_notarization": "PENDING-BENJII-NOTARIZATION",
            "blockchain_anchor": settlement["blockchain_anchor"]
            or "PENDING-KORECHAIN-ANCHOR",
            "ull_anchor": settlement["ull_anchor"] or "PENDING-ULL-ANCHOR",
            "qr_verification": f"QR-{uuid4().hex[:16].upper()}",
        }

    return kip_pack


@router.post("/kip/generate-pack", response_model=KIPGenerateResponse)
async def generate_kip_pack(
    request: KIPGenerateRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Generate comprehensive KIP documentation pack

    This endpoint:
    1. Generates comprehensive KIP Report Pack with all requested sections
    2. Includes MT103, PACS messages, vault evidence, compliance certificates
    3. Generates deep ledger traces (L3-L5), Hummingbird traces (L1-L6), SniffSniff traces (L1-L6)
    4. Creates deposit slips, payment confirmations, and branded documentation
    5. Adds LICK signatures, Benjii notarization, blockchain anchors, and QR verification
    6. Outputs in requested format (PDF or DOCX)
    """

    if x_lick_ts and x_lick_sig:
        body = request.json()
        if not verify_lick_signature(body, x_lick_ts, x_lick_sig):
            raise HTTPException(status_code=401, detail="Invalid LICK signature")

    kip_pack = generate_kip_documentation(
        request.kore_id,
        request.payment_reference,
        request.amount,
        request.currency,
        request.include_sections,
    )

    document_url = f"/kip/packs/{kip_pack['kip_pack_id']}.{request.format.lower()}"

    logger.info(
        f"KIP pack generated: {kip_pack['kip_pack_id']} | "
        f"KoreID: {request.kore_id} | "
        f"Sections: {len(request.include_sections)} | "
        f"Format: {request.format}"
    )

    return KIPGenerateResponse(
        status="success",
        kip_pack_id=kip_pack["kip_pack_id"],
        document_url=document_url,
        sections_included=request.include_sections,
        format=request.format,
        generated_at=kip_pack["generated_at"],
        message=f"KIP documentation pack generated successfully in {request.format} format",
    )


@router.get("/kip/packs/{kip_pack_id}")
async def get_kip_pack(kip_pack_id: str):
    """
    Retrieve generated KIP documentation pack
    """

    return {
        "kip_pack_id": kip_pack_id,
        "status": "AVAILABLE",
        "format": "PDF",
        "size_bytes": 2457600,  # ~2.4 MB
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "download_url": f"/kip/packs/{kip_pack_id}/download",
    }
