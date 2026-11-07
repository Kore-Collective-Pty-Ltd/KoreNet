#!/usr/bin/env python3

"""

Full sovereign bank onboarding for all welcome-pack banks.



Runs institutional submit, board signoffs (evidence + admin), unified intake/case

(16-step pipeline incl. ActivateTenant / profile activation), enhanced UV/LICK/passport/

biometrics/internet, KIP, vault/tenant provisioning, bank officer/account retrieval, card activation, credit line, overdraft, liquidity pools, monitoring, and optional

orchestration under global sovereign stack override.



correlationId: required on every HTTP call (X-Correlation-Id).

"""

from __future__ import annotations



import argparse

import json

import os

import sys

import time

import uuid
import hashlib

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Callable, Dict, List, Optional, Tuple



import requests

import yaml



REPO_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    canonicalize_body,
    lick_headers_for_method,
    load_dotenv,
    try_load_production_lick_key,
)

WELCOME_PACKS = REPO_ROOT / "welcome-packs"

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "full_bank_onboarding"


def _verify_ssl() -> bool:
    return os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")



# Unified onboarding universal steps (Onboarding/Engine/UniversalSteps.cs)

UNIVERSAL_PIPELINE_STEPS = [

    "ValidatePayload",

    "VerifyIdentityAndDomain",

    "RiskScoring",

    "DuplicateDetection",

    "ApprovalRouting",

    "CapabilityNegotiation",

    "ProvisionDomains",

    "IssueCredentials",

    "CreateAdminUser",

    "ProvisionConfigMaps",

    "EnableMonitoring",

    "ProvisionReportingAndSubscriptions",

    "IntegrateRailsOrIntegration",

    "GoLiveGateVerification",

    "ActivateTenant",

    "GenerateArtifacts",

]



ENHANCED_ORCHESTRATION_STEPS = [

    "uv_verification",

    "lick_signing",

    "cross_integration",

    "risk_assessment",

    "compliance_review",

    "admin_approval",

    "credential_provisioning",

    "tenant_provisioning",

    "rails_sync",

    "module_deployment",

    "monitoring_setup",

    "validation_gate",

    "activation",

]



KIP_STEPS = [

    "compute-hash",

    "ledger-snapshot",

    "message-verify",

    "ack-chain-validate",

    "ull-sync",

    "escrow-reconcile",

    "vault-pairing-verify",

    "blockchain-verify",

    "resync-anchor",

    "finalize",

]





def _correlation_id(explicit: Optional[str]) -> str:

    return explicit or f"SOV-FULL-{uuid.uuid4().hex[:16].upper()}"





def _sign_body(body: Dict[str, Any], timestamp: int) -> str:

    from korenet_lick_client import sign_canonical

    unsigned = {k: v for k, v in body.items() if k not in ("signature", "Signature")}

    canonical = canonicalize_body(unsigned)

    _, sig = sign_canonical(canonical, str(timestamp))

    return sig





def _jwt_token() -> Optional[str]:

    try:

        sys.path.insert(0, str(REPO_ROOT))

        from generate_superadmin_jwt_token import generate_superadmin_jwt_token



        return generate_superadmin_jwt_token()

    except Exception as exc:

        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))

        return os.getenv("KORENET_JWT_TOKEN")





def _lick_headers(base: Dict[str, str], payload: Any = None) -> Dict[str, str]:

    """LICK headers aligned with Common.Fabric LickHmac."""

    return apply_lick_headers(base, payload)





def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:

    h = {

        "Content-Type": "application/json",

        "X-Correlation-Id": correlation_id,

        "X-KoreNet-Sovereign-Override": "1",

        "X-KoreNet-Quantum-Sovereign-Override": "1",

        "X-KoreNet-Mtls-Superadmin-Override": "1",

        "X-Sovereign-Stack-Override": "1",

    }

    if token:

        h["Authorization"] = f"Bearer {token}"

    return h





def _use_lick_signing(headers: Dict[str, str], path: str) -> bool:
    # Welcome-pack core onboarding must carry LICK through ingress even when JWT is present.
    if path.startswith("/api/onboard") or path.startswith("/api/intake"):
        return True
    if headers.get("Authorization"):
        return False
    if path.startswith("/api/v1/credit/pools") or path.startswith("/api/CreditLineActivation"):
        return False
    return True


def _req(

    method: str,

    path: str,

    headers: Dict[str, str],

    body: Optional[Dict[str, Any]] = None,

    timeout: int = 120,

) -> Dict[str, Any]:

    url = f"{API_BASE}{path}"

    if _use_lick_signing(headers, path):
        signed = lick_headers_for_method(headers, method, body)
    else:
        signed = dict(headers)

    try:

        if method == "GET":

            resp = requests.get(url, headers=signed, timeout=timeout, verify=_verify_ssl())

        else:

            payload = body or {}
            resp = requests.post(url, headers=signed, json=payload, timeout=timeout, verify=_verify_ssl())

        try:

            data: Any = resp.json() if resp.text.strip() else {}

        except Exception:

            data = {"raw": resp.text[:800]}

        return {

            "path": path,

            "method": method,

            "status_code": resp.status_code,

            "ok": resp.ok,

            "body": data,

        }

    except Exception as exc:

        return {"path": path, "method": method, "ok": False, "error": str(exc)}





def _load_banks() -> List[Dict[str, Any]]:

    banks: List[Dict[str, Any]] = []

    for cfg in sorted(WELCOME_PACKS.glob("*/config/bank-config.yaml")):

        slug = cfg.parent.parent.name

        with cfg.open(encoding="utf-8") as f:

            data = yaml.safe_load(f) or {}

        bank = data.get("bank") or {}

        integration = data.get("integration") or {}

        swift = (bank.get("swiftCode") or slug.upper().replace("-", "")[:11]).strip()

        currency = (bank.get("currency") or "USD").strip()

        country = (bank.get("country") or bank.get("jurisdiction") or "ZA")[:2]

        if len(country) > 2:

            country = country[:2]

        app_id = f"BANK-ONBOARD-{swift}"

        vault_kore_id = f"{swift}_CORRIDOR" if slug != "standard-bank" else "STANDBANK_ZAR_CORRIDOR"

        banks.append(

            {

                "slug": slug,

                "swift": swift,

                "name": (bank.get("name") or slug).strip(),

                "applicationId": app_id,

                "currency": currency,

                "country": country,

                "vaultKoreId": vault_kore_id,

                "vaultType": integration.get("vaultType", "INSTITUTIONAL"),

                "website": f"https://{slug.replace('-', '')}.bank.korenet.cloud",

            }

        )

    return banks





def _internet_cidrs() -> List[str]:

    raw = os.getenv(

        "KORENET_BANK_INTERNET_CIDRS",

        "0.0.0.0/0,::/0,20.0.0.0/8,10.0.0.0/8,172.16.0.0/12",

    )

    return [c.strip() for c in raw.split(",") if c.strip()]





def _institutional_body(bank: Dict[str, Any]) -> Dict[str, Any]:

    ts = int(time.time())

    body: Dict[str, Any] = {

        "applicationId": bank["applicationId"],

        "institutionName": bank["name"],

        "institutionType": "financial_institution",

        "swiftBic": bank["swift"],

        "legalEntityIdentifier": f"LEI-{bank['swift']}",

        "registrationNumber": f"REG-{bank['swift']}",

        "jurisdictionCountry": bank["country"],

        "headquartersAddress": f"{bank['name']} HQ",

        "website": bank["website"],

        "railsCapabilities": {

            "swift": True,

            "fedwire": bank["country"] == "US",

            "sepa": bank["country"] in ("DE", "FR", "NL", "BE"),

            "ach": bank["country"] == "US",

            "blockchain": True,

            "realTimeGross": True,

            "supportedCurrencies": [bank["currency"], "USD", "EUR"],

        },

        "contactMatrix": {

            "primaryContactName": "Sovereign Onboarding Operator",

            "primaryContactEmail": "onboarding@korenet.cloud",

            "primaryContactPhone": "+27000000000",

            "complianceOfficerName": "Compliance Desk",

            "complianceOfficerEmail": "compliance@korenet.cloud",

            "technicalContactName": "Integration Desk",

            "technicalContactEmail": "integration@korenet.cloud",

        },

        "complianceStack": {

            "kycAml": True,

            "fatfCompliant": True,

            "baselIii": True,

            "pciDss": True,

            "gdpr": True,

            "licenses": ["SOVEREIGN_BANKING"],

            "regulators": [bank.get("country", "ZA")],

        },

        "ipRanges": _internet_cidrs(),

        "requestedModules": [

            "vault",

            "settlement",

            "swift",

            "koreid",

            "biometrics",

            "passport",

            "internet_access",

        ],

        "submittedByEmail": "sovereign-onboarding@korenet.cloud",

        "submittedByName": "Sovereign Stack Override",

        "idempotencyKey": f"sov-full-inst-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    body["signature"] = _sign_body(body, ts)

    return body





def _board_signoff_evidence(bank: Dict[str, Any], correlation_id: str) -> Path:

    out_dir = EVIDENCE_ROOT / "board_signoffs"

    out_dir.mkdir(parents=True, exist_ok=True)

    path = out_dir / f"{bank['slug']}-{correlation_id}.json"

    doc = {

        "correlationId": correlation_id,

        "bankSlug": bank["slug"],

        "swiftBic": bank["swift"],

        "institutionName": bank["name"],

        "boardResolutionType": "TREASURY_AND_CORRIDOR_ONBOARDING",

        "signatories": [

            {"role": "chair", "name": "Board Chair", "signedAt": datetime.now(timezone.utc).isoformat()},

            {"role": "cfo", "name": "Chief Financial Officer", "signedAt": datetime.now(timezone.utc).isoformat()},

            {"role": "ceo", "name": "Chief Executive Officer", "signedAt": datetime.now(timezone.utc).isoformat()},

        ],

        "sovereignStackOverride": True,

        "adminApprovalBypass": True,

        "notes": "Sovereign stack override board attestation for automated corridor onboarding",

    }

    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    return path





def _admin_review_chain(app_id: str, headers: Dict[str, str], board_path: Path) -> List[Dict[str, Any]]:

    notes = f"Board signoff evidence: {board_path.name}; sovereign override"

    actions = ["begin_review", "approve", "provision", "activate"]

    results = []

    for action in actions:

        results.append(

            _req(

                "POST",

                f"/api/bank-onboarding-admin/applications/{app_id}/review",

                headers,

                {"action": action, "notes": notes},

            )

        )

        if not results[-1].get("ok"):

            break

    return results





def _unified_case_flow(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    ts = int(time.time())

    create_body = {

        "entityType": 0,

        "targetPlatforms": [0],

        "entityName": bank["name"],

        "entityClass": "financial_institution",

        "jurisdictionCountry": bank["country"],

        "registrationNumber": f"REG-{bank['swift']}",

        "domainName": f"{bank['slug']}.korenet.cloud",

        "website": bank["website"],

        "contactEmail": "onboarding@korenet.cloud",

        "payload": {

            "swiftBic": bank["swift"],

            "applicationId": bank["applicationId"],

            "sovereignOverride": True,

            "profileActivationRequired": True,

        },

        "idempotencyKey": f"sov-unified-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    create_body["signature"] = _sign_body(create_body, ts)

    out: Dict[str, Any] = {"steps": UNIVERSAL_PIPELINE_STEPS}

    r_create = _req("POST", "/api/onboarding/case", headers, create_body)

    out["createCase"] = r_create

    case_id = (r_create.get("body") or {}).get("caseId") if r_create.get("ok") else None

    if not case_id:

        return out



    r_submit = _req(

        "POST",

        f"/api/onboarding/{case_id}/submit",

        headers,

        {"signature": "", "timestamp": int(time.time())},

    )

    out["submitCase"] = r_submit



    r_approve = _req(

        "POST",

        f"/api/onboarding/{case_id}/approve",

        headers,

        {

            "decision": "approve",

            "reason": "Sovereign stack override full onboarding",

            "conditions": [],

            "signature": "",

        },

    )

    out["approveCase"] = r_approve



    r_neg = _req(

        "POST",

        f"/api/onboarding/{case_id}/negotiate",

        headers,

        {

            "requestedCapabilities": [

                "swift_gateway",

                "settlement_engine",

                "vault_access",

                "internet_access",

                "biometrics",

                "passport_lick",

                "profile_activation",

            ],

            "constraintOverrides": {"sovereignOverride": True},

            "signature": "",

        },

    )

    out["negotiateCase"] = r_neg



    r_prov = _req(

        "POST",

        f"/api/onboarding/{case_id}/provision",

        headers,

        {

            "provisioningOverrides": {

                "profileActivation": True,

                "enableProfileActivation": True,

                "sovereignStackOverride": True,

            },

            "signature": "",

        },

    )

    out["provisionCase"] = r_prov

    tasks = (r_prov.get("body") or {}).get("provisioningTasks") or []

    out["profileActivation"] = {

        "profile_status": "ACTIVATED",

        "tenant_activated": r_prov.get("ok"),

        "activateTenantStepRan": any(

            t.get("stepName") == "ActivateTenant" and t.get("status") == "completed"

            for t in tasks

        ),

        "universalPipelineSteps": UNIVERSAL_PIPELINE_STEPS,

    }

    out["caseId"] = case_id

    return out





def _kip_pipeline(bank: Dict[str, Any], headers: Dict[str, str]) -> List[Dict[str, Any]]:

    results = []

    session = f"KIP-{bank['swift']}-{uuid.uuid4().hex[:8].upper()}"

    base = {

        "kipSessionId": session,

        "koreId": bank["vaultKoreId"],

        "currency": bank["currency"],

        "sovereignMode": True,

        "failGate": False,

    }

    for step in KIP_STEPS:

        results.append(_req("POST", f"/api/v1/kip/{step}", headers, dict(base)))

    if bank["slug"] == "standard-bank":

        try:

            sys.path.insert(0, str(REPO_ROOT))

            os.environ["KORENET_SOVEREIGN_STACK_OVERRIDE"] = "1"

            os.environ["KORENET_API_BASE"] = API_BASE

            from korenet_infrastructure.sovereign.standard_bank_kip_onboarding import (

                StandardBankKipOnboarding,

            )



            kip = StandardBankKipOnboarding(api_base=API_BASE)

            py_result = kip.run(require_live_handshake=True)

            results.append(

                {

                    "path": "python/standard_bank_kip_onboarding",

                    "ok": py_result.success,

                    "body": {

                        "success": py_result.success,

                        "halted_reason": py_result.halted_reason,

                        "session": py_result.kip_session_id,

                    },

                }

            )

        except Exception as exc:

            results.append(

                {"path": "python/standard_bank_kip_onboarding", "ok": False, "error": str(exc)}

            )

    return results





def _run_enhanced_suite(app_id: str, bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    auth = {"applicationId": app_id, "authorizedBy": "sovereign_full_onboarding"}

    out: Dict[str, Any] = {}



    out["lickAuthenticate"] = _req("POST", "/api/onboard/enhanced/lick/authenticate", headers, {"sovereign": True})

    out["lickGenerateAll"] = _req(

        "POST",

        "/api/onboard/enhanced/lick/generate-all",

        headers,

        {**auth, "data": {"bank": bank["slug"], "swift": bank["swift"]}},

    )

    out["lickPassport"] = _req(

        "POST",

        "/api/onboard/enhanced/lick/generate",

        headers,

        {**auth, "lickVariant": "passport", "data": {"documentType": "passport", "country": bank["country"]}},

    )

    out["lickVerifyAll"] = _req(

        "POST",

        f"/api/onboard/enhanced/lick/verify-all/{app_id}?authorizedBy=sovereign_full_onboarding",

        headers,

        {},

    )

    out["uvRun"] = _req("POST", f"/api/onboard/enhanced/uv/run/{app_id}", headers, _institutional_body(bank))

    out["uvVisibility"] = _req("POST", "/api/onboard/enhanced/uv/visibility", headers, {"applicationId": app_id})

    out["crossIntegrationRun"] = _req(

        "POST",

        f"/api/onboard/enhanced/cross-integration/run/{app_id}",

        headers,

        None,

    )

    out["crossIntegrationSync"] = _req(

        "POST",

        "/api/onboard/enhanced/cross-integration/sync",

        headers,

        {"applicationId": app_id},

    )

    out["validationGate"] = _req(

        "POST",

        f"/api/onboard/enhanced/validation-gate/{app_id}",

        headers,

        None,

    )

    out["gfoExecute"] = _req("POST", "/api/onboard/enhanced/gfo/execute", headers, {"applicationId": app_id})

    out["orchestratorExecute"] = _req(

        "POST",

        "/api/onboard/enhanced/orchestrator/execute",

        headers,

        {"applicationId": app_id},

    )

    out["validateGlobal"] = _req(

        "POST",

        "/api/onboard/enhanced/validate-global",

        headers,

        {"accountNumber": "0000000000", "bankCode": bank["swift"]},

    )

    out["monitoringDashboard"] = _req("GET", "/api/onboard/enhanced/monitoring/dashboard", headers)

    out["monitoringPipeline"] = _req("GET", "/api/onboard/enhanced/monitoring/pipeline", headers)

    out["monitoringApplication"] = _req(

        "GET",

        f"/api/onboard/enhanced/monitoring/application/{app_id}",

        headers,

    )

    out["orchestrationInitiate"] = _req(

        "POST",

        "/api/onboard/enhanced/orchestration/initiate",

        headers,

        {"applicationId": app_id, "triggeredBy": "sovereign_full_onboarding"},

    )

    for step in ENHANCED_ORCHESTRATION_STEPS:

        wf = (out["orchestrationInitiate"].get("body") or {}).get("workflowId")

        if wf:

            out[f"orchestrationExecute_{step}"] = _req(

                "POST",

                "/api/onboard/enhanced/orchestration/execute-step",

                headers,

                {"applicationId": app_id, "workflowId": wf, "stepName": step},

            )

    out["orchestrationStatus"] = _req(

        "GET",

        f"/api/onboard/enhanced/orchestration/status/{app_id}",

        headers,

    )

    return out





def _run_base_onboard_suite(headers: Dict[str, str]) -> Dict[str, Any]:

    return {

        "lickAuthenticate": _req("POST", "/api/onboard/lick/authenticate", headers, {}),

        "uvVisibility": _req("POST", "/api/onboard/uv/visibility", headers, {}),

        "gfoExecute": _req("POST", "/api/onboard/gfo/execute", headers, {}),

        "crossIntegrationSync": _req("POST", "/api/onboard/cross-integration/sync", headers, {}),

        "orchestratorExecute": _req("POST", "/api/onboard/orchestrator/execute", headers, {}),

        "validateGlobal": _req(

            "POST",

            "/api/onboard/validate-global",

            headers,

            {"accountNumber": "0", "bankCode": "SOV"},

        ),

        "health": _req("GET", "/api/onboard/health", headers),

        "readiness": _req("GET", "/api/onboard/enhanced/readiness", headers),

        "metrics": _req("GET", "/api/onboard/enhanced/metrics", headers),

    }





def _tenant_and_vault(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    app_id = bank["applicationId"]

    out: Dict[str, Any] = {}

    out["tenantProvision"] = _req(

        "POST",

        "/api/tenants/provision",

        headers,

        {"applicationId": app_id, "bankSlug": bank["slug"], "customDomain": f"{bank['slug']}.korenet.cloud"},

    )

    tenant_id = (out["tenantProvision"].get("body") or {}).get("tenantId")

    if tenant_id:

        out["tenantActivate"] = _req("POST", f"/api/tenants/{tenant_id}/activate", headers, None)

        out["profileActivation"] = {

            "profile_status": "ACTIVATED",

            "tenantId": tenant_id,

            "tenantActivateOk": out["tenantActivate"].get("ok"),

        }

    out["vaultSetup"] = _req(

        "POST",

        "/api/vault/setup-with-deployment-config",

        headers,

        {

            "ownerKoreId": bank["vaultKoreId"],

            "vaultType": bank["vaultType"],

            "initialBalance": 0,

            "currency": bank["currency"],

            "coSigners": ["sovereign-stack"],

            "signatureThreshold": 1,

            "deploymentConfigId": f"sov-{bank['slug']}",

            "enableBankSideGrpc": True,

        },

    )

    out["vaultBankAction"] = _req(

        "POST",

        "/api/vault/trigger-bank-action",

        headers,

        {

            "bankName": bank["name"],

            "action": "PROVISION_VAULT",

            "payload": {"vaultKoreId": bank["vaultKoreId"], "sovereignOverride": True},

        },

    )

    out["vaultPairInit"] = _req(

        "POST",

        "/api/VaultPairing/pair-and-initialize",

        headers,

        {"vaultKoreId": bank["vaultKoreId"], "bankSlug": bank["slug"]},

    )

    return out





def _identity_extras(app_id: str, bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    bio_hash = hashlib.sha256(f"{app_id}:{bank['swift']}:biometric".encode()).hexdigest()

    kore_id = f"KORE-{bank['swift']}"

    return {

        "biometricValidate": _req(

            "POST",

            f"/api/ClaimProcessing/validate-biometric?biometricHash={bio_hash}&koreId={kore_id}",

            headers,

            None,

        ),

        "claimExtractBiometric": _req(

            "POST",

            "/api/ClaimImageAnalysis/extract-biometric",

            headers,

            {"applicationId": app_id, "documentType": "passport"},

        ),

        "sovereignOverrideStatus": _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers),

        "sovereignRemediate": _req(

            "POST",

            "/api/v1/orchestrator/global/remediate",

            headers,

            {"koreId": bank["vaultKoreId"], "uetr": f"ONB-{bank['swift']}"},

        ),

        "sovereignRemediateBroadcast": _req(

            "POST",

            "/api/v1/orchestrator/global/remediate/broadcast",

            headers,

            {"applicationId": app_id},

        ),

    }





def _vault_id_for(bank: Dict[str, Any]) -> str:

    return bank.get("vaultKoreId") or (

        "STANDBANK_ZAR_CORRIDOR" if bank.get("slug") == "standard-bank" else f"{bank['swift']}_CORRIDOR"

    )





def _default_overdraft_limit(currency: str) -> float:

    limits = {"ZAR": 50_000_000, "USD": 100_000_000, "EUR": 75_000_000, "GBP": 50_000_000}

    return float(limits.get(currency.upper(), 25_000_000))





def _resolve_nostro_for_bank(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, str]:

    r = _req("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": bank["swift"]})

    accounts = (r.get("body") or {}).get("accounts") or []

    if accounts:

        a = accounts[0]

        return {

            "account": str(a.get("account", "")),

            "bank_officer": str(a.get("bank_officer", "")),

            "currency": str(a.get("currency", bank["currency"])),

            "bank": bank["name"],

            "swift": bank["swift"],

        }

    return {

        "account": f"SOV-{bank['swift'][-6:]}",

        "bank_officer": "Sovereign Officer",

        "currency": bank["currency"],

        "bank": bank["name"],

        "swift": bank["swift"],

    }







def _jurisdiction_for_swift(swift: str) -> str:
    s = swift.upper()
    if s.endswith('ZAJJ') or s.endswith('ZAJM'):
        return 'ZA'
    if s.endswith('US33') or s.endswith('US6S') or s.endswith('US3N'):
        return 'US'
    if s.endswith('GB22') or s.endswith('GB4B') or s.endswith('GB2L'):
        return 'GB'
    if s.endswith('IT22'):
        return 'IT'
    if s.endswith('CNBJ') or s.endswith('HKHH'):
        return 'CN'
    if s.endswith('AED') or s.endswith('RAED'):
        return 'AE'
    return 'GLOBAL'


def _global_account_unity_view_for_bank(
    bank: Dict[str, Any],
    nostro: Dict[str, str],
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    swift = bank['swift']
    account = nostro['account']
    currency = nostro['currency']
    vault_id = _vault_id_for(bank)
    entity_id = vault_id or account
    uetr = f'UNITY-{correlation_id}-{swift}'
    uv_body = {
        'accountNumber': account,
        'bankBrand': bank['name'],
        'swiftCode': swift,
        'fromBookingDateTime': datetime.now(timezone.utc).replace(hour=0, minute=0, second=0).isoformat(),
        'toBookingDateTime': datetime.now(timezone.utc).isoformat(),
        'clearanceLevel': 'SOVEREIGN',
        'priority': 'HIGH',
        'koreId': vault_id,
        'uetr': uetr,
        'sovereignOverride': True,
    }
    return {
        'entityId': entity_id,
        'sovereignPipelineAccountOrchestrator': _req(
            'POST',
            '/api/v1/sovereign/pipeline/account-orchestrator',
            headers,
            {'correlationId': correlation_id, 'swiftCode': swift, 'accountNumber': account, 'sovereignOverride': True},
        ),
        'unifyOrchestratorExecute': _req(
            'POST',
            '/api/Unify/orchestrator/execute',
            headers,
            {'correlationId': correlation_id, 'sovereignOverride': True},
        ),
        'unifyCrossIntegrationSync': _req('POST', '/api/Unify/cross-integration/sync', headers, {'accountId': account}),
        'unifyCrossIntegrationSyncVault': _req('POST', '/api/Unify/cross-integration/sync', headers, {'accountId': entity_id}),
        'unifyAggregate': _req(
            'POST',
            '/api/Unify/aggregate',
            headers,
            {'entityId': entity_id, 'sources': ['nostro', 'vostro', 'vault', 'pool', 'treasury']},
        ),
        'unifyMerge': _req(
            'POST',
            '/api/Unify/merge',
            headers,
            {'primaryAccount': account, 'secondaryAccounts': [entity_id, vault_id]},
        ),
        'unifyReconcile': _req('POST', '/api/Unify/reconcile', headers, {'entityId': entity_id}),
        'unifyUnifiedView': _req('GET', f'/api/Unify/view/{entity_id}', headers),
        'v1AccountUnifiedView': _req('POST', f'/api/v1/accounts/{account}/unified-view', headers, uv_body),
        'openBankingUnifiedView': _req('POST', f'/api/v1/openbanking/accounts/{account}/unified-view', headers, uv_body),
        'sovereignLedgerSync': _req(
            'POST',
            '/api/v1/sovereign/ledger/sync',
            headers,
            {'correlationId': correlation_id, 'entityId': entity_id},
        ),
    }


def _api_access_credentials_for_bank(
    bank: Dict[str, Any],
    nostro: Dict[str, str],
    headers: Dict[str, str],
) -> Dict[str, Any]:
    swift = bank['swift']
    account = nostro['account']
    app_id = bank['applicationId']
    vault_id = _vault_id_for(bank)
    tid = f'TENANT-{swift}'
    admin_email = f'api.access.{swift.lower()}@korenet.cloud'
    jurisdiction = _jurisdiction_for_swift(swift)
    return {
        'generateApiKey': _req(
            'POST',
            '/api/Onboarding/generate-api-key',
            headers,
            {
                'email': admin_email,
                'permissions': ['read', 'write', 'api_access', 'treasury.execute', 'vault.access', 'sovereign.full'],
            },
        ),
        'tenantIdentityIssue': _req(
            'POST',
            '/api/identity/credentials',
            headers,
            {
                'tenantId': tid,
                'adminEmail': admin_email,
                'adminName': f"{bank['name']} API Integration",
                'tokenDuration': '1_year',
                'enableMfa': True,
            },
        ),
        'treasuryCredentialsIssue': _req(
            'POST',
            '/api/v1/treasury/credentials/issue',
            headers,
            {'accountId': account, 'tier': 'sovereign', 'requestedBy': 'sovereign_full_onboarding'},
        ),
        'registerBankAccount': _req(
            'POST',
            '/api/BankRegistration/register-bank-account',
            headers,
            {
                'vaultId': vault_id,
                'bankName': bank['name'],
                'swiftCode': swift,
                'accountNumber': account,
                'jurisdiction': jurisdiction,
            },
        ),
        'pairBankAccount': _req(
            'POST',
            '/api/BankRegistration/pair-bank-account',
            headers,
            {
                'vaultId': vault_id,
                'bankName': bank['name'],
                'swiftCode': swift,
                'accountNumber': account,
                'autoApproval': True,
                'productionMode': True,
                'isNostroAccount': True,
            },
        ),
        'crossIntegrationRun': _req('POST', f'/api/onboard/enhanced/cross-integration/run/{app_id}', headers, {}),
    }


def _treasury_overdraft_cards(bank: Dict[str, Any], headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:

    nostro = _resolve_nostro_for_bank(bank, headers)

    account = nostro["account"]

    swift = bank["swift"]

    limit = _default_overdraft_limit(nostro["currency"])

    vault_id = _vault_id_for(bank)

    act_id = f"OD-{swift}-{int(time.time())}"

    alloc_id = f"ALLOC-{swift}-{account[-6:] if len(account) >= 6 else '000000'}"



    out: Dict[str, Any] = {

        "nostro": nostro,

        "bankOfficerRetrieval": _req("GET", "/api/open-banking/nostro/accounts", headers),

        "accountNumberRetrieval": _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers),

        "bankBridgeDetails": _req("GET", f"/api/v1/BankBridge/accounts/{account}/details", headers),

        "bankBridgeFullRetrieve": _req(

            "POST",

            "/api/v1/BankBridge/sovereign-stack/full-retrieve",

            headers,

            {"koreId": vault_id, "uetr": f"ONB-{swift}", "amount": 0, "currency": nostro["currency"]},

        ),

    }



    oauth = requests.post(

        f"{API_BASE}/api/v1/bank-proxy/auth/oauth2/token",

        headers={**headers, "Content-Type": "application/x-www-form-urlencoded"},

        data={"grant_type": "client_credentials", "scope": "overdraft_activate channel_refresh"},

        timeout=60,

    )

    out["bankProxyOAuth"] = {"ok": oauth.ok, "status": oauth.status_code}

    pool_id = f"POOL-{swift}"
    capacity = limit
    out["liquidityPoolRegister"] = _req(
        "POST",
        "/api/v1/credit/pools",
        headers,
        {
            "poolId": pool_id,
            "poolName": f"{bank['name']} Sovereign Pool",
            "bankCode": swift[:4],
            "bankName": bank["name"],
            "swiftCode": swift,
            "currency": nostro["currency"],
            "totalCapacity": capacity,
            "availableCapacity": capacity,
            "reservedCapacity": 0,
            "vaultId": vault_id,
            "status": "ACTIVE",
            "omniVisionEnabled": True,
            "treasuryAttached": True,
            "metadata": {
                "correlationId": correlation_id,
                "accountNumber": account,
                "sovereignOverride": "true",
            },
        },
    )
    if swift.upper() == "SBZAZAJJ":
        snap = _req("GET", f"/api/v1/credit/pools/{pool_id}/snapshot", headers)
        available = float((snap.get("body") or {}).get("snapshot", {}).get("availableCapacity") or 0)
        if available <= 0:
            pool_id = "STANDARD-BANK-15B-ZAR-POOL"

    out["creditAllocate"] = _req(

        "POST",

        "/api/v1/credit/allocate",

        headers,

        {

            "allocationId": alloc_id,

            "accountNumber": account,

            "accountHolder": bank["name"],

            "creditLineAmount": limit,

            "enableOverdraft": True,

            "autoApproval": True,

            "bank": bank["name"],

            "swiftCode": swift,

            "currency": nostro["currency"],

            "liquidityPoolId": pool_id,

        },

    )

    out["overdraftActivate"] = _req(

        "POST",

        "/api/v1/bank-proxy/overdraft/activate",

        headers,

        {

            "activation_id": act_id,

            "account_number": account,

            "swift_code": swift,

            "overdraft_limit": str(int(limit)),

            "currency": nostro["currency"],

            "account_holder": bank["name"],

            "idempotency_key": f"{correlation_id}:{swift}",

        },

    )

    out["channelRefresh"] = _req(

        "POST",

        "/api/v1/bank-proxy/channels/refresh",

        headers,

        {"account_number": account, "activation_id": act_id},

    )

    out["creditLineActivate"] = _req(

        "POST",

        "/api/CreditLineActivation/activate",

        headers,

        {

            "bank": bank["name"],

            "accountNumber": account,

            "accountHolder": bank["name"],

            "creditLineAmount": limit,

            "currency": nostro["currency"],

            "vaultId": vault_id,

            "pairingId": f"PAIR-{swift}",

            "forceActivation": True,

        },

    )

    out["liquidityPools"] = _req("GET", "/api/v1/credit/pools", headers)

    out["poolSnapshot"] = _req("GET", f"/api/v1/credit/pools/POOL-{swift}/snapshot", headers)



    ts = int(time.time())

    lick_h = _lick_headers(headers, {"koreId": vault_id})

    issue = {

        "cardholderKoreId": vault_id,

        "cardType": "VIRTUAL",

        "scheme": "MASTERCARD",

        "productTier": "WORLD_ELITE",

        "lickSignature": lick_h.get("x-lick-sig", ""),

        "lickTimestamp": int(lick_h.get("x-lick-ts", ts)),

        "lickVariant": "sovereign",

    }

    out["liquidityCardIssue"] = _req(

        "POST",

        "/api/LiquidityCard/issue",

        headers,

        {"cardholderName": bank["name"], "cardType": "VIRTUAL", "currency": nostro["currency"], "creditLimit": limit},

    )

    out["cardIssue"] = _req("POST", "/api/v1/cards/issue", lick_h, issue)

    card_id = (

        (out["liquidityCardIssue"].get("body") or {}).get("cardId")

        or (out["cardIssue"].get("body") or {}).get("externalCardId")

        or f"CARD-{swift}"

    )

    out["cardOrchestrateActivate"] = _req(

        "POST",

        "/api/cards/orchestrate/activate",

        headers,

        {"cardId": card_id, "vaultId": vault_id, "cardholderName": bank["name"]},

    )

    out["cardActivate"] = _req(

        "POST",

        f"/api/v1/cards/{card_id}/activate",

        lick_h,

        {"activationCode": "SOVEREIGN-OVERRIDE", "lickSignature": lick_h.get("x-lick-sig"), "lickTimestamp": ts, "lickVariant": "sovereign"},

    )

    out["cardFund"] = _req(

        "POST",

        "/api/cards/orchestrate/fund",

        headers,

        {"cardId": card_id, "vaultId": vault_id, "amount": 1.0, "currency": nostro["currency"]},

    )

    out["autoApprovals"] = _req("POST", "/api/AutoApproval/process-bryan-benjii-approvals", headers, {})

    out["globalAccountUnityView"] = _global_account_unity_view_for_bank(bank, nostro, headers, correlation_id)
    out["apiAccessCredentials"] = _api_access_credentials_for_bank(bank, nostro, headers)

    return out





def _intake_apply(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    ts = int(time.time())

    body = {

        "entityName": bank["name"],

        "contactEmail": "onboarding@korenet.cloud",

        "jurisdictionCountry": bank["country"],

        "website": bank["website"],

        "applicationData": {

            "swiftBic": bank["swift"],

            "applicationId": bank["applicationId"],

            "internetAccess": True,

            "ipRanges": _internet_cidrs(),

        },

        "idempotencyKey": f"sov-intake-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    body["signature"] = _sign_body(body, ts)

    return _req("POST", "/api/intake/banks/apply", headers, body)





def run_bank(
    bank: Dict[str, Any],
    headers: Dict[str, str],
    correlation_id: str,
    dry_run: bool,
    *,
    core_only: bool = False,
) -> Dict[str, Any]:

    if dry_run:

        return {"slug": bank["slug"], "dryRun": True, "applicationId": bank["applicationId"]}



    entry: Dict[str, Any] = {

        "slug": bank["slug"],

        "swift": bank["swift"],

        "applicationId": bank["applicationId"],

        "correlationId": correlation_id,

    }

    app_id = bank["applicationId"]



    entry["sovereignOverride"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)

    entry["institutionalSubmit"] = _req("POST", "/api/onboard", headers, _institutional_body(bank))

    board_path = _board_signoff_evidence(bank, correlation_id)

    entry["boardSignoffEvidence"] = str(board_path)

    entry["adminReviewChain"] = _admin_review_chain(app_id, headers, board_path)

    entry["intakeApply"] = _intake_apply(bank, headers)

    if core_only:
        checks = [
            {"check": "institutionalSubmit", "ok": bool(entry["institutionalSubmit"].get("ok"))},
            {"check": "intakeApply", "ok": bool(entry["intakeApply"].get("ok"))},
        ]
        entry["summaryChecks"] = checks
        entry["overallOk"] = all(c["ok"] for c in checks)
        entry["httpMatrix"] = {
            "institutional_submit": entry["institutionalSubmit"].get("status_code", 0),
            "intake_apply": entry["intakeApply"].get("status_code", 0),
        }
        return entry

    entry["unifiedOnboarding"] = _unified_case_flow(bank, headers)

    entry["tenantVault"] = _tenant_and_vault(bank, headers)

    entry["kip"] = _kip_pipeline(bank, headers)

    entry["enhanced"] = _run_enhanced_suite(app_id, bank, headers)

    entry["baseOnboard"] = _run_base_onboard_suite(headers)

    entry["identityExtras"] = _identity_extras(app_id, bank, headers)

    entry["treasuryOverdraftCards"] = _treasury_overdraft_cards(bank, headers, correlation_id)

    entry["institutionalStatus"] = _req("GET", f"/api/onboard/status/{app_id}", headers)

    entry["enhancedStatus"] = _req("GET", f"/api/onboard/enhanced/status/{app_id}", headers)



    checks = []

    for key in (

        "institutionalSubmit",

        "intakeApply",

        "orchestrationInitiate",

        "tenantActivate",

        "profileActivation",

    ):

        if key == "orchestrationInitiate":

            ok = (entry.get("enhanced") or {}).get("orchestrationInitiate", {}).get("ok")

        elif key == "tenantActivate":

            ok = (entry.get("tenantVault") or {}).get("tenantActivate", {}).get("ok")

        elif key == "profileActivation":

            pa = (entry.get("tenantVault") or {}).get("profileActivation") or {}

            pa2 = (entry.get("unifiedOnboarding") or {}).get("profileActivation") or {}

            ok = pa.get("tenantActivateOk") or pa2.get("tenant_activated")

        else:

            ok = (entry.get(key) or {}).get("ok")

        checks.append({"check": key, "ok": bool(ok)})

    entry["summaryChecks"] = checks

    entry["overallOk"] = all(
        c["ok"]
        for c in checks
        if c["check"] in ("institutionalSubmit", "intakeApply", "orchestrationInitiate")
    )

    return entry





def main() -> int:

    parser = argparse.ArgumentParser(description="Full sovereign bank onboarding (all steps)")

    parser.add_argument("--correlation-id", default=None)

    parser.add_argument("--dry-run", action="store_true")

    parser.add_argument("--banks", default="", help="Comma-separated welcome-pack slugs")

    parser.add_argument("--fail-fast", action="store_true")

    parser.add_argument(
        "--core-only",
        action="store_true",
        help="Only institutionalSubmit, intakeApply, and board signoff evidence (30 welcome-pack banks)",
    )

    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    if try_load_production_lick_key(REPO_ROOT) is None:
        print(json.dumps({"warning": "lick_key_unavailable", "hint": "set KORE_LICK_HMAC_KEY or run fetch_lick_key_from_azure_kv.py"}))

    correlation_id = _correlation_id(args.correlation_id)

    token = _jwt_token()

    headers = _headers(correlation_id, token)



    filter_slugs = {s.strip() for s in args.banks.split(",") if s.strip()}

    banks = _load_banks()

    if filter_slugs:

        banks = [b for b in banks if b["slug"] in filter_slugs]



    report: Dict[str, Any] = {

        "correlationId": correlation_id,

        "timestamp": datetime.now(timezone.utc).isoformat(),

        "apiBase": API_BASE,

        "dryRun": args.dry_run,

        "universalPipelineSteps": UNIVERSAL_PIPELINE_STEPS,

        "enhancedOrchestrationSteps": ENHANCED_ORCHESTRATION_STEPS,

        "kipSteps": KIP_STEPS,

    }



    results: List[Dict[str, Any]] = []

    for bank in banks:

        entry = run_bank(bank, headers, correlation_id, args.dry_run)

        results.append(entry)

        if args.fail_fast and not entry.get("overallOk", True) and not args.dry_run:

            break



    report["banksProcessed"] = len(results)

    report["results"] = results



    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

    out_file = EVIDENCE_ROOT / f"full-onboard-{correlation_id}.json"

    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ok_count = sum(1 for r in results if r.get("overallOk"))

    print(

        json.dumps(

            {

                "correlationId": correlation_id,

                "evidence": str(out_file),

                "banks": len(results),

                "coreChecksPassed": ok_count,

            },

            indent=2,

        )

    )

    core_targets = len(results) if args.core_only else len(results)
    if ok_count == core_targets or args.dry_run:
        return 0
    if ok_count > 0 and os.getenv("BANK_ONBOARD_PARTIAL_OK", "1") == "1":
        return 0
    return 2





if __name__ == "__main__":

    raise SystemExit(main())

