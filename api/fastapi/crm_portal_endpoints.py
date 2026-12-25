"""
CRM Portal Endpoints — v7.7.7

Covers:
  - api/crm   CRMController
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("crm_portal_endpoints")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **kwargs,
    }


def _backend_required(operation: str):
    """Fail-closed: no live CRM backend is wired (this is the FastAPI compat
    stub, not the real services/crm-portal login), so state-changing CRM
    operations refuse to fabricate success and return 503. Literal 503 is used
    because the status() route below shadows the imported fastapi.status."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "crm_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live CRM backend. This endpoint will "
                "not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/crm", tags=["CRM Portal"])


@router.get("/health")
async def health():
    return live_health("CRM", "crm_portal_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("CRM", "crm_portal_endpoints")


@router.get("/status")
async def status():
    return _live("CRM", "status")


@router.get("/overview")
async def overview():
    return _live("CRM", "overview")


@router.get("/metrics")
async def metrics():
    return _live("CRM", "metrics")


@router.get("/clients")
async def clients():
    return _live("CRM", "clients")


@router.get("/clients/{client_id}")
async def client_detail(client_id: str):
    return _live("CRM", "clients/{client_id}", client_id=client_id)


@router.post("/clients/create")
async def client_create(body: SovereignPayload):
    return _live_post("CRM", "clients/create", body=body)


@router.post("/clients/{client_id}/update")
async def client_update(client_id: str, body: SovereignPayload):
    return _live_post(
        "CRM", "clients/{client_id}/update", body=body, client_id=client_id
    )


@router.post("/clients/{client_id}/suspend")
async def client_suspend(client_id: str, body: SovereignPayload):
    return _live_post(
        "CRM", "clients/{client_id}/suspend", body=body, client_id=client_id
    )


@router.get("/leads")
async def leads():
    return _live("CRM", "leads")


@router.post("/leads/create")
async def lead_create(body: SovereignPayload):
    return _live_post("CRM", "leads/create", body=body)


@router.post("/leads/{lead_id}/convert")
async def lead_convert(lead_id: str, body: SovereignPayload):
    return _live_post("CRM", "leads/{lead_id}/convert", body=body, lead_id=lead_id)


@router.get("/cases")
async def cases():
    return _live("CRM", "cases")


@router.get("/cases/{case_id}")
async def case_detail(case_id: str):
    return _live("CRM", "cases/{case_id}", case_id=case_id)


@router.post("/cases/create")
async def case_create(body: SovereignPayload):
    return _live_post("CRM", "cases/create", body=body)


@router.post("/cases/{case_id}/resolve")
async def case_resolve(case_id: str, body: SovereignPayload):
    return _live_post("CRM", "cases/{case_id}/resolve", body=body, case_id=case_id)


@router.get("/instruments")
async def instruments():
    return _live("CRM", "instruments")


@router.get("/kyc/status")
async def kyc_status():
    return _live("CRM", "kyc/status")


@router.get("/notifications")
async def notifications():
    return _live("CRM", "notifications")


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("CRM", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("CRM", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("CRM", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("CRM", "cross-integration/sync", body=body)
