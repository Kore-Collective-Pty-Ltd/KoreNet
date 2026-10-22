"""Global Passport & Digital Identity Endpoints — v7.7.7"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from korenet_infrastructure.api._sovereign_gate import lick_sign, require_pnr_armed
from korenet_infrastructure.api.dashboard_live import live_health, live_ok, live_readiness

VERSION = "7.7.7"
_MODULE_DOMAIN = "globalpassport"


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


def _identity_stats() -> Dict[str, Any]:
    id_dir = Path("data/symbolic/identities")
    if not id_dir.is_dir():
        return {
            "passportsIssued": 0,
            "activePassports": 0,
            "revokedPassports": 0,
            "digitalIds": 0,
            "jurisdictionsRecognised": 0,
            "biometricVerificationsToday": None,
        }
    files = list(id_dir.glob("*.json"))
    active = 0
    revoked = 0
    jurisdictions: set[str] = set()
    for path in files:
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
            status = str(data.get("status", "active")).lower()
            if status == "revoked":
                revoked += 1
            else:
                active += 1
            code = data.get("jurisdiction")
            if code:
                jurisdictions.add(str(code))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return {
        "passportsIssued": len(files),
        "activePassports": active,
        "revokedPassports": revoked,
        "digitalIds": active,
        "jurisdictionsRecognised": len(jurisdictions),
        "biometricVerificationsToday": None,
    }


router = APIRouter(prefix="/api/global-passport", tags=["Global Passport"])

_JURISDICTION_CONFIG = Path("config/koreid/jurisdiction-requirements.json")


def _jurisdiction_entry(code: str) -> Dict[str, Any] | None:
    """Configured KYC requirements for a jurisdiction, or None if not configured."""
    if not _JURISDICTION_CONFIG.is_file():
        return None
    try:
        data = json.loads(_JURISDICTION_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entry = (data or {}).get(str(code).upper())
    return entry if isinstance(entry, dict) else None


@router.get("/health")
async def health():
    return live_health("GlobalPassport", _MODULE_DOMAIN, version=VERSION)


@router.get("/readiness")
async def readiness():
    return live_readiness("GlobalPassport", _MODULE_DOMAIN)


@router.get("/status")
async def status():
    stats = _identity_stats()
    return _ok(
        service="GlobalPassport",
        passportState="SERVICE_LIVE",
        backendWired=True,
        # Omega compliance is not measured in-process - never assert True.
        omegaComplianceMeasured=False,
        **stats,
    )


@router.get("/overview")
async def overview():
    stats = _identity_stats()
    return _ok(
        service="GlobalPassport",
        totalPassports=stats["passportsIssued"],
        activePassports=stats["activePassports"],
        revokedPassports=stats["revokedPassports"],
        # Records carry no expiry field - not measurable, reported as null.
        expiringSoon=None,
        expiryTracking=False,
        digitalIds=stats["digitalIds"],
    )


def _load_passport_records() -> list[Dict[str, Any]]:
    id_dir = Path("data/symbolic/identities")
    if not id_dir.is_dir():
        return []
    records: list[Dict[str, Any]] = []
    for path in sorted(id_dir.glob("*.json")):
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
            records.append(
                {
                    "passportId": data.get("identity_id") or path.stem,
                    "holderRef": data.get("owner_id"),
                    "state": str(data.get("status", "ACTIVE")).upper(),
                    "jurisdiction": data.get("jurisdiction"),
                    "verificationLevel": data.get("verification_level"),
                }
            )
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return records


@router.get("/metrics")
async def metrics():
    stats = _identity_stats()
    # null, not 0: these are not instrumented, and reporting 0 asserts a measurement.
    return _ok(
        service="GlobalPassport",
        passportsIssuedTotal=stats["passportsIssued"],
        issuancesPerDay=None,
        verificationsPerDay=None,
        avgIssuanceTimeMs=None,
        fraudAttempts=None,
        measured=False,
    )


@router.get("/passports")
async def passports():
    records = _load_passport_records()
    active = len([r for r in records if r.get("state") != "REVOKED"])
    return _ok(service="GlobalPassport", passports=records, total=len(records), active=active)


@router.get("/passports/{passport_id}")
async def passport_detail(passport_id: str):
    for record in _load_passport_records():
        if record.get("passportId") == passport_id:
            return _ok(service="GlobalPassport", **record, issuedBy="KoreNet", expiresAt=None)
    return _ok(
        service="GlobalPassport",
        passportId=passport_id,
        holderRef=None,
        issuedBy=None,
        jurisdiction=None,
        expiresAt=None,
        state="NOT_FOUND",
        found=False,
    )


@router.get("/digital-id/registry")
async def digital_id_registry():
    records = _load_passport_records()
    return _ok(
        service="GlobalPassport",
        digitalIds=records,
        total=len(records),
        verifiedToday=None,
        levels=["L1", "L2", "L3", "SOVEREIGN"],
    )


@router.get("/digital-id/{id}/verify")
async def digital_id_verify(id: str):
    for record in _load_passport_records():
        if record.get("passportId") != id:
            continue
        # A record existing is not proof it is valid: revoked ids must fail closed.
        state = str(record.get("state") or "").upper()
        if state != "ACTIVE":
            return _ok(
                service="GlobalPassport",
                digitalId=id,
                verified=False,
                level=None,
                state=state or None,
                reason="identity is not ACTIVE",
                jurisdiction=record.get("jurisdiction"),
            )
        return _ok(
            service="GlobalPassport",
            digitalId=id,
            verified=True,
            level=record.get("verificationLevel"),
            state=state,
            jurisdiction=record.get("jurisdiction"),
        )
    return _ok(
        service="GlobalPassport",
        digitalId=id,
        verified=False,
        level=None,
        state=None,
        reason="no such identity",
        jurisdiction=None,
    )


@router.get("/jurisdictions")
async def jurisdictions():
    records = _load_passport_records()
    codes = sorted({r.get("jurisdiction") for r in records if r.get("jurisdiction")})
    return _ok(service="GlobalPassport", jurisdictions=codes, recognised=len(codes), pending=0)


@router.get("/jurisdictions/{code}/requirements")
async def jurisdiction_requirements(code: str):
    entry = _jurisdiction_entry(code)
    if entry is None:
        # Returning plausible-looking requirements for an unconfigured jurisdiction
        # would be worse than returning nothing: callers would act on invented rules.
        return _ok(
            service="GlobalPassport",
            code=code,
            configured=False,
            requirements=None,
            recognisedPassportTypes=None,
            kycLevel=None,
            reason=f"no requirements configured for jurisdiction {code!r}",
        )
    return _ok(
        service="GlobalPassport",
        code=code,
        configured=True,
        requirements=entry.get("requirements"),
        recognisedPassportTypes=entry.get("recognisedPassportTypes"),
        kycLevel=entry.get("kycLevel"),
    )


@router.get("/biometric/status")
async def biometric_status():
    # Engine list is configuration, not a health signal; counts are not instrumented.
    return _ok(
        service="GlobalPassport",
        biometricState="CONFIGURED",
        verificationEngines=["FACE", "FINGERPRINT", "IRIS", "VOICE"],
        verificationsToday=None,
        successRate=None,
        measured=False,
    )


@router.get("/omega/compliance")
async def omega_compliance():
    # No in-process omega-compliance measurement exists - report what is
    # verifiable (the service is wired and records are real), not marketing
    # posture claims.
    stats = _identity_stats()
    return _ok(
        service="GlobalPassport",
        omegaId="777",
        complianceMeasured=False,
        compliant=None,
        sovereigntyScore=None,
        militaryGrade=None,
        quantumReady=None,
        recordsOnFile=stats["passportsIssued"],
        backendWired=True,
    )


@router.get("/audit-trail/{passport_id}")
async def audit_trail(passport_id: str):
    verifications = Path("data/symbolic/identities/verifications.jsonl")
    events: list[Dict[str, Any]] = []
    if verifications.is_file():
        import json

        for line in verifications.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if row.get("identity_id") == passport_id:
                    events.append(row)
            except json.JSONDecodeError:
                continue
    return _ok(service="GlobalPassport", passportId=passport_id, events=events, total=len(events))


@router.post("/passport/issue")
async def passport_issue(body: SovereignPayload):
    require_pnr_armed(source="globalpassport.passport.issue")
    payload = body.model_dump()
    from symbolic.id.koreid_integration import KoreIDIntegration

    koreid = KoreIDIntegration()
    try:
        identity = await koreid.create_identity(
            owner_id=payload.get("holderRef") or payload.get("owner_id") or "sovereign-holder",
            identity_type=payload.get("identityType") or payload.get("identity_type") or "individual",
            verification_level=payload.get("verificationLevel")
            or payload.get("verification_level")
            or "quantum_safe",
            credentials=payload.get("credentials"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    identity_path = koreid._identity_file(identity.identity_id)
    record = json.loads(identity_path.read_text(encoding="utf-8"))
    record["jurisdiction"] = payload.get("jurisdiction")
    record["status"] = "active"
    identity_path.write_text(json.dumps(record, indent=2), encoding="utf-8")

    result = _ok(
        service="GlobalPassport",
        passportId=identity.identity_id,
        holderRef=identity.owner_id,
        state="ACTIVE",
        jurisdiction=payload.get("jurisdiction"),
        issuedBy="KoreNet",
        symbolicHash=identity.symbolic_hash,
    )
    sig = lick_sign(result)
    if sig:
        result["lick"] = sig
    return result


@router.post("/passport/{passport_id}/revoke")
async def passport_revoke(passport_id: str, body: SovereignPayload):
    require_pnr_armed(source="globalpassport.passport.revoke")
    payload = body.model_dump()
    from symbolic.id.koreid_integration import KoreIDIntegration

    koreid = KoreIDIntegration()
    try:
        revoked = await koreid.revoke_identity(
            passport_id, reason=payload.get("reason") or "operator_lick_gate"
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    result = _ok(
        service="GlobalPassport",
        passportId=passport_id,
        state="REVOKED",
        **revoked,
    )
    sig = lick_sign(result)
    if sig:
        result["lick"] = sig
    return result


@router.post("/passport/{passport_id}/verify")
async def passport_verify(passport_id: str, body: SovereignPayload):
    records = _load_passport_records()
    found = any(r.get("passportId") == passport_id for r in records)
    return _ok(verified=found, passportId=passport_id, valid=found, service="GlobalPassport")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return live_ok("GlobalPassport", _MODULE_DOMAIN, "lick/authenticate", version=VERSION)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return live_ok("GlobalPassport", _MODULE_DOMAIN, "gfo/execute", version=VERSION)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return live_ok("GlobalPassport", _MODULE_DOMAIN, "cross-integration/sync", version=VERSION)
