"""KoreNet Prime — Agent OS control plane (capability #1, PRIMARY PRIORITY).

The orchestration brain of the KoreNet Sovereign Enterprise OS. It:

  * maintains a fleet agent registry,
  * plans multi-agent work (shadow-mode: it PROPOSES, it never executes),
  * owns the Unified Agent Memory Fabric (capability #2) with real Redis /
    SQL Server backends and Azure OpenAI embedding-based semantic recall,
  * proposes workflows/runbooks through the gated runbook-executor path
    (capability #8) — it NEVER executes, approves, or reverses a payment,
    settlement, or any state change on its own.

Doctrine (governed by AGENTS.md / copilot-instructions.md / shadow-mode-governance):
  * NO_EVENT_NO_ACTION  — every authoritative action emits a structured event.
  * NO_SILENT_FAILURES  — every caught error is logged AND surfaced.
  * FAIL_CLOSED         — ambiguity/unknown → refuse + emit an infra error event.
  * Tier-2 (money/settlement/arming) is PROPOSE-ONLY here; execution is gated by
    `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight in runbook-executor.

Backends activate from environment (Redis/SQL Server/Azure OpenAI). With none set,
the service still runs on an in-memory fallback with lexical recall.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import embeddings
from anomaly import AnomalyDetector, AnomalyError
from commandcentre import CommandCentre, CommandCentreError
from correlation import CorrelationAnalyzer, CorrelationError
from diagnostics import AgentDiagnostics, DiagnosticsError
from enterprise_search import (
    EnterpriseSearch,
    EnterpriseSearchError,
    GraphSearchSource,
    MemorySearchSource,
)
from eventfabric import EventPublisher, EventValidationError
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fleet_seed import seed_fleet
from forecast import Forecaster, ForecastError
from knowledgegraph import KnowledgeGraph, KnowledgeGraphError
from memory import MemoryFabric
from omegaprime_bridge import (
    OmegaPrimeBridgeError,
    OmegaPrimeClient,
    OmegaPrimeConflict,
    OmegaPrimeNotConfigured,
)
from pydantic import BaseModel, Field
from readiness import check_dependencies
from registry import AgentRegistry
from rootcause import RootCauseAnalyzer, RootCauseError
from trust import TrustError, get_engine

import db

# Canonical payment-truth controls (services/shared), optional import: every
# runbook proposal this control plane emits is an internal outcome that
# advances workflow — each is preceded by a durable InternalOutcomeDecision.
# This service NEVER executes payments/settlements (propose-only by doctrine);
# proposal responses carry canonicalEvidenceClass=None.
_shared_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None
try:
    import agent_self_heartbeat as _agent_hb
except ImportError:  # pragma: no cover - shared not shipped in image
    _agent_hb = None

VERSION = "1.2.0"
SERVICE = "korenet-prime"

# Tier-2 keywords a plan step must NOT autonomously perform. Presence forces the
# step onto the propose-only runbook path (fail-closed).
_TIER2_MARKERS = (
    "pay",
    "payment",
    "settle",
    "settlement",
    "transfer",
    "release",
    "reverse",
    "arm",
    "disburse",
    "withdraw",
)

# ---------------------------------------------------------------- logging / events
logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# Real-Time Event Fabric (capability #7): canonical envelope + multi-sink fan-out
# (stdout always; Service Bus / Event Hub / Event Grid activate from env).
_publisher = EventPublisher(service=SERVICE, version=VERSION, logger=_log)

# Durable internal-outcome decisions (KORENET_PRIME_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORENET_PRIME_DECISION_LOG_PATH", "").strip() or None,
        decider="korenet:korenet-prime",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_action: str,
) -> None:
    """Audit-only decision record; never blocks the proposal response."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass


def _emit(
    event_type: str, correlation_id: str, payload: Dict[str, Any], severity: str = "LOW"
) -> None:
    """Authoritative event emission via the Event Fabric (never raises for
    cloud-sink errors; fails closed only on an invalid envelope)."""
    try:
        _publisher.emit(
            event_type, correlation_id, payload, severity, causation_id=correlation_id
        )
    except EventValidationError as exc:  # malformed envelope is a programming error
        _log.error(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "korenet_prime.event.invalid",
                        "correlationId": correlation_id,
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )


def _cid(supplied: Optional[str]) -> str:
    return supplied.strip() if supplied and supplied.strip() else str(uuid.uuid4())


# ---------------------------------------------------------------- backends
try:
    _memory = MemoryFabric()
except (RuntimeError, ValueError, ImportError, OSError) as error:
    _emit(
        "korenet_prime.memory.startup_rejected",
        "startup",
        {"reasonType": type(error).__name__, "topic": "korenet-infrastructure-errors"},
        severity="HIGH",
    )
    raise
_registry = AgentRegistry()
_command_centre = CommandCentre()
_graph = KnowledgeGraph()
_rca = RootCauseAnalyzer()
_diagnostics = AgentDiagnostics()
_anomaly = AnomalyDetector()
_forecaster = Forecaster()
_correlation = CorrelationAnalyzer()
_enterprise_search = EnterpriseSearch(
    [
        MemorySearchSource(_memory, "session"),
        MemorySearchSource(_memory, "agent"),
        MemorySearchSource(_memory, "org"),
        GraphSearchSource(_graph),
    ]
)
try:
    _trust, _trust_ephemeral = get_engine()
except TrustError as error:
    _emit(
        "korenet_prime.trust.startup_rejected",
        "startup",
        {"reasonType": type(error).__name__, "topic": "korenet-vault-errors"},
        severity="HIGH",
    )
    raise
if _trust_ephemeral:
    _emit(
        "korenet_prime.trust.ephemeral_keys",
        "startup",
        {
            "reason": "KORENET_SIGNING_KEY / KORENET_LICK_KEY not configured; "
            "using per-process ephemeral keys (dev only — not cross-replica/restart)",
            "topic": "korenet-vault-errors",
        },
        severity="MEDIUM",
    )

# Registry durability: SqlServerBackend persists registrations across restarts;
# InMemoryBackend silently loses them. Report the fallback rather than letting
# the fleet look registered when its registry is empty.
if _registry.backend() != "SqlServerBackend":
    _emit(
        "korenet_prime.registry.ephemeral",
        "startup",
        {
            "reason": "agent registry is in-memory; registrations will be lost "
            "on restart (SQL Server not configured or unreachable)",
            "backend": _registry.backend(),
            "topic": "korenet-infrastructure-errors",
        },
        severity="MEDIUM",
    )

# Fleet self-seed: pre-register the known fleet + seed 'unknown' heartbeat
# markers so Mission Control reflects the fleet on boot (observability only; no
# capability granted, no liveness asserted). Disable with
# FLEET_SEED_ON_STARTUP=false. Live bus heartbeats supersede these markers once
# event ingestion is wired.
_fleet_seed_pending = (
    os.getenv("FLEET_SEED_ON_STARTUP", "true").strip().lower() != "false"
)
_fleet_seed_lock = threading.Lock()


def _seed_fleet_if_pending(cid: str = "startup") -> None:
    """Seed once; retried after a durable registry recovers from a startup outage."""
    global _fleet_seed_pending
    if not _fleet_seed_pending or not _fleet_seed_lock.acquire(blocking=False):
        return
    try:
        if not _fleet_seed_pending:
            return
        seeded = seed_fleet(_registry, _command_centre)
        _fleet_seed_pending = False
        _emit("korenet_prime.fleet.seeded", cid, {"agents": seeded})
    except Exception as exc:  # never block startup
        _emit(
            "korenet_prime.fleet.seed_failed",
            cid,
            {
                "reasonType": type(exc).__name__,
                "topic": "korenet-infrastructure-errors",
            },
            severity="MEDIUM",
        )
    finally:
        _fleet_seed_lock.release()


_seed_fleet_if_pending()


def _check_dependencies(cid: str) -> Dict[str, bool]:
    return check_dependencies(
        _memory,
        _registry,
        _trust_ephemeral,
        _publisher,
        cid,
        on_durable_registry=_seed_fleet_if_pending,
    )


# ---------------------------------------------------------------- models
class AgentRegistration(BaseModel):
    agentId: str = Field(..., min_length=1)
    displayName: str = Field(..., min_length=1)
    capabilities: List[str] = Field(default_factory=list)
    tier: int = Field(0, ge=0, le=2)  # 0/1 autonomous-eligible, 2 propose-only


class OrchestrationRequest(BaseModel):
    objective: str = Field(..., min_length=1)
    steps: List[str] = Field(default_factory=list)


class DurableDispatchRequest(BaseModel):
    """OmegaPrime Wave 002: stage a non-Tier-2 engineering plan as a durable
    omegaprime mission (registered → validated → AWAITING_APPROVAL). Never
    approves, never dispatches kernel work — approval stays a recorded
    authorised act on the omegaprime side."""

    objective: str = Field(..., min_length=1)
    steps: List[str] = Field(default_factory=list)
    missionType: str = "engineering"
    assignedAgent: Optional[str] = None
    assignedFleet: Optional[str] = None
    requestedBy: str = "korenet-prime"
    accountableOwner: str = "BENJII-PRIME"
    priority: int = Field(default=50, ge=0, le=1000)
    riskClassification: str = "LOW"


class MemoryPut(BaseModel):
    scope: str
    key: str = Field(..., min_length=1)
    value: Any
    ttlSeconds: Optional[int] = Field(default=None, ge=1)
    meta: Optional[Dict[str, Any]] = None


class MemorySearch(BaseModel):
    scope: str
    query: str = Field(..., min_length=1)
    limit: int = Field(default=10, ge=1, le=100)


class RunbookProposal(BaseModel):
    runbookId: str = Field(..., min_length=1)
    parameters: Dict[str, Any] = Field(default_factory=dict)
    rationale: str = Field(..., min_length=1)


class IdentityMint(BaseModel):
    subject: str = Field(..., min_length=1)
    tier: int = Field(0, ge=0, le=2)
    scope: List[str] = Field(default_factory=list)
    ttlSeconds: Optional[int] = Field(default=None, ge=1)


class IdentityVerify(BaseModel):
    token: str = Field(..., min_length=1)


class CredentialIssue(BaseModel):
    issuer: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    claims: Dict[str, Any] = Field(default_factory=dict)
    ttlSeconds: Optional[int] = Field(default=None, ge=1)


class CredentialVerify(BaseModel):
    credential: Dict[str, Any]
    proof: Dict[str, Any]


class RiskScore(BaseModel):
    signals: Dict[str, Any] = Field(default_factory=dict)


class GadgetSignal(BaseModel):
    kind: str = Field(..., description="heartbeat | alert | compliance | risk")
    id: str = Field(..., min_length=1)
    # Shared / kind-specific fields (validated per-kind in the handler).
    status: Optional[str] = None
    severity: Optional[str] = None
    level: Optional[str] = None
    source: Optional[str] = None
    framework: Optional[str] = None
    category: Optional[str] = None
    summary: Optional[str] = None


class GraphNode(BaseModel):
    id: str = Field(..., min_length=1)
    type: str = Field(..., min_length=1)
    props: Dict[str, Any] = Field(default_factory=dict)


class GraphRelation(BaseModel):
    src: str = Field(..., min_length=1)
    dst: str = Field(..., min_length=1)
    relType: str = Field(..., min_length=1)
    props: Dict[str, Any] = Field(default_factory=dict)


class GraphQuery(BaseModel):
    type: Optional[str] = None
    propsMatch: Optional[Dict[str, Any]] = None
    limit: int = Field(default=50, ge=1, le=500)


class GraphSearch(BaseModel):
    query: str = Field(..., min_length=1)
    limit: int = Field(default=10, ge=1, le=100)


class RcaSignal(BaseModel):
    id: Optional[str] = None
    timestamp: Any = Field(..., description="epoch seconds or ISO-8601")
    severity: str = Field(..., description="LOW | MEDIUM | HIGH | CRITICAL")
    source: Optional[str] = None
    category: Optional[str] = None
    correlationId: Optional[str] = None
    message: Optional[str] = None


class RcaAnalyze(BaseModel):
    signals: List[RcaSignal] = Field(default_factory=list)
    windowSeconds: Optional[float] = Field(default=None, gt=0)


class SearchQuery(BaseModel):
    query: str = Field(..., min_length=1)
    limit: int = Field(default=10, ge=1, le=100)
    sources: Optional[List[str]] = None
    perSourceLimit: Optional[int] = Field(default=None, ge=1, le=100)


class DiagnosticsSample(BaseModel):
    agentId: str = Field(..., min_length=1)
    latencyMs: float = Field(..., ge=0)
    success: bool
    tokens: Optional[int] = Field(default=None, ge=0)
    qualityScore: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    timestamp: Optional[float] = None


class AnomalyDetect(BaseModel):
    metric: str = Field(..., min_length=1)
    points: List[Any] = Field(
        ..., min_length=1, description="ordered numbers, or {value, timestamp?, label?}"
    )
    method: str = Field(default="robust_z", description="robust_z | ewma")


class ForecastRequest(BaseModel):
    metric: str = Field(..., min_length=1)
    points: List[Any] = Field(
        ..., min_length=1, description="ordered numbers, or {value, timestamp?, label?}"
    )
    horizon: Optional[int] = Field(
        default=None, ge=1, le=1000, description="steps ahead; defaults to 5"
    )
    method: str = Field(default="linear", description="linear | holt")


class CorrelationRequest(BaseModel):
    series: Dict[str, List[Any]] = Field(
        ...,
        min_length=2,
        description="name -> ordered numbers or {value,...}; all equal length",
    )
    method: str = Field(default="pearson", description="pearson | spearman")


# ---------------------------------------------------------------- app
app = FastAPI(title="KoreNet Prime — Agent OS", version=VERSION)
_SELF_HEARTBEAT = (
    _agent_hb.start_agent_self_heartbeat(SERVICE, logger=_log)
    if _agent_hb is not None
    else None
)
_audit_heartbeat: Optional[asyncio.Task] = None


@app.on_event("startup")
async def start_audit_readiness():
    global _audit_heartbeat
    if os.getenv("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS", "").lower() != "true":
        return

    async def heartbeat():
        while True:
            await asyncio.to_thread(
                _emit,
                "korenet_prime.readiness.heartbeat",
                str(uuid.uuid4()),
                {"eventType": "korenet_prime.readiness.heartbeat"},
            )
            await asyncio.sleep(60)

    _audit_heartbeat = asyncio.create_task(heartbeat())


@app.on_event("shutdown")
async def stop_audit_readiness():
    if _audit_heartbeat is not None:
        _audit_heartbeat.cancel()
        try:
            await _audit_heartbeat
        except asyncio.CancelledError:
            pass


class ReadinessResponse(BaseModel):
    service: str
    ready: bool
    checks: Dict[str, bool]
    correlationId: str
    timestampUtc: str


@app.middleware("http")
async def production_dependency_gate(request: Request, call_next):
    """No API operations when durable production dependencies are unavailable."""
    required = (
        os.getenv("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS", "").strip().lower()
        == "true"
    )
    if required and request.url.path not in {
        "/livez",
        "/health",
        "/readyz",
        "/openapi.json",
    }:
        cid = _cid(request.headers.get("X-Correlation-ID"))
        checks = _check_dependencies(cid)
        if not all(checks.values()):
            return JSONResponse(
                status_code=503,
                content={"service": SERVICE, "ready": False, "correlationId": cid},
            )
    return await call_next(request)


@app.get(
    "/readyz",
    operation_id="primeGetReadiness",
    response_model=ReadinessResponse,
    responses={
        503: {
            "model": ReadinessResponse,
            "description": "Required production dependencies unavailable",
        }
    },
    openapi_extra={"x-ms-visibility": "internal"},
)
def readyz(x_correlation_id: Optional[str] = Header(default=None)):
    cid = _cid(x_correlation_id)
    checks = _check_dependencies(cid)
    ready = all(checks.values())
    if not ready:
        _emit(
            "korenet_prime.readiness.failed",
            cid,
            {"checks": checks, "topic": "korenet-infrastructure-errors"},
            severity="HIGH",
        )
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "service": SERVICE,
            "ready": ready,
            "checks": checks,
            "correlationId": cid,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.get("/livez")
def livez() -> Dict[str, Any]:
    """Liveness is independent of credentials, queues and durable backends."""
    return {"service": SERVICE, "live": True}


@app.get("/health")
def health() -> Dict[str, Any]:
    required = (
        os.getenv("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS", "").strip().lower()
        == "true"
    )
    checks = _check_dependencies("health") if required else {}
    ready = all(checks.values()) if required else True
    return {
        "service": SERVICE,
        "version": VERSION,
        "ready": ready,
        "status": "healthy" if ready else "degraded",
        "eventSinks": _publisher.describe_sinks(),
        "embeddings": "configured" if embeddings.is_configured() else "lexical-only",
        "memoryBackends": _memory.backends(),
        "memoryDegraded": _memory.degraded(),
        "registryBackend": _registry.backend(),
        "registryPersistent": _registry.backend() == "SqlServerBackend",
        "registeredAgents": _registry.count(),
        "trust": "ephemeral-keys" if _trust_ephemeral else "configured-keys",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/v1/agents/register")
def register_agent(
    reg: AgentRegistration, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        _registry.register(reg.agentId, reg.displayName, reg.capabilities, reg.tier)
    except Exception as exc:  # NO_SILENT_FAILURES
        _emit(
            "korenet_prime.agent.register_failed",
            cid,
            {
                "agentId": reg.agentId,
                "reason": str(exc),
                "topic": "korenet-infrastructure-errors",
            },
            severity="HIGH",
        )
        raise HTTPException(status_code=500, detail="registration failed")
    _emit(
        "korenet_prime.agent.registered",
        cid,
        {"agentId": reg.agentId, "tier": reg.tier},
    )
    return {"registered": True, "agentId": reg.agentId, "correlationId": cid}


@app.get("/api/v1/agents")
def list_agents() -> Dict[str, Any]:
    agents = _registry.list()
    return {"agents": agents, "count": len(agents)}


@app.post("/api/v1/orchestrate")
def orchestrate(
    req: OrchestrationRequest, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Produce a SHADOW plan. Any step touching a Tier-2 marker is flagged
    propose-only and routed to the runbook path — never auto-executed."""
    cid = _cid(x_correlation_id)
    plan: List[Dict[str, Any]] = []
    for idx, step in enumerate(req.steps or [req.objective]):
        lowered = step.lower()
        tier2 = any(m in lowered for m in _TIER2_MARKERS)
        plan.append(
            {
                "order": idx,
                "action": step,
                "mode": "propose-only" if tier2 else "shadow-execute",
                "requiresRunbookGate": tier2,
            }
        )
    _record_decision(
        scope=f"korenet-prime:orchestration:{cid}",
        decision="accept_for_purpose",
        rule_id="prime.orchestrate-plan",
        evidence_ref=f"objective:{req.objective[:80]}",
        next_action="tier-2 steps require gated runbook confirmation phrase",
    )
    result = {
        "objective": req.objective,
        "plan": plan,
        "executed": False,  # shadow-mode: the brain never executes directly
        "canonicalEvidenceClass": None,
        "truthNote": ("shadow plan only — no settlement evidence class is asserted"),
        "correlationId": cid,
    }
    _emit(
        "korenet_prime.orchestration.planned",
        cid,
        {
            "objective": req.objective,
            "steps": len(plan),
            "tier2Steps": sum(1 for p in plan if p["requiresRunbookGate"]),
        },
    )
    return result


_omegaprime = OmegaPrimeClient()


@app.post("/api/v1/orchestrate/dispatch")
def orchestrate_dispatch(
    req: DurableDispatchRequest, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Stage a non-Tier-2 engineering plan as a durable omegaprime mission.

    Fail-closed in both directions: any Tier-2 marker in the objective or a
    step refuses the whole dispatch (gated runbook path instead), and an
    unconfigured bridge returns 503 rather than silently degrading to a shadow
    plan. The mission is registered, validated and staged to
    AWAITING_APPROVAL — this service never approves and never dispatches
    kernel work items; an authorised approver grants approval on the
    omegaprime approval inbox before any execution path opens.
    """
    cid = _cid(x_correlation_id)
    steps = req.steps or [req.objective]
    tier2_hits = [
        s
        for s in [req.objective, *steps]
        if any(m in s.lower() for m in _TIER2_MARKERS)
    ]
    if tier2_hits:
        _emit(
            "korenet_prime.orchestration.dispatch_refused",
            cid,
            {"objective": req.objective, "tier2Hits": len(tier2_hits)},
            severity="MEDIUM",
        )
        raise HTTPException(
            status_code=422,
            detail=(
                "objective/steps contain Tier-2 markers — refuse durable "
                "dispatch; route through the gated runbook path"
            ),
        )
    if not _omegaprime.configured():
        _emit(
            "korenet_prime.orchestration.dispatch_unconfigured",
            cid,
            {"objective": req.objective},
            severity="MEDIUM",
        )
        raise HTTPException(
            status_code=503,
            detail="omegaprime bridge not configured (OMEGAPRIME_BASE_URL unset)",
        )

    mission_id = f"KPRIME-{cid[:12].upper()}"
    try:
        _omegaprime.register_mission(
            mission_id=mission_id,
            mission_name=req.objective[:256],
            description=(
                f"KoreNet Prime orchestration dispatch ({cid}). " f"Steps: {len(steps)}"
            ),
            requested_by=req.requestedBy,
            accountable_owner=req.accountableOwner,
            mission_type=req.missionType,
            assigned_agent=req.assignedAgent,
            assigned_fleet=req.assignedFleet,
            priority=req.priority,
            risk_classification=req.riskClassification,
            execution_plan={"objective": req.objective, "steps": steps},
            correlation_id=cid,
        )
        _omegaprime.transition(
            mission_id,
            "VALIDATED",
            actor="korenet-prime",
            reason="orchestration dispatch validated",
            correlation_id=cid,
        )
        _omegaprime.transition(
            mission_id,
            "AWAITING_APPROVAL",
            actor="korenet-prime",
            reason="staged for authorised approval",
            correlation_id=cid,
        )
    except OmegaPrimeConflict:
        _emit(
            "korenet_prime.orchestration.dispatch_conflict",
            cid,
            {"missionId": mission_id},
            severity="LOW",
        )
        raise HTTPException(
            status_code=409, detail=f"mission {mission_id} already exists"
        )
    except OmegaPrimeBridgeError as exc:
        _emit(
            "korenet_prime.orchestration.dispatch_failed",
            cid,
            {"missionId": mission_id, "reason": str(exc)},
            severity="HIGH",
        )
        raise HTTPException(status_code=502, detail=f"omegaprime bridge error: {exc}")

    _record_decision(
        scope=f"korenet-prime:orchestration-dispatch:{cid}",
        decision="accept_for_purpose",
        rule_id="prime.orchestrate-dispatch",
        evidence_ref=f"mission:{mission_id}",
        next_action="authorised approver grants via omegaprime approval inbox",
    )
    _emit(
        "korenet_prime.orchestration.dispatched",
        cid,
        {"missionId": mission_id, "objective": req.objective, "steps": len(steps)},
    )
    return {
        "missionId": mission_id,
        "executionStatus": "AWAITING_APPROVAL",
        "objective": req.objective,
        "steps": len(steps),
        "executed": False,
        "canonicalEvidenceClass": None,
        "truthNote": (
            "durable mission staged in omegaprime registry — no kernel work "
            "dispatched; approval remains a recorded authorised act"
        ),
        "correlationId": cid,
    }


@app.post("/api/v1/memory")
def memory_put(
    req: MemoryPut, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        embedded = _memory.put(req.scope, req.key, req.value, req.ttlSeconds, req.meta)
    except ValueError as exc:  # FAIL_CLOSED on invalid scope
        _emit(
            "korenet_prime.memory.rejected",
            cid,
            {"reason": str(exc), "topic": "korenet-infrastructure-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # NO_SILENT_FAILURES on backend error
        _emit(
            "korenet_prime.memory.store_failed",
            cid,
            {
                "scope": req.scope,
                "key": req.key,
                "reason": str(exc),
                "topic": "korenet-infrastructure-errors",
            },
            severity="HIGH",
        )
        raise HTTPException(status_code=500, detail="memory store failed")
    _emit(
        "korenet_prime.memory.stored",
        cid,
        {"scope": req.scope, "key": req.key, "embedded": embedded},
    )
    return {
        "stored": True,
        "scope": req.scope,
        "key": req.key,
        "embedded": embedded,
        "correlationId": cid,
    }


@app.get("/api/v1/memory/{scope}/{key}")
def memory_get(scope: str, key: str) -> Dict[str, Any]:
    try:
        value = _memory.get(scope, key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if value is None:
        raise HTTPException(status_code=404, detail="not found or expired")
    return {"scope": scope, "key": key, "value": value}


@app.post("/api/v1/memory/search")
def memory_search(req: MemorySearch) -> Dict[str, Any]:
    try:
        results, mode = _memory.search(req.scope, req.query, req.limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "scope": req.scope,
        "query": req.query,
        "mode": mode,
        "results": results,
        "count": len(results),
    }


@app.post("/api/v1/runbook/propose")
def propose_runbook(
    req: RunbookProposal, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """PROPOSE ONLY. Returns the exact confirmation phrase a human must supply to
    runbook-executor. This service never calls runbooks_execute and never
    executes/approves/reverses any payment or settlement."""
    cid = _cid(x_correlation_id)
    phrase = f"CONFIRM RUNBOOK EXECUTION: {req.runbookId}"
    _record_decision(
        scope=f"korenet-prime:runbook:{req.runbookId}",
        decision="accept_for_purpose",
        rule_id="prime.propose-runbook",
        evidence_ref=req.runbookId,
        next_action="human supplies confirmation phrase to gated runbook-executor",
    )
    _emit(
        "korenet_prime.runbook.proposed",
        cid,
        {"runbookId": req.runbookId, "rationale": req.rationale},
        severity="MEDIUM",
    )
    return {
        "proposal": {
            "runbookId": req.runbookId,
            "parameters": req.parameters,
            "rationale": req.rationale,
        },
        "executed": False,
        "canonicalEvidenceClass": None,
        "truthNote": (
            "runbook proposal only — no settlement evidence class is asserted"
        ),
        "note": "Human must supply the confirmation phrase to runbook-executor; "
        "PNR preflight (armed + kill-switch clear) is enforced there.",
        "confirmationPhrase": phrase,
        "correlationId": cid,
    }


# ---------------------------------------------------------------- trust layer (#3)
@app.post("/api/v1/identity/mint")
def identity_mint(
    req: IdentityMint, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        token = _trust.mint_koreid(req.subject, req.tier, req.scope, req.ttlSeconds)
    except TrustError as exc:  # FAIL_CLOSED
        _emit(
            "korenet_prime.identity.mint_rejected",
            cid,
            {"reason": str(exc), "topic": "korenet-vault-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.identity.minted", cid, {"subject": req.subject, "tier": req.tier}
    )
    return {"token": token, "subject": req.subject, "correlationId": cid}


@app.post("/api/v1/identity/verify")
def identity_verify(
    req: IdentityVerify, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        claims = _trust.verify_koreid(req.token)
    except TrustError as exc:  # FAIL_CLOSED
        _emit(
            "korenet_prime.identity.verify_failed",
            cid,
            {"reason": str(exc), "topic": "korenet-vault-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=401, detail=str(exc))
    return {"valid": True, "claims": claims, "correlationId": cid}


@app.post("/api/v1/credentials/issue")
def credentials_issue(
    req: CredentialIssue, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        vc = _trust.issue_credential(
            req.issuer, req.subject, req.claims, req.ttlSeconds
        )
    except TrustError as exc:  # FAIL_CLOSED
        _emit(
            "korenet_prime.credential.issue_rejected",
            cid,
            {"reason": str(exc), "topic": "korenet-vault-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.credential.issued",
        cid,
        {"issuer": req.issuer, "subject": req.subject},
    )
    return {**vc, "correlationId": cid}


@app.post("/api/v1/credentials/verify")
def credentials_verify(
    req: CredentialVerify, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        body = _trust.verify_credential(
            {"credential": req.credential, "proof": req.proof}
        )
    except TrustError as exc:  # FAIL_CLOSED
        _emit(
            "korenet_prime.credential.verify_failed",
            cid,
            {"reason": str(exc), "topic": "korenet-vault-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=401, detail=str(exc))
    return {"valid": True, "credential": body, "correlationId": cid}


@app.post("/api/v1/access/risk-score")
def access_risk_score(
    req: RiskScore, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    result = _trust.risk_score(req.signals)
    _emit(
        "korenet_prime.access.risk_scored",
        cid,
        {"decision": result["decision"], "score": result["score"]},
        severity="HIGH" if result["decision"] == "deny" else "LOW",
    )
    return {**result, "correlationId": cid}


# ---------------------------------------------------------------- command centre (#4)
@app.post("/api/v1/gadget/signal")
def gadget_signal(
    sig: GadgetSignal, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Ingest a read-only observability signal (never mutates financial state)."""
    cid = _cid(x_correlation_id)
    try:
        if sig.kind == "heartbeat":
            _command_centre.record_heartbeat(sig.id, sig.status or "")
        elif sig.kind == "alert":
            _command_centre.record_alert(
                sig.id, sig.severity or "", sig.source or "", sig.summary or ""
            )
        elif sig.kind == "compliance":
            _command_centre.record_compliance(
                sig.id, sig.status or "", sig.framework or ""
            )
        elif sig.kind == "risk":
            _command_centre.record_risk(
                sig.id, sig.level or "", sig.category or "", sig.summary or ""
            )
        else:
            raise CommandCentreError(f"unknown signal kind: {sig.kind}")
    except CommandCentreError as exc:  # FAIL_CLOSED
        _emit(
            "korenet_prime.gadget.signal_rejected",
            cid,
            {
                "kind": sig.kind,
                "reason": str(exc),
                "topic": "korenet-infrastructure-errors",
            },
            severity="MEDIUM",
        )
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ingested": True, "kind": sig.kind, "id": sig.id, "correlationId": cid}


@app.get("/api/v1/gadget/overview")
def gadget_overview() -> Dict[str, Any]:
    return _command_centre.overview()


@app.get("/api/v1/gadget/stream")
async def gadget_stream() -> StreamingResponse:
    """Server-Sent Events live feed of the operational posture (overview),
    pushed every KORENET_PRIME_STREAM_INTERVAL seconds (default 5)."""
    try:
        interval = max(1.0, float(os.getenv("KORENET_PRIME_STREAM_INTERVAL", "5")))
    except ValueError:
        interval = 5.0

    async def _events():
        while True:
            payload = json.dumps(_command_centre.overview())
            yield f"data: {payload}\n\n"
            await asyncio.sleep(interval)

    return StreamingResponse(
        _events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/gadget/fleet")
def gadget_fleet() -> Dict[str, Any]:
    return _command_centre.fleet_health()


@app.get("/api/v1/gadget/threats")
def gadget_threats() -> Dict[str, Any]:
    return _command_centre.threat_centre()


@app.get("/api/v1/gadget/compliance")
def gadget_compliance() -> Dict[str, Any]:
    return _command_centre.compliance_centre()


@app.get("/api/v1/gadget/risk")
def gadget_risk() -> Dict[str, Any]:
    return _command_centre.risk_centre()


# ---------------------------------------------------------------- knowledge graph (#6)
@app.post("/api/v1/graph/nodes")
def graph_upsert_node(
    node: GraphNode, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        embedded = _graph.upsert_node(node.id, node.type, node.props)
    except KnowledgeGraphError as exc:  # FAIL_CLOSED
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.graph.node_upserted",
        cid,
        {"id": node.id, "type": node.type, "embedded": embedded},
    )
    return {"upserted": True, "id": node.id, "embedded": embedded, "correlationId": cid}


@app.post("/api/v1/graph/relations")
def graph_relate(
    rel: GraphRelation, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        _graph.relate(rel.src, rel.dst, rel.relType, rel.props)
    except KnowledgeGraphError as exc:  # FAIL_CLOSED (e.g. missing node)
        _emit(
            "korenet_prime.graph.relate_rejected",
            cid,
            {"reason": str(exc), "topic": "korenet-infrastructure-errors"},
            severity="MEDIUM",
        )
        raise HTTPException(status_code=400, detail=str(exc))
    return {"related": True, "src": rel.src, "dst": rel.dst, "correlationId": cid}


@app.get("/api/v1/graph/nodes/{node_id}")
def graph_get_node(node_id: str) -> Dict[str, Any]:
    node = _graph.get_node(node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="node not found or archived")
    return node


@app.get("/api/v1/graph/nodes/{node_id}/neighbors")
def graph_neighbors(
    node_id: str, depth: int = 1, relType: Optional[str] = None
) -> Dict[str, Any]:
    try:
        neighbors = _graph.neighbors(node_id, depth=depth, rel_type=relType)
    except KnowledgeGraphError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"id": node_id, "neighbors": neighbors, "count": len(neighbors)}


@app.get("/api/v1/graph/path")
def graph_path(src: str, dst: str, maxDepth: int = 6) -> Dict[str, Any]:
    path = _graph.find_path(src, dst, max_depth=maxDepth)
    return {"src": src, "dst": dst, "path": path, "found": path is not None}


@app.post("/api/v1/graph/query")
def graph_query(q: GraphQuery) -> Dict[str, Any]:
    results = _graph.query(node_type=q.type, props_match=q.propsMatch, limit=q.limit)
    return {"results": results, "count": len(results)}


@app.post("/api/v1/graph/search")
def graph_search(req: GraphSearch) -> Dict[str, Any]:
    results, mode = _graph.search(req.query, req.limit)
    return {"query": req.query, "mode": mode, "results": results, "count": len(results)}


@app.delete("/api/v1/graph/nodes/{node_id}")
def graph_archive_node(
    node_id: str, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    archived = _graph.archive_node(node_id)
    if not archived:
        raise HTTPException(status_code=404, detail="node not found")
    _emit("korenet_prime.graph.node_archived", cid, {"id": node_id})
    return {"archived": True, "id": node_id, "correlationId": cid}


@app.get("/api/v1/graph/stats")
def graph_stats() -> Dict[str, Any]:
    return _graph.stats()


# ---------------------------------------------------------------- root cause (#23)
@app.post("/api/v1/rca/analyze")
def rca_analyze(
    req: RcaAnalyze, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Root Cause Analysis (capability #23) — PROPOSE-ONLY. Correlates error/event
    signals into incidents, identifies the probable root cause with an explainable
    causal chain + confidence, and PROPOSES a gated remediation runbook. Never
    executes, approves, or reverses anything (`executed` is always False)."""
    cid = _cid(x_correlation_id)
    try:
        report = _rca.analyze(
            [s.model_dump() for s in req.signals],
            window_seconds=req.windowSeconds,
            correlation_id=cid,
        )
    except RootCauseError as exc:
        _emit(
            "korenet_prime.rca.rejected", cid, {"reason": str(exc)}, severity="MEDIUM"
        )
        raise HTTPException(status_code=400, detail=str(exc))
    top = report["incidents"][0]["severityPeak"] if report["incidents"] else "NONE"
    _emit(
        "korenet_prime.rca.analyzed",
        cid,
        {
            "reportId": report["reportId"],
            "signalCount": report["signalCount"],
            "incidentCount": report["incidentCount"],
            "severityPeak": top,
        },
        severity=(
            "HIGH"
            if top == "CRITICAL"
            else "MEDIUM" if report["incidentCount"] else "LOW"
        ),
    )
    return report


@app.get("/api/v1/rca/runbooks")
def rca_runbooks() -> Dict[str, Any]:
    """Read-only catalogue of the category -> PROPOSE-ONLY remediation runbook mapping."""
    return _rca.remediation_catalogue()


@app.get("/api/v1/rca/{report_id}")
def rca_get(report_id: str) -> Dict[str, Any]:
    report = _rca.get(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"RCA report {report_id} not found")
    return report


# ---------------------------------------------------------------- enterprise search (#12)
@app.post("/api/v1/search")
def enterprise_search_query(
    req: SearchQuery, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Enterprise Semantic Search (capability #12) — one ranked query federated
    across the memory fabric scopes and the knowledge graph, semantic when
    embeddings are configured (else lexical). READ-ONLY; never mutates state."""
    cid = _cid(x_correlation_id)
    try:
        report = _enterprise_search.query(
            req.query,
            limit=req.limit,
            sources=req.sources,
            per_source_limit=req.perSourceLimit,
        )
    except EnterpriseSearchError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.search.query",
        cid,
        {
            "count": report["count"],
            "mode": report["mode"],
            "totalHits": report["totalHits"],
        },
        severity="LOW",
    )
    report["correlationId"] = cid
    return report


@app.get("/api/v1/search/sources")
def enterprise_search_sources() -> Dict[str, Any]:
    """List the federated search sources (declaration order = rank priority)."""
    return {"sources": _enterprise_search.source_names()}


# ---------------------------------------------------------------- diagnostics (#24/#25/#29)
@app.post("/api/v1/diagnostics/samples")
def diagnostics_ingest(
    req: DiagnosticsSample, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Record one agent telemetry sample (AI observability #24). READ-ONLY
    observability: stores + summarizes telemetry, never mutates any financial or
    settlement state. Fail-closed on malformed input."""
    cid = _cid(x_correlation_id)
    try:
        sample = _diagnostics.ingest(
            req.agentId,
            req.latencyMs,
            req.success,
            tokens=req.tokens,
            quality_score=req.qualityScore,
            correlation_id=cid,
            timestamp=req.timestamp,
        )
    except DiagnosticsError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.diagnostics.sample",
        cid,
        {"agentId": sample["agentId"], "success": sample["success"]},
        severity="LOW",
    )
    return {"correlationId": cid, "accepted": True, "seq": sample["seq"]}


@app.get("/api/v1/diagnostics")
def diagnostics_fleet(
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Fleet-wide diagnostic rollup (agent diagnostics #25 + quality scoring #29)."""
    cid = _cid(x_correlation_id)
    report = _diagnostics.fleet_report()
    _emit(
        "korenet_prime.diagnostics.fleet",
        cid,
        {"agentCount": report["agentCount"], "fleetStatus": report["fleetStatus"]},
        severity=(
            "HIGH"
            if report["fleetStatus"] == "UNHEALTHY"
            else "MEDIUM" if report["fleetStatus"] == "DEGRADED" else "LOW"
        ),
    )
    report["correlationId"] = cid
    return report


@app.get("/api/v1/diagnostics/{agent_id}")
def diagnostics_agent(
    agent_id: str, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Per-agent diagnostic rollup (latency p50/p95/p99, error rate, throughput,
    quality + composite health score, HEALTHY/DEGRADED/UNHEALTHY status)."""
    cid = _cid(x_correlation_id)
    try:
        report = _diagnostics.agent_report(agent_id)
    except DiagnosticsError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    report["correlationId"] = cid
    return report


# ---------------------------------------------------------------- anomaly detection (#26)
@app.post("/api/v1/anomaly/detect")
def anomaly_detect(
    req: AnomalyDetect, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Score a metric time-series for anomalies (capability #26). READ-ONLY
    analytics: robust z-score (median/MAD) or EWMA residual detection with
    per-point severity + a summary roster. Never mutates any financial or
    settlement state. Fail-closed on malformed input."""
    cid = _cid(x_correlation_id)
    try:
        report = _anomaly.detect(req.metric, req.points, method=req.method)
    except AnomalyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.anomaly.detect",
        cid,
        {
            "metric": report["metric"],
            "method": report["method"],
            "anomalyCount": report["anomalyCount"],
            "worstSeverity": report["worstSeverity"],
        },
        severity=(
            "HIGH"
            if report["worstSeverity"] in ("HIGH", "CRITICAL")
            else "MEDIUM" if report["worstSeverity"] == "MEDIUM" else "LOW"
        ),
    )
    report["correlationId"] = cid
    return report


# ---------------------------------------------------------------- forecasting (#27)
@app.post("/api/v1/forecast")
def forecast_metric(
    req: ForecastRequest, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Project a metric time-series forward (capability #27). READ-ONLY
    analytics: OLS linear-trend or Holt double-exponential smoothing with an
    in-sample residual prediction band. Never mutates any financial or
    settlement state. Fail-closed on malformed input."""
    cid = _cid(x_correlation_id)
    try:
        report = _forecaster.forecast(
            req.metric, req.points, horizon=req.horizon, method=req.method
        )
    except ForecastError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _emit(
        "korenet_prime.forecast",
        cid,
        {
            "metric": report["metric"],
            "method": report["method"],
            "horizon": report["horizon"],
            "trendDirection": report["trendDirection"],
            "sufficientData": report["sufficientData"],
        },
        severity="LOW",
    )
    report["correlationId"] = cid
    return report


# ---------------------------------------------------------------- correlation (#28)
@app.post("/api/v1/correlation")
def correlation_analyze(
    req: CorrelationRequest, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    """Compute the pairwise correlation matrix across metric series (capability
    #28). READ-ONLY analytics: Pearson (linear) or Spearman (rank/monotonic)
    with per-pair strength + a strongest-relationship roster. Never mutates any
    financial or settlement state. Fail-closed on malformed input."""
    cid = _cid(x_correlation_id)
    try:
        report = _correlation.analyze(req.series, method=req.method)
    except CorrelationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    strongest = report["strongestPair"]
    _emit(
        "korenet_prime.correlation",
        cid,
        {
            "method": report["method"],
            "seriesCount": report["seriesCount"],
            "maxAbsCoefficient": report["maxAbsCoefficient"],
            "strongestStrength": strongest["strength"] if strongest else "NONE",
        },
        severity="LOW",
    )
    report["correlationId"] = cid
    return report
