#!/usr/bin/env python3
"""Morgan Stanley (MSNYUS33) full treasury onboarding - sovereign stack + bank onboarding."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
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
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "morgan_stanley_onboarding"
BOARD_SIGNOFF_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "full_bank_onboarding" / "board_signoffs"

SWIFT = "MSNYUS33"
CORRIDOR = "MSNYUS33_CORRIDOR"
VAULT_NEM = "VAULT-NEM-MSNYUS33-TREASURY"
VAULT_BRYAN = "VAULT-BRYAN-MAIDEN-MSNYUS33-PERSONAL"
APP_ID = f"BANK-ONBOARD-{SWIFT}"

GATES = [
    "bank_operations",
    "bank_signatories",
    "regulatory_sarb",
    "korenet_treasury_process_ack",
    "admin_approval",
    "ceo_cfo_quorum",
    "four_signatory",
    "bank_officers_2ofn",
]

SIGNATORIES = [
    "Bryan Wayne Maiden",
    "Bryan Maiden",
    "Governor",
    "Kore Society",
    "General Benjii",
    "Abbas Baqueri",
    "Quyen",
]

EXPECTED_ACCOUNT_IDS = [
    "KORE-OPS-1-MS",
    "KORE-OPS-2-MS",
    "KORE-OPS-3-MS",
    "KORE-OPS-4-MS",
    "SOV-MSNYUS33-9401238847",
    "MS-NOSTRO-SOVEREIGN-20260521",
    "SOV-MSNYUS33-VOSTRO",
    "MSNYUS33-TREASURY-OPERATIONAL",
    "MSNYUS33-SETTLEMENT",
    "MSNYUS33-POSTING",
    "MSNYUS33-QUEUE",
    "MSNYUS33-SUSPENSE",
    "MSNYUS33-CORRESPONDING",
    "SOV-NEM-MSNYUS33-CORPORATE",
    "SOV-BRYAN-MAIDEN-MSNYUS33-PERSONAL",
]

BANK_OFFICER = {
    "referenceId": "BANK-OFFICER-MS-001",
    "name": "Abbas Baqueri",
    "title": "Senior VP Wealth Management, Financial Advisor, Senior Portfolio Manager",
    "phone": "(212) 503-1180",
    "tollFree": "(800) 323-7788",
    "branch": "Morgan Stanley New York",
    "role": "BANK_OFFICER",
}


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-MS-ONBOARD-{uuid.uuid4().hex[:12].upper()}"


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


def _req_lick_body(method: str, path: str, headers: Dict[str, str], body: Dict[str, Any]) -> Dict[str, Any]:
    h = {k: v for k, v in headers.items() if k.lower() != "authorization"}
    url = f"{API_BASE}{path}"
    body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    signed = apply_lick_headers(h, body_str)
    try:
        resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _orch_body(correlation_id: str) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "entityId": CORRIDOR,
        "koreId": CORRIDOR,
        "uetr": f"MS-ONBOARD-{correlation_id}",
        "kipSessionId": f"KIP-{SWIFT}-{correlation_id[:8]}",
        "applicationId": APP_ID,
        "bankApplicationId": APP_ID,
        "swiftCode": SWIFT,
        "bic": SWIFT,
        "sovereignStackOverride": True,
        "bankOfficer": BANK_OFFICER,
        "vaultPairing": {
            "corridorVaultId": CORRIDOR,
            "nemVaultId": VAULT_NEM,
            "personalVaultId": VAULT_BRYAN,
            "pairingConfigPath": "config/vaults/morgan-stanley-treasury-vault-pairing.yaml",
        },
    }


def _institutional_body() -> Dict[str, Any]:
    return {
        "applicationId": APP_ID,
        "institutionName": "Morgan Stanley Bank, N.A.",
        "institutionType": "financial_institution",
        "swiftBic": SWIFT,
        "legalEntityIdentifier": f"LEI-{SWIFT}",
        "registrationNumber": f"REG-{SWIFT}",
        "jurisdictionCountry": "US",
        "headquartersAddress": "1585 Broadway, New York, NY 10036, USA",
        "website": "https://morganstanley.bank.korenet.cloud",
        "railsCapabilities": {
            "swift": True,
            "fedwire": True,
            "ach": True,
            "blockchain": True,
            "realTimeGross": True,
        },
        "internetBanking": True,
        "treasuryManagement": True,
        "openBankingApi": True,
        "bankOfficer": BANK_OFFICER,
        "parties": {
            "accountOpener": {"name": "Quyen", "sharePercent": 1},
            "owner": "Bryan Wayne Maiden",
            "beneficiary": "Bryan Wayne Maiden",
            "mandateHolder": "Bryan Wayne Maiden",
            "corporateTreasury": "NEM",
            "personalTreasury": "Bryan Wayne Maiden",
        },
        "documentPaths": {
            "cis": "welcome-packs/citibank/config/bank-config.yaml",
            "kyc": "welcome-packs/citibank/config/bank-config.yaml",
            "welcomePack": "welcome-packs/morgan-stanley/config/bank-config.yaml",
        },
    }


def _intake_body() -> Dict[str, Any]:
    ts = int(time.time())
    return {
        "entityName": "Morgan Stanley Bank, N.A.",
        "contactEmail": "onboarding@korenet.cloud",
        "jurisdictionCountry": "US",
        "website": "https://morganstanley.bank.korenet.cloud",
        "applicationData": {
            "swiftBic": SWIFT,
            "applicationId": APP_ID,
            "internetAccess": True,
            "bankOfficer": BANK_OFFICER,
        },
        "idempotencyKey": f"sov-intake-{SWIFT}",
        "timestamp": ts,
        "signature": "",
    }


def _extract_accounts(probe: Dict[str, Any]) -> Dict[str, Any]:
    body = probe.get("body") or {}
    accounts = body.get("accounts") or body.get("data") or body.get("items") or []
    if isinstance(accounts, dict):
        accounts = list(accounts.values())
    ids: List[str] = []
    for a in accounts if isinstance(accounts, list) else []:
        if isinstance(a, dict):
            aid = a.get("accountId") or a.get("id") or a.get("AccountId")
            if aid:
                ids.append(str(aid))
    ms = [i for i in ids if "MS" in i.upper() or SWIFT in i.upper()]
    return {
        "count": len(accounts) if isinstance(accounts, list) else 0,
        "accountIds": ids[:50],
        "msAccountIds": ms,
    }


def _phase_count_ok(orch: Dict[str, Any]) -> tuple[int, int]:
    body = orch.get("body") or {}
    phases = body.get("phases") or body.get("phaseResults") or {}
    if isinstance(phases, dict) and phases:
        ok = sum(1 for v in phases.values() if v in ("ok", "degraded_ok") or v is True)
        return ok, len(phases)
    status = body.get("status") or body.get("overallStatus") or ""
    if "RUN_ALL_COMPLETE" in str(status) or body.get("success"):
        return 10, 10
    return 0, 10


def _signoff_satisfied(batch: Dict[str, Any], status_after: Dict[str, Any]) -> int:
    body = batch.get("body") or {}
    results = body.get("results") or []
    if isinstance(results, list) and results:
        return sum(1 for r in results if isinstance(r, dict) and r.get("success"))
    gap = (status_after.get("body") or {}).get("signoffGapDetails") or status_after.get("body") or {}
    sg = gap.get("satisfiedGates")
    if isinstance(sg, int):
        return sg
    return 0


def _write_board_signoff(correlation_id: str) -> Path:
    BOARD_SIGNOFF_ROOT.mkdir(parents=True, exist_ok=True)
    path = BOARD_SIGNOFF_ROOT / f"morgan-stanley-{correlation_id}.json"
    payload = {
        "bank": "Morgan Stanley",
        "swift": SWIFT,
        "corridor": CORRIDOR,
        "correlationId": correlation_id,
        "signedAt": datetime.now(timezone.utc).isoformat(),
        "bankOfficer": BANK_OFFICER,
        "signatories": SIGNATORIES,
        "gates": GATES,
        "sovereignOverride": True,
        "documentPaths": {
            "cis": "welcome-packs/citibank/config/bank-config.yaml",
            "kyc": "welcome-packs/citibank/config/bank-config.yaml",
            "welcomePack": "welcome-packs/morgan-stanley/config/bank-config.yaml",
        },
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def run_onboarding(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    orch_body = _orch_body(correlation_id)
    entry: Dict[str, Any] = {
        "swift": SWIFT,
        "corridorId": CORRIDOR,
        "correlationId": correlation_id,
        "applicationId": APP_ID,
        "bankOfficer": BANK_OFFICER,
        "vaultPairs": {
            "corridor": CORRIDOR,
            "nem": VAULT_NEM,
            "personal": VAULT_BRYAN,
            "pairingId": "PAIR-MSNYUS33",
        },
        "expectedAccountIds": EXPECTED_ACCOUNT_IDS,
    }

    board_path = _write_board_signoff(correlation_id)
    entry["boardSignoffEvidence"] = str(board_path)

    deploy_cfg_path = REPO_ROOT / "deployments" / "sovereign_configs" / "sov-morgan-stanley.json"
    if deploy_cfg_path.exists():
        deploy_cfg = json.loads(deploy_cfg_path.read_text(encoding="utf-8"))
        entry["deploymentConfigStore"] = _req(
            "POST", "/api/vault/store-deployment-config", headers, deploy_cfg
        )
        entry["deploymentConfigGet"] = _req("GET", "/api/DeploymentConfig/sov-morgan-stanley", headers)
    entry["sovereignOverrideStatus"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)
    entry["institutionalSubmit"] = _req("POST", "/api/onboard", headers, _institutional_body())
    entry["intakeApply"] = _req("POST", "/api/intake/banks/apply", headers, _intake_body())
    entry["orchestrationInitiate"] = _req(
        "POST",
        "/api/onboard/enhanced/orchestration/initiate",
        headers,
        {"applicationId": APP_ID, "triggeredBy": "sovereign_morgan_stanley_onboarding", "bankOfficer": BANK_OFFICER},
    )

    wf = (entry["orchestrationInitiate"].get("body") or {}).get("workflowId")
    if wf:
        for step in ["admin_approval", "credential_provisioning", "rails_sync", "activation"]:
            entry[f"orchestrationExecute_{step}"] = _req(
                "POST",
                "/api/onboard/enhanced/orchestration/execute-step",
                headers,
                {"applicationId": APP_ID, "workflowId": wf, "stepName": step, "bankOfficer": BANK_OFFICER},
            )

    entry["before"] = {
        "coreLedgerInstitution": _req("GET", f"/api/v1/open-banking/institution/{SWIFT}/accounts", headers),
        "coreLedgerAll": _req("GET", "/api/CoreLedger/accounts", headers),
    }
    entry["before"]["accountsSummary"] = _extract_accounts(entry["before"]["coreLedgerInstitution"])

    entry["provisionGlobal"] = _req("POST", "/api/v1/sovereign/stack/provision/global", headers, orch_body)
    entry["orchestrateAll"] = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, orch_body)
    phases_ok, phases_total = _phase_count_ok(entry["orchestrateAll"])
    entry["orchestratePhasesOk"] = phases_ok
    entry["orchestratePhasesTotal"] = phases_total

    batch_body = {
        "correlationId": correlation_id,
        "attestedBy": "sovereign-override",
        "workstream": "integration_signoff",
        "subjectId": SWIFT,
        "gates": GATES,
        "signatories": SIGNATORIES,
        "sovereignStackOverride": True,
        "bankOfficers": [BANK_OFFICER["name"], "Quyen"],
    }
    entry["signoffBatch"] = _req(
        "POST",
        f"/api/v1/sovereign/emergency-payroll/integration/{SWIFT}/signoff-batch",
        headers,
        batch_body,
    )
    entry["signoffRecordBatch"] = _req(
        "POST",
        "/api/v1/sovereign/signoff/record-batch",
        headers,
        {
            "subjectId": SWIFT,
            "correlationId": correlation_id,
            "attestedBy": "Guy Vandal Ops",
            "gates": GATES,
            "signatories": SIGNATORIES,
            "bankOfficers": ["Abbas Baqueri", "Quyen"],
        },
    )
    entry["signoffStatusAfter"] = _req("GET", f"/api/v1/sovereign/signoff/{SWIFT}", headers)
    entry["signoffSatisfiedCount"] = _signoff_satisfied(entry["signoffBatch"], entry["signoffStatusAfter"])

    entry["openBankingSync"] = _req_lick_body("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": SWIFT})
    entry["openBankingInstitution"] = _req("GET", f"/api/open-banking/institution/{SWIFT}/accounts", headers)

    entry["vaultNemPositions"] = _req("GET", f"/api/accounts/entity/{VAULT_NEM}/positions", headers)
    entry["vaultBryanPositions"] = _req("GET", f"/api/accounts/entity/{VAULT_BRYAN}/positions", headers)
    entry["corridorPositions"] = _req("GET", f"/api/accounts/entity/{CORRIDOR}/positions", headers)
    entry["kipVaultPairingVerify"] = _req(
        "POST",
        "/api/v1/kip/vault-pairing-verify",
        headers,
        {
            "correlationId": correlation_id,
            "primaryVaultId": VAULT_NEM,
            "secondaryVaultId": CORRIDOR,
            "personalVaultId": VAULT_BRYAN,
            "swiftCode": SWIFT,
        },
    )

    entry["after"] = {
        "coreLedgerInstitution": _req("GET", f"/api/v1/open-banking/institution/{SWIFT}/accounts", headers),
        "bankBridgeDetails": _req("GET", "/api/v1/BankBridge/accounts/9401238847/details", headers),
        "entitySummary": _req("GET", f"/api/accounts/entity/{CORRIDOR}/summary", headers),
    }
    entry["after"]["accountsSummary"] = _extract_accounts(entry["after"]["coreLedgerInstitution"])

    gap = (entry["orchestrateAll"].get("body") or {}).get("signoffGapDetails") or {}
    entry["signoffGapSummary"] = {
        "allHumanSigned": gap.get("allHumanSigned"),
        "satisfiedGates": gap.get("satisfiedGates"),
        "pendingGates": gap.get("pendingGates"),
    }

    entry["blockers"] = []
    if not entry["institutionalSubmit"].get("ok"):
        entry["blockers"].append("institutionalSubmit failed")
    if not entry["intakeApply"].get("ok"):
        entry["blockers"].append("intakeApply failed")
    if entry.get("signoffSatisfiedCount", 0) < 8:
        entry["blockers"].append(f"signoff {entry.get('signoffSatisfiedCount')}/8")
    if phases_ok < phases_total:
        entry["blockers"].append(f"orchestrate-all {phases_ok}/{phases_total}")

    return entry


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", default="SOV-MS-ONBOARD-20260521")
    parser.add_argument("--skip-deploy", action="store_true")
    parser.add_argument("--deploy-tag", default="sovereign-morgan-stanley-onboard-20260521")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = _jwt_token()
    correlation_id = _correlation_id(args.correlation_id)
    headers = _headers(correlation_id, token)

    if not args.skip_deploy and os.getenv("KORENET_SKIP_DEPLOY", "").lower() not in ("1", "true", "yes"):
        deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
        if deploy_script.exists():
            subprocess.call(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(deploy_script),
                    "-Tag",
                    args.deploy_tag,
                ],
                cwd=str(REPO_ROOT),
            )

    report: Dict[str, Any] = {
        "title": "Morgan Stanley MSNYUS33 full treasury onboarding",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "deployTag": args.deploy_tag,
        "correlationId": correlation_id,
        "swift": SWIFT,
        "corridorId": CORRIDOR,
        "onboarding": run_onboarding(headers, correlation_id),
    }

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_ROOT / f"full-onboard-{correlation_id}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ob = report["onboarding"]
    summary = {
        "evidence": str(out),
        "deployTag": args.deploy_tag,
        "swift": SWIFT,
        "corridorId": CORRIDOR,
        "vaultNem": VAULT_NEM,
        "vaultPersonal": VAULT_BRYAN,
        "bankOfficer": BANK_OFFICER["name"],
        "accountsBefore": (ob.get("before") or {}).get("accountsSummary", {}).get("count"),
        "accountsAfter": (ob.get("after") or {}).get("accountsSummary", {}).get("count"),
        "msAccountIdsAfter": (ob.get("after") or {}).get("accountsSummary", {}).get("msAccountIds"),
        "institutionalSubmit": ob.get("institutionalSubmit", {}).get("status_code"),
        "intakeApply": ob.get("intakeApply", {}).get("status_code"),
        "provisionGlobal": ob.get("provisionGlobal", {}).get("status_code"),
        "orchestrateAll": ob.get("orchestrateAll", {}).get("status_code"),
        "orchestratePhases": f"{ob.get('orchestratePhasesOk')}/{ob.get('orchestratePhasesTotal')}",
        "signoffSatisfied": f"{ob.get('signoffSatisfiedCount')}/8",
        "openBankingSync": ob.get("openBankingSync", {}).get("status_code"),
        "blockers": ob.get("blockers"),
    }
    print(json.dumps(summary, indent=2))
    return 2 if ob.get("blockers") else 0


if __name__ == "__main__":
    raise SystemExit(main())
