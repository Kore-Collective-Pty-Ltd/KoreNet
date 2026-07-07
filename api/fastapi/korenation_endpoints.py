"""KoreNation Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from sqga_audit import GENESIS_ROOT, sqga_audit, sqga_signing_active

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


def _backend_required(operation: str) -> Dict[str, Any]:
    # FAIL-CLOSED (MACHINE LAW): no backend wired; refuse to fabricate success.
    # NB: use the literal 503 because the fastapi `status` import is shadowed by
    # the module-level `status()` route below.
    raise HTTPException(
        status_code=503,
        detail={
            "error": "korenation_backend_not_wired",
            "operation": operation,
            "message": "This operation cannot be performed: no backend is connected.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# --------------------------------------------------------------------------- SQGA
# Sovereign Quantum Global Audit (SQGA): every authoritative KoreNation action is
# written to the shared SQGA plane (LICK-signed intent envelope + canonical SHA-256,
# GENESIS-07 root, NEXUS Quantum Sovereign Mesh Fabric) BEFORE it is treated as
# authoritative. Delegates to the shared emitter (api/fastapi/sqga_audit.py) so the
# whole fleet shares one implementation, including the opt-in KoreChain anchor path.
def _sqga_audit(
    operation: str, body: Optional[BaseModel], gate_outcome: str
) -> Dict[str, Any]:
    """Record an authoritative KoreNation action to SQGA (fail-closed; never raises)."""
    try:
        params = body.model_dump() if body is not None else None
    except Exception:  # noqa: BLE001 - never let param extraction break the record
        params = None
    return sqga_audit("KoreNation", operation, params, gate_outcome)


router = APIRouter(prefix="/api/korenation", tags=["KoreNation"])


@router.get("/health")
async def health():
    return _ok(service="KoreNation", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "KoreNation"}


@router.get("/status")
async def status():
    return _ok(
        service="KoreNation",
        nationState="UNKNOWN",
        citizensRegistered=0,
        servicesActive=0,
        gdpProxy=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="KoreNation",
        jurisdictions=0,
        citizens=0,
        sovereignEntities=0,
        corridorsActive=0,
        globalReach=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="KoreNation",
        transactionsToday=0,
        valueUSD=0,
        onboardingRate=0,
        retentionRate=0.0,
    )


@router.get("/jurisdictions")
async def jurisdictions():
    return _ok(service="KoreNation", jurisdictions=[], total=0, active=0)


@router.get("/jurisdictions/{code}")
async def jurisdiction_detail(code: str):
    return _ok(
        service="KoreNation",
        code=code,
        state="UNKNOWN",
        citizens=0,
        regulatoryFramework=None,
    )


@router.get("/citizens")
async def citizens():
    return _ok(service="KoreNation", citizens=[], total=0, active=0, verified=0)


@router.get("/citizens/{citizen_id}")
async def citizen_detail(citizen_id: str):
    return _ok(
        service="KoreNation",
        citizenId=citizen_id,
        status="UNKNOWN",
        verificationLevel="UNKNOWN",
        jurisdiction=None,
    )


@router.get("/services")
async def services():
    return _ok(service="KoreNation", services=[], total=0, live=0)


@router.get("/services/{service_id}/status")
async def service_status(service_id: str):
    return _ok(service="KoreNation", serviceId=service_id, state="UNKNOWN", uptime=0.0)


@router.get("/global-passport/status")
async def global_passport_status():
    return _ok(
        service="KoreNation",
        passportState="UNKNOWN",
        passportsIssued=0,
        jurisdictionsRecognised=0,
        omegaCompliant=False,
    )


@router.get("/sovereignty/score")
async def sovereignty_score():
    return _ok(
        service="KoreNation",
        sovereigntyScore=0.0,
        militaryGrade=False,
        quantumReady=False,
        auditCompliant=sqga_signing_active(),
    )


@router.get("/audit/sqga/status")
async def sqga_status():
    """SQGA (Sovereign Quantum Global Audit) plane status for KoreNation.

    Read-only: reports whether the NEXUS Quantum Sovereign Mesh Fabric audit plane is
    actively LICK-signing. Every authoritative KoreNation action is written to SQGA (a
    signed intent envelope + canonical SHA-256); the KoreChain anchor is pending until
    the anchor service is wired. Fail-closed: unsigned entries are marked signed=False.
    """
    return _ok(
        service="KoreNation",
        plane="SQGA",
        fabric="nexus-quantum-sovereign-mesh-fabric",
        chainRoot=GENESIS_ROOT,
        lickSigningActive=sqga_signing_active(),
        anchorState="PENDING-KORECHAIN-ANCHOR",
    )


@router.post("/citizen/register")
async def citizen_register(body: SovereignPayload):
    _sqga_audit("citizen/register", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("citizen/register")


@router.post("/jurisdiction/activate")
async def jurisdiction_activate(body: SovereignPayload):
    _sqga_audit("jurisdiction/activate", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("jurisdiction/activate")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    _sqga_audit("lick/authenticate", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("lick/authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    _sqga_audit("gfo/execute", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("gfo/execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    _sqga_audit("cross-integration/sync", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("cross-integration/sync")


@router.post("/quorum/sign")
async def quorum_sign(body: SovereignPayload):
    _sqga_audit("quorum/sign", body, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("quorum/sign")
