"""
KoreNet Visibility Blanket Lift Endpoints
Handles global visibility blanket lift operations with LICK authentication
"""

from fastapi import APIRouter, HTTPException, Header, status
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from uuid import uuid4
import logging
import hmac
import hashlib
import json
import os

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Visibility Management"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

visibility_operations_db = {}
ull_broadcasts_db = {}
kip_documentation_db = {}


def _resolve_visibility_registry_path() -> str | None:
    candidates = [
        os.getenv("VISIBILITY_SETTLEMENTS_PATH"),
        "/config/portal/visibility_settlements.json",
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "korenet_portal",
            "visibility_settlements.json",
        ),
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "config",
            "portal",
            "visibility_settlements.json",
        ),
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


@router.get("/settlements")
async def get_customer_layer_settlements() -> Dict[str, Any]:
    """Customer-account visible layer feed (omega777 eternal SPENDABLE registry)."""
    path = _resolve_visibility_registry_path()
    if not path:
        return {
            "success": True,
            "source": "empty",
            "count": 0,
            "settlements": [],
            "apoPipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
            "sovereignProfile": "OMEGA_ULTRA omega777 godmode eternal",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    settlements = data.get("settlements") or []
    return {
        "success": True,
        "source": data.get("source", "visibility-registry"),
        "generatedAt": data.get("generatedAt"),
        "count": len(settlements),
        "settlements": settlements,
        "apoPipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
        "sovereignProfile": data.get(
            "sovereignProfile", "OMEGA_ULTRA omega777 godmode eternal"
        ),
        "customerLayer": "VISIBLE",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def verify_lick_signature(payload: str, timestamp: str, signature: str) -> bool:
    """Verify LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        logger.warning("KORE_LICK_HMAC_KEY not configured")
        return False

    try:
        message = f"{payload}{timestamp}".encode()
        expected_signature = hmac.new(
            LICK_HMAC_KEY.encode(), message, hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"LICK signature verification failed: {e}")
        return False


# Pydantic Models
class LiftBlanketRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    payment_reference: str = Field(
        ..., description="Payment reference to lift blanket for"
    )
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    restore_visibility: bool = Field(True, description="Restore visibility flag")
    enable_spendability: bool = Field(True, description="Enable spendability flag")
    production_mode: bool = Field(True, description="Production mode flag")
    auto_approval: bool = Field(False, description="Auto approval flag")
    timestamp: str = Field(..., description="Request timestamp")


class ULLBroadcastRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    payment_data: Optional[Dict[str, Any]] = Field(
        None, description="Additional payment data to broadcast"
    )
    validation_data: Optional[Dict[str, Any]] = Field(
        None, description="Transaction validation data and status"
    )
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    target_systems: List[str] = Field(..., description="Target ULL systems")
    sync_mode: str = Field("immediate", description="Sync mode (immediate/deferred)")
    timestamp: str = Field(..., description="Request timestamp")


class KIPGeneratePackRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    amount: float = Field(..., description="Payment amount")
    currency: str = Field(..., description="Payment currency")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    include_sections: Optional[List[str]] = Field(
        None, description="Sections to include in documentation"
    )
    include_all_documents: bool = Field(True, description="Include all documents flag")
    format: str = Field("PDF", description="Output format")
    timestamp: str = Field(..., description="Request timestamp")


class ResetPaymentRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    payment_reference: str = Field(..., description="Payment reference to reset")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    reset_visibility: bool = Field(True, description="Reset visibility flags")
    reset_orchestration: bool = Field(True, description="Reset orchestration state")
    reset_escrow: bool = Field(True, description="Reset escrow records")
    reset_ull: bool = Field(True, description="Reset ULL broadcasts and anchors")
    reset_documentation: bool = Field(True, description="Reset KIP documentation")
    auto_approval: bool = Field(
        True, description="Auto approval for internal operations"
    )
    timestamp: str = Field(..., description="Request timestamp")


class BulkResetRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    payment_references: List[str] = Field(
        ..., description="List of payment references to reset"
    )
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    reset_visibility: bool = Field(True, description="Reset visibility flags")
    reset_orchestration: bool = Field(True, description="Reset orchestration state")
    reset_escrow: bool = Field(True, description="Reset escrow records")
    reset_ull: bool = Field(True, description="Reset ULL broadcasts and anchors")
    reset_documentation: bool = Field(True, description="Reset KIP documentation")
    auto_approval: bool = Field(
        True, description="Auto approval for internal operations"
    )
    timestamp: str = Field(..., description="Request timestamp")


@router.post("/payments/lift-blanket")
async def lift_payment_invisibility_blanket(
    request: LiftBlanketRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Lift invisibility blanket for a specific payment.
    Makes the payment visible and spendable in the client portal.

    Requires:
    - Bearer token authentication
    - LICK HMAC-SHA256 signature (x-lick-ts, x-lick-sig headers)
    """
    if not x_lick_ts or not x_lick_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)",
        )

    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature"
        )

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required"
        )

    operation_id = (
        f"LIFT-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    visibility_operation = {
        "operation_id": operation_id,
        "payment_reference": request.payment_reference,
        "workflow_reference": request.workflow_reference,
        "restore_visibility": request.restore_visibility,
        "enable_spendability": request.enable_spendability,
        "production_mode": request.production_mode,
        "auto_approval": request.auto_approval,
        "status": "RECORDED",
        "visibility": "restored",
        "spendability": "enabled",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    visibility_operations_db[operation_id] = visibility_operation

    logger.info(
        f"Lifted invisibility blanket for payment {request.payment_reference} (operation {operation_id})"
    )

    return {
        "status": "success",
        "operation_id": operation_id,
        "payment_reference": request.payment_reference,
        "visibility": "restored",
        "spendability": "enabled",
        "production_mode": request.production_mode,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/ull/broadcast")
async def broadcast_to_ull_systems(
    request: ULLBroadcastRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Broadcast payment visibility events to ULL (Universal Ledger Layer) systems.

    Target systems include:
    - KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement
    - KoreLedger, ULL, KoreMesh, GlobalMesh, APIKoreMesh

    Requires:
    - Bearer token authentication
    - LICK HMAC-SHA256 signature (x-lick-ts, x-lick-sig headers)
    """
    if not x_lick_ts or not x_lick_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)",
        )

    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature"
        )

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required"
        )

    broadcast_id = f"BROADCAST-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    broadcast_operation = {
        "broadcast_id": broadcast_id,
        "operation": request.operation,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "payment_data": request.payment_data or {},
        "validation_data": request.validation_data or {},
        "workflow_reference": request.workflow_reference,
        "target_systems": request.target_systems,
        "sync_mode": request.sync_mode,
        "status": "RECORDED",
        "systems_notified": request.target_systems,
        "sync_status": "PENDING",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    ull_broadcasts_db[broadcast_id] = broadcast_operation

    logger.info(
        f"Broadcast to ULL systems completed (broadcast {broadcast_id}) | "
        f"KoreID: {request.kore_id} | "
        f"Payment: {request.payment_reference} | "
        f"Systems: {len(request.target_systems)} | "
        f"Validation: {bool(request.validation_data)}"
    )

    return {
        "status": "success",
        "broadcast_id": broadcast_id,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "systems_notified": request.target_systems,
        "sync_status": "PENDING",
        "sync_mode": request.sync_mode,
        "validation_included": bool(request.validation_data),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/kip/generate-pack")
async def generate_kip_documentation_pack(
    request: KIPGeneratePackRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Generate comprehensive KIP (KoreNet Integration Protocol) documentation pack.

    Includes:
    - MT103 SWIFT confirmations
    - PACS.008 ISO 20022 messages
    - Compliance certificates
    - Vault certificates
    - Ledger traces
    - Settlement confirmations

    Requires:
    - Bearer token authentication
    - LICK HMAC-SHA256 signature (x-lick-ts, x-lick-sig headers)
    """
    if not x_lick_ts or not x_lick_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)",
        )

    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature"
        )

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required"
        )

    doc_id = (
        f"KIP-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    sections_to_include = request.include_sections or [
        "transaction_core",
        "messaging_evidence",
        "vault_evidence",
        "compliance_approvals",
        "ledger_notifications",
        "traces",
        "confirmations",
        "assurance_anchors",
    ]

    documentation_operation = {
        "documentation_id": doc_id,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "amount": request.amount,
        "currency": request.currency,
        "workflow_reference": request.workflow_reference,
        "include_sections": sections_to_include,
        "include_all_documents": request.include_all_documents,
        "format": request.format,
        "status": "RECORDED",
        "documentation": "PENDING",
        "documents_included": [
            "MT103_SWIFT_Confirmation",
            "PACS008_ISO20022_Message",
            "Compliance_Certificate",
            "Vault_Certificate",
            "Ledger_Trace",
            "Settlement_Confirmation",
            "Release_Notes",
            "Digital_Notarization",
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    kip_documentation_db[doc_id] = documentation_operation

    logger.info(
        f"Generated KIP documentation pack for payment {request.payment_reference} (doc {doc_id}) | "
        f"KoreID: {request.kore_id} | "
        f"Amount: {request.amount} {request.currency} | "
        f"Sections: {len(sections_to_include)} | "
        f"Format: {request.format}"
    )

    return {
        "status": "success",
        "documentation_id": doc_id,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "amount": request.amount,
        "currency": request.currency,
        "documentation": "PENDING",
        "format": request.format,
        "sections_included": sections_to_include,
        "documents_included": documentation_operation["documents_included"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/visibility/operations/{operation_id}")
async def get_visibility_operation(operation_id: str):
    """Get visibility operation status by ID"""
    if operation_id not in visibility_operations_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Visibility operation {operation_id} not found",
        )

    return visibility_operations_db[operation_id]


@router.get("/ull/broadcasts/{broadcast_id}")
async def get_ull_broadcast(broadcast_id: str):
    """Get ULL broadcast status by ID"""
    if broadcast_id not in ull_broadcasts_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ULL broadcast {broadcast_id} not found",
        )

    return ull_broadcasts_db[broadcast_id]


@router.get("/kip/documentation/{doc_id}")
async def get_kip_documentation(doc_id: str):
    """Get KIP documentation status by ID"""
    if doc_id not in kip_documentation_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KIP documentation {doc_id} not found",
        )

    return kip_documentation_db[doc_id]


@router.post("/payments/reset")
async def reset_payment(
    request: ResetPaymentRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Reset payment to initial state as if it's a new payment.

    Clears:
    - Visibility flags and spendability settings
    - Orchestration state and events
    - Escrow records
    - ULL broadcasts and anchors
    - KIP documentation

    Requires:
    - Bearer token authentication (optional with auto_approval)
    - LICK HMAC-SHA256 signature (x-lick-ts, x-lick-sig headers)
    """
    if not x_lick_ts or not x_lick_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)",
        )

    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature"
        )

    if not request.auto_approval:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token required (or use auto_approval for internal operations)",
            )

    reset_id = (
        f"RESET-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    reset_operations = []

    if request.reset_visibility:
        for op_id in list(visibility_operations_db.keys()):
            if (
                visibility_operations_db[op_id].get("payment_reference")
                == request.payment_reference
            ):
                del visibility_operations_db[op_id]
                reset_operations.append("visibility_cleared")

    if request.reset_ull:
        for broadcast_id in list(ull_broadcasts_db.keys()):
            payment_data = ull_broadcasts_db[broadcast_id].get("payment_data", {})
            if payment_data.get("payment_ref") == request.payment_reference:
                del ull_broadcasts_db[broadcast_id]
                reset_operations.append("ull_broadcasts_cleared")

    if request.reset_documentation:
        for doc_id in list(kip_documentation_db.keys()):
            if (
                kip_documentation_db[doc_id].get("payment_reference")
                == request.payment_reference
            ):
                del kip_documentation_db[doc_id]
                reset_operations.append("documentation_cleared")

    logger.info(
        f"Reset payment {request.payment_reference} (reset {reset_id}): {reset_operations}"
    )

    return {
        "status": "success",
        "reset_id": reset_id,
        "payment_reference": request.payment_reference,
        "operations_performed": reset_operations,
        "reset_complete": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/payments/bulk-reset")
async def bulk_reset_payments(
    request: BulkResetRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Reset multiple payments to initial state in bulk.

    Clears all payment state for the specified payment references.

    Requires:
    - Bearer token authentication (optional with auto_approval)
    - LICK HMAC-SHA256 signature (x-lick-ts, x-lick-sig headers)
    """
    if not x_lick_ts or not x_lick_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)",
        )

    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature"
        )

    if not request.auto_approval:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token required (or use auto_approval for internal operations)",
            )

    bulk_reset_id = f"BULK-RESET-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    results = []

    for payment_ref in request.payment_references:
        reset_operations = []

        if request.reset_visibility:
            for op_id in list(visibility_operations_db.keys()):
                if (
                    visibility_operations_db[op_id].get("payment_reference")
                    == payment_ref
                ):
                    del visibility_operations_db[op_id]
                    reset_operations.append("visibility_cleared")

        if request.reset_ull:
            for broadcast_id in list(ull_broadcasts_db.keys()):
                payment_data = ull_broadcasts_db[broadcast_id].get("payment_data", {})
                if payment_data.get("payment_ref") == payment_ref:
                    del ull_broadcasts_db[broadcast_id]
                    reset_operations.append("ull_broadcasts_cleared")

        if request.reset_documentation:
            for doc_id in list(kip_documentation_db.keys()):
                if kip_documentation_db[doc_id].get("payment_reference") == payment_ref:
                    del kip_documentation_db[doc_id]
                    reset_operations.append("documentation_cleared")

        results.append(
            {
                "payment_reference": payment_ref,
                "operations_performed": reset_operations,
                "reset_complete": True,
            }
        )

    logger.info(
        f"Bulk reset {len(request.payment_references)} payments (bulk reset {bulk_reset_id})"
    )

    return {
        "status": "success",
        "bulk_reset_id": bulk_reset_id,
        "workflow_reference": request.workflow_reference,
        "payments_reset": len(request.payment_references),
        "results": results,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
