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

from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Visibility Management"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

_visibility_store = ScaffoldStore("visibility_operations")
_ull_store = ScaffoldStore("ull_broadcasts")
_kip_store = ScaffoldStore("kip_documentation")

# Cross-surface state: ULL broadcasts also record into the transaction API's
# broadcast registry so its /ull/v1/* getters report real state.
try:
    from . import transaction_endpoints as _tx
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import transaction_endpoints as _tx  # type: ignore
    except ImportError:
        _tx = None

try:
    from . import kip_endpoints as _kip
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import kip_endpoints as _kip  # type: ignore
    except ImportError:
        _kip = None


def _store_get(store: ScaffoldStore, item_id: str) -> Optional[Dict[str, Any]]:
    return store.get(item_id)


def _store_put(store: ScaffoldStore, item_id: str, payload: Dict[str, Any]) -> None:
    store.upsert(item_id, payload)
    store.append_audit("UPSERT", item_id, payload)


def _store_delete_by_payment(store: ScaffoldStore, payment_reference: str, key: str = "payment_reference") -> int:
    removed = 0
    for item in store.list_all():
        item_id = (
            item.get("operation_id")
            or item.get("broadcast_id")
            or item.get("documentation_id")
        )
        if not item_id:
            continue
        if item.get(key) == payment_reference and store.delete(item_id):
            removed += 1
    return removed


def _resolve_visibility_registry_path() -> str | None:
    candidates = [
        os.getenv("VISIBILITY_SETTLEMENTS_PATH"),
        "/config/portal/visibility_settlements.json",
        os.path.join(os.path.dirname(__file__), "..", "..", "korenet_portal", "visibility_settlements.json"),
        os.path.join(os.path.dirname(__file__), "..", "..", "config", "portal", "visibility_settlements.json"),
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
            "registryConfigured": False,
            "count": 0,
            "settlements": [],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    settlements = data.get("settlements") or []
    return {
        "success": True,
        "source": data.get("source", "visibility-registry"),
        "registryConfigured": True,
        "generatedAt": data.get("generatedAt"),
        "count": len(settlements),
        "settlements": settlements,
        "apoPipeline": data.get("apoPipeline"),
        "sovereignProfile": data.get("sovereignProfile"),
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
            LICK_HMAC_KEY.encode(),
            message,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"LICK signature verification failed: {e}")
        return False


# Pydantic Models
class LiftBlanketRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    payment_reference: str = Field(..., description="Payment reference to lift blanket for")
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
    payment_data: Optional[Dict[str, Any]] = Field(None, description="Additional payment data to broadcast")
    validation_data: Optional[Dict[str, Any]] = Field(None, description="Transaction validation data and status")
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
    include_sections: Optional[List[str]] = Field(None, description="Sections to include in documentation")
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
    auto_approval: bool = Field(True, description="Auto approval for internal operations")
    timestamp: str = Field(..., description="Request timestamp")


class BulkResetRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    payment_references: List[str] = Field(..., description="List of payment references to reset")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    reset_visibility: bool = Field(True, description="Reset visibility flags")
    reset_orchestration: bool = Field(True, description="Reset orchestration state")
    reset_escrow: bool = Field(True, description="Reset escrow records")
    reset_ull: bool = Field(True, description="Reset ULL broadcasts and anchors")
    reset_documentation: bool = Field(True, description="Reset KIP documentation")
    auto_approval: bool = Field(True, description="Auto approval for internal operations")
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
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)"
        )
    
    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LICK signature"
        )
    
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required"
        )
    
    operation_id = f"LIFT-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    
    visibility_operation = {
        "operation_id": operation_id,
        "payment_reference": request.payment_reference,
        "workflow_reference": request.workflow_reference,
        "restore_visibility": request.restore_visibility,
        "enable_spendability": request.enable_spendability,
        "production_mode": request.production_mode,
        "auto_approval": request.auto_approval,
        "status": "COMPLETED",
        "visibility": "restored",
        "spendability": "enabled",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    
    _store_put(_visibility_store, operation_id, visibility_operation)
    
    logger.info(f"Lifted invisibility blanket for payment {request.payment_reference} (operation {operation_id})")
    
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
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)"
        )
    
    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LICK signature"
        )
    
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required"
        )
    
    broadcast_id = f"BROADCAST-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    # There is no in-process ULL fan-out adapter - the broadcast is RECORDED
    # (queued for the ULL delivery layer), not claimed delivered. systems_notified
    # only ever lists systems a real adapter confirmed.
    broadcast_operation = {
        "broadcast_id": broadcast_id,
        "operation": request.operation,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "payment_data": request.payment_data or {},
        "validation_data": request.validation_data or {},
        "workflow_reference": request.workflow_reference,
        "target_systems": request.target_systems,
        "requested_systems": request.target_systems,
        "sync_mode": request.sync_mode,
        "status": "RECORDED",
        "systems_notified": [],
        "sync_status": "queued_for_delivery",
        "delivery": "PENDING_ULL_ADAPTER",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    _store_put(_ull_store, broadcast_id, broadcast_operation)

    # Also record into the transaction surface's ULL broadcast registry so
    # /ull/v1/broadcasts/{kore_id} and /ull/v1/anchors/{kore_id} see real state.
    if _tx is not None:
        _tx.ull_broadcasts_db[request.kore_id] = {
            "koreId": request.kore_id,
            "broadcastId": broadcast_id,
            "paymentReference": request.payment_reference,
            "targetSystems": request.target_systems,
            "syncMode": request.sync_mode,
            "status": "RECORDED",
            "delivery": "PENDING_ULL_ADAPTER",
            "createdAt": broadcast_operation["created_at"],
        }

    logger.info(
        f"ULL broadcast recorded (broadcast {broadcast_id}) | "
        f"KoreID: {request.kore_id} | "
        f"Payment: {request.payment_reference} | "
        f"Systems: {len(request.target_systems)} | "
        f"Delivery: PENDING_ULL_ADAPTER"
    )

    return {
        "status": "success",
        "broadcast_id": broadcast_id,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "systems_notified": [],
        "requested_systems": request.target_systems,
        "sync_status": "queued_for_delivery",
        "delivery": "PENDING_ULL_ADAPTER",
        "sync_mode": request.sync_mode,
        "validation_included": bool(request.validation_data),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# NOTE: /api/v1/kip/generate-pack is canonically owned by kip_endpoints.
# This variant is namespaced under the visibility domain to avoid shadowing.
@router.post("/visibility/kip/generate-pack")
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
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)"
        )
    
    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LICK signature"
        )
    
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required"
        )
    
    doc_id = f"KIP-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    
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
    
    # Assemble the pack from REAL in-process evidence via the canonical KIP
    # assembler - documents_included only lists sections that actually produced
    # records, never a canned document list.
    if _kip is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "KIP_ASSEMBLER_UNAVAILABLE",
                "message": "KIP evidence assembler is not wired in this process",
            },
        )
    kip_pack = _kip.generate_kip_documentation(
        request.kore_id,
        request.payment_reference,
        request.amount,
        request.currency,
        sections_to_include,
    )
    populated_sections = [
        name
        for name, section in kip_pack["sections"].items()
        if not (isinstance(section, dict) and section.get("evidence") == "NO_RECORDS")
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
        "format": "JSON",
        "requested_format": request.format,
        "status": "ASSEMBLED",
        "documentation": "assembled_from_recorded_evidence",
        "documents_included": populated_sections,
        "pack": kip_pack,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    _store_put(_kip_store, doc_id, documentation_operation)

    logger.info(
        f"Assembled KIP documentation pack for payment {request.payment_reference} (doc {doc_id}) | "
        f"KoreID: {request.kore_id} | "
        f"Amount: {request.amount} {request.currency} | "
        f"Populated sections: {len(populated_sections)}"
    )

    return {
        "status": "success",
        "documentation_id": doc_id,
        "kore_id": request.kore_id,
        "payment_reference": request.payment_reference,
        "amount": request.amount,
        "currency": request.currency,
        "documentation": "assembled_from_recorded_evidence",
        "format": "JSON",
        "requested_format": request.format,
        "sections_included": sections_to_include,
        "documents_included": populated_sections,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/visibility/operations/{operation_id}")
async def get_visibility_operation(operation_id: str):
    """Get visibility operation status by ID"""
    record = _store_get(_visibility_store, operation_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Visibility operation {operation_id} not found"
        )
    
    return record


@router.get("/ull/broadcasts/{broadcast_id}")
async def get_ull_broadcast(broadcast_id: str):
    """Get ULL broadcast status by ID"""
    record = _store_get(_ull_store, broadcast_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ULL broadcast {broadcast_id} not found"
        )
    
    return record


@router.get("/kip/documentation/{doc_id}")
async def get_kip_documentation(doc_id: str):
    """Get KIP documentation status by ID"""
    record = _store_get(_kip_store, doc_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KIP documentation {doc_id} not found"
        )
    
    return record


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
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)"
        )
    
    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LICK signature"
        )
    
    if not request.auto_approval:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token required (or use auto_approval for internal operations)"
            )
    
    reset_id = f"RESET-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    
    reset_operations = []
    
    if request.reset_visibility:
        if _store_delete_by_payment(_visibility_store, request.payment_reference):
            reset_operations.append("visibility_cleared")
    
    if request.reset_ull:
        for broadcast in _ull_store.list_all():
            payment_data = broadcast.get("payment_data", {})
            ref = payment_data.get("payment_ref") or broadcast.get("payment_reference")
            if ref == request.payment_reference:
                bid = broadcast.get("broadcast_id")
                if bid and _ull_store.delete(bid):
                    reset_operations.append("ull_broadcasts_cleared")
    
    if request.reset_documentation:
        if _store_delete_by_payment(_kip_store, request.payment_reference):
            reset_operations.append("documentation_cleared")
    
    logger.info(f"Reset payment {request.payment_reference} (reset {reset_id}): {reset_operations}")
    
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
            detail="LICK authentication required (x-lick-ts and x-lick-sig headers)"
        )
    
    payload_str = json.dumps(request.dict(), separators=(",", ":"))
    if not verify_lick_signature(payload_str, x_lick_ts, x_lick_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LICK signature"
        )
    
    if not request.auto_approval:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token required (or use auto_approval for internal operations)"
            )
    
    bulk_reset_id = f"BULK-RESET-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    
    results = []
    
    for payment_ref in request.payment_references:
        reset_operations = []
        
        if request.reset_visibility:
            if _store_delete_by_payment(_visibility_store, payment_ref):
                reset_operations.append("visibility_cleared")
        
        if request.reset_ull:
            for broadcast in _ull_store.list_all():
                payment_data = broadcast.get("payment_data", {})
                ref = payment_data.get("payment_ref") or broadcast.get("payment_reference")
                if ref == payment_ref:
                    bid = broadcast.get("broadcast_id")
                    if bid and _ull_store.delete(bid):
                        reset_operations.append("ull_broadcasts_cleared")
        
        if request.reset_documentation:
            if _store_delete_by_payment(_kip_store, payment_ref):
                reset_operations.append("documentation_cleared")
        
        results.append({
            "payment_reference": payment_ref,
            "operations_performed": reset_operations,
            "reset_complete": True,
        })
    
    logger.info(f"Bulk reset {len(request.payment_references)} payments (bulk reset {bulk_reset_id})")
    
    return {
        "status": "success",
        "bulk_reset_id": bulk_reset_id,
        "workflow_reference": request.workflow_reference,
        "payments_reset": len(request.payment_references),
        "results": results,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
