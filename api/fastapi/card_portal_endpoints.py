"""Card Portal Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("card_portal_endpoints")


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
    """Fail-closed: no live card issuer / processor / token-vault backend is
    wired, so the dashboard refuses to fabricate a successful state change. Card
    issuance, freeze/unfreeze, LICK auth and GFO return 503 until a real backend
    is connected - no simulated success, no fabricated PAN, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "card_portal_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live card issuer / processor backend. "
                "This endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/card", tags=["Card Portal"])


@router.get("/health")
async def health():
    return live_health("CardPortal", "card_portal_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("CardPortal", "card_portal_endpoints")


@router.get("/status")
async def status():
    return _live("CardPortal", "status")


@router.get("/overview")
async def overview():
    return _live("CardPortal", "overview")


@router.get("/metrics")
async def metrics():
    return _live("CardPortal", "metrics")


@router.get("/cards")
async def cards():
    return _live("CardPortal", "cards")


@router.get("/cards/{card_id}")
async def card_detail(card_id: str):
    return _live("CardPortal", "cards/{card_id}", card_id=card_id)


@router.get("/cards/{card_id}/transactions")
async def card_transactions(card_id: str):
    return _live("CardPortal", "cards/{card_id}/transactions", card_id=card_id)


@router.get("/issuance/queue")
async def issuance_queue():
    return _live("CardPortal", "issuance/queue")


@router.get("/processor/status")
async def processor_status():
    return _live("CardPortal", "processor/status")


@router.get("/token-vault/status")
async def token_vault_status():
    return _live("CardPortal", "token-vault/status")


@router.get("/virtual-card/stats")
async def virtual_card_stats():
    return _live("CardPortal", "virtual-card/stats")


@router.get("/correspondence/status")
async def correspondence_status():
    return _live("CardPortal", "correspondence/status")


@router.post("/card/issue")
async def card_issue(body: SovereignPayload):
    return _live_post("CardPortal", "card/issue", body=body)


@router.post("/card/{card_id}/freeze")
async def card_freeze(card_id: str, body: SovereignPayload):
    return _live_post("CardPortal", "card/{card_id}/freeze", body=body, card_id=card_id)


@router.post("/card/{card_id}/unfreeze")
async def card_unfreeze(card_id: str, body: SovereignPayload):
    return _live_post(
        "CardPortal", "card/{card_id}/unfreeze", body=body, card_id=card_id
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("CardPortal", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("CardPortal", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("CardPortal", "cross-integration/sync", body=body)
