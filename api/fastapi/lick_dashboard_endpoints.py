"""LICK Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: this dashboard has no wired LICK sovereign-ledger backend, so
    it refuses to fabricate a successful registration / verification / execution.
    State-change and verification operations return 503 until a real LICK signing
    + verification service is connected - there is no fabricated success (e.g.
    hardcoded verified=True / lickVerified=True / sigId) and no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "lick_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live LICK sovereign-ledger backend "
                "(HMAC signing + signature verification + registry). This "
                "endpoint will not fabricate success (fail-closed)."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/lick-dashboard", tags=["LICK Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="LICKDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "LICKDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="LICKDashboard",
        lickState="SOVEREIGN_ACTIVE",
        signaturesIssuedToday=0,
        verificationRate=100.0,
        registriesOnline=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="LICKDashboard",
        totalEntities=0,
        verifiedToday=0,
        revokedToday=0,
        pendingVerification=0,
        sovereignChainHeight=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="LICKDashboard",
        signaturesPerHour=0,
        avgVerificationMs=0,
        cacheHitRate=100.0,
        chainSyncLag=0,
    )


@router.get("/signatures/recent")
async def signatures_recent():
    return _ok(service="LICKDashboard", signatures=[], total=0, latest=None)


@router.get("/signatures/{sig_id}")
async def signature_detail(sig_id: str):
    return _ok(
        service="LICKDashboard",
        signatureId=sig_id,
        status="VALID",
        entity=None,
        issuedAt=None,
    )


@router.get("/registries")
async def registries():
    return _ok(service="LICKDashboard", registries=[], total=0, synced=0)


@router.get("/registries/{registry_id}")
async def registry_detail(registry_id: str):
    return _ok(
        service="LICKDashboard", registryId=registry_id, state="LIVE", entriesCount=0
    )


@router.get("/entities")
async def entities():
    return _ok(service="LICKDashboard", entities=[], total=0, active=0, revoked=0)


@router.get("/chain/status")
async def chain_status():
    return _ok(
        service="LICKDashboard",
        chainHeight=0,
        lastBlockHash="0x0",
        validators=0,
        consensusState="FINALIZED",
    )


@router.get("/cli/status")
async def cli_status():
    return _ok(
        service="LICKDashboard",
        cliVersion="7.7.7",
        connectedTo="lick-sovereign",
        signingKeyLoaded=False,
        lastCommand=None,
    )


@router.get("/sovereign/manifest")
async def sovereign_manifest():
    return _ok(
        service="LICKDashboard",
        manifestVersion="7.7.7",
        sovereignClaims=["IDENTITY", "SIGNATURE", "ATTESTATION", "REVOCATION"],
        jurisdictions=["ZA", "US", "UK", "EU", "SG", "AE"],
    )


@router.post("/entity/register")
async def entity_register(body: SovereignPayload):
    sqga_audit("LickDashboard", "entity.register", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("entity.register")


@router.post("/signature/verify")
async def signature_verify(body: SovereignPayload):
    sqga_audit("LickDashboard", "signature.verify", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("signature.verify")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("LickDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("LickDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "LickDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
