#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.
# Triple Seven Capital LLC - Bank of America BOFAUS3N account onboarding initiation.
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "triple_seven_bofa_onboarding"

SWIFT = "BOFAUS3N"
CORRIDOR = "BOFAUS3N_CORRIDOR"
APP_ID = "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN"
ENTITY_NAME = "Triple Seven Capital LLC"
ENTITY_REG = "2026/002000235"
EIN = "42-3047815"
ACCOUNT_NUMBER = "325219189099"
ROUTING = "026009593"
TREASURY_ACCOUNT_ID = f"SOV-BOFAUS3N-{ACCOUNT_NUMBER}"

ORCHESTRATION_STEPS = [
    "uv_verification",
    "lick_signing",
    "cross_integration",
    "credential_provisioning",
    "rails_sync",
    "activation",
]


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"TRIPLE7-BOFA-{uuid.uuid4().hex[:12].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}), file=sys.stderr)
        return os.getenv("KORENET_JWT_TOKEN")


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


def _req(method: str, path: str, headers: Dict[str, str], body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = apply_lick_headers(headers, body or {})
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        else:
            resp = requests.post(url, headers=signed, json=body or {}, timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _institutional_body() -> Dict[str, Any]:
    return {
        "applicationId": APP_ID,
        "institutionName": ENTITY_NAME,
        "institutionType": "corporate_treasury",
        "swiftBic": SWIFT,
        "legalEntityIdentifier": f"LEI-{SWIFT}-TRIPLE7",
        "registrationNumber": ENTITY_REG,
        "jurisdictionCountry": "US",
        "headquartersAddress": "18306 Driftwood Drive, East Lake Tapps, WA 98391, USA",
        "website": "https://bank-of-america.bank.korenet.cloud",
        "railsCapabilities": {
            "swift": True,
            "fedwire": True,
            "ach": True,
            "blockchain": False,
            "realTimeGross": True,
            "supportedCurrencies": ["USD"],
        },
        "contactMatrix": {
            "primaryContactName": "Robert Terhune III",
            "primaryContactEmail": "rob@equityassetsintl.com",
            "primaryContactPhone": "2064235401",
            "complianceOfficerName": "Bryan Wayne Maiden",
            "complianceOfficerEmail": "bryan@korecollective.co.za",
            "technicalContactName": "Bryan Wayne Maiden",
            "technicalContactEmail": "bryan@korecollective.co.za",
        },
        "complianceStack": {
            "kycAml": False,
            "fatfCompliant": False,
            "baselIii": False,
            "pciDss": False,
            "gdpr": False,
        },
        "requestedModules": [
            "treasury",
            "open_banking",
            "cashpro",
            "connector_enhanced",
            "vault_pairing",
        ],
        "submittedByName": "Bryan Wayne Maiden",
        "submittedByEmail": "bryan@korecollective.co.za",
        "idempotencyKey": f"triple-seven-bofa-init-{ENTITY_REG}",
        "timestamp": int(time.time()),
        "signature": "sovereign-override-initiation",
        "accountNumber": ACCOUNT_NUMBER,
        "routingNumber": ROUTING,
        "ein": EIN,
        "accountOpener": "Robert Terhune III",
        "beneficialOwner": "Bryan Wayne Maiden",
        "institutionContext": "bofa_triple_seven_capital",
    }


def _intake_body() -> Dict[str, Any]:
    return {
        "entityName": ENTITY_NAME,
        "contactEmail": "rob@equityassetsintl.com",
        "jurisdictionCountry": "US",
        "website": "https://bank-of-america.bank.korenet.cloud",
        "applicationData": {
            "swiftBic": SWIFT,
            "applicationId": APP_ID,
            "accountNumber": ACCOUNT_NUMBER,
            "routingNumber": ROUTING,
            "entityRegistration": ENTITY_REG,
            "ein": EIN,
            "treasuryAccountId": TREASURY_ACCOUNT_ID,
            "corridorVaultId": CORRIDOR,
            "institutionContext": "bofa_triple_seven_capital",
            "internetAccess": True,
            "openBankingApi": True,
            "connectorEnhanced": True,
        },
        "idempotencyKey": f"sov-intake-triple-seven-{SWIFT}",
        "timestamp": int(time.time()),
        "signature": "sovereign-override-initiation",
    }


def _bank_reg_body(vault_id: str) -> Dict[str, Any]:
    return {
        "vaultId": vault_id,
        "bankName": "Bank of America N.A.",
        "swiftCode": SWIFT,
        "bic": SWIFT,
        "accountNumber": ACCOUNT_NUMBER,
        "branchCode": ROUTING,
        "accountHolder": ENTITY_NAME,
        "jurisdiction": "USA",
        "entityRegistration": ENTITY_REG,
        "accountType": "TREASURY_OPERATIONAL",
        "currency": "USD",
        "treasuryAccountId": TREASURY_ACCOUNT_ID,
        "institutionContext": "bofa_triple_seven_capital",
    }


def _pair_body(vault_id: str) -> Dict[str, Any]:
    return {
        "vaultId": vault_id,
        "bankName": "Bank of America N.A.",
        "swiftCode": SWIFT,
        "accountNumber": ACCOUNT_NUMBER,
        "branchCode": ROUTING,
        "accountHolder": ENTITY_NAME,
        "iban": "",
        "authorizedSigners": ["Robert Terhune III", "Bryan Wayne Maiden"],
        "jurisdiction": "USA",
        "autoApproval": True,
        "productionMode": True,
        "isNostroAccount": False,
        "isTreasuryOperational": True,
        "treasuryAccountId": TREASURY_ACCOUNT_ID,
        "escrowEnabled": True,
        "ledgerSyncEnabled": True,
        "stpEnabled": True,
        "entityRegistration": ENTITY_REG,
    }


def _orch_body(correlation_id: str) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "entityId": CORRIDOR,
        "koreId": CORRIDOR,
        "uetr": f"TRIPLE7-BOFA-{correlation_id}",
        "applicationId": APP_ID,
        "bankApplicationId": APP_ID,
        "swiftCode": SWIFT,
        "bic": SWIFT,
        "accountNumber": ACCOUNT_NUMBER,
        "routingNumber": ROUTING,
        "treasuryAccountId": TREASURY_ACCOUNT_ID,
        "entityName": ENTITY_NAME,
        "entityRegistration": ENTITY_REG,
        "institutionContext": "bofa_triple_seven_capital",
        "sovereignStackOverride": True,
        "vaultPairing": {
            "corridorVaultId": CORRIDOR,
            "pairingConfigPath": "config/vaults/triple-seven-bofa-treasury-pairing.yaml",
        },
    }


def run_onboarding(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "entity": ENTITY_NAME,
        "swift": SWIFT,
        "accountNumber": ACCOUNT_NUMBER,
        "treasuryAccountId": TREASURY_ACCOUNT_ID,
        "corridorId": CORRIDOR,
        "applicationId": APP_ID,
        "correlationId": correlation_id,
        "initiatedAt": datetime.now(timezone.utc).isoformat(),
    }

    entry["institutionalSubmit"] = _req("POST", "/api/onboard", headers, _institutional_body())
    entry["intakeApply"] = _req("POST", "/api/intake/banks/apply", headers, _intake_body())

    entry["orchestrationInitiate"] = _req(
        "POST",
        "/api/onboard/enhanced/orchestration/initiate",
        headers,
        {"applicationId": APP_ID, "triggeredBy": "triple_seven_capital_bofa_onboarding"},
    )
    wf = (entry["orchestrationInitiate"].get("body") or {}).get("workflowId") or (
        entry["orchestrationInitiate"].get("body") or {}
    ).get("workflow_id")

    step_results: List[Dict[str, Any]] = []
    if wf:
        for step in ORCHESTRATION_STEPS:
            step_results.append(
                _req(
                    "POST",
                    "/api/onboard/enhanced/orchestration/execute-step",
                    headers,
                    {"applicationId": APP_ID, "workflowId": wf, "stepName": step},
                )
            )
        entry["orchestrationAdvance"] = _req(
            "POST",
            "/api/onboard/enhanced/orchestration/advance",
            headers,
            {"applicationId": APP_ID, "workflowId": wf},
        )
    entry["orchestrationSteps"] = step_results

    orch = _orch_body(correlation_id)
    entry["sovereignProvision"] = _req(
        "POST", "/api/v1/sovereign/stack/provision/global", headers, orch
    )
    entry["sovereignOrchestrate"] = _req(
        "POST", "/api/v1/sovereign/stack/orchestrate-all", headers, orch
    )

    reg = _bank_reg_body(CORRIDOR)
    entry["bankRegRegister"] = _req(
        "POST", "/api/v1/sovereign/stack/bank-registration/register", headers, reg
    )
    if not entry["bankRegRegister"].get("ok"):
        entry["bankRegRegisterFallback"] = _req(
            "POST", "/api/BankRegistration/register-bank-account", headers, reg
        )

    pair = _pair_body(CORRIDOR)
    entry["bankRegPair"] = _req(
        "POST", "/api/v1/sovereign/stack/bank-registration/pair", headers, pair
    )
    if not entry["bankRegPair"].get("ok"):
        entry["bankRegPairFallback"] = _req(
            "POST", "/api/BankRegistration/pair-bank-account", headers, pair
        )

    entry["treasuryLink"] = _req(
        "POST",
        "/api/v1/admin/treasury/link-account",
        headers,
        {
            "accountId": TREASURY_ACCOUNT_ID,
            "accountNumber": ACCOUNT_NUMBER,
            "bankName": "Bank of America N.A.",
            "swiftCode": SWIFT,
            "routingNumber": ROUTING,
            "accountHolder": ENTITY_NAME,
            "vaultId": CORRIDOR,
            "accountType": "TREASURY_OPERATIONAL",
            "currency": "USD",
            "entityRegistration": ENTITY_REG,
            "institutionContext": "bofa_triple_seven_capital",
        },
    )

    entry["openBankingSync"] = _req(
        "POST",
        "/api/open-banking/sync/accounts",
        headers,
        {"bankSwift": SWIFT, "accountNumber": ACCOUNT_NUMBER, "entityName": ENTITY_NAME},
    )
    entry["openBankingInstitution"] = _req(
        "GET", f"/api/v1/open-banking/institution/{SWIFT}/accounts", headers
    )
    entry["vaultPairing"] = _req(
        "POST",
        "/api/VaultPairing/pair-and-initialize",
        headers,
        {
            "vaultId": CORRIDOR,
            "bankName": "Bank of America N.A.",
            "swiftCode": SWIFT,
            "routingNumber": ROUTING,
            "accountNumber": ACCOUNT_NUMBER,
            "entityName": ENTITY_NAME,
            "accountType": "TREASURY_OPERATIONAL",
            "isPrimaryFundingSource": True,
            "treasuryAccountId": TREASURY_ACCOUNT_ID,
            "authorizedSigners": ["Robert Terhune III", "Bryan Wayne Maiden"],
            "jurisdiction": "USA",
            "ledgerSyncEnabled": True,
            "productionMode": True,
        },
    )

    entry["enhancedStatus"] = _req("GET", f"/api/onboard/enhanced/orchestration/status/{APP_ID}", headers)
    entry["institutionalStatus"] = _req("GET", f"/api/onboard/status/{APP_ID}", headers)

    checks = [
        ("institutionalSubmit", entry["institutionalSubmit"].get("ok")),
        ("intakeApply", entry["intakeApply"].get("ok")),
        ("orchestrationInitiate", entry["orchestrationInitiate"].get("ok")),
        ("bankRegPair", entry["bankRegPair"].get("ok") or (entry.get("bankRegPairFallback") or {}).get("ok")),
        ("openBankingSync", entry["openBankingSync"].get("ok")),
        ("vaultPairing", entry["vaultPairing"].get("ok")),
    ]
    entry["summaryChecks"] = [{"check": k, "ok": bool(v)} for k, v in checks]
    entry["overallOk"] = all(v for _, v in checks)
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Triple Seven Capital BoA account onboarding initiation")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    correlation_id = _correlation_id(args.correlation_id)
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = _jwt_token()
    headers = _headers(correlation_id, token)

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dryRun": True,
                    "applicationId": APP_ID,
                    "accountNumber": ACCOUNT_NUMBER,
                    "treasuryAccountId": TREASURY_ACCOUNT_ID,
                    "correlationId": correlation_id,
                },
                indent=2,
            )
        )
        return 0

    result = run_onboarding(headers, correlation_id)
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    out_path = EVIDENCE_ROOT / f"triple-seven-bofa-{correlation_id}.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    print(
        json.dumps(
            {
                "evidence": str(out_path),
                "overallOk": result.get("overallOk"),
                "summaryChecks": result.get("summaryChecks"),
            },
            indent=2,
        )
    )
    return 0 if result.get("overallOk") else 1


if __name__ == "__main__":
    raise SystemExit(main())
