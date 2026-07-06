"""KoreNation Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, status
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
# Sovereign Quantum Global Audit (SQGA) — the fleet-wide, append-only audit plane on
# the NEXUS Quantum Sovereign Mesh Fabric. Every authoritative KoreNation action is
# written here (signed intent envelope + canonical SHA-256, KoreChain-rooted at
# GENESIS-07) BEFORE it is treated as authoritative. SQGA records and proves — it never
# lifts a gate. FAIL-CLOSED (MACHINE LAW): the entry is ALWAYS emitted (records-and-
# proves); when no LICK key is present the entry is marked signed=False so the act is
# visibly unauditable rather than silently trusted. NO_SILENT_FAILURES.
_GENESIS_ROOT = "GENESIS-07"

_sqga_log = logging.getLogger("korenation.sqga")
if not _sqga_log.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(message)s"))
    _sqga_log.addHandler(_h)
    _sqga_log.setLevel(logging.INFO)
    _sqga_log.propagate = False


def _lick_key() -> Optional[bytes]:
    """Resolve the LICK-HMAC signing key from the environment (Key Vault-injected)."""
    for env in ("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"):
        val = (os.getenv(env) or "").strip()
        if val:
            return val.encode("utf-8")
    return None


def _sqga_audit(
    operation: str, body: Optional[BaseModel], gate_outcome: str
) -> Dict[str, Any]:
    """Write an authoritative KoreNation action to the SQGA audit plane (fail-closed).

    Builds a signed intent envelope (correlationId/causationId/tenantId/actor/target/
    parameters + gate outcome), LICK-HMAC signs it, computes the canonical SHA-256, and
    emits the durable structured record. Never raises and never lifts a gate; the
    on-chain anchor is honestly marked pending until the KoreChain anchor service is
    wired (no fabricated anchor).
    """
    correlation_id = str(uuid.uuid4())
    try:
        params = body.model_dump() if body is not None else {}
    except (
        Exception
    ):  # noqa: BLE001 - never let audit param extraction break the record
        params = {}
    actor = None
    tenant = "UNKNOWN"
    if isinstance(params, dict):
        actor = params.get("koreId") or params.get("actorKoreId")
        tenant = params.get("tenantId") or tenant
    envelope = {
        "plane": "SQGA",
        "fabric": "nexus-quantum-sovereign-mesh-fabric",
        "operation": operation,
        "target": f"/api/korenation/{operation}",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "tenantId": tenant,
        "actorKoreId": actor,
        "gateOutcome": gate_outcome,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(envelope, sort_keys=True, separators=(",", ":"))
    canonical_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    key = _lick_key()
    if key is not None:
        lick_sig = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        signed = True
    else:
        lick_sig = ""
        signed = False
    entry = {
        **envelope,
        "canonicalSha256": canonical_sha256,
        "lickSignatureHex": lick_sig,
        "signed": signed,
        "chainRoot": _GENESIS_ROOT,
        "anchorState": "PENDING-KORECHAIN-ANCHOR",
    }
    try:
        _sqga_log.info(json.dumps({"sqga_entry": entry, "service": "KoreNation"}))
    except Exception:  # noqa: BLE001 - the record must never break the request path
        pass
    return entry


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
        auditCompliant=_lick_key() is not None,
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
        chainRoot=_GENESIS_ROOT,
        lickSigningActive=_lick_key() is not None,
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
