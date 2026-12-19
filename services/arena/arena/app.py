"""KoreNet Arena — operational command surface for the unified fabric.

GET  /health | /readyz                  probes
GET  /api/v1/arena/me                   persona resolution for the caller
GET  /api/v1/arena/workspaces           workspace catalog for caller's personas
GET  /api/v1/arena/status               aggregate upstream health (truthful)
GET  /api/v1/arena/map                  Continental Bridge live topology
GET  /api/v1/arena/twins/{payment_id}   payment digital twin (§16, §18)
GET  /api/v1/arena/actions              action catalog for caller's personas
POST /api/v1/arena/actions/{id}         execute or propose (§17)
GET  /api/v1/arena/proposals            governed proposals + quorum state
POST /api/v1/arena/proposals/{id}/approve|reject|handoff
GET  /api/v1/arena/cases                exceptions / investigations / incidents
GET  /api/v1/arena/audit                hash-chained audit trail + verify
GET  /api/v1/arena/sla                  SLA catalog + recorded breaches
GET  /api/v1/arena/events               recently emitted arena.* events
GET  /                                  operator UI (static)

AuthN: fleet JWT (RS256, korenet-fleet) + optional LICK, via the shared
flat-copy security module. ARENA_AUTH_ENFORCE=true fails closed.
AuthZ: persona entitlements from verified role claims; UNPROVISIONED sees
health-tier only and may run zero actions.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, FrozenSet, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse

from . import actions as act
from .audit import AuditTrail
from .cases import CaseStore
from .config import ArenaConfig, load
from .events import ArenaEvents
from .intel import compute_intelligence
from .rbac import Persona, can_access_workspace, personas_from_claims, workspaces_for
from .security import FleetAuthError, FleetSecurity
from .sla import SlaMonitor
from .twins import assemble_twin
from .upstreams import Upstreams

logger = logging.getLogger("arena")

CFG: ArenaConfig = load()
SECURITY = FleetSecurity("arena", "ARENA", enforce_default=True)
UPSTREAMS = Upstreams(CFG, SECURITY)
EVENTS = ArenaEvents()
CASES = CaseStore()
AUDIT = AuditTrail(dsn=CFG.sql_dsn, require_persistence=CFG.audit_require_persistence)
SLA = SlaMonitor(EVENTS.emit, CASES.open_case)
REGISTRY = act.build_registry(
    UPSTREAMS, CASES, EVENTS.emit, CFG.governed_approvals_required
)

app = FastAPI(title="KoreNet Arena", version=CFG.version)

import agent_self_heartbeat as agent_hb

_SELF_HEARTBEAT = agent_hb.start_agent_self_heartbeat(
    "arena", logger=logging.getLogger("korenet.arena.self_heartbeat")
)


class _Ctx:
    def __init__(self, claims: Dict[str, Any]) -> None:
        self.claims = claims
        self.actor = str(claims.get("azp") or claims.get("sub") or "unknown")
        self.personas: FrozenSet[Persona] = personas_from_claims(claims)


def _ctx(request: Request) -> _Ctx:
    try:
        claims = SECURITY.verify_request(request)
    except FleetAuthError as exc:
        raise HTTPException(
            exc.http_status, {"error": exc.code, "message": exc.message}
        )
    return _Ctx(claims)


@app.exception_handler(act.ActionDenied)
def _denied(_, exc: act.ActionDenied):
    return JSONResponse(
        status_code=exc.status, content={"error": exc.code, "message": str(exc)}
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "service": "arena", "version": CFG.version}


@app.get("/readyz")
def readyz() -> JSONResponse:
    checks = {
        "authEnforced": SECURITY.auth_enforce,
        "jwtKeyProvisioned": bool(SECURITY.jwt_public_key),
        "auditPersistence": AUDIT.persistent or not CFG.audit_require_persistence,
        "pcfConfigured": bool(CFG.pcf_base_url),
        "bridgeConfigured": bool(CFG.bridge_base_url),
    }
    ready = all(checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "service": "arena",
            "checks": checks,
        },
    )


@app.get("/api/v1/arena/me")
def me(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    return {
        "actor": ctx.actor,
        "verified": bool(ctx.claims.get("verified")),
        "authMethod": ctx.claims.get("auth_method"),
        "personas": sorted(p.value for p in ctx.personas),
    }


@app.get("/api/v1/arena/workspaces")
def workspaces(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    return {"workspaces": workspaces_for(ctx.personas)}


@app.get("/api/v1/arena/workspaces/{workspace}")
def workspace(workspace: str, ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    if not can_access_workspace(ctx.personas, workspace):
        raise HTTPException(
            403,
            {
                "error": "WORKSPACE_NOT_ENTITLED",
                "message": f"workspace '{workspace}' not in your persona scope",
            },
        )
    ws = workspaces_for(ctx.personas).get(workspace)
    return {"workspace": workspace, **ws}


@app.get("/api/v1/arena/status")
def status(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    return {
        "arena": {"status": "ok", "version": CFG.version},
        "upstreams": UPSTREAMS.status_summary(),
        "audit": {"persistent": AUDIT.persistent, **AUDIT.verify_chain()},
    }


@app.get("/api/v1/arena/intelligence")
def intelligence(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    return compute_intelligence(
        CASES.list(limit=1000),
        SLA.breaches(),
        {**AUDIT.verify_chain(), "persistent": AUDIT.persistent},
    )


@app.get("/api/v1/arena/map")
def live_map(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    """§31 — only what the bridge reports; UNAVAILABLE when not configured."""
    if not can_access_workspace(ctx.personas, "bridges"):
        raise HTTPException(403, {"error": "WORKSPACE_NOT_ENTITLED"})
    result = UPSTREAMS.bridge_map()
    if not result.get("available"):
        return {
            "available": False,
            "error": result.get("error"),
            "note": "No fabricated connectivity — map requires live bridge data.",
        }
    return {"available": True, "map": result.get("data")}


@app.get("/api/v1/arena/twins/{payment_id}")
def twin(payment_id: str, ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    if not (
        ctx.personas
        & (
            act._OPS
            | {
                Persona.RECONCILIATION,
                Persona.AUDIT,
                Persona.COMPLIANCE,
                Persona.RISK,
                Persona.EXECUTIVE,
                Persona.UNIVERSAL_BANKER,
                Persona.SUPER_ADMIN,
            }
        )
    ):
        raise HTTPException(403, {"error": "TWIN_NOT_ENTITLED"})
    return assemble_twin(payment_id, UPSTREAMS, CFG)


@app.get("/api/v1/arena/twins/{payment_id}/sla")
def twin_sla(payment_id: str, ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    twin_result = assemble_twin(payment_id, UPSTREAMS, CFG)
    timeline = twin_result.get("timeline") or []
    started = timeline[0]["at"] if timeline else None
    dims = {}
    conv = (twin_result["legs"]["convergence"] or {}).get("data") or {}
    for dim, val in (conv.get("dimensions") or {}).items():
        if isinstance(val, dict) and val.get("state") in {
            "PROVEN",
            "SETTLED",
            "CONFIRMED",
        }:
            dims[dim] = val["state"]
    return {
        "paymentId": payment_id,
        "evaluated": bool(started),
        "slas": (
            SLA.evaluate_payment(
                payment_id=payment_id, started_at=started, dimension_states=dims
            )
            if started
            else []
        ),
    }


@app.get("/api/v1/arena/actions")
def action_catalog(ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    entitled = {Persona.SUPER_ADMIN in ctx.personas}
    return {
        "actions": [
            dict(a.describe(), entitled=entitled or bool(ctx.personas & a.personas))
            for a in REGISTRY.values()
        ]
    }


@app.post("/api/v1/arena/actions/{action_id}")
def run_action(
    action_id: str, ctx: _Ctx = Depends(_ctx), body: Dict[str, Any] = Body(default={})
) -> Dict[str, Any]:
    action = REGISTRY.get(action_id)
    if not action:
        raise HTTPException(404, {"error": "ACTION_UNKNOWN"})
    # UETR contract: downstream must pass/require the caller's correlation id
    # or UETR — synthesising one would mint an untraceable payment reference.
    correlation_id = body.get("correlationId") or body.get("uetr")
    if not correlation_id:
        raise HTTPException(422, {"error": "CORRELATION_ID_REQUIRED"})
    reason = body.get("reason") or ""
    outcome = "RECORDED"
    try:
        result = act.execute(
            action,
            actor=ctx.actor,
            personas=ctx.personas,
            target=body.get("target") or body.get("paymentId") or "",
            reason=reason,
            params=body.get("params") or {},
            correlation_id=correlation_id,
            cases=CASES,
            governed_approvals=CFG.governed_approvals_required,
        )
        outcome = "PROPOSED" if result.get("governed") else "EXECUTED"
        EVENTS.emit(
            (
                "arena.action.proposed"
                if result.get("governed")
                else "arena.action.executed"
            ),
            {
                "action": action_id,
                "actor": ctx.actor,
                "target": result.get("proposal", {}).get("detail", {}).get("target"),
            },
            idempotency_key=f"action:{action_id}:{correlation_id}",
            correlation_id=correlation_id,
        )
        return {"correlationId": correlation_id, **result}
    except act.ActionDenied as exc:
        outcome = f"DENIED:{exc.code}"
        raise
    finally:
        try:
            AUDIT.record(
                actor=ctx.actor,
                action=action_id,
                target=body.get("target") or body.get("paymentId"),
                reason=reason,
                correlation_id=correlation_id,
                outcome=outcome,
                detail={"params": body.get("params")},
            )
        except RuntimeError:
            if outcome == "RECORDED":
                raise HTTPException(
                    503,
                    {
                        "error": "AUDIT_PERSISTENCE_UNAVAILABLE",
                        "message": "action refused — audit trail not durable",
                    },
                )


@app.get("/api/v1/arena/proposals")
def proposals(status: str = Query(default=""), ctx: _Ctx = Depends(_ctx)):
    return {"proposals": CASES.list(kind="GOVERNED_PROPOSAL", status=status)}


def _proposal_or_404(case_id: str) -> Dict[str, Any]:
    case = CASES.get(case_id)
    if not case or case["kind"] != "GOVERNED_PROPOSAL":
        raise HTTPException(404, {"error": "PROPOSAL_NOT_FOUND"})
    return case


@app.post("/api/v1/arena/proposals/{case_id}/approve")
def approve(case_id: str, ctx: _Ctx = Depends(_ctx)) -> Dict[str, Any]:
    _proposal_or_404(case_id)
    if not (ctx.personas & act._OPS or Persona.SUPER_ADMIN in ctx.personas):
        raise HTTPException(403, {"error": "APPROVAL_NOT_ENTITLED"})
    try:
        case = CASES.approve(case_id, ctx.actor)
    except PermissionError:
        raise HTTPException(403, {"error": "SELF_APPROVAL_DENIED"})
    except ValueError as exc:
        raise HTTPException(409, {"error": "APPROVAL_INVALID", "message": str(exc)})
    AUDIT.record(
        actor=ctx.actor,
        action="approve-proposal",
        target=case_id,
        correlation_id=case["correlationId"],
        outcome="APPROVED",
    )
    EVENTS.emit(
        "arena.action.approved",
        {"caseId": case_id, "approver": ctx.actor},
        idempotency_key=f"approve:{case_id}:{ctx.actor}",
        correlation_id=case["correlationId"],
    )
    return case


@app.post("/api/v1/arena/proposals/{case_id}/reject")
def reject(
    case_id: str, ctx: _Ctx = Depends(_ctx), body: Dict[str, Any] = Body(default={})
) -> Dict[str, Any]:
    _proposal_or_404(case_id)
    try:
        case = CASES.reject(case_id, ctx.actor, body.get("note", ""))
    except ValueError as exc:
        raise HTTPException(409, {"error": "REJECT_INVALID", "message": str(exc)})
    AUDIT.record(
        actor=ctx.actor,
        action="reject-proposal",
        target=case_id,
        reason=body.get("note"),
        correlation_id=case["correlationId"],
        outcome="REJECTED",
    )
    return case


@app.post("/api/v1/arena/proposals/{case_id}/handoff")
def handoff(
    case_id: str, ctx: _Ctx = Depends(_ctx), body: Dict[str, Any] = Body(default={})
) -> Dict[str, Any]:
    """Record governed-executor pickup. Requires quorum reached + a real
    handoff reference (e.g. runbook-execution id). Arena does not execute."""
    _proposal_or_404(case_id)
    if not (ctx.personas & {Persona.PLATFORM_OPERATIONS, Persona.SUPER_ADMIN}):
        raise HTTPException(403, {"error": "HANDOFF_NOT_ENTITLED"})
    ref = body.get("handoffRef")
    if not ref:
        raise HTTPException(
            400,
            {
                "error": "HANDOFF_REF_REQUIRED",
                "message": "handoff requires the governed executor's reference",
            },
        )
    try:
        case = CASES.handoff(case_id, ctx.actor, ref)
    except ValueError as exc:
        raise HTTPException(409, {"error": "HANDOFF_INVALID", "message": str(exc)})
    AUDIT.record(
        actor=ctx.actor,
        action="handoff-proposal",
        target=case_id,
        correlation_id=case["correlationId"],
        outcome="HANDED_OFF",
        detail={"handoffRef": ref},
    )
    return case


@app.get("/api/v1/arena/cases")
def list_cases(
    kind: str = Query(default=""),
    status: str = Query(default=""),
    ctx: _Ctx = Depends(_ctx),
):
    return {"cases": CASES.list(kind=kind, status=status)}


@app.get("/api/v1/arena/audit")
def audit_trail(limit: int = Query(default=200, le=1000), ctx: _Ctx = Depends(_ctx)):
    if not (
        ctx.personas
        & {
            Persona.AUDIT,
            Persona.COMPLIANCE,
            Persona.SUPER_ADMIN,
            Persona.PLATFORM_OPERATIONS,
        }
    ):
        raise HTTPException(403, {"error": "AUDIT_NOT_ENTITLED"})
    return {"chain": AUDIT.verify_chain(), "records": AUDIT.list(limit=limit)}


@app.get("/api/v1/arena/audit/verify")
def audit_verify(ctx: _Ctx = Depends(_ctx)):
    if not (ctx.personas & {Persona.AUDIT, Persona.COMPLIANCE, Persona.SUPER_ADMIN}):
        raise HTTPException(403, {"error": "AUDIT_NOT_ENTITLED"})
    return AUDIT.verify_chain()


@app.get("/api/v1/arena/sla")
def sla(ctx: _Ctx = Depends(_ctx)):
    return {"catalog": SLA.catalog, "breaches": SLA.breaches()}


@app.get("/api/v1/arena/events")
def arena_events(limit: int = Query(default=100, le=500), ctx: _Ctx = Depends(_ctx)):
    return {"transport": EVENTS.transport, "events": EVENTS.recent(limit)}


@app.get("/")
def ui() -> FileResponse:
    import pathlib

    index = pathlib.Path(__file__).parent / "static" / "index.html"
    if not index.exists():
        raise HTTPException(404, {"error": "UI_NOT_BUILT"})
    return FileResponse(index)
