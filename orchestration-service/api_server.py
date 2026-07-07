"""
FastAPI server for KoreNet Universal Orchestration Service
"""

import asyncio
import hashlib
import hmac
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from orchestrator import KoreNetOrchestrator, OrchestrationContext
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

app = FastAPI(
    title="KoreNet Universal Orchestration API",
    description="Coordinates cross-module integration across the entire KoreNet ecosystem",
    version="7.7.7",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# In-process orchestration state store (production: backed by Redis/PostgreSQL)
# ---------------------------------------------------------------------------
_orchestration_store: Dict[str, Dict[str, Any]] = {}
_audit_store: Dict[str, List[Dict[str, Any]]] = {}


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------
class TransferRequest(BaseModel):
    transaction_id: str
    uetr: str
    itt_id: str
    amount: float
    currency: str
    status: str = "INITIATED"
    metadata: Dict[str, Any] = {}


class BatchTransferRequest(BaseModel):
    """Batch orchestration supporting parallel execution and repeat cycles."""

    transfers: List[TransferRequest]
    parallel: int = Field(default=40, ge=1, le=200, description="Concurrency factor")
    repeat: int = Field(default=1, ge=1, le=100, description="Repeat cycles")


class CancelRequest(BaseModel):
    reason: str = "User requested cancellation"


class RetryRequest(BaseModel):
    max_retries: int = Field(default=3, ge=1, le=10)
    backoff_seconds: float = Field(default=3.0, ge=0.5, le=60.0)


class ValidateRequest(BaseModel):
    transaction_id: str
    uetr: str
    itt_id: str
    amount: float
    currency: str
    metadata: Dict[str, Any] = {}


class ModuleEventPayload(BaseModel):
    module_name: str
    event_type: str
    transaction_id: Optional[str] = None
    payload: Dict[str, Any] = {}
    timestamp: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str


class AIChatRequest(BaseModel):
    personaId: str
    message: str
    context: Dict[str, Any]


class AIChatResponse(BaseModel):
    message: str
    action: Optional[Dict[str, Any]] = None
    persona: str
    timestamp: str


# ---------------------------------------------------------------------------
# Helper: LICK signature computation
# ---------------------------------------------------------------------------
def _compute_lick_signature(data: str) -> str:
    """Compute HMAC-SHA256 LICK signature for audit anchoring."""
    key = LICK_HMAC_KEY.encode("utf-8") if LICK_HMAC_KEY else b"korenet-default"
    return hmac.new(key, data.encode("utf-8"), hashlib.sha256).hexdigest()


def _record_audit(transaction_id: str, action: str, details: Dict[str, Any]) -> None:
    """Append an audit record for the given transaction."""
    ts = datetime.now(timezone.utc).isoformat()
    record = {
        "audit_id": uuid.uuid4().hex,
        "transaction_id": transaction_id,
        "action": action,
        "details": details,
        "timestamp": ts,
        "lick_signature": _compute_lick_signature(f"{transaction_id}|{action}|{ts}"),
    }
    _audit_store.setdefault(transaction_id, []).append(record)


def _update_status(
    orchestration_id: str,
    status: str,
    phase: Optional[str] = None,
    error: Optional[str] = None,
    result: Optional[Dict[str, Any]] = None,
) -> None:
    """Update orchestration status in the state store."""
    entry = _orchestration_store.get(orchestration_id, {})
    entry["status"] = status
    entry["updated_at"] = datetime.now(timezone.utc).isoformat()
    if phase:
        entry.setdefault("phases_completed", []).append(phase)
        entry["current_phase"] = phase
    if error:
        entry["error"] = error
    if result:
        entry["result"] = result
    _orchestration_store[orchestration_id] = entry


def _unverified(subject: str) -> str:
    """Fail-closed (MACHINE LAW): this orchestration service has NO live backend
    wired to authoritatively confirm compliance / SWIFT / blockchain / settlement
    / escrow status. Persona chat MUST NOT fabricate PASSED / VERIFIED /
    TRANSMITTED / ACTIVE / SETTLED. Status-asserting replies return an explicitly
    NON-AUTHORITATIVE (PENDING) message instead of a fabricated success."""
    return (
        f"⚠️ {subject} cannot be confirmed here (status: PENDING-NOT-AUTHORITATIVE). "
        "This orchestration service has no live backend wired, so I will not report "
        "an unverified status as passed, verified, transmitted, active, or complete. "
        "Query the authoritative KoreNet API for the verified state."
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        version="7.7.7",
    )


@app.post("/orchestrate")
async def orchestrate_transfer(request: TransferRequest) -> Dict[str, Any]:
    """
    Orchestrate a complete transfer across all integrated modules
    """
    orchestration_id = uuid.uuid4().hex
    try:
        context = OrchestrationContext(
            transaction_id=request.transaction_id,
            uetr=request.uetr,
            itt_id=request.itt_id,
            amount=request.amount,
            currency=request.currency,
            status=request.status,
            timestamp=datetime.now(timezone.utc),
            metadata=request.metadata,
        )

        _orchestration_store[orchestration_id] = {
            "orchestration_id": orchestration_id,
            "transaction_id": request.transaction_id,
            "status": "IN_PROGRESS",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "phases_completed": [],
            "current_phase": "routing",
        }
        _record_audit(
            request.transaction_id,
            "ORCHESTRATION_STARTED",
            {"orchestration_id": orchestration_id},
        )

        async with KoreNetOrchestrator() as orchestrator:
            result = await orchestrator.orchestrate_transfer(context)

        _update_status(orchestration_id, "COMPLETED", result=result)
        _record_audit(
            request.transaction_id,
            "ORCHESTRATION_COMPLETED",
            {"orchestration_id": orchestration_id, "status": "COMPLETED"},
        )

        result["orchestration_id"] = orchestration_id
        return result

    except Exception as e:
        _update_status(orchestration_id, "FAILED", error=str(e))
        _record_audit(
            request.transaction_id,
            "ORCHESTRATION_FAILED",
            {"orchestration_id": orchestration_id, "error": str(e)},
        )
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/orchestrate/batch")
async def orchestrate_batch(request: BatchTransferRequest) -> Dict[str, Any]:
    """
    Batch orchestration with configurable parallelism and repeat cycles.
    Supports parallel 40 repeat 10 pattern for high-throughput processing.
    """
    batch_id = uuid.uuid4().hex
    total_transfers = len(request.transfers)
    total_executions = total_transfers * request.repeat
    results: List[Dict[str, Any]] = []
    failed_count = 0
    success_count = 0

    _record_audit(
        batch_id,
        "BATCH_ORCHESTRATION_STARTED",
        {
            "batch_id": batch_id,
            "total_transfers": total_transfers,
            "parallel": request.parallel,
            "repeat": request.repeat,
            "total_executions": total_executions,
        },
    )

    semaphore = asyncio.Semaphore(request.parallel)

    async def _execute_single(transfer: TransferRequest, cycle: int) -> Dict[str, Any]:
        async with semaphore:
            exec_id = uuid.uuid4().hex
            try:
                context = OrchestrationContext(
                    transaction_id=transfer.transaction_id,
                    uetr=transfer.uetr,
                    itt_id=transfer.itt_id,
                    amount=transfer.amount,
                    currency=transfer.currency,
                    status=transfer.status,
                    timestamp=datetime.now(timezone.utc),
                    metadata={
                        **transfer.metadata,
                        "batch_id": batch_id,
                        "cycle": cycle,
                    },
                )

                _orchestration_store[exec_id] = {
                    "orchestration_id": exec_id,
                    "transaction_id": transfer.transaction_id,
                    "batch_id": batch_id,
                    "cycle": cycle,
                    "status": "IN_PROGRESS",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "phases_completed": [],
                    "current_phase": "routing",
                }

                async with KoreNetOrchestrator() as orchestrator:
                    result = await orchestrator.orchestrate_transfer(context)

                _update_status(exec_id, "COMPLETED", result=result)
                return {
                    "orchestration_id": exec_id,
                    "transaction_id": transfer.transaction_id,
                    "cycle": cycle,
                    "status": "COMPLETED",
                    "result": result,
                }
            except Exception as e:
                _update_status(exec_id, "FAILED", error=str(e))
                return {
                    "orchestration_id": exec_id,
                    "transaction_id": transfer.transaction_id,
                    "cycle": cycle,
                    "status": "FAILED",
                    "error": str(e),
                }

    tasks = []
    for cycle in range(1, request.repeat + 1):
        for transfer in request.transfers:
            tasks.append(_execute_single(transfer, cycle))

    execution_results = await asyncio.gather(*tasks, return_exceptions=True)

    for r in execution_results:
        if isinstance(r, Exception):
            failed_count += 1
            results.append({"status": "FAILED", "error": str(r)})
        elif isinstance(r, dict):
            if r.get("status") == "COMPLETED":
                success_count += 1
            else:
                failed_count += 1
            results.append(r)

    _record_audit(
        batch_id,
        "BATCH_ORCHESTRATION_COMPLETED",
        {
            "batch_id": batch_id,
            "success_count": success_count,
            "failed_count": failed_count,
        },
    )

    return {
        "batch_id": batch_id,
        "total_executions": total_executions,
        "parallel": request.parallel,
        "repeat": request.repeat,
        "success_count": success_count,
        "failed_count": failed_count,
        "results": results,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/orchestrate/cancel/{orchestration_id}")
async def cancel_orchestration(
    orchestration_id: str, request: CancelRequest
) -> Dict[str, Any]:
    """Cancel a running orchestration by ID."""
    entry = _orchestration_store.get(orchestration_id)
    if not entry:
        raise HTTPException(
            status_code=404,
            detail=f"Orchestration {orchestration_id} not found",
        )
    if entry.get("status") not in ("IN_PROGRESS",):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Orchestration {orchestration_id} is not in progress "
                f"(status: {entry.get('status')})"
            ),
        )

    _update_status(orchestration_id, "CANCELLED")
    transaction_id = entry.get("transaction_id", orchestration_id)
    _record_audit(
        transaction_id,
        "ORCHESTRATION_CANCELLED",
        {"orchestration_id": orchestration_id, "reason": request.reason},
    )

    return {
        "orchestration_id": orchestration_id,
        "status": "CANCELLED",
        "reason": request.reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/orchestrate/retry/{orchestration_id}")
async def retry_orchestration(
    orchestration_id: str, request: RetryRequest
) -> Dict[str, Any]:
    """Retry a failed orchestration with exponential backoff."""
    entry = _orchestration_store.get(orchestration_id)
    if not entry:
        raise HTTPException(
            status_code=404,
            detail=f"Orchestration {orchestration_id} not found",
        )
    if entry.get("status") not in ("FAILED", "CANCELLED"):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Orchestration {orchestration_id} cannot be retried "
                f"(status: {entry.get('status')})"
            ),
        )

    transaction_id = entry.get("transaction_id", "")
    retry_id = uuid.uuid4().hex
    last_error: Optional[str] = None

    _record_audit(
        transaction_id,
        "ORCHESTRATION_RETRY_STARTED",
        {
            "original_orchestration_id": orchestration_id,
            "retry_id": retry_id,
            "max_retries": request.max_retries,
        },
    )

    orig_result = entry.get("result", {})

    for attempt in range(1, request.max_retries + 1):
        try:
            context = OrchestrationContext(
                transaction_id=transaction_id,
                uetr=orig_result.get("uetr", ""),
                itt_id=orig_result.get("itt_id", ""),
                amount=orig_result.get("amount", 0.0),
                currency=orig_result.get("currency", "USD"),
                status="RETRY",
                timestamp=datetime.now(timezone.utc),
                metadata={
                    "retry_attempt": attempt,
                    "original_orchestration_id": orchestration_id,
                },
            )

            _orchestration_store[retry_id] = {
                "orchestration_id": retry_id,
                "transaction_id": transaction_id,
                "status": "IN_PROGRESS",
                "retry_of": orchestration_id,
                "attempt": attempt,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "phases_completed": [],
                "current_phase": "routing",
            }

            async with KoreNetOrchestrator() as orchestrator:
                result = await orchestrator.orchestrate_transfer(context)

            _update_status(retry_id, "COMPLETED", result=result)
            _record_audit(
                transaction_id,
                "ORCHESTRATION_RETRY_COMPLETED",
                {"retry_id": retry_id, "attempt": attempt},
            )

            return {
                "retry_id": retry_id,
                "original_orchestration_id": orchestration_id,
                "status": "COMPLETED",
                "attempt": attempt,
                "result": result,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            last_error = str(e)
            logger.warning(
                "Retry attempt %d/%d failed for %s: %s",
                attempt,
                request.max_retries,
                orchestration_id,
                last_error,
            )
            if attempt < request.max_retries:
                backoff = request.backoff_seconds * (2 ** (attempt - 1))
                await asyncio.sleep(backoff)

    _update_status(retry_id, "FAILED", error=last_error)
    _record_audit(
        transaction_id,
        "ORCHESTRATION_RETRY_EXHAUSTED",
        {
            "retry_id": retry_id,
            "max_retries": request.max_retries,
            "last_error": last_error,
        },
    )

    return {
        "retry_id": retry_id,
        "original_orchestration_id": orchestration_id,
        "status": "FAILED",
        "attempts_made": request.max_retries,
        "last_error": last_error,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/orchestrate/history")
async def orchestration_history(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status_filter: Optional[str] = Query(default=None),
    transaction_id: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Return orchestration execution history with filtering and pagination."""
    entries = list(_orchestration_store.values())

    if status_filter:
        entries = [e for e in entries if e.get("status") == status_filter.upper()]
    if transaction_id:
        entries = [e for e in entries if e.get("transaction_id") == transaction_id]

    entries.sort(key=lambda e: e.get("created_at", ""), reverse=True)
    total = len(entries)
    page = entries[offset : offset + limit]

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "entries": page,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/orchestrate/validate")
async def validate_orchestration(request: ValidateRequest) -> Dict[str, Any]:
    """Pre-validate an orchestration request without executing it."""
    errors: List[str] = []
    warnings: List[str] = []

    if not request.transaction_id:
        errors.append("transaction_id is required")
    if not request.uetr:
        errors.append("uetr is required")
    if not request.itt_id:
        errors.append("itt_id is required")
    if request.amount <= 0:
        errors.append("amount must be positive")
    if not request.currency or len(request.currency) != 3:
        errors.append("currency must be a valid 3-letter ISO 4217 code")

    orchestrator = KoreNetOrchestrator()
    for module_name, module in orchestrator.modules.items():
        if not module.enabled:
            warnings.append(f"Module '{module_name}' is disabled")

    if request.amount > 1_000_000_000:
        warnings.append(
            "Amount exceeds 1B threshold - requires enhanced multi-sig authorization"
        )

    is_valid = len(errors) == 0
    _record_audit(
        request.transaction_id or "unknown",
        "ORCHESTRATION_VALIDATED",
        {"is_valid": is_valid, "errors": errors, "warnings": warnings},
    )

    return {
        "is_valid": is_valid,
        "errors": errors,
        "warnings": warnings,
        "modules_available": len(
            [m for m in orchestrator.modules.values() if m.enabled]
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/modules")
async def list_modules() -> Dict[str, Any]:
    """List all integrated modules"""
    orchestrator = KoreNetOrchestrator()
    return {
        "modules": {
            name: {
                "name": module.name,
                "url": module.url,
                "grpc_port": module.grpc_port,
                "enabled": module.enabled,
            }
            for name, module in orchestrator.modules.items()
        }
    }


@app.get("/modules/{module_name}/health")
async def module_health(module_name: str) -> Dict[str, Any]:
    """Check health of a specific integrated module."""
    orchestrator = KoreNetOrchestrator()
    module = orchestrator.modules.get(module_name)
    if not module:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Module '{module_name}' not found. "
                f"Available: {list(orchestrator.modules.keys())}"
            ),
        )

    health_status = "UNKNOWN"
    latency_ms: Optional[float] = None
    error_detail: Optional[str] = None

    try:
        import aiohttp

        start = time.monotonic()
        async with aiohttp.ClientSession() as session:
            health_url = f"{module.url}/health"
            async with session.get(
                health_url, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                latency_ms = round((time.monotonic() - start) * 1000, 2)
                if resp.status == 200:
                    health_status = "HEALTHY"
                else:
                    health_status = "DEGRADED"
                    error_detail = f"HTTP {resp.status}"
    except Exception as e:
        health_status = "UNREACHABLE"
        error_detail = str(e)

    return {
        "module_name": module_name,
        "display_name": module.name,
        "url": module.url,
        "grpc_port": module.grpc_port,
        "enabled": module.enabled,
        "health_status": health_status,
        "latency_ms": latency_ms,
        "error": error_detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/status/{transaction_id}")
async def get_status(transaction_id: str) -> Dict[str, Any]:
    """Get orchestration status for a transaction with full phase tracking."""
    matching = [
        entry
        for entry in _orchestration_store.values()
        if entry.get("transaction_id") == transaction_id
    ]

    if not matching:
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                status_url = f"{API_BASE_URL}/orchestration/status/{transaction_id}"
                async with session.get(
                    status_url, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return {
                            "transaction_id": transaction_id,
                            "source": "remote",
                            "orchestrations": [data] if data else [],
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
        except Exception as e:
            logger.warning("Remote status lookup failed for %s: %s", transaction_id, e)

        return {
            "transaction_id": transaction_id,
            "source": "local",
            "orchestrations": [],
            "message": "No orchestration records found for this transaction",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    matching.sort(key=lambda e: e.get("created_at", ""), reverse=True)

    return {
        "transaction_id": transaction_id,
        "source": "local",
        "orchestrations": matching,
        "latest_status": matching[0].get("status"),
        "latest_phase": matching[0].get("current_phase"),
        "phases_completed": matching[0].get("phases_completed", []),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/webhook/module-event")
async def receive_module_event(event: ModuleEventPayload) -> Dict[str, Any]:
    """Receive and process webhook events from integrated modules."""
    event_id = uuid.uuid4().hex
    event_timestamp = event.timestamp or datetime.now(timezone.utc).isoformat()

    logger.info(
        "Module event received: module=%s type=%s txn=%s",
        event.module_name,
        event.event_type,
        event.transaction_id,
    )

    if event.transaction_id:
        _record_audit(
            event.transaction_id,
            f"MODULE_EVENT_{event.event_type.upper()}",
            {
                "event_id": event_id,
                "module_name": event.module_name,
                "payload": event.payload,
            },
        )

        matching = [
            oid
            for oid, entry in _orchestration_store.items()
            if entry.get("transaction_id") == event.transaction_id
            and entry.get("status") == "IN_PROGRESS"
        ]
        for oid in matching:
            _update_status(
                oid,
                "IN_PROGRESS",
                phase=f"webhook_{event.module_name}_{event.event_type}",
            )

    processed = True
    action_taken = "event_recorded"

    if event.event_type == "settlement_complete" and event.transaction_id:
        for oid, entry in _orchestration_store.items():
            if (
                entry.get("transaction_id") == event.transaction_id
                and entry.get("status") == "IN_PROGRESS"
            ):
                _update_status(oid, "SETTLED")
                action_taken = "orchestration_settled"

    elif event.event_type == "validation_failed" and event.transaction_id:
        for oid, entry in _orchestration_store.items():
            if (
                entry.get("transaction_id") == event.transaction_id
                and entry.get("status") == "IN_PROGRESS"
            ):
                _update_status(
                    oid,
                    "FAILED",
                    error=(
                        f"Validation failed from {event.module_name}: "
                        f"{event.payload.get('reason', 'unknown')}"
                    ),
                )
                action_taken = "orchestration_failed"

    return {
        "event_id": event_id,
        "processed": processed,
        "action_taken": action_taken,
        "timestamp": event_timestamp,
    }


@app.get("/reconciliation/status")
async def reconciliation_status(
    transaction_id: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Cross-module reconciliation status across the orchestration pipeline."""
    orchestrator = KoreNetOrchestrator()
    module_statuses: Dict[str, str] = {}

    for module_name, module in orchestrator.modules.items():
        if not module.enabled:
            module_statuses[module_name] = "DISABLED"
            continue
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                recon_url = f"{module.url}/reconciliation/status"
                params: Dict[str, str] = {}
                if transaction_id:
                    params["transaction_id"] = transaction_id
                async with session.get(
                    recon_url,
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status == 200:
                        module_statuses[module_name] = "RECONCILED"
                    else:
                        module_statuses[module_name] = "DRIFT_DETECTED"
        except Exception:
            module_statuses[module_name] = "UNREACHABLE"

    reconciled_count = sum(1 for s in module_statuses.values() if s == "RECONCILED")
    total_enabled = sum(1 for s in module_statuses.values() if s != "DISABLED")
    drift_score = (
        round(1.0 - (reconciled_count / total_enabled), 4) if total_enabled > 0 else 0
    )

    overall = "RECONCILED" if drift_score == 0 else "DRIFT_DETECTED"

    return {
        "overall_status": overall,
        "drift_score": drift_score,
        "modules": module_statuses,
        "reconciled_count": reconciled_count,
        "total_enabled": total_enabled,
        "transaction_id": transaction_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/audit/trail/{transaction_id}")
async def audit_trail(transaction_id: str) -> Dict[str, Any]:
    """Retrieve the full LICK-signed audit trail for an orchestration."""
    records = _audit_store.get(transaction_id, [])

    if not records:
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                audit_url = f"{API_BASE_URL}/audit/trail/{transaction_id}"
                async with session.get(
                    audit_url, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return {
                            "transaction_id": transaction_id,
                            "source": "remote",
                            "records": data.get("records", []),
                            "total": data.get("total", 0),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
        except Exception as e:
            logger.warning("Remote audit lookup failed for %s: %s", transaction_id, e)

    all_verified = True
    for record in records:
        expected_sig = _compute_lick_signature(
            f"{record['transaction_id']}|{record['action']}|{record['timestamp']}"
        )
        if record.get("lick_signature") != expected_sig:
            record["integrity"] = "TAMPERED"
            all_verified = False
        else:
            record["integrity"] = "VERIFIED"

    return {
        "transaction_id": transaction_id,
        "source": "local",
        "records": records,
        "total": len(records),
        "integrity_status": "ALL_VERIFIED" if all_verified else "INTEGRITY_BREACH",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest) -> AIChatResponse:
    """
    AI Persona Chat Endpoint
    Provides intelligent responses from 8 specialized AI personas
    """
    persona_id = request.personaId
    message = request.message.lower()
    context = request.context

    personas = {
        "diagnostic": {"name": "🔍 Diagnostic AI", "role": "System Diagnostics"},
        "compliance": {"name": "✅ Compliance AI", "role": "Regulatory Compliance"},
        "settlement": {"name": "💸 Settlement AI", "role": "Settlement Operations"},
        "blockchain": {"name": "⛓️ Blockchain AI", "role": "Blockchain Operations"},
        "swift": {"name": "📄 SWIFT AI", "role": "SWIFT Operations"},
        "support": {"name": "💬 Support AI", "role": "Technical Support"},
        "bryan": {"name": "👤 Bryan Maiden", "role": "Primary Authorizer"},
        "benjii": {"name": "👤 General Benjii", "role": "Secondary Authorizer"},
    }

    persona = personas.get(persona_id, personas["diagnostic"])
    response_message = ""
    action = None

    if persona_id == "diagnostic":
        if "diagnostic" in message or "check" in message:
            response_message = _unverified(
                f"System diagnostics for {context.get('ittId', 'this transfer')} "
                "(SWIFT / blockchain / escrow / overall health)"
            )
        elif "error" in message or "issue" in message:
            response_message = _unverified(
                f"Error/validation state for {context.get('ittId', 'this transfer')}"
            )
            action = {"type": "diagnose"}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can run diagnostics, check connectivity, and analyze errors for your transfer."

    elif persona_id == "compliance":
        if "aml" in message or "kyc" in message or "compliance" in message:
            response_message = _unverified(
                "Compliance status (AML / KYC / sanctions / fraud screening)"
            )
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can verify AML/KYC status, review sanctions, and ensure regulatory compliance."

    elif persona_id == "settlement":
        if "force" in message or "settle" in message:
            response_message = f"💸 Settlement options available:\n\nI can initiate force settlement for {context.get('ittId', 'this transfer')}. This will bypass normal settlement windows and process immediately. Requires multi-signature approval.\n\nProceed with force settlement?"
            action = {"type": "force_settlement"}
        elif "escrow" in message or "release" in message:
            response_message = _unverified("Escrow contract / fund-release state")
            action = {"type": "check_escrow"}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can force settlement, check escrow status, and release funds."

    elif persona_id == "blockchain":
        if "blockchain" in message or "anchor" in message or "confirm" in message:
            response_message = _unverified("Blockchain anchor / confirmation state")
        elif "nudge" in message or "contract" in message:
            response_message = "Preparing to nudge escrow smart contract. This will trigger a status check and potentially advance the settlement state."
            action = {"type": "nudge_escrow"}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can verify blockchain anchors, check confirmations, and nudge smart contracts."

    elif persona_id == "swift":
        if "swift" in message or "mt103" in message or "message" in message:
            response_message = _unverified(
                f"SWIFT/MT103 transmission state for UETR {context.get('uetr', 'N/A')}"
            )
            action = {"type": "view_swift"}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can view MT103 messages, check transmission status, and generate PACS.008."

    elif persona_id == "support":
        if "escalate" in message or "support" in message or "help" in message:
            response_message = "💬 I can escalate this transfer to the support team. This will create a priority ticket and notify technical support, settlement operations, and compliance officers.\n\nEscalate now?"
            action = {"type": "escalate"}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can escalate issues, create tickets, and contact the support team."

    elif persona_id == "bryan":
        if "override" in message or "auth" in message or "approve" in message:
            response_message = f"👤 Authorization Override Available\n\nAs primary authorizer, I can override standard authorization requirements for {context.get('ittId', 'this transfer')}. This will bypass pending approvals and force immediate processing.\n\nConfirm override?"
            action = {"type": "override_auth"}
        elif "halt" in message or "stop" in message or "emergency" in message:
            response_message = "🚨 Emergency Halt Protocol\n\nI can initiate emergency halt. This will freeze all processing, lock escrow funds, and suspend SWIFT transmission.\n\nThis action is IRREVERSIBLE. Confirm?"
            action = {"type": "emergency_halt"}
        else:
            response_message = f"I'm {persona['name']}, {persona['role']}. I can override authorizations, approve transfers, and initiate emergency halts."

    elif persona_id == "benjii":
        if "co-sign" in message or "approve" in message or "verify" in message:
            response_message = f"👤 Secondary Authorization\n\nAs secondary authorizer, I can co-sign this transfer. Current status requires dual authorization for force settlement, manual release, and override actions.\n\nReady to provide secondary signature."
        else:
            response_message = f"I'm {persona['name']}, {persona['role']}. I can co-sign transfers, review approvals, and verify compliance."

    else:
        response_message = f"I'm {persona['name']}, your {persona['role']} assistant. How can I help you with this transfer?"

    return AIChatResponse(
        message=response_message,
        action=action,
        persona=persona["name"],
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


if __name__ == "__main__":
    uvicorn.run(
        "api_server:app", host="0.0.0.0", port=8000, reload=False, log_level="info"
    )
