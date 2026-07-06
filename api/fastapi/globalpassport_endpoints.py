"""Global Passport & Digital Identity Endpoints — v7.7.7"""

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


def _backend_required(operation: str) -> Dict[str, Any]:
    # FAIL-CLOSED (MACHINE LAW): no backend wired; refuse to fabricate success.
    # literal 503 (the fastapi `status` import would be shadowed by status() route).
    raise HTTPException(
        status_code=503,
        detail={
            "error": "global_passport_backend_not_wired",
            "operation": operation,
            "message": "This operation cannot be performed: no backend is connected.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/global-passport", tags=["Global Passport"])


@router.get("/health")
async def health():
    return _ok(service="GlobalPassport", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "GlobalPassport"}


@router.get("/status")
async def status():
    return _ok(
        service="GlobalPassport",
        passportState="UNKNOWN",
        passportsIssued=0,
        jurisdictionsRecognised=0,
        biometricVerificationsToday=0,
        omegaCompliant=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="GlobalPassport",
        totalPassports=0,
        activePassports=0,
        revokedPassports=0,
        expiringSoon=0,
        digitalIds=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="GlobalPassport",
        issuancesPerDay=0,
        verificationsPerDay=0,
        avgIssuanceTimeMs=0,
        fraudAttempts=0,
    )


@router.get("/passports")
async def passports():
    return _ok(service="GlobalPassport", passports=[], total=0, active=0)


@router.get("/passports/{passport_id}")
async def passport_detail(passport_id: str):
    return _ok(
        service="GlobalPassport",
        passportId=passport_id,
        holderRef=None,
        issuedBy=None,
        jurisdiction=None,
        expiresAt=None,
        state="UNKNOWN",
    )


@router.get("/digital-id/registry")
async def digital_id_registry():
    return _ok(
        service="GlobalPassport",
        digitalIds=[],
        total=0,
        verifiedToday=0,
        levels=["L1", "L2", "L3", "SOVEREIGN"],
    )


@router.get("/digital-id/{id}/verify")
async def digital_id_verify(id: str):
    return _ok(
        service="GlobalPassport",
        digitalId=id,
        verified=False,
        level="UNKNOWN",
        jurisdiction=None,
    )


@router.get("/jurisdictions")
async def jurisdictions():
    return _ok(service="GlobalPassport", jurisdictions=[], recognised=0, pending=0)


@router.get("/jurisdictions/{code}/requirements")
async def jurisdiction_requirements(code: str):
    return _ok(
        service="GlobalPassport",
        code=code,
        requirements=[],
        recognisedPassportTypes=[],
        kycLevel="L2",
    )


@router.get("/biometric/status")
async def biometric_status():
    return _ok(
        service="GlobalPassport",
        biometricState="UNKNOWN",
        verificationEngines=["FACE", "FINGERPRINT", "IRIS", "VOICE"],
        verificationsToday=0,
        successRate=0.0,
    )


@router.get("/omega/compliance")
async def omega_compliance():
    return _ok(
        service="GlobalPassport",
        omegaId="777",
        compliant=False,
        sovereigntyScore=0.0,
        militaryGrade=False,
        quantumReady=False,
    )


@router.get("/audit-trail/{passport_id}")
async def audit_trail(passport_id: str):
    return _ok(service="GlobalPassport", passportId=passport_id, events=[], total=0)


@router.post("/passport/issue")
async def passport_issue(body: SovereignPayload):
    sqga_audit("Globalpassport", "passport/issue", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("passport/issue")


@router.post("/passport/{passport_id}/revoke")
async def passport_revoke(passport_id: str, body: SovereignPayload):
    sqga_audit("Globalpassport", "passport/revoke", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("passport/revoke")


@router.post("/passport/{passport_id}/verify")
async def passport_verify(passport_id: str, body: SovereignPayload):
    sqga_audit("Globalpassport", "passport/verify", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("passport/verify")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("Globalpassport", "lick/authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("lick/authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Globalpassport", "gfo/execute", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("gfo/execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Globalpassport", "cross-integration/sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    return _backend_required("cross-integration/sync")
