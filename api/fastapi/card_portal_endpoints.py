"""Card Portal Dashboard Endpoints — v7.7.7"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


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
    return _ok(service="CardPortal", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "CardPortal"}


@router.get("/status")
async def status():
    return _ok(
        service="CardPortal",
        cardState="LIVE",
        cardsIssued=0,
        transactionsToday=0,
        declineRate=0.0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="CardPortal",
        totalCards=0,
        activeCards=0,
        frozenCards=0,
        virtualCards=0,
        physicalCards=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="CardPortal",
        txPerHour=0,
        approvalRate=0.0,
        fraudRate=0.0,
        avgTxValueUSD=0,
    )


@router.get("/cards")
async def cards():
    return _ok(service="CardPortal", cards=[], total=0, active=0)


@router.get("/cards/{card_id}")
async def card_detail(card_id: str):
    return _ok(
        service="CardPortal",
        cardId=card_id,
        state="UNKNOWN",
        type=None,
        maskedPan=None,
        expiryDate=None,
    )


@router.get("/cards/{card_id}/transactions")
async def card_transactions(card_id: str):
    return _ok(service="CardPortal", cardId=card_id, transactions=[], total=0)


@router.get("/issuance/queue")
async def issuance_queue():
    return _ok(service="CardPortal", queued=0, processing=0, issued=0, failed=0)


@router.get("/processor/status")
async def processor_status():
    # No card processor is wired: do not assert LIVE with connected networks.
    return _ok(
        service="CardPortal",
        processorState="UNKNOWN",
        networksConnected=[],
        tps=0,
        latencyMs=0,
    )


@router.get("/token-vault/status")
async def token_vault_status():
    return _ok(
        service="CardPortal",
        tokenVaultState="UNKNOWN",
        tokensStored=0,
        tokensExpiring=0,
    )


@router.get("/virtual-card/stats")
async def virtual_card_stats():
    return _ok(
        service="CardPortal",
        virtualCards=0,
        singleUse=0,
        recurring=0,
        spendLimitTotal=0,
    )


@router.get("/correspondence/status")
async def correspondence_status():
    return _ok(
        service="CardPortal",
        notificationsSentToday=0,
        deliveryRate=0.0,
        channels=["email", "sms", "push"],
    )


@router.post("/card/issue")
async def card_issue(body: SovereignPayload):
    sqga_audit("CardPortal", "card.issue", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("card.issue")


@router.post("/card/{card_id}/freeze")
async def card_freeze(card_id: str, body: SovereignPayload):
    _backend_required(f"card.freeze:{card_id}")


@router.post("/card/{card_id}/unfreeze")
async def card_unfreeze(card_id: str, body: SovereignPayload):
    _backend_required(f"card.unfreeze:{card_id}")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("CardPortal", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("CardPortal", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "CardPortal", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
