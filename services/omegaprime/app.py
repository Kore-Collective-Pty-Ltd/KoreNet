"""OmegaPrime — Prime Continuity Kernel + Mission Registry (Wave 001).

One durable execution foundation for the KoreNet OmegaPrime program:

  * Mission Registry — authoritative MSSQL-backed mission records with the
    §4.3 lifecycle state machine, approvals, dependencies, evidence and an
    append-only state history. General Benjii / dashboards read global status
    from here — progress is never fabricated, only reported from records.

  * Prime Continuity Kernel — durable work queue with worker leases, fencing
    tokens, checkpoints, bounded retries, dead-letters and a recovery sweep.
    This is what lets an approved engineering mission continue after the
    interactive session (or the worker) that dispatched it is gone.

Doctrine (AGENTS.md / shadow-mode-governance):
  * NO_EVENT_NO_ACTION   — every mutation appends audit + emits an event
  * NO_SILENT_FAILURES   — errors surface with correlationId
  * FAIL_CLOSED          — illegal transitions, approval-less gated moves,
                           dependency cycles and stale leases are rejected
  * The kernel executes ENGINEERING work only. Financial state changes are
    never dispatched here — missions classified FINANCIAL/GOVERNANCE require
    recorded approvals and remain runbook/PNR gated downstream.

Backends: MSSQL via env (see db.py). Without configuration the service runs
on an in-memory store — dev/test only; set OMEGAPRIME_REQUIRE_MSSQL=1 in
production to refuse startup without durable persistence.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

import capabilities as capmod
import db as dbmod
import models
import store as storemod
from events import EventPublisher, EventValidationError
from kernel import KernelError, LeaseLost, PrimeKernel
from registry import (ApprovalRequired, CycleError, DependencyViolation,
                      MissionRegistry, RegistryError, TransitionDenied)

VERSION = "0.2.0"
SERVICE = "omegaprime"

logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                    format="%(message)s")
_log = logging.getLogger(SERVICE)

_publisher = EventPublisher(service=SERVICE, version=VERSION, logger=_log)

# Fail-closed posture check happens at import for the API surface and in
# worker.py for the executor — REQUIRE_MSSQL raises if persistence is absent.
_store = storemod.get_store()
_registry = MissionRegistry(_store, _publisher)
_kernel = PrimeKernel(_store, _publisher)

app = FastAPI(title="KoreNet OmegaPrime", version=VERSION)


class ProgramRequest(BaseModel):
    programId: str = Field(min_length=1)
    programName: str = Field(min_length=1)
    description: Optional[str] = None
    accountableOwner: str = Field(min_length=1)
    actor: str = Field(min_length=1)


class WorkerHeartbeatBody(BaseModel):
    pass


# --------------------------------------------------------------- error mapping


def _map(exc: Exception) -> HTTPException:
    if isinstance(exc, LeaseLost):
        return HTTPException(409, f"lease lost: {exc}")
    if isinstance(exc, ApprovalRequired):
        return HTTPException(409, str(exc))
    if isinstance(exc, (TransitionDenied, DependencyViolation, CycleError)):
        return HTTPException(409, str(exc))
    if isinstance(exc, storemod.MissionNotFoundError):
        return HTTPException(404, str(exc))
    if isinstance(exc, storemod.DuplicateMissionError):
        return HTTPException(409, f"duplicate mission: {exc}")
    if isinstance(exc, RegistryError):
        msg = str(exc)
        if "not found" in msg or "does not exist" in msg:
            return HTTPException(404, msg)
        return HTTPException(400, msg)
    if isinstance(exc, EventValidationError):
        return HTTPException(500, f"event validation failed: {exc}")
    if isinstance(exc, (KernelError, storemod.StoreError)):
        return HTTPException(400, str(exc))
    return HTTPException(500, "internal error")


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except HTTPException:
        raise
    except Exception as exc:  # surfaced with correlation, never silent
        raise _map(exc)


# -------------------------------------------------------------------- health


@app.get("/health")
def health() -> Dict[str, Any]:
    backend = type(_store).__name__
    mssql = dbmod.get_connection() is not None
    required = bool(os.getenv("OMEGAPRIME_REQUIRE_MSSQL"))
    healthy = (backend == "MssqlStore") if required else True
    return {
        "service": SERVICE,
        "version": VERSION,
        "status": "healthy" if healthy else "degraded",
        "backend": backend,
        "mssqlConfigured": dbmod.mssql_configured(),
        "mssqlConnected": mssql,
        "requireMssql": required,
        "durable": backend == "MssqlStore",
        "eventBus": "service-bus" if _publisher._sb_sender else "stdout",
    }


# ------------------------------------------------------------------ programs


@app.post("/api/v1/programs", status_code=201)
def upsert_program(req: ProgramRequest) -> Dict[str, Any]:
    return _call(_registry.upsert_program, req.programId, req.programName,
                 req.description, req.accountableOwner, req.actor)


@app.get("/api/v1/programs")
def list_programs() -> Dict[str, Any]:
    return {"programs": _call(_registry.list_programs)}


# ------------------------------------------------------------------ missions


@app.post("/api/v1/missions", status_code=201)
def register_mission(req: models.MissionRegisterRequest) -> Dict[str, Any]:
    return _call(_registry.register, req)


@app.get("/api/v1/missions")
def list_missions(status: Optional[str] = None,
                  programId: Optional[str] = None,
                  owner: Optional[str] = None,
                  assignedAgent: Optional[str] = None) -> Dict[str, Any]:
    return {"missions": _call(_registry.list, status, programId, owner,
                              assignedAgent)}


@app.get("/api/v1/missions/{mission_id}")
def get_mission(mission_id: str, detail: bool = False) -> Dict[str, Any]:
    if detail:
        return _call(_registry.detail, mission_id)
    return _call(_registry.get, mission_id)


@app.post("/api/v1/missions/{mission_id}/transition")
def transition_mission(mission_id: str,
                       req: models.TransitionRequest) -> Dict[str, Any]:
    return _call(_registry.transition, mission_id, req)


@app.post("/api/v1/missions/{mission_id}/assign")
def assign_mission(mission_id: str,
                   req: models.AssignRequest) -> Dict[str, Any]:
    return _call(_registry.update_assignment, mission_id,
                 req.assignedAgent, req.assignedFleet, req.actor,
                 req.correlationId)


@app.post("/api/v1/missions/{mission_id}/dependencies", status_code=201)
def add_dependency(mission_id: str,
                   req: models.DependencyRequest) -> Dict[str, Any]:
    deps = _call(_registry.add_dependency, mission_id,
                 req.dependsOnMissionId, "api", req.correlationId)
    return {"missionId": mission_id, "dependencies": deps}


@app.post("/api/v1/missions/{mission_id}/references", status_code=201)
def add_reference(mission_id: str,
                  req: models.ReferenceRequest) -> Dict[str, Any]:
    return {"references": _call(_registry.add_reference, mission_id, req,
                                "api")}


@app.get("/api/v1/missions/{mission_id}/history")
def mission_history(mission_id: str) -> Dict[str, Any]:
    _call(_registry.get, mission_id)
    return {"history": _store.list_history(mission_id)}


# ------------------------------------------------- status queries (Benjii)


@app.get("/api/v1/status/global")
def global_status() -> Dict[str, Any]:
    return _call(_registry.status_views)


@app.get("/api/v1/status/{view}")
def status_view(view: str) -> Dict[str, Any]:
    mapping = {
        "active": ("EXECUTING", "TESTING", "ASSIGNED", "QUEUED"),
        "blocked": ("BLOCKED",),
        "failed": ("FAILED",),
        "completed": ("COMPLETED",),
        "approvals": ("AWAITING_APPROVAL",),
    }
    statuses = mapping.get(view)
    if statuses is None:
        raise HTTPException(404, f"unknown status view {view}")
    missions: List[Dict[str, Any]] = []
    for s in statuses:
        missions.extend(_call(_registry.list, s))
    return {"view": view, "missions": missions}


@app.get("/api/v1/audit")
def audit(missionId: Optional[str] = None,
          correlationId: Optional[str] = None) -> Dict[str, Any]:
    return {"audit": _call(_registry.audit_trail, missionId, correlationId)}


# ---------------------------------------------------- KUAO capability surface
#
# §4.2 agent capability registry + §4.3 matching + §3 learning feedback.
# Writes are audited; a capability row describes eligibility, not authority.


@app.get("/api/v1/capabilities")
def list_capabilities(status: Optional[str] = None,
                      workType: Optional[str] = None) -> Dict[str, Any]:
    return {"capabilities": _call(_store.list_capabilities, status, workType)}


@app.post("/api/v1/capabilities", status_code=201)
def upsert_capability(req: models.CapabilityUpsertRequest) -> Dict[str, Any]:
    return {"capability": _call(_registry.upsert_capability, req)}


@app.get("/api/v1/capabilities/match")
def match_capabilities(workType: Optional[str] = None,
                       tags: Optional[str] = None,
                       kind: Optional[str] = None,
                       minAutonomy: Optional[str] = None) -> Dict[str, Any]:
    tag_list = [t for t in (tags or "").split(",") if t]
    return {"candidates": _call(capmod.match_candidates, _store, workType,
                                tag_list, minAutonomy, kind)}


@app.get("/api/v1/missions/{mission_id}/outcomes")
def list_outcomes(mission_id: str,
                  agentId: Optional[str] = None) -> Dict[str, Any]:
    _call(_registry.get, mission_id)
    return {"outcomes": _call(_store.list_outcomes, mission_id, agentId)}


@app.post("/api/v1/missions/{mission_id}/outcomes", status_code=201)
def record_outcome(mission_id: str,
                   req: models.OutcomeRecordRequest) -> Dict[str, Any]:
    return {"outcomes": _call(_registry.record_outcome, mission_id, req)}


# --------------------------------------------------------------------- kernel


@app.post("/api/v1/kernel/enqueue", status_code=201)
def enqueue(req: models.EnqueueRequest) -> Dict[str, Any]:
    item, created = _call(_kernel.enqueue, req, "api")
    return {"workItem": item, "created": created}


@app.post("/api/v1/missions/{mission_id}/dispatch", status_code=201)
def dispatch(mission_id: str, req: models.DispatchRequest) -> Dict[str, Any]:
    _call(_registry.get, mission_id)
    item, created = _call(_kernel.dispatch, mission_id, req.workType,
                          req.payload, req.actor, req.idempotencyKey,
                          req.priority, req.maxAttempts)
    return {"workItem": item, "created": created}


@app.post("/api/v1/kernel/acquire")
def acquire(req: models.AcquireRequest) -> Dict[str, Any]:
    item = _call(_kernel.acquire, req.workerId, req.workTypes,
                 req.leaseSeconds)
    return {"workItem": item}


@app.post("/api/v1/kernel/heartbeat")
def heartbeat(req: models.HeartbeatRequest) -> Dict[str, Any]:
    _call(_kernel.heartbeat, req)
    return {"ok": True}


@app.post("/api/v1/kernel/items/{work_item_id}/checkpoint")
def checkpoint(work_item_id: str,
               req: models.CheckpointRequest) -> Dict[str, Any]:
    seq = _call(_kernel.checkpoint, work_item_id, req)
    return {"workItemId": work_item_id, "seq": seq}


@app.get("/api/v1/kernel/items/{work_item_id}/checkpoint")
def latest_checkpoint(work_item_id: str) -> Dict[str, Any]:
    cp = _call(_kernel.latest_checkpoint, work_item_id)
    return {"checkpoint": cp}


@app.post("/api/v1/kernel/items/{work_item_id}/complete")
def complete(work_item_id: str,
             req: models.CompleteRequest) -> Dict[str, Any]:
    item = _call(_kernel.complete, work_item_id, req)
    return {"workItem": item}


@app.post("/api/v1/kernel/items/{work_item_id}/fail")
def fail(work_item_id: str, req: models.FailRequest) -> Dict[str, Any]:
    outcome = _call(_kernel.fail, work_item_id, req)
    return {"outcome": outcome}


@app.post("/api/v1/kernel/sweep")
def sweep() -> Dict[str, Any]:
    return {"recovered": _call(_kernel.sweep)}


@app.get("/api/v1/kernel/items")
def list_items(status: Optional[str] = None,
               missionId: Optional[str] = None) -> Dict[str, Any]:
    return {"workItems": _call(_kernel.list_work_items, status, missionId)}


@app.get("/api/v1/kernel/dead-letters")
def dead_letters() -> Dict[str, Any]:
    return {"deadLetters": _call(_kernel.list_dead_letters)}


@app.post("/api/v1/kernel/workers/register", status_code=201)
def register_worker(req: models.WorkerRegisterRequest) -> Dict[str, Any]:
    return {"worker": _call(_kernel.register_worker, req)}


@app.post("/api/v1/kernel/workers/{worker_id}/heartbeat")
def worker_heartbeat(worker_id: str) -> Dict[str, Any]:
    if not _call(_kernel.worker_heartbeat, worker_id):
        raise HTTPException(404, f"worker {worker_id} not registered")
    return {"ok": True}


@app.get("/api/v1/kernel/workers")
def list_workers() -> Dict[str, Any]:
    return {"workers": _call(_kernel.list_workers)}
