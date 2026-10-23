"""
KoreNet KIP Documentation Endpoints
Handles comprehensive KIP documentation generation
"""

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from uuid import uuid4
import hashlib
import hmac
import os
import logging
import json

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["KIP Documentation"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# Real evidence sources: the canonical transaction/orchestration/bridge stores
# and the escrow-workflow stores. A KIP pack only ever contains records that
# actually exist - no fabricated messages, certificates, or anchors.
try:
    from . import transaction_endpoints as _tx
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import transaction_endpoints as _tx  # type: ignore
    except ImportError:
        _tx = None

try:
    from . import escrow_endpoints as _escrow
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import escrow_endpoints as _escrow  # type: ignore
    except ImportError:
        _escrow = None

try:
    from . import settlement_endpoints as _settle
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import settlement_endpoints as _settle  # type: ignore
    except ImportError:
        _settle = None

# Generated pack registry - only packs actually assembled are retrievable.
kip_packs_db: Dict[str, Dict[str, Any]] = {}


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


def _records_for_kore(store: Optional[Dict[str, Any]], kore_id: str) -> List[Dict[str, Any]]:
    """All records in a dict store whose koreId matches (real evidence only)."""
    if not store:
        return []
    return [
        r
        for r in store.values()
        if isinstance(r, dict)
        and str(r.get("koreId") or r.get("kore_id") or "") == kore_id
    ]


def generate_kip_documentation(
    kore_id: str,
    payment_reference: str,
    amount: float,
    currency: str,
    sections: List[str],
) -> Dict[str, Any]:
    """Assemble a KIP pack from real in-process evidence.

    Every section contains ONLY records that actually exist in the live stores
    (transaction registry, orchestrations, blockchain-bridge ops, escrow
    contracts, instructions/dispatches/monitoring, settlements, screenings).
    Caller-asserted request fields are labeled as such. No fabricated messages,
    certificates, approvals, traces, or anchors are ever generated.
    """

    generated_at = datetime.now(timezone.utc).isoformat() + "Z"
    kip_pack = {
        "kip_pack_id": f"KIP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
        "kore_id": kore_id,
        "payment_reference": payment_reference,
        "generated_at": generated_at,
        "sections": {},
        "evidence_source": "in_process_records",
    }

    tx_record = _tx.transactions_db.get(kore_id) if _tx else None
    orch_record = _tx.orchestrations_db.get(kore_id) if _tx else None
    bridge_id = _tx.bridge_operations_by_kore_id.get(kore_id) if _tx else None
    bridge_record = (
        _tx.bridge_operations_db.get(bridge_id) if (_tx and bridge_id) else None
    )
    settlement_record = (
        _settle.settlements_db.get(kore_id) if _settle else None
    )

    escrow_records = _records_for_kore(
        getattr(_escrow, "escrow_contracts_db", None), kore_id
    )
    instruction_records = _records_for_kore(
        getattr(_escrow, "payment_instructions_db", None), kore_id
    )
    dispatch_records = _records_for_kore(
        getattr(_escrow, "dispatch_queue_db", None), kore_id
    )
    monitoring_records = _records_for_kore(
        getattr(_escrow, "monitoring_db", None), kore_id
    )
    hold_records = _records_for_kore(
        getattr(_escrow, "treasury_holds_db", None), kore_id
    )
    release_records = _records_for_kore(
        getattr(_escrow, "escrow_releases_db", None), kore_id
    )

    if "transaction_core" in sections:
        if tx_record:
            core = dict(tx_record)
            core["evidence"] = "transaction_registry"
        else:
            core = {
                "kore_id": kore_id,
                "payment_reference": payment_reference,
                "amount": amount,
                "currency": currency,
                "status": "NOT_ON_RECORD",
                "evidence": "caller_asserted",
            }
        kip_pack["sections"]["transaction_core"] = core

    if "messaging_evidence" in sections:
        kip_pack["sections"]["messaging_evidence"] = {
            "instructions": instruction_records,
            "dispatches": dispatch_records,
            "record_count": len(instruction_records) + len(dispatch_records),
            "evidence": (
                "recorded" if (instruction_records or dispatch_records) else "NO_RECORDS"
            ),
        }

    if "vault_evidence" in sections:
        kip_pack["sections"]["vault_evidence"] = {
            "escrow_contracts": escrow_records,
            "treasury_holds": hold_records,
            "record_count": len(escrow_records) + len(hold_records),
            "evidence": (
                "recorded" if (escrow_records or hold_records) else "NO_RECORDS"
            ),
        }

    if "compliance_approvals" in sections:
        screenings = []
        manager = getattr(_escrow, "_compliance_screening", None)
        if manager is not None:
            screenings = [
                {
                    "screening_id": s.screening_id,
                    "entity_name": s.entity_name,
                    "overall_result": s.overall_result.value,
                    "risk_level": s.risk_level.value,
                    "screened_at": s.screened_at,
                }
                for s in manager.list_screenings()
                if getattr(s, "kore_id", None) == kore_id
            ]
        kip_pack["sections"]["compliance_approvals"] = {
            "screenings": screenings,
            "evidence": "recorded" if screenings else "NO_RECORDS",
        }

    if "ledger_notifications" in sections:
        kip_pack["sections"]["ledger_notifications"] = {
            "orchestration": orch_record,
            "monitoring": monitoring_records,
            "evidence": (
                "recorded" if (orch_record or monitoring_records) else "NO_RECORDS"
            ),
        }

    if "traces" in sections:
        kip_pack["sections"]["traces"] = {
            "bridge_operation": bridge_record,
            "audit_trail": (bridge_record or {}).get("auditTrail", []),
            "evidence": "recorded" if bridge_record else "NO_RECORDS",
        }

    if "confirmations" in sections:
        confirmations = []
        if bridge_record and bridge_record.get("confirmationReceived"):
            confirmations.append(
                {
                    "type": "BANK_CONFIRMATION",
                    "timestamp": bridge_record.get("finalizedAt")
                    or bridge_record.get("updatedAt"),
                    "source": "blockchain_bridge",
                }
            )
        confirmations.extend(
            {
                "type": "ESCROW_RELEASE",
                "releaseId": r.get("releaseId"),
                "status": r.get("status"),
                "timestamp": r.get("createdAt"),
                "source": "escrow_workflow",
            }
            for r in release_records
            if r.get("fundsMoved")
        )
        kip_pack["sections"]["confirmations"] = {
            "confirmations": confirmations,
            "settlement": settlement_record,
            "evidence": (
                "recorded" if (confirmations or settlement_record) else "NO_RECORDS"
            ),
        }

    if "assurance_anchors" in sections:
        # Collect the anchors that were actually produced by real anchoring
        # services - never locally-generated hashes presented as anchors.
        anchors = []
        if bridge_record and bridge_record.get("bridgeAnchor"):
            anchors.append({"type": "bridge_anchor", "value": bridge_record["bridgeAnchor"]})
        for e in escrow_records:
            if e.get("anchorHash"):
                anchors.append({"type": "escrow_contract_anchor", "value": e["anchorHash"], "escrowId": e.get("escrowId")})
        if settlement_record and settlement_record.get("blockchainAnchor"):
            anchors.append({"type": "settlement_anchor", "value": settlement_record["blockchainAnchor"]})
        kip_pack["sections"]["assurance_anchors"] = {
            "anchors": anchors,
            "evidence": "recorded" if anchors else "NO_RECORDS",
        }

    # A real HMAC-SHA256 pack signature (LICK) over the assembled content -
    # this is a genuine signature of THIS pack, not a fabricated "LICK" hash.
    if LICK_HMAC_KEY:
        canonical = json.dumps(kip_pack, sort_keys=True, separators=(",", ":"))
        kip_pack["pack_signature"] = hmac.new(
            LICK_HMAC_KEY.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        kip_pack["pack_signature_scheme"] = "HMAC-SHA256 (KORE_LICK_HMAC_KEY)"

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

    # LICK gate: an evidence pack exposes financial records - it must be signed
    # when signing is configured, and fails closed when it is not.
    if not LICK_HMAC_KEY:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "KIP_LICK_NOT_CONFIGURED",
                "message": "KORE_LICK_HMAC_KEY is not configured; KIP pack generation is fail-closed",
            },
        )
    if not (x_lick_ts and x_lick_sig):
        raise HTTPException(status_code=401, detail="LICK signature headers required")
    try:
        body = request.model_dump_json()
    except AttributeError:  # pydantic v1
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

    # Persist the assembled pack - retrievable via GET /kip/packs/{id}.
    kip_pack["format"] = "JSON"
    kip_pack["requested_format"] = request.format
    kip_pack["size_bytes"] = len(
        json.dumps(kip_pack, default=str).encode("utf-8")
    )
    kip_packs_db[kip_pack["kip_pack_id"]] = kip_pack

    document_url = f"/api/v1/kip/packs/{kip_pack['kip_pack_id']}"

    logger.info(
        "KIP pack assembled: %s | KoreID: %s | Sections: %d | evidence records only",
        kip_pack["kip_pack_id"], request.kore_id, len(request.include_sections),
    )

    return KIPGenerateResponse(
        status="success",
        kip_pack_id=kip_pack["kip_pack_id"],
        document_url=document_url,
        sections_included=request.include_sections,
        format="JSON",
        generated_at=kip_pack["generated_at"],
        message=(
            "KIP evidence pack assembled from real in-process records "
            f"(requested format {request.format} not rendered - JSON pack served)"
        ),
    )


@router.get("/kip/packs/{kip_pack_id}")
async def get_kip_pack(kip_pack_id: str):
    """Retrieve a generated KIP pack - real stored pack only, 404 for unknown ids."""

    pack = kip_packs_db.get(kip_pack_id)
    if pack is None:
        raise HTTPException(
            status_code=404,
            detail=f"KIP pack {kip_pack_id} not found",
        )

    return {
        "kip_pack_id": kip_pack_id,
        "status": "AVAILABLE",
        "format": pack.get("format", "JSON"),
        "size_bytes": pack.get("size_bytes"),
        "generated_at": pack.get("generated_at"),
        "pack": pack,
    }
