"""tenant.korenet.cloud — multi-tenant control-plane HTTP surface (FastAPI).

The tenancy spine of the Sovereign Financial Stack. Every other system scopes
its data, quotas and features to a ``Tenant`` registered here.

Exposes:
  Lifecycle .... register, activate, suspend, reactivate, deactivate
  Config ....... change plan, set quota, toggle feature, set residency
  Provisioning . PROPOSE infra provisioning (gated) — never provisions here
  Registry ..... tenant snapshot (by id or slug), list, audit trail

DOCTRINE — no infrastructure (namespaces, databases, Key Vault scopes) is created
here. ``propose-provisioning`` only emits a proposal; the actual provisioning is a
gated runbook action executed by the runbook-executor with the confirmation phrase.
Quotas are exact integers — no float anywhere.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))
_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if os.path.isdir(_SHARED):
    sys.path.insert(0, _SHARED)

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from domain import Tenant, TenantError  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402

VERSION = "1.0.0"
SERVICE = "tenant-platform"
PROVISIONING_RUNBOOK = "RB-TENANT-PROVISION-001"

app = FastAPI(title="KoreNet Tenant Platform (tenant.korenet.cloud)", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_tenants = Repository(_store, _publisher, Tenant.rehydrate)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except Exception as exc:
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid, severity="CRITICAL")
        return JSONResponse(status_code=500, content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {"status": "ready", "service": SERVICE, "executionMode": "propose-only",
            "provisioningRunbook": PROVISIONING_RUNBOOK}


# ------------------------------------------------------------------- models

class RegisterReq(BaseModel):
    slug: str = Field(..., description="dns-safe slug, 3-40 chars")
    display_name: str
    owner_kore_id: str
    plan: str = "starter"
    isolation: str = "pool"
    residency: str = "eu-west"


class PlanReq(BaseModel):
    plan: str


class QuotaReq(BaseModel):
    quotas: Dict[str, int]


class FeatureReq(BaseModel):
    feature: str
    enabled: bool = True


class ResidencyReq(BaseModel):
    residency: str


# ------------------------------------------------------------------- lifecycle

@app.post("/api/v1/tenants")
def register_tenant(req: RegisterReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    if _store.slug_taken(req.slug):
        raise HTTPException(status_code=409, detail=f"slug already registered: {req.slug}")
    try:
        tenant, evt = Tenant.register(
            slug=req.slug, display_name=req.display_name, owner_kore_id=req.owner_kore_id,
            plan=req.plan, isolation=req.isolation, residency=req.residency, correlation_id=cid)
        _tenants.save_new(tenant.aggregate_id, [evt])
        _store.index_slug(tenant.slug, tenant.aggregate_id)
        return {"correlationId": cid, "tenant": tenant.snapshot()}
    except TenantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/tenants/{tenant_id}/activate")
def activate(tenant_id: str, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id, lambda t, cid: t.activate(correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/plan")
def change_plan(tenant_id: str, req: PlanReq, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.change_plan(plan=req.plan, correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/quota")
def set_quota(tenant_id: str, req: QuotaReq, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.set_quota(quotas=req.quotas, correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/feature")
def toggle_feature(tenant_id: str, req: FeatureReq, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.toggle_feature(feature=req.feature, enabled=req.enabled,
                                                    correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/residency")
def set_residency(tenant_id: str, req: ResidencyReq, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.set_residency(residency=req.residency, correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/suspend")
def suspend(tenant_id: str, reason: str = Body("", embed=True),
            x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.suspend(reason=reason, correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/reactivate")
def reactivate(tenant_id: str, x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id, lambda t, cid: t.reactivate(correlation_id=cid))


@app.post("/api/v1/tenants/{tenant_id}/deactivate")
def deactivate(tenant_id: str, reason: str = Body("", embed=True),
               x_correlation_id: Optional[str] = Header(None)):
    return _mutate(tenant_id, x_correlation_id,
                   lambda t, cid: t.deactivate(reason=reason, correlation_id=cid))


# ------------------------------------------------------------------- provisioning (gated)

@app.post("/api/v1/tenants/{tenant_id}/propose-provisioning")
def propose_provisioning(tenant_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    tenant = _tenant_or_404(tenant_id)
    try:
        v = tenant.version
        evt = tenant.propose_provisioning(runbook_id=PROVISIONING_RUNBOOK, correlation_id=cid)
        _tenants.append(tenant.aggregate_id, [evt], v)
        return {
            "correlationId": cid, "tenant": tenant.snapshot(),
            "proposedPlan": evt.plan, "executionMode": "propose-only",
            "gatedExecution": {
                "runbookId": PROVISIONING_RUNBOOK,
                "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {PROVISIONING_RUNBOOK}",
                "note": "Namespace/database/Key Vault scope creation is executed by the "
                        "gated runbook-executor with PNR preflight. This service only proposes.",
            },
        }
    except TenantError as e:
        raise HTTPException(status_code=409, detail=str(e))


# ------------------------------------------------------------------- registry

@app.get("/api/v1/tenants")
def list_tenants() -> Dict[str, Any]:
    out: List[Dict[str, Any]] = []
    for aid in _store.all_ids():
        t = _tenants.load(aid)
        if t is not None:
            out.append(t.snapshot())
    return {"count": len(out), "tenants": out}


@app.get("/api/v1/tenants/{tenant_id}")
def get_tenant(tenant_id: str):
    return _tenant_or_404(tenant_id).snapshot()


@app.get("/api/v1/tenants/by-slug/{slug}")
def get_by_slug(slug: str):
    aid = _store.id_for_slug(slug)
    if aid is None:
        raise HTTPException(status_code=404, detail="tenant not found")
    return _tenant_or_404(aid).snapshot()


@app.get("/api/v1/tenants/{tenant_id}/audit")
def tenant_audit(tenant_id: str):
    trail = _tenants.audit_trail(tenant_id)
    if not trail:
        raise HTTPException(status_code=404, detail="tenant not found")
    return {"tenantId": tenant_id, "events": trail}


# ------------------------------------------------------------------- helpers

def _tenant_or_404(tenant_id: str) -> Tenant:
    tenant = _tenants.load(tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="tenant not found")
    return tenant


def _mutate(tenant_id: str, x_correlation_id: Optional[str], fn) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    tenant = _tenant_or_404(tenant_id)
    try:
        v = tenant.version
        evt = fn(tenant, cid)
        _tenants.append(tenant.aggregate_id, [evt], v)
        return {"correlationId": cid, "tenant": tenant.snapshot()}
    except TenantError as e:
        raise HTTPException(status_code=409, detail=str(e))
