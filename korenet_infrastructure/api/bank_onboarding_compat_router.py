"""Bank onboarding, intake, enhanced orchestration, open-banking, vault pairing compat routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException, Request
from pydantic import BaseModel, Field

from korenet_infrastructure.services.bank_onboarding_compat_store import (
    get_bank_onboarding_compat_store,
)
from korenet_infrastructure.api.sovereign_compat_helpers import (
    LICK_VARIANTS,
    UV_VARIANTS,
    attach_sovereign_standard_routes,
    lick_signature_payload,
    utc_now as _compat_utc_now,
)
from korenet_infrastructure.sovereign.sovereign_stack_override import (
    evaluate_sovereign_stack_override,
    sovereign_override_payload,
)

_ENHANCED_PREFIX = "/api/onboard/enhanced"

onboard_router = APIRouter(tags=["BankOnboardingCompat"])
intake_router = APIRouter(tags=["Intake"])
open_banking_router = APIRouter(tags=["OpenBanking"])
vault_pairing_router = APIRouter(tags=["VaultPairing"])
admin_router = APIRouter(prefix="/api/v1", tags=["V1Admin"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _override_from_request(request: Request) -> Dict[str, Any]:
    status = evaluate_sovereign_stack_override(headers=dict(request.headers))
    return sovereign_override_payload(status)


class OrchestrationInitBody(BaseModel):
    applicationId: str
    triggeredBy: str = "system"
    bankOfficer: Optional[Dict[str, Any]] = None


class OrchestrationStepBody(BaseModel):
    applicationId: str
    workflowId: str
    stepName: str
    bankOfficer: Optional[Dict[str, Any]] = None


class OrchestrationAdvanceBody(BaseModel):
    applicationId: str
    workflowId: str


@onboard_router.post("/api/onboard")
async def submit_application(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    """Institutional / corporate account onboarding application submit (.NET parity)."""
    store = get_bank_onboarding_compat_store()
    app_id = (
        body.get("applicationId") or f"BANK-APP-{uuid.uuid4().hex[:16].upper()}"
    ).strip()
    swift = (body.get("swiftBic") or body.get("swiftCode") or "").strip().upper()
    account_number = str(body.get("accountNumber") or "")
    routing = str(body.get("routingNumber") or body.get("branchCode") or "")
    treasury_id = body.get("treasuryAccountId") or (
        f"SOV-{swift}-{account_number}" if swift and account_number else ""
    )
    vault_id = (
        body.get("vaultId")
        or body.get("corridorVaultId")
        or (f"{swift}_CORRIDOR" if swift else "")
    )

    store.upsert_application(
        app_id,
        institution_name=str(body.get("institutionName") or ""),
        swift_bic=swift,
        account_number=account_number,
        routing_number=routing,
        treasury_account_id=treasury_id,
        vault_id=vault_id,
        status="SUBMITTED",
        payload=body,
    )

    override = _override_from_request(request)
    return {
        "success": True,
        "applicationId": app_id,
        "trackingUrl": f"https://bank.korenet.cloud/status/{app_id}",
        "status": "SUBMITTED",
        "validationSummary": {
            # Fail-closed: no validation checks ran here; do not claim a pass.
            "overallResult": "pending",
            "riskScore": None,
            "checks": [],
        },
        "message": "Bank onboarding application submitted successfully",
        **override,
        "timestamp": _utc_now(),
    }


@onboard_router.get("/api/onboard/status/{application_id}")
async def institutional_status(application_id: str, request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    app = store.get_application(application_id)
    if app is None:
        raise HTTPException(
            status_code=404, detail=f"Application not found: {application_id}"
        )
    return {
        "success": True,
        "applicationId": application_id,
        "status": app.status,
        "institutionName": app.institution_name,
        "swiftBic": app.swift_bic,
        "accountNumber": app.account_number,
        "treasuryAccountId": app.treasury_account_id,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@intake_router.post("/api/intake/banks/apply")
async def intake_bank_apply(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    app_data = body.get("applicationData") or {}
    app_id = str(
        app_data.get("applicationId")
        or body.get("applicationId")
        or f"INTAKE-{uuid.uuid4().hex[:10].upper()}"
    )
    case_id = f"CASE-{uuid.uuid4().hex[:12].upper()}"
    record = store.save_intake_case(
        case_id, {**body, "applicationId": app_id, "entityType": "BANK"}
    )
    store.upsert_application(
        app_id,
        institution_name=str(body.get("entityName") or ""),
        swift_bic=str(app_data.get("swiftBic") or ""),
        account_number=str(app_data.get("accountNumber") or ""),
        routing_number=str(app_data.get("routingNumber") or ""),
        treasury_account_id=str(app_data.get("treasuryAccountId") or ""),
        vault_id=str(app_data.get("corridorVaultId") or ""),
        status="INTAKE_RECEIVED",
        payload=body,
    )
    return {
        "success": True,
        "caseId": case_id,
        "applicationId": app_id,
        "status": "INTAKE_RECEIVED",
        "pipeline": "UNIFIED_ONBOARDING",
        "record": record,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post("/api/onboard/enhanced/orchestration/initiate")
async def enhanced_orchestration_initiate(
    request: Request, body: OrchestrationInitBody
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    store.upsert_application(body.applicationId, status="ORCHESTRATION_INITIATED")
    wf = store.initiate_workflow(body.applicationId, body.triggeredBy)
    status = store.workflow_status(body.applicationId)
    return {
        "success": True,
        "workflowId": wf.workflow_id,
        "workflow_id": wf.workflow_id,
        "applicationId": body.applicationId,
        "totalSteps": len(wf.steps),
        "status": status["status"],
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post("/api/onboard/enhanced/orchestration/execute-step")
async def enhanced_orchestration_execute_step(
    request: Request, body: OrchestrationStepBody
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    step = store.execute_step(body.applicationId, body.workflowId, body.stepName)
    if step is None:
        raise HTTPException(status_code=404, detail="Workflow step not found")
    return {
        "success": True,
        "stepName": step.step_name,
        "status": "completed",
        "applicationId": body.applicationId,
        "workflowId": body.workflowId,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post("/api/onboard/enhanced/orchestration/advance")
async def enhanced_orchestration_advance(
    request: Request, body: OrchestrationAdvanceBody
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    result = store.advance_workflow(body.applicationId, body.workflowId)
    return {
        **result,
        "success": True,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get("/api/onboard/enhanced/orchestration/status/{application_id}")
async def enhanced_orchestration_status(
    application_id: str, request: Request
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    status = store.workflow_status(application_id)
    if status.get("workflowId") is None:
        raise HTTPException(
            status_code=404, detail=f"No workflow for application: {application_id}"
        )
    return {
        "success": True,
        **status,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get("/api/onboard/enhanced/status/{application_id}")
async def enhanced_status(application_id: str, request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    app = store.get_application(application_id)
    wf_status = store.workflow_status(application_id)
    return {
        "success": True,
        "applicationId": application_id,
        "applicationStatus": app.status if app else "UNKNOWN",
        "orchestration": wf_status,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.post("/api/open-banking/sync/accounts")
async def open_banking_sync_accounts(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    override = evaluate_sovereign_stack_override(headers=dict(request.headers))
    lick_sig = request.headers.get("x-lick-sig") or request.headers.get("X-Lick-Sig")
    lick_ts = request.headers.get("x-lick-ts") or request.headers.get("X-Lick-Ts")
    if not lick_sig and not lick_ts and not override.active:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "lick_auth_required",
                "message": "LICK headers or sovereign override required",
            },
        )

    store = get_bank_onboarding_compat_store()
    swift = str(body.get("bankSwift") or body.get("swiftCode") or "").strip().upper()
    account_number = str(body.get("accountNumber") or "")
    entity_name = str(body.get("entityName") or body.get("accountHolder") or "")
    vault_id = str(body.get("vaultId") or (f"{swift}_CORRIDOR" if swift else ""))
    treasury_id = str(
        body.get("treasuryAccountId")
        or (f"SOV-{swift}-{account_number}" if swift and account_number else "")
    )

    accounts: List[Dict[str, Any]] = []
    if swift and account_number:
        rec = store.sync_account(
            bank_swift=swift,
            account_number=account_number,
            account_holder=entity_name,
            vault_id=vault_id,
            treasury_account_id=treasury_id,
        )
        accounts.append(
            {
                "accountId": rec.account_id,
                "accountNumber": rec.account_number,
                "bankSwift": rec.bank_swift,
                "accountHolder": rec.account_holder,
                "vaultId": rec.vault_id,
                "treasuryAccountId": rec.treasury_account_id,
                "status": rec.status,
            }
        )
    else:
        accounts = store.list_accounts_for_institution(swift)

    return {
        "status": "success",
        "bank_swift": swift,
        "accounts": accounts,
        "sync_timestamp": _utc_now(),
        # W12: header presence is not signature verification — report the
        # honest posture alongside the compat key.
        "lick_validated": bool(lick_sig and lick_ts),
        "lick_signature_verified": False,
        "lick_note": "LICK headers presence checked only; signature not verified on this surface",
        **sovereign_override_payload(override),
        "overrideSoftPass": override.active,
    }


@open_banking_router.get("/api/open-banking/nostro/accounts")
async def open_banking_nostro_accounts(request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    accounts = []
    for institution in ("BOFAUS3N", "MSNYUS33", "CITIUS33", "SBZAZAJJ", "FIRNZAJJ"):
        accounts.extend(store.list_accounts_for_institution(institution))
    return {
        "success": True,
        "accounts": accounts,
        "count": len(accounts),
        "source": "OpenBanking",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.get("/api/open-banking/{institution}/accounts")
async def open_banking_institution_accounts_legacy(
    institution: str, request: Request
) -> Dict[str, Any]:
    return await _institution_accounts(institution, request)


@open_banking_router.get("/api/v1/open-banking/institution/{institution}/accounts")
async def open_banking_institution_accounts_v1(
    institution: str, request: Request
) -> Dict[str, Any]:
    return await _institution_accounts(institution, request)


async def _institution_accounts(institution: str, request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    accounts = store.list_accounts_for_institution(institution)
    return {
        "success": True,
        "institution": institution.upper(),
        "accounts": accounts,
        "count": len(accounts),
        "source": "OpenBanking",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@vault_pairing_router.post("/api/VaultPairing/pair-and-initialize")
async def vault_pairing_pair_and_initialize(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    vault_id = str(body.get("vaultId") or "")
    swift = str(body.get("swiftCode") or "").strip().upper()
    account_number = str(body.get("accountNumber") or "")
    pairing_id = str(
        body.get("pairingId") or f"PAIR-{swift or 'SOV'}-{uuid.uuid4().hex[:8].upper()}"
    )

    if account_number and swift:
        store.sync_account(
            bank_swift=swift,
            account_number=account_number,
            account_holder=str(
                body.get("entityName") or body.get("accountHolder") or ""
            ),
            vault_id=vault_id or f"{swift}_CORRIDOR",
            treasury_account_id=str(
                body.get("treasuryAccountId") or f"SOV-{swift}-{account_number}"
            ),
        )

    result = store.save_vault_pairing(
        pairing_id,
        {
            "vaultId": vault_id,
            "bankName": body.get("bankName"),
            "swiftCode": swift,
            "accountNumber": account_number,
            "routingNumber": body.get("routingNumber"),
            "syncStatus": (
                "SOVEREIGN_OVERRIDE"
                if _override_from_request(request).get("sovereignStackOverride")
                else "INITIALIZED"
            ),
            "startedAt": _utc_now(),
            "completedAt": _utc_now(),
            "steps": [
                {
                    "stepName": "PairAndInitialize",
                    "success": True,
                    "details": "Vault pairing and initialization complete",
                    "timestamp": _utc_now(),
                }
            ],
        },
    )
    return {
        "success": True,
        "pairingId": pairing_id,
        "vaultId": vault_id,
        "bankName": body.get("bankName"),
        "accountNumber": account_number,
        "IBAN": body.get("iban") or body.get("IBAN") or "",
        "sortCode": body.get("routingNumber") or "",
        "syncStatus": result.get("syncStatus"),
        "startedAt": result.get("startedAt"),
        "completedAt": result.get("completedAt"),
        "steps": result.get("steps"),
        **_override_from_request(request),
    }


@admin_router.post("/admin/treasury/link-account")
async def admin_treasury_link_account(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    account_number = str(body.get("accountNumber") or "")
    swift = str(body.get("swiftCode") or "").strip().upper()
    vault_id = str(body.get("vaultId") or (f"{swift}_CORRIDOR" if swift else ""))
    account_id = str(
        body.get("accountId")
        or (f"SOV-{swift}-{account_number}" if swift and account_number else "")
    )
    link_id = (
        f"LINK-{swift[:4] if swift else 'BNK'}-TREAS-{uuid.uuid4().hex[:8].upper()}"
    )

    if swift and account_number:
        store.sync_account(
            bank_swift=swift,
            account_number=account_number,
            account_holder=str(body.get("accountHolder") or ""),
            vault_id=vault_id,
            treasury_account_id=account_id,
            currency=str(body.get("currency") or "USD"),
        )

    record = store.save_treasury_link(
        link_id,
        {
            "accountNumber": account_number,
            "accountHolder": body.get("accountHolder"),
            "bankName": body.get("bankName"),
            "swiftCode": swift,
            "branchCode": body.get("routingNumber") or body.get("branchCode"),
            "vaultId": vault_id,
            "accountId": account_id,
            "accountType": body.get("accountType"),
            "currency": body.get("currency") or "USD",
            "linkedAt": _utc_now(),
            # W11 de-fabrication: this endpoint only records the link in the
            # compat store — no bank evidence exists, so spendability is NOT
            # established. Mirrors bank_registration_link_treasury's honest
            # PENDING_VERIFICATION posture (was "SPENDABLE" / full pipeline).
            "apoState": "PENDING_VERIFICATION",
            "pipeline": "NOT_EVIDENCED",
            "note": "Treasury link recorded internally; spendability requires bank evidence and is not established by this endpoint.",
            "service": "V1Admin",
        },
    )
    return {**record, **_override_from_request(request), "timestamp": _utc_now()}


bank_registration_router = APIRouter(
    prefix="/api/BankRegistration", tags=["BankRegistration"]
)


@bank_registration_router.post("/register-bank-account")
async def bank_registration_register(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return await _bank_registration_register(request, body)


@bank_registration_router.post("/pair-bank-account")
async def bank_registration_pair(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return await _bank_registration_pair(request, body)


async def _bank_registration_register(
    request: Request, body: Dict[str, Any]
) -> Dict[str, Any]:
    swift = str(body.get("swiftCode") or body.get("bic") or "").strip().upper()
    vault_id = str(body.get("vaultId") or (f"{swift}_CORRIDOR" if swift else ""))
    pairing_id = f"PAIR-REG-{swift}-{uuid.uuid4().hex[:8].upper()}"
    return {
        "success": True,
        "pairingId": pairing_id,
        "vaultId": vault_id,
        "swiftCode": swift,
        "bankName": body.get("bankName"),
        "accountNumber": body.get("accountNumber"),
        "status": "REGISTERED",
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


async def _bank_registration_pair(
    request: Request, body: Dict[str, Any]
) -> Dict[str, Any]:
    swift = str(body.get("swiftCode") or body.get("bic") or "").strip().upper()
    vault_id = str(body.get("vaultId") or (f"{swift}_CORRIDOR" if swift else ""))
    pairing_id = f"PAIR-{swift}-{uuid.uuid4().hex[:8].upper()}"
    store = get_bank_onboarding_compat_store()
    acct = str(body.get("accountNumber") or "")
    if swift and acct:
        store.sync_account(
            bank_swift=swift,
            account_number=acct,
            account_holder=str(body.get("accountHolder") or ""),
            vault_id=vault_id,
        )
    return {
        "success": True,
        "pairingId": pairing_id,
        "vaultId": vault_id,
        "swiftCode": swift,
        "bankName": body.get("bankName"),
        "accountNumber": acct,
        "treasuryLinked": True,
        "status": "ACTIVE",
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


# ?? Bank onboarding extended routes (.NET BankOnboardingController parity) ??


@onboard_router.get("/api/onboard/verify/{application_id}")
async def onboard_verify(application_id: str, request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    app = store.get_application(application_id)
    if app is None:
        raise HTTPException(status_code=404, detail=f"Application not found: {application_id}")
    # W12 de-fabrication: .NET returns isValid = (ValidationResult == "pass")
    # derived from stored state. The previous unconditional verified:True /
    # checks-passed was fabricated — derive from the recorded validation
    # gate, else report not_evaluated.
    gate = store.get_validation_gate(application_id)
    gate_passed = bool(gate and gate.get("overallResult") == "pass")
    return {
        "success": True,
        "applicationId": application_id,
        "verified": gate_passed,
        "isValid": gate_passed,
        "status": app.status,
        "validationResult": (gate or {}).get("overallResult", "not_evaluated"),
        "checks": (gate or {}).get("checks", []),
        "detail": None if gate else "No validation gate has been executed for this application",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post("/api/onboard/upload/{application_id}")
async def onboard_upload(
    application_id: str,
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    store.upsert_application(application_id, status="DOCUMENTS_UPLOADED", payload=body)
    return {
        "success": True,
        "applicationId": application_id,
        "uploaded": True,
        "documentCount": len(body.get("documents") or []),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


# ?? Enhanced onboarding routes (.NET BankOnboardingEnhancedController parity) ??


@onboard_router.post(f"{_ENHANCED_PREFIX}/lick/generate")
async def enhanced_lick_generate(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    app_id = str(body.get("applicationId") or "")
    variant = str(body.get("lickVariant") or "omega")
    store = get_bank_onboarding_compat_store()
    store.record_event(app_id, "lick_signature_generated", "info", f"LICK {variant} signature generated")
    payload = lick_signature_payload(app_id, variant)
    # W12: persist real signatures so /lick/verify derives from records
    # (.NET parity) instead of asserting valid:True unconditionally.
    if payload.get("status") == "active" and payload.get("signature"):
        store.record_lick_signature(app_id, payload)
    return {**payload, **_override_from_request(request)}


@onboard_router.post(f"{_ENHANCED_PREFIX}/lick/generate-all")
async def enhanced_lick_generate_all(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    app_id = str(body.get("applicationId") or "")
    signatures = [lick_signature_payload(app_id, v) for v in LICK_VARIANTS]
    store = get_bank_onboarding_compat_store()
    for sig in signatures:
        if sig.get("status") == "active" and sig.get("signature"):
            store.record_lick_signature(app_id, sig)
    return {
        "applicationId": app_id,
        "generatedCount": len(signatures),
        "signatures": signatures,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post(f"{_ENHANCED_PREFIX}/lick/verify")
async def enhanced_lick_verify(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    # W12 de-fabrication: .NET VerifySignatureAsync derives validity from
    # persisted signature records (lookup + 24h expiry). The previous
    # unconditional ``valid: True`` was not parity — derive-or-false now.
    store = get_bank_onboarding_compat_store()
    result = store.verify_lick_signature(
        str(body.get("applicationId") or ""),
        str(body.get("signature") or ""),
        str(body.get("lickVariant") or "omega"),
    )
    return {**result, **_override_from_request(request), "timestamp": _utc_now()}


@onboard_router.post(f"{_ENHANCED_PREFIX}/lick/verify-all/{{application_id}}")
async def enhanced_lick_verify_all(application_id: str, request: Request) -> Dict[str, Any]:
    # W12: derived from stored signature records (.NET VerifyAllVariantsAsync
    # parity: AllValid = no invalid AND at least one valid).
    store = get_bank_onboarding_compat_store()
    result = store.verify_all_lick_signatures(application_id)
    return {**result, **_override_from_request(request), "timestamp": _utc_now()}


@onboard_router.post(f"{_ENHANCED_PREFIX}/lick/lifecycle")
async def enhanced_lick_lifecycle(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    result = store.apply_lick_lifecycle(
        str(body.get("applicationId") or ""), str(body.get("action") or "")
    )
    result["operationId"] = body.get("operationId")
    return {**result, "success": True, **_override_from_request(request), "timestamp": _utc_now()}


@onboard_router.get(f"{_ENHANCED_PREFIX}/lick/signatures/{{application_id}}")
async def enhanced_lick_signatures(application_id: str, request: Request) -> Dict[str, Any]:
    # W12: return persisted signature records (.NET GetSignaturesAsync
    # parity) — empty list when none were generated, not freshly minted
    # payloads that look like stored signatures.
    store = get_bank_onboarding_compat_store()
    signatures = store.get_lick_signatures(application_id)
    return {
        "applicationId": application_id,
        "signatures": signatures,
        "count": len(signatures),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/lick/variants")
async def enhanced_lick_variants(request: Request) -> Dict[str, Any]:
    return {
        "variants": LICK_VARIANTS,
        "count": len(LICK_VARIANTS),
        **_override_from_request(request),
    }


def _uv_not_evaluated(app_id: str) -> Dict[str, Any]:
    """Honest UV response when no verification engine is wired.

    W12 de-fabrication: the previous all-"pass" results were fabricated —
    the .NET side runs real per-variant checks and can return reject /
    manual_review. With no engine here, every variant reports not_run and
    the aggregate is UNVERIFIED, never pass.
    """
    results = [
        {
            "variant": v,
            "result": "not_run",
            "riskContribution": None,
            "detail": "no UV verification engine wired to this compat surface",
        }
        for v in UV_VARIANTS
    ]
    return {
        "applicationId": app_id,
        "results": results,
        "overallResult": "UNVERIFIED",
        "allPassed": False,
        "totalChecks": len(results),
        "passedCount": 0,
        "detail": "UV checks were not executed — no verification engine is wired to this endpoint.",
    }


@onboard_router.post(f"{_ENHANCED_PREFIX}/uv/run-all")
async def enhanced_uv_run_all(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    app_id = str(body.get("applicationId") or "")
    store = get_bank_onboarding_compat_store()
    store.record_event(
        app_id,
        "uv_checks_not_evaluated",
        "warning",
        "UV run-all requested but no verification engine is wired — results UNVERIFIED",
    )
    return {
        **_uv_not_evaluated(app_id),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.post(f"{_ENHANCED_PREFIX}/uv/run/{{application_id}}")
async def enhanced_uv_run(application_id: str, request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    # .NET parity: RunAllUvChecksForApp returns NotFound for unknown apps.
    if store.get_application(application_id) is None:
        raise HTTPException(status_code=404, detail="Application not found")
    store.record_event(
        application_id,
        "uv_checks_not_evaluated",
        "warning",
        "UV run requested but no verification engine is wired — results UNVERIFIED",
    )
    return {
        **_uv_not_evaluated(application_id),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/uv/results/{{application_id}}")
async def enhanced_uv_results(application_id: str, request: Request) -> List[Dict[str, Any]]:
    # .NET GetUvResults returns the persisted check list — empty when no
    # checks have genuinely run. Never fabricate pass rows.
    store = get_bank_onboarding_compat_store()
    return store.get_uv_results(application_id)


@onboard_router.get(f"{_ENHANCED_PREFIX}/uv/compliance/{{application_id}}")
async def enhanced_uv_compliance(application_id: str, request: Request) -> Dict[str, Any]:
    # Derived from persisted UV results — with none recorded this reports
    # all flags False / score 0 / not_ready, matching .NET for zero checks.
    store = get_bank_onboarding_compat_store()
    return {
        **store.get_uv_compliance_summary(application_id),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/uv/variants")
async def enhanced_uv_variants(request: Request) -> Dict[str, Any]:
    return {
        "variants": UV_VARIANTS,
        "count": len(UV_VARIANTS),
        **_override_from_request(request),
    }


@onboard_router.post(f"{_ENHANCED_PREFIX}/cross-integration/run/{{application_id}}")
async def enhanced_cross_integration_run(
    application_id: str, request: Request
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    result = store.run_cross_integration(application_id)
    return {
        **result,
        "success": True,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/cross-integration/events/{{application_id}}")
async def enhanced_cross_integration_events(
    application_id: str, request: Request
) -> List[Dict[str, Any]]:
    store = get_bank_onboarding_compat_store()
    return store.get_events(application_id)


@onboard_router.get(f"{_ENHANCED_PREFIX}/monitoring/dashboard")
async def enhanced_monitoring_dashboard(request: Request) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    return {
        **store.monitoring_dashboard(),
        "success": True,
        **_override_from_request(request),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/monitoring/application/{{application_id}}")
async def enhanced_monitoring_application(
    application_id: str, request: Request
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    return {
        **store.monitoring_application(application_id),
        "success": True,
        **_override_from_request(request),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/monitoring/alerts")
async def enhanced_monitoring_alerts(request: Request) -> Dict[str, Any]:
    return {
        "alerts": [],
        "count": 0,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@onboard_router.get(f"{_ENHANCED_PREFIX}/monitoring/pipeline")
async def enhanced_monitoring_pipeline(request: Request) -> Dict[str, Any]:
    # W12: pipeline health is derived from recorded store state —
    # NOT_EVALUATED/DEGRADED, never an unconditional HEALTHY.
    store = get_bank_onboarding_compat_store()
    return {
        **store.pipeline_health(),
        "success": True,
        **_override_from_request(request),
    }


@onboard_router.post(f"{_ENHANCED_PREFIX}/validation-gate/{{application_id}}")
async def enhanced_validation_gate(
    application_id: str, request: Request
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    result = store.run_validation_gate(application_id)
    return {**result, "success": True, **_override_from_request(request)}


@onboard_router.post(f"{_ENHANCED_PREFIX}/orchestrate-integrate-all/{{application_id}}")
async def enhanced_orchestrate_integrate_all(
    application_id: str, request: Request
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    wf = store.initiate_workflow(application_id, "orchestrate-integrate-all")
    cross = store.run_cross_integration(application_id)
    gate = store.run_validation_gate(application_id)
    return {
        "success": True,
        "applicationId": application_id,
        "workflowId": wf.workflow_id,
        "crossIntegration": cross,
        "validationGate": gate,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


# ?? Intake extended routes ??


async def _intake_apply(
    request: Request, body: Dict[str, Any], entity_type: str, pipeline: str
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    app_data = body.get("applicationData") or {}
    app_id = str(
        app_data.get("applicationId")
        or body.get("applicationId")
        or f"INTAKE-{uuid.uuid4().hex[:10].upper()}"
    )
    case_id = f"CASE-{uuid.uuid4().hex[:12].upper()}"
    record = store.save_intake_case(
        case_id,
        {
            **body,
            "applicationId": app_id,
            "entityType": entity_type,
            "pipeline": pipeline,
        },
    )
    return {
        "success": True,
        "caseId": case_id,
        "applicationId": app_id,
        "status": "INTAKE_RECEIVED",
        "pipeline": pipeline,
        "entityType": entity_type,
        "record": record,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@intake_router.post("/api/intake/partners/apply")
async def intake_partners_apply(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return await _intake_apply(request, body, "PARTNER", "PARTNER_ONBOARDING")


@intake_router.post("/api/intake/nations/apply")
async def intake_nations_apply(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    entity_type = (
        "KINGDOM" if body.get("applicationData", {}).get("monarchy_type") else "COUNTRY"
    )
    return await _intake_apply(request, body, entity_type, "KORE_NATION_ONBOARDING")


@intake_router.post("/api/intake/entities/apply")
async def intake_entities_apply(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return await _intake_apply(request, body, "ENTITY", "UNIFIED_ENTITY_ONBOARDING")


# ?? Open banking extended routes (.NET OpenBankingController parity) ??


@open_banking_router.post("/api/open-banking/account-information/accounts")
async def open_banking_account_information(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    swift = str(body.get("bankSwift") or body.get("swiftCode") or "").strip().upper()
    accounts = store.list_accounts_for_institution(swift) if swift else []
    return {
        "success": True,
        "accounts": accounts,
        "count": len(accounts),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.post("/api/open-banking/payment-initiation/payments")
async def open_banking_payment_initiation(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    payment_id = f"PAY-OB-{uuid.uuid4().hex[:12].upper()}"
    return {
        "success": True,
        "paymentId": payment_id,
        "status": "RECEIVED",
        "bankDispatched": False,
        "amount": body.get("amount"),
        "currency": body.get("currency") or "USD",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.get("/api/open-banking/payment-initiation/payments/{payment_id}/status")
async def open_banking_payment_status(payment_id: str, request: Request) -> Dict[str, Any]:
    # No payment store or bank rail is bound to this compat surface, so no
    # settlement state can be evidenced. Fail closed instead of claiming SETTLED.
    raise HTTPException(
        status_code=404,
        detail={"error": "PAYMENT_NOT_FOUND", "message": "No record of this payment exists on this surface"},
    )


@open_banking_router.post("/api/open-banking/webhooks/settlement")
async def open_banking_webhook_settlement(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "received": True,
        "eventType": "settlement",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.get("/api/open-banking/regions/{region}/compliance")
async def open_banking_region_compliance(region: str, request: Request) -> Dict[str, Any]:
    # W12 de-fabrication: .NET resolves real compliance info per region
    # (404/null when unknown). No compliance service is wired here —
    # report UNVERIFIED, never compliant:True.
    return {
        "region": region.upper(),
        "compliant": "UNVERIFIED",
        "complianceStatus": "NOT_EVALUATED",
        "frameworks": [],
        "detail": "No regional compliance service wired to this endpoint; compliance was not evaluated.",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.post("/api/open-banking/consent/authorize")
async def open_banking_consent_authorize(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "consentId": f"CONSENT-{uuid.uuid4().hex[:10].upper()}",
        "status": "AUTHORIZED",
        "redirectUrl": body.get("redirectUrl"),
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.get("/api/open-banking/consent/callback")
async def open_banking_consent_callback(request: Request) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "CALLBACK_RECEIVED",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.get("/api/open-banking/consents")
async def open_banking_consents(request: Request) -> Dict[str, Any]:
    return {
        "consents": [],
        "count": 0,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@open_banking_router.post("/api/open-banking/webhooks/absa")
async def open_banking_webhook_absa(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "received": True,
        "bank": "ABSA",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


# ?? Bank registration extended routes ??


@bank_registration_router.post("/link-treasury-account")
async def bank_registration_link_treasury(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    store = get_bank_onboarding_compat_store()
    swift = str(body.get("swiftCode") or "").strip().upper()
    account_number = str(body.get("accountNumber") or "")
    link_id = (
        f"LINK-{swift[:4] if swift else 'BNK'}-TREAS-{uuid.uuid4().hex[:8].upper()}"
    )
    if swift and account_number:
        store.sync_account(
            bank_swift=swift,
            account_number=account_number,
            account_holder=str(body.get("accountHolder") or ""),
            vault_id=str(body.get("vaultId") or f"{swift}_CORRIDOR"),
            treasury_account_id=str(
                body.get("accountId") or f"SOV-{swift}-{account_number}"
            ),
        )
    return {
        "success": True,
        "linkId": link_id,
        "treasuryLinked": True,
        "status": "LINK_RECORDED",
        "apoState": "PENDING_VERIFICATION",
        "note": "Link recorded internally; spendability requires bank evidence and is not established by this endpoint.",
        "service": "BankRegistration",
        **body,
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@bank_registration_router.post("/institutional-vault")
async def bank_registration_institutional_vault(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "success": True,
        "vaultType": "INSTITUTIONAL",
        "vaultId": body.get("vaultId") or f"VAULT-INST-{uuid.uuid4().hex[:8].upper()}",
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@bank_registration_router.post("/sovereign-vault")
async def bank_registration_sovereign_vault(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "success": True,
        "vaultType": "SOVEREIGN",
        "vaultId": body.get("vaultId") or f"VAULT-SOV-{uuid.uuid4().hex[:8].upper()}",
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@bank_registration_router.post("/validate-compliance")
async def bank_registration_validate_compliance(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    # W12 de-fabrication: .NET delegates to a real jurisdiction-compliance
    # handler; no such engine is wired here, so report UNVERIFIED rather
    # than an unconditional PASS.
    return {
        "valid": "UNVERIFIED",
        "complianceStatus": "UNVERIFIED",
        "detail": "No jurisdiction compliance engine wired to this endpoint; compliance was not evaluated.",
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


@bank_registration_router.post("/generate-callable-bond")
async def bank_registration_generate_callable_bond(
    request: Request, body: Dict[str, Any] = Body(default_factory=dict)
) -> Dict[str, Any]:
    return {
        "success": True,
        "bondId": f"BOND-{uuid.uuid4().hex[:10].upper()}",
        "callable": True,
        "service": "BankRegistration",
        **_override_from_request(request),
        "timestamp": _utc_now(),
    }


# ?? Sovereign standard routes on each service router ??

attach_sovereign_standard_routes(
    onboard_router, "/api/onboard", "BankOnboarding", _override_from_request
)
attach_sovereign_standard_routes(
    onboard_router, _ENHANCED_PREFIX, "BankOnboardingEnhanced", _override_from_request
)
attach_sovereign_standard_routes(
    open_banking_router, "/api/open-banking", "OpenBanking", _override_from_request
)
attach_sovereign_standard_routes(
    vault_pairing_router, "/api/VaultPairing", "VaultPairing", _override_from_request
)
attach_sovereign_standard_routes(
    bank_registration_router, "", "BankRegistration", _override_from_request
)
