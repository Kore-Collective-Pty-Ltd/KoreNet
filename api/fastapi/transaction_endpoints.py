"""
KoreNet Transaction Management API Endpoints
Implements transaction, orchestration, and ULL broadcast endpoints
"""

import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field

try:  # package-relative when imported as api.fastapi.transaction_endpoints
    from .pipeline_endpoints import full_ecosystem_auth, run_global_audit
except ImportError:  # top-level import (api/fastapi on sys.path), matching siblings
    from pipeline_endpoints import full_ecosystem_auth, run_global_audit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Transactions"])

execution_intents_db = {}
transactions_db = {}
orchestrations_db = {}
ull_broadcasts_db = {}
bridge_operations_db: Dict[str, Dict[str, Any]] = {}
bridge_operations_by_kore_id: Dict[str, str] = {}
bridge_operations_by_uetr: Dict[str, str] = {}
bridge_idempotency_index: Dict[str, str] = {}
bridge_audit_log: List[Dict[str, Any]] = []
bridge_state_lock = threading.RLock()


class Transaction(BaseModel):
    koreId: str
    uetr: str
    trn: str
    paymentReference: str
    amount: float
    currency: str
    sourceVault: str
    beneficiary: Dict[str, Any]
    status: str
    createdAt: datetime
    updatedAt: Optional[datetime] = None
    completedAt: Optional[datetime] = None


class OrchestrationStatus(BaseModel):
    koreId: str
    status: str
    currentStep: str
    completedSteps: List[str]
    events: List[Dict[str, Any]]
    createdAt: datetime
    updatedAt: datetime


class ULLBroadcast(BaseModel):
    koreId: str
    broadcastId: str
    targets: List[str]
    status: str
    completedTargets: List[str]
    failedTargets: List[str]
    anchorHash: Optional[str] = None
    createdAt: datetime


class ExecutionIntentRequest(BaseModel):
    mode: str
    operation_type: str
    amount: Optional[float] = None
    currency: Optional[str] = None
    timestamp: str
    client: str


class BlockchainBridgeRequest(BaseModel):
    koreId: str = Field(..., min_length=3)
    amount: float = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=12)
    sourceVault: str = Field(..., min_length=1)
    destinationVault: str = Field(..., min_length=1)
    uetr: Optional[str] = None
    transactionRef: Optional[str] = None
    idempotencyKey: Optional[str] = None
    bridgeRail: str = Field(default="UNIVERSAL_LEDGER_BRIDGE")
    notes: Optional[str] = None
    beneficiary: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    capabilityProfile: Dict[str, Any] = Field(default_factory=dict)


class BlockchainBridgeFinalizeRequest(BaseModel):
    settlementReference: Optional[str] = None
    # Fail-closed defaults: a finalize call must EXPLICITLY assert a received
    # settlement confirmation and a terminal status. Defaulting to
    # confirmationReceived=True / FINALIZED was fail-open (it marked a bridge
    # settled with no proof).
    confirmationReceived: bool = False
    settlementStatus: str = Field(default="PENDING_CONFIRMATION")
    notes: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


def _bridge_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bridge_canonical(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True, default=str)


def _bridge_anchor(payload: Dict[str, Any]) -> str:
    import hashlib

    return hashlib.sha256(_bridge_canonical(payload).encode("utf-8")).hexdigest()


def _bridge_capability_profile() -> Dict[str, Dict[str, str]]:
    # These are DECLARED capabilities, not verified attestations. Nothing here
    # runs a real capability check, so stamping every entry 'pass' was a
    # fabricated 100% attestation (a fail-open enhancement score). Each entry is
    # 'declared' until a real verifier upgrades it to 'verified'; the enhancement
    # score counts only 'verified' entries, so declared-only -> 0 (fail-closed).
    _highest = {
        "Apex Sovereign",
        "Military Grade",
        "Primeval Grandmaster",
        "World Expert Master",
        "Eternal Dragon Kingdom",
        "Eternal Gateway",
    }
    _names = [
        "Apex Sovereign", "Military Grade", "Primeval Grandmaster",
        "World Expert Master", "Enterprise Advanced", "Passport", "Symbolic",
        "Celestial", "Transcendental", "Omega777", "Infinity", "Infinite",
        "Prime", "Universal", "Omniversal", "OneKore", "KESF", "ESC",
        "KoreChain", "KoreID", "KoreRouter", "KoreOrchestrator", "KoreHQ",
        "QUEST", "AUI/ML", "KoreNow", "KoreNext", "KoreUp", "Sahara", "RRR",
        "Eternal Dragon Kingdom", "Eternal Gateway", "FastPass Sovereign VCloud",
        "KoreNation", "flashloan", "tokenisation", "bonds", "settlement",
        "treasury", "vaults", "PayLockX", "PayBlockX", "KoreBridge",
        "KoreOracle", "KoreExchange", "KoreDEX", "CryptoHost",
        "integration orchestration", "cross-integration enhancement",
        "validation", "monitoring", "deployment", "KoreOps", "GBCC",
    ]
    return {
        name: {
            "verdict": "declared",
            "severity": "highest" if name in _highest else "high",
        }
        for name in _names
    }


def _bridge_enhancement_score(profile: Dict[str, Dict[str, str]]) -> int:
    # Fail-closed: count only genuinely 'verified' capabilities. Declared-but-
    # unverified capabilities do not contribute to the score (no fabricated 100%).
    total = len(profile)
    verified = sum(1 for item in profile.values() if item.get("verdict") == "verified")
    return int(round((verified / total) * 100)) if total else 0


def _bridge_response(record: Dict[str, Any], *, replayed: bool = False) -> Dict[str, Any]:
    return {
        **record,
        "replayed": replayed,
        "status": record.get("status", "UNKNOWN"),
    }


def _bridge_audit_event(
    *,
    bridge_id: str,
    kore_id: str,
    operation: str,
    auth_result: Dict[str, Any],
    mutation_summary: Dict[str, Any],
    capability_profile: Dict[str, Dict[str, str]],
    anchor: str,
) -> Dict[str, Any]:
    event = {
        "timestamp": _bridge_now(),
        "bridgeId": bridge_id,
        "koreId": kore_id,
        "operation": operation,
        "correlationId": mutation_summary.get("correlationId") or anchor[:32],
        "auditAnchor": anchor,
        "authVerdicts": {
            "ecosystem": auth_result.get("ecosystem_status", "UNVERIFIED"),
            "lick": auth_result.get("lick_authentication", {}).get("header", {}).get("header_verified", False),
            "uv": auth_result.get("uv_verification", {}).get("all_verified", False),
            "quantum": auth_result.get("quantum_validation", {}).get("quantum_verified", False),
            "passport": auth_result.get("passport_validation", {}).get("passport_validated", False),
            "genesis": auth_result.get("genesis_validation", {}).get("genesis_validated", False),
            "global": auth_result.get("global_validation", {}).get("global_validated", False),
            "symbolic": auth_result.get("symbolic_validation", {}).get("symbolic_validated", False),
            "apexSovereign": auth_result.get("apex_sovereign_validation", {}).get("apex_sovereign_validated", False),
            "omnivision": auth_result.get("omnivision_validation", {}).get("omnivision_validated", False),
        },
        "capabilityProfile": capability_profile,
        "apexEnhancementScore": _bridge_enhancement_score(capability_profile),
        "mutationSummary": mutation_summary,
    }
    bridge_audit_log.append(event)
    return event


async def _authorize_bridge_request(
    request_payload: Dict[str, Any],
    *,
    operation: str,
    step: int,
    authorization: Optional[str],
    x_lick_ts: Optional[str],
    x_lick_sig: Optional[str],
    x_lick_variant: Optional[str],
) -> Dict[str, Any]:
    session_id = request_payload.get("koreId") or request_payload.get("bridgeId") or request_payload.get("idempotencyKey") or "BRIDGE-SESSION"
    payload_json = _bridge_canonical(request_payload)
    return full_ecosystem_auth(
        request_payload,
        session_id,
        operation,
        step,
        payload_json,
        authorization,
        x_lick_ts,
        x_lick_sig,
        x_lick_variant,
    )


@router.post("/exec-intents")
async def create_execution_intent(request: ExecutionIntentRequest):
    """
    Create execution intent for simulation gating.
    Validates execution mode and returns intent_id for tracking.
    """
    if request.mode not in ["dry_run", "execute"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid execution mode: {request.mode}. Must be 'dry_run' or 'execute'",
        )

    intent_id = f"INTENT-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    intent_record = {
        "intent_id": intent_id,
        "mode": request.mode,
        "operation_type": request.operation_type,
        "amount": request.amount,
        "currency": request.currency,
        "client": request.client,
        "timestamp": request.timestamp,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "ACTIVE",
        "allowed_actions": (
            ["create_transaction", "execute_payment"]
            if request.mode == "execute"
            else ["dry_run_transaction"]
        ),
    }

    execution_intents_db[intent_id] = intent_record

    logger.info(f"Created execution intent {intent_id} with mode {request.mode}")

    return intent_record


@router.get("/transactions/{kore_id}")
async def get_transaction(kore_id: str):
    """Get transaction by KoreID"""

    if kore_id in transactions_db:
        return transactions_db[kore_id]

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail=f"Transaction {kore_id} not found"
    )


@router.get("/transactions/uetr/{uetr}")
async def get_transaction_by_uetr(uetr: str):
    """Get transaction by UETR"""

    for tx in transactions_db.values():
        if tx.get("uetr") == uetr:
            return tx

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Transaction with UETR {uetr} not found",
    )


# NOTE: /api/v1/payments/history is canonically owned by main.py's inline route
# (live KoreNet.API proxy). This local transactions_db variant is namespaced to
# avoid shadowing the live surface.
@router.get("/payments/history/local")
async def get_payments_history(
    page: int = 1,
    pageSize: int = 100,
    statuses: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
):
    """Get payment history for retroactive ops reconciliation.

    This endpoint returns historical payment transactions for the retro-ops-runall
    command to scan, reconcile, and rebroadcast visibility.

    Args:
        page: Page number (1-indexed)
        pageSize: Number of records per page
        statuses: Comma-separated list of statuses (RELEASED,POSTED,CREDIT_CONFIRMED)
        from_date: Start date filter (ISO format or GENESIS)
        to_date: End date filter (ISO format or NOW)

    Returns:
        List of transactions with visibility and settlement status
    """
    status_list = (
        [item.strip() for item in statuses.split(",") if item.strip()]
        if statuses
        else ["RELEASED", "POSTED", "CREDIT_CONFIRMED"]
    )

    start_dt: Optional[datetime] = None
    end_dt: Optional[datetime] = None
    try:
        if from_date and from_date.upper() != "GENESIS":
            start_dt = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
        if to_date and to_date.upper() != "NOW":
            end_dt = datetime.fromisoformat(to_date.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date filter format: {exc}",
        )

    live_transactions: List[Dict[str, Any]] = []
    for tx in transactions_db.values():
        status_value = str(tx.get("status") or "UNKNOWN")
        if status_value not in status_list:
            continue

        created_raw = tx.get("createdAt") or tx.get("created_at")
        created_dt: Optional[datetime] = None
        if isinstance(created_raw, str):
            try:
                created_dt = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
            except ValueError:
                created_dt = None

        if start_dt and created_dt and created_dt < start_dt:
            continue
        if end_dt and created_dt and created_dt > end_dt:
            continue

        beneficiary = tx.get("beneficiary", {})
        if not isinstance(beneficiary, dict):
            beneficiary = {}

        live_transactions.append(
            {
                "tx_id": tx.get("koreId"),
                "uetr": tx.get("uetr"),
                "amount": tx.get("amount"),
                "currency": tx.get("currency"),
                "status": status_value,
                "visibility_status": tx.get("visibilityStatus", "PENDING"),
                "settlement_status": tx.get("settlementStatus", "INCOMPLETE"),
                "original_release_ts": tx.get("createdAt") or tx.get("created_at"),
                "created_at": tx.get("createdAt") or tx.get("created_at"),
                "from_account": tx.get("sourceVault"),
                "to_account": beneficiary.get("accountNumber") or beneficiary.get("account"),
                "reference": tx.get("paymentReference"),
                "beneficiary_name": beneficiary.get("name"),
                "beneficiary_account": beneficiary.get("accountNumber") or beneficiary.get("account"),
            }
        )

    if not live_transactions:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No live payment history is currently available for the supplied filters",
        )

    filtered = live_transactions

    start_idx = (page - 1) * pageSize
    end_idx = start_idx + pageSize
    paginated = filtered[start_idx:end_idx]

    return {
        "transactions": paginated,
        "total": len(filtered),
        "page": page,
        "pageSize": pageSize,
        "hasMore": end_idx < len(filtered),
    }


@router.get("/payments/{payment_ref}")
async def get_payment(payment_ref: str):
    """Get payment by payment reference"""

    for tx in transactions_db.values():
        if tx.get("paymentReference") == payment_ref:
            return tx

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail=f"Payment {payment_ref} not found"
    )


@router.post("/transactions")
async def create_transaction(transaction: Dict[str, Any]):
    """Create a new transaction"""

    kore_id = transaction.get(
        "koreId",
        f"KORE-TXN-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}",
    )

    tx_record = {
        "koreId": kore_id,
        "uetr": transaction.get("uetr", str(uuid4())),
        "trn": transaction.get(
            "trn",
            f"TRN-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}",
        ),
        "paymentReference": transaction.get(
            "paymentReference",
            f"PAY-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}",
        ),
        "amount": transaction.get("amount"),
        "currency": transaction.get("currency"),
        "sourceVault": transaction.get("sourceVault"),
        "beneficiary": transaction.get("beneficiary", {}),
        "status": "INITIATED",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }

    transactions_db[kore_id] = tx_record

    orchestrations_db[kore_id] = {
        "koreId": kore_id,
        "status": "IN_PROGRESS",
        "currentStep": "compliance_validation",
        "completedSteps": [],
        "events": [
            {
                "type": "TransactionInitiated",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": {"koreId": kore_id},
            }
        ],
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"Created transaction {kore_id}")

    return tx_record


@router.get("/orchestrations/{kore_id}/status")
async def get_orchestration_status(kore_id: str):
    """Get orchestration status"""

    if kore_id in orchestrations_db:
        return orchestrations_db[kore_id]

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Orchestration for {kore_id} not found",
    )


@router.get("/orchestrations/{kore_id}/events")
async def get_orchestration_events(kore_id: str):
    """Get orchestration events"""

    if kore_id in orchestrations_db:
        return {
            "koreId": kore_id,
            "events": orchestrations_db[kore_id].get("events", []),
        }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Orchestration events for {kore_id} not found",
    )


@router.get("/events/search")
async def search_events(kore_id: Optional[str] = None, types: Optional[str] = None):
    """Search events by KoreID and types"""

    if not kore_id:
        return {"events": []}

    if kore_id not in orchestrations_db:
        return {"events": []}

    events = orchestrations_db[kore_id].get("events", [])

    if types:
        event_types = [t.strip() for t in types.split(",")]
        events = [e for e in events if e.get("type") in event_types]

    return {"events": events}


def _find_escrow_record(escrow_id: str) -> Optional[Dict[str, Any]]:
    """Locate the real record backing an escrow id across the live stores."""
    for tx in transactions_db.values():
        if tx.get("escrowId") == escrow_id:
            return tx
    for record in bridge_operations_db.values():
        if record.get("escrowId") == escrow_id:
            return record
    return None


@router.get("/escrow/contracts/{escrow_id}")
async def get_escrow_contract(escrow_id: str):
    """Get escrow contract details - derived from the real record only."""

    tx = _find_escrow_record(escrow_id)
    if tx is not None:
        response = {
            "escrowId": escrow_id,
            "koreId": tx.get("koreId"),
            "amount": tx.get("amount"),
            "currency": tx.get("currency"),
            "status": tx.get("status", "RECORDED"),
            "createdAt": tx.get("createdAt"),
            "updatedAt": tx.get("updatedAt"),
            "recordSource": "transaction_registry",
        }
        # Only surface release terms/signers/visibility when they were actually
        # recorded on the contract - never invent them.
        for field in ("releaseConditions", "signers", "clientPortalVisibilityFlag"):
            if field in tx:
                response[field] = tx[field]
        return response

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Escrow contract {escrow_id} not found",
    )


@router.get("/escrow/contracts/{escrow_id}/audit")
async def get_escrow_audit(escrow_id: str):
    """Get escrow audit trail - real recorded events only, 404 for unknown ids."""

    tx = _find_escrow_record(escrow_id)
    if tx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {escrow_id} not found",
        )

    # Bridge operations carry a real signed auditTrail; transaction records
    # contribute their recorded creation/update timestamps.
    audit_events: List[Dict[str, Any]] = []
    recorded_trail = tx.get("auditTrail")
    if isinstance(recorded_trail, list):
        audit_events.extend(recorded_trail)
    if tx.get("createdAt"):
        audit_events.append(
            {
                "event": "ESCROW_RECORDED",
                "timestamp": tx["createdAt"],
                "actor": tx.get("createdBy", "transaction_api"),
            }
        )
    if tx.get("updatedAt") and tx.get("updatedAt") != tx.get("createdAt"):
        audit_events.append(
            {
                "event": "ESCROW_UPDATED",
                "timestamp": tx["updatedAt"],
                "actor": "transaction_api",
            }
        )

    return {
        "escrowId": escrow_id,
        "auditTrail": audit_events,
        "eventCount": len(audit_events),
    }


@router.get("/escrow/contracts/{escrow_id}/status")
async def get_escrow_status(escrow_id: str):
    """Get escrow status - real record state, 404 for unknown ids."""

    tx = _find_escrow_record(escrow_id)
    if tx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {escrow_id} not found",
        )

    return {
        "escrowId": escrow_id,
        "status": tx.get("status", "RECORDED"),
        # Only claim fundsReserved/releaseApproved when the record says so.
        "fundsReserved": bool(tx.get("fundsReserved", False)),
        "releaseApproved": bool(tx.get("releaseApproved", False)),
        "updatedAt": tx.get("updatedAt"),
    }


@router.get("/ull/v1/broadcasts/{kore_id}")
async def get_ull_broadcast(kore_id: str):
    """Get ULL broadcast status"""

    if kore_id in ull_broadcasts_db:
        return ull_broadcasts_db[kore_id]

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"ULL broadcast for {kore_id} not found",
    )


@router.get("/ull/v1/anchors/{kore_id}")
async def get_ull_anchors(kore_id: str):
    """Get ULL blockchain anchors - only fields actually recorded on the broadcast."""

    if kore_id in ull_broadcasts_db:
        broadcast = ull_broadcasts_db[kore_id]
        response = {
            "koreId": kore_id,
            "anchorHash": broadcast.get("anchorHash"),
            "timestamp": broadcast.get("createdAt"),
        }
        # Network and confirmation depth are only honest when the broadcast
        # record carries them - never invent chain-finality evidence.
        for field in ("blockchainNetwork", "confirmations", "blockHeight", "anchorFinality"):
            if field in broadcast:
                response[field] = broadcast[field]
        return response

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"ULL anchors for {kore_id} not found",
    )


@router.get("/ull/v1/transactions/{kore_id}")
async def get_ull_transaction(kore_id: str):
    """Get ULL transaction record - sync status derived from the real broadcast store."""

    if kore_id in transactions_db:
        tx = transactions_db[kore_id]
        broadcast = ull_broadcasts_db.get(kore_id)
        return {
            "koreId": kore_id,
            "status": tx.get("status"),
            "amount": tx.get("amount"),
            "currency": tx.get("currency"),
            "ullSyncStatus": "SYNCED" if broadcast else "NOT_BROADCAST",
            "lastSyncTimestamp": broadcast.get("createdAt") if broadcast else None,
        }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"ULL transaction record for {kore_id} not found",
    )


@router.get("/vaults/{vault_id}/status")
async def get_vault_status(vault_id: str):
    """Fail closed until this compatibility route has an authoritative vault adapter."""

    logger.error(
        "Vault status lookup rejected because no authoritative vault source is configured",
        extra={"vaultId": vault_id},
    )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "code": "VAULT_STATUS_SOURCE_UNAVAILABLE",
            "vaultId": vault_id,
            "message": (
                "Vault status cannot be determined from this transaction API. "
                "Use an authenticated vault-manager or vault-balance endpoint."
            ),
        },
    )


@router.get("/settlements/{kore_id}")
async def get_settlement(kore_id: str):
    """Get settlement record - honest state derived from the real transaction/bridge record."""

    tx = transactions_db.get(kore_id)
    bridge = None
    if tx is None:
        bridge_id = bridge_operations_by_kore_id.get(kore_id)
        if bridge_id:
            bridge = bridge_operations_db.get(bridge_id)
            tx = bridge
    else:
        bridge_id = bridge_operations_by_kore_id.get(kore_id)
        bridge = bridge_operations_db.get(bridge_id) if bridge_id else None

    if tx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Settlement record for {kore_id} not found",
        )

    tx_status = str(tx.get("status") or "").upper()
    settled = tx_status in {"SETTLED", "COMPLETED", "FINALIZED", "RELEASED"}
    response = {
        "koreId": kore_id,
        "status": "COMPLETED" if settled else "NOT_SETTLED",
        "amount": tx.get("amount"),
        "currency": tx.get("currency"),
        "transactionStatus": tx.get("status"),
    }
    # Only report settlement details the record actually carries.
    for field in ("settlementType", "settledAt", "settlementRef", "finalizedAt"):
        if tx.get(field):
            response[field] = tx[field]
    if bridge is not None:
        response["bridgeId"] = bridge.get("bridgeId")
        response["bridgeStatus"] = bridge.get("status")
        response["confirmationReceived"] = bridge.get("confirmationReceived", False)
    return response


@router.get("/settlements/{kore_id}/confirmations")
async def get_settlement_confirmations(kore_id: str):
    """Get settlement confirmations - built from real recorded evidence only."""

    tx = transactions_db.get(kore_id)
    bridge_id = bridge_operations_by_kore_id.get(kore_id)
    bridge = bridge_operations_db.get(bridge_id) if bridge_id else None

    if tx is None and bridge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Settlement confirmations for {kore_id} not found",
        )

    confirmations: List[Dict[str, Any]] = []
    if bridge is not None:
        if bridge.get("confirmationReceived"):
            confirmations.append(
                {
                    "type": "BANK_CONFIRMATION",
                    "status": "RECEIVED",
                    "timestamp": bridge.get("finalizedAt") or bridge.get("updatedAt"),
                    "source": "blockchain_bridge",
                }
            )
        for event in bridge.get("auditTrail") or []:
            if isinstance(event, dict) and "FINALIZE" in str(event.get("operation", "")):
                confirmations.append(
                    {
                        "type": "BRIDGE_FINALIZATION",
                        "status": "EXECUTED",
                        "timestamp": event.get("timestamp"),
                        "source": "blockchain_bridge",
                    }
                )
    # Surface confirmations the transaction record itself captured.
    if tx is not None:
        recorded = tx.get("confirmations")
        if isinstance(recorded, list):
            confirmations.extend(recorded)

    return {
        "koreId": kore_id,
        "confirmations": confirmations,
        "confirmationCount": len(confirmations),
    }


@router.post("/universal-ledger/blockchain-bridge/create")
async def create_blockchain_bridge(
    request: BlockchainBridgeRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
    x_lick_variant: Optional[str] = Header(None),
    x_sentinel_trace: Optional[str] = Header(None),
    x_idempotency_key: Optional[str] = Header(None),
):
    payload = request.model_dump(mode="json")
    if x_idempotency_key and not payload.get("idempotencyKey"):
        payload["idempotencyKey"] = x_idempotency_key

    capability_profile = payload.get("capabilityProfile") or _bridge_capability_profile()
    payload["capabilityProfile"] = capability_profile
    payload["correlationId"] = payload.get("metadata", {}).get("correlationId") or x_sentinel_trace or payload.get("idempotencyKey") or payload["koreId"]

    auth_result = await _authorize_bridge_request(
        payload,
        operation="BLOCKCHAIN_BRIDGE_CREATE",
        step=1,
        authorization=authorization,
        x_lick_ts=x_lick_ts,
        x_lick_sig=x_lick_sig,
        x_lick_variant=x_lick_variant,
    )

    bridge_anchor = _bridge_anchor(payload)
    bridge_id = f"BRG-{bridge_anchor[:24].upper()}"
    now = _bridge_now()

    with bridge_state_lock:
        idempotency_key = str(payload.get("idempotencyKey") or bridge_anchor)
        existing_bridge_id = bridge_idempotency_index.get(idempotency_key)
        if existing_bridge_id and existing_bridge_id in bridge_operations_db:
            return _bridge_response(bridge_operations_db[existing_bridge_id], replayed=True)

        audit_event = _bridge_audit_event(
            bridge_id=bridge_id,
            kore_id=payload["koreId"],
            operation="BLOCKCHAIN_BRIDGE_CREATE",
            auth_result=auth_result,
            mutation_summary={
                "action": "create",
                "status": "CREATED",
                "amount": payload["amount"],
                "currency": payload["currency"],
                "sourceVault": payload["sourceVault"],
                "destinationVault": payload["destinationVault"],
                "transactionRef": payload.get("transactionRef"),
                "uetr": payload.get("uetr"),
                "correlationId": payload.get("correlationId"),
                "bridgeAnchor": bridge_anchor,
            },
            capability_profile=capability_profile,
            anchor=bridge_anchor,
        )

        record = {
            "bridgeId": bridge_id,
            "bridgeAnchor": bridge_anchor,
            "koreId": payload["koreId"],
            "uetr": payload.get("uetr"),
            "transactionRef": payload.get("transactionRef"),
            "bridgeRail": payload.get("bridgeRail", "UNIVERSAL_LEDGER_BRIDGE"),
            "amount": payload["amount"],
            "currency": payload["currency"],
            "sourceVault": payload["sourceVault"],
            "destinationVault": payload["destinationVault"],
            "beneficiary": payload.get("beneficiary", {}),
            "metadata": payload.get("metadata", {}),
            "notes": payload.get("notes"),
            "status": "CREATED",
            "createdAt": now,
            "updatedAt": now,
            "finalizedAt": None,
            "confirmationReceived": False,
            "idempotencyKey": idempotency_key,
            "correlationId": payload.get("correlationId"),
            "capabilityProfile": capability_profile,
            "apexEnhancementScore": _bridge_enhancement_score(capability_profile),
            "authMode": auth_result.get("auth_mode"),
            "ecosystemStatus": auth_result.get("ecosystem_status"),
            "globalAudit": auth_result.get("global_audit"),
            "authResult": auth_result,
            "auditTrail": [audit_event],
            "replayed": False,
        }

        bridge_operations_db[bridge_id] = record
        bridge_idempotency_index[idempotency_key] = bridge_id
        bridge_operations_by_kore_id[payload["koreId"]] = bridge_id
        if payload.get("uetr"):
            bridge_operations_by_uetr[str(payload["uetr"])] = bridge_id
        bridge_audit_log.append(audit_event)

    return _bridge_response(record)


@router.get("/universal-ledger/blockchain-bridge/list")
async def list_blockchain_bridges(
    status: Optional[str] = Query(None),
    kore_id: Optional[str] = Query(None, alias="koreId"),
    uetr: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    with bridge_state_lock:
        records = list(bridge_operations_db.values())

    if status:
        records = [record for record in records if record.get("status") == status]
    if kore_id:
        records = [record for record in records if record.get("koreId") == kore_id]
    if uetr:
        records = [record for record in records if record.get("uetr") == uetr]

    total = len(records)
    window = records[offset : offset + limit]
    return {
        "count": total,
        "offset": offset,
        "limit": limit,
        "items": [_bridge_response(record) for record in window],
    }


@router.get("/universal-ledger/blockchain-bridge/search")
async def search_blockchain_bridge(
    bridge_id: Optional[str] = Query(None, alias="bridgeId"),
    kore_id: Optional[str] = Query(None, alias="koreId"),
    uetr: Optional[str] = Query(None),
    idempotency_key: Optional[str] = Query(None, alias="idempotencyKey"),
):
    matches: List[Dict[str, Any]] = []
    with bridge_state_lock:
        if bridge_id and bridge_id in bridge_operations_db:
            matches.append(bridge_operations_db[bridge_id])
        elif kore_id and kore_id in bridge_operations_by_kore_id:
            found_id = bridge_operations_by_kore_id[kore_id]
            if found_id in bridge_operations_db:
                matches.append(bridge_operations_db[found_id])
        elif uetr and uetr in bridge_operations_by_uetr:
            found_id = bridge_operations_by_uetr[uetr]
            if found_id in bridge_operations_db:
                matches.append(bridge_operations_db[found_id])
        elif idempotency_key and idempotency_key in bridge_idempotency_index:
            found_id = bridge_idempotency_index[idempotency_key]
            if found_id in bridge_operations_db:
                matches.append(bridge_operations_db[found_id])

    return {
        "count": len(matches),
        "items": [_bridge_response(record) for record in matches],
    }


@router.get("/universal-ledger/blockchain-bridge/{bridge_id}")
async def get_blockchain_bridge(bridge_id: str):
    with bridge_state_lock:
        record = bridge_operations_db.get(bridge_id)

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bridge operation {bridge_id} not found",
        )

    return _bridge_response(record)


@router.post("/universal-ledger/blockchain-bridge/{bridge_id}/finalize")
async def finalize_blockchain_bridge(
    bridge_id: str,
    request: BlockchainBridgeFinalizeRequest,
    authorization: Optional[str] = Header(None),
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
    x_lick_variant: Optional[str] = Header(None),
    x_sentinel_trace: Optional[str] = Header(None),
):
    with bridge_state_lock:
        existing = bridge_operations_db.get(bridge_id)

    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bridge operation {bridge_id} not found",
        )

    if not request.confirmationReceived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bridge finalization requires explicit confirmationReceived=true",
        )

    payload = request.model_dump(mode="json")
    payload.update(
        {
            "bridgeId": bridge_id,
            "koreId": existing.get("koreId"),
            "uetr": existing.get("uetr"),
            "amount": existing.get("amount"),
            "currency": existing.get("currency"),
            "sourceVault": existing.get("sourceVault"),
            "destinationVault": existing.get("destinationVault"),
            "correlationId": existing.get("correlationId") or x_sentinel_trace or existing.get("bridgeAnchor"),
        }
    )
    capability_profile = existing.get("capabilityProfile") or _bridge_capability_profile()

    auth_result = await _authorize_bridge_request(
        payload,
        operation="BLOCKCHAIN_BRIDGE_FINALIZE",
        step=2,
        authorization=authorization,
        x_lick_ts=x_lick_ts,
        x_lick_sig=x_lick_sig,
        x_lick_variant=x_lick_variant,
    )

    with bridge_state_lock:
        record = bridge_operations_db.get(bridge_id)
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Bridge operation {bridge_id} not found",
            )

        if record.get("status") == "FINALIZED":
            return _bridge_response(record, replayed=True)

        if record.get("status") not in {"CREATED", "IN_FLIGHT"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Bridge operation {bridge_id} is not in a finalizable state",
            )

        # Fail-closed finality gate: refuse to mark a bridge FINALIZED/confirmed
        # without an explicit received settlement confirmation AND a settlement
        # reference proving it. No fabricated confirmation, no fail-open default.
        if not request.confirmationReceived or not str(
            request.settlementReference or ""
        ).strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Bridge finalize requires confirmationReceived=true and a "
                    "settlementReference proving a real settlement confirmation. "
                    "Refusing to fabricate FINALIZED/confirmed (fail-closed)."
                ),
            )

        now = _bridge_now()
        audit_event = _bridge_audit_event(
            bridge_id=bridge_id,
            kore_id=record.get("koreId", "UNKNOWN"),
            operation="BLOCKCHAIN_BRIDGE_FINALIZE",
            auth_result=auth_result,
            mutation_summary={
                "action": "finalize",
                "status": request.settlementStatus,
                "settlementReference": request.settlementReference,
                "confirmationReceived": request.confirmationReceived,
                "correlationId": payload.get("correlationId"),
                "bridgeAnchor": record.get("bridgeAnchor"),
            },
            capability_profile=capability_profile,
            anchor=record.get("bridgeAnchor", bridge_id),
        )

        record.update(
            {
                "status": request.settlementStatus,
                "finalizedAt": now,
                "updatedAt": now,
                "confirmationReceived": request.confirmationReceived,
                "settlementReference": request.settlementReference or record.get("transactionRef"),
                "finalizationNotes": request.notes,
                "finalizationMetadata": request.metadata,
                "finalizationAuthMode": auth_result.get("auth_mode"),
                "finalizationGlobalAudit": auth_result.get("global_audit"),
                "finalizationAuditAnchor": audit_event["auditAnchor"],
            }
        )
        record.setdefault("auditTrail", []).append(audit_event)
        bridge_audit_log.append(audit_event)

    return _bridge_response(record)
