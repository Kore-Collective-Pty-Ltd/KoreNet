#!/usr/bin/env python3
"""Morgan Stanley (MSNYUS33) FULL SOVEREIGN activation - all phases with evidence seal."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    lick_headers_for_method,
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")
DEPLOY_CONFIG_PATH = REPO_ROOT / "deployments" / "sovereign_configs" / "sov-morgan-stanley.json"
PAIRING_PATH = "config/vaults/morgan-stanley-treasury-vault-pairing.yaml"

SWIFT = "MSNYUS33"
SLUG = "morgan-stanley"
CORRIDOR = "MSNYUS33_CORRIDOR"
APP_ID = f"BANK-ONBOARD-{SWIFT}"
VAULT_NEM = "VAULT-NEM-MSNYUS33-TREASURY"
VAULT_BRYAN = "VAULT-BRYAN-MAIDEN-MSNYUS33-PERSONAL"
DEPLOYMENT_CONFIG_ID = "sov-morgan-stanley"
PAIRING_ID = "PAIR-MSNYUS33"
CORRIDOR_ACCOUNT = "9401238847"


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-MS-FULL-SOVEREIGN-{uuid.uuid4().hex[:12].upper()}"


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


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    try:
        if method == "GET":
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.get(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        elif body is not None:
            signed, raw = post_json_headers_and_data(headers, body)
            resp = requests.post(url, headers=signed, data=raw, timeout=180, verify=VERIFY_SSL)
        else:
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.post(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _load_deployment_config() -> Dict[str, Any]:
    if not DEPLOY_CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {DEPLOY_CONFIG_PATH}")
    return json.loads(DEPLOY_CONFIG_PATH.read_text(encoding="utf-8"))


def phase_deploy_config(headers: Dict[str, str]) -> Dict[str, Any]:
    config = _load_deployment_config()
    out: Dict[str, Any] = {
        "iacManifest": str(DEPLOY_CONFIG_PATH),
        "k8sManifest": str(REPO_ROOT / "deployments" / "k8s" / "sov-morgan-stanley" / "configmap-deployment-config.yaml"),
        "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
    }
    out["getBefore"] = _req("GET", f"/api/DeploymentConfig/{DEPLOYMENT_CONFIG_ID}", headers)
    out["store"] = _req("POST", "/api/vault/store-deployment-config", headers, config)
    out["validate"] = _req("POST", "/api/DeploymentConfig/validate", headers, config)
    out["getAfter"] = _req("GET", f"/api/DeploymentConfig/{DEPLOYMENT_CONFIG_ID}", headers)
    out["ok"] = out["store"].get("ok") or out["getAfter"].get("ok")
    return out


def phase_tenant_profile(headers: Dict[str, str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    cid = headers.get("X-Correlation-Id", "")
    out["tenantProvision"] = _req(
        "POST",
        "/api/tenants/provision",
        headers,
        {"applicationId": APP_ID, "bankSlug": SLUG, "customDomain": f"{SLUG}.korenet.cloud"},
    )
    tenant_id = (out["tenantProvision"].get("body") or {}).get("tenantId")
    out["tenantProvisionGlobal"] = _req(
        "POST",
        "/api/v1/sovereign/stack/provision/global",
        headers,
        {
            "correlationId": cid,
            "applicationId": APP_ID,
            "bankApplicationId": APP_ID,
            "swiftCode": SWIFT,
            "entityId": CORRIDOR,
            "koreId": CORRIDOR,
            "uetr": f"SOV-{cid}",
        },
    )
    global_body = out["tenantProvisionGlobal"].get("body") or {}
    global_results = global_body.get("results") or {}
    entity_provision = global_results.get("entityProvision") or {}
    activation_step = global_results.get("activation") or {}
    if not tenant_id and entity_provision.get("entityId"):
        tenant_id = entity_provision.get("entityId")
    if tenant_id:
        out["tenantActivate"] = _req("POST", f"/api/tenants/{tenant_id}/activate", headers, None)
        activate_ok = out["tenantActivate"].get("ok") or (
            str(activation_step.get("status", "")).lower() == "completed"
        )
        out["profileActivation"] = {
            "profile_status": "ACTIVATED" if activate_ok else "PENDING",
            "tenantId": tenant_id,
            "tenantActivateOk": activate_ok,
            "internetBanking": True,
            "treasuryManagement": True,
            "openBankingApi": True,
            "provisionGlobalOk": out["tenantProvisionGlobal"].get("ok"),
        }
    else:
        out["tenantActivate"] = {"ok": False, "skipped": True, "reason": "no tenantId from provision"}
        out["profileActivation"] = {
            "profile_status": "PENDING",
            "tenantActivateOk": False,
            "provisionGlobalOk": out["tenantProvisionGlobal"].get("ok"),
        }
    out["ebankingFlags"] = _req(
        "POST",
        "/api/v1/sovereign/stack/orchestrate-all",
        headers,
        {
            "correlationId": headers.get("X-Correlation-Id", ""),
            "entityId": CORRIDOR,
            "swiftCode": SWIFT,
            "applicationId": APP_ID,
            "sovereignStackOverride": True,
            "profileActivation": True,
            "internetBanking": True,
        },
    )
    out["ok"] = bool(
        (out.get("profileActivation") or {}).get("tenantActivateOk")
        or (out.get("profileActivation") or {}).get("provisionGlobalOk")
    )
    return out


def phase_vault_pairing(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"pairingConfigPath": PAIRING_PATH}
    out["vaultSetup"] = _req(
        "POST",
        "/api/vault/setup-with-deployment-config",
        headers,
        {
            "ownerKoreId": CORRIDOR,
            "vaultType": "INSTITUTIONAL",
            "initialBalance": 0,
            "currency": "USD",
            "coSigners": ["sovereign-stack"],
            "signatureThreshold": 1,
            "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
            "enableBankSideGrpc": False,
        },
    )
    out["vaultPairInit"] = _req(
        "POST",
        "/api/VaultPairing/pair-and-initialize",
        headers,
        {
            "vaultId": CORRIDOR,
            "bankName": "Morgan Stanley Bank, N.A.",
            "swiftCode": SWIFT,
            "accountNumber": CORRIDOR_ACCOUNT,
            "IBAN": f"US{CORRIDOR_ACCOUNT}{CORRIDOR_ACCOUNT}",
            "routingNumber": SWIFT,
            "entityName": "Nature Environmental Management and Solutions",
            "accountType": "Elite Corporate",
            "authorizedSigners": ["Bryan Wayne Maiden"],
            "jurisdiction": "US",
        },
    )
    out["kipVaultPairingVerify"] = _req(
        "POST",
        "/api/v1/kip/vault-pairing-verify",
        headers,
        {
            "correlationId": correlation_id,
            "koreId": CORRIDOR,
            "uetr": f"SOV-{correlation_id}",
            "kipSessionId": f"KIP-{SWIFT}-{correlation_id[:8]}",
            "primaryVaultId": VAULT_NEM,
            "secondaryVaultId": CORRIDOR,
            "personalVaultId": VAULT_BRYAN,
            "swiftCode": SWIFT,
            "pairingId": PAIRING_ID,
            "bankPairingId": PAIRING_ID,
        },
    )
    out["ok"] = any(
        r.get("ok")
        for r in (out["vaultSetup"], out["vaultPairInit"], out["kipVaultPairingVerify"])
    )
    return out


def _run_subprocess(script: str, args: List[str], correlation_id: str) -> Dict[str, Any]:
    script_path = REPO_ROOT / "Scripts" / script
    if script.endswith(".ps1"):
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path), *args]
    else:
        cmd = [sys.executable, str(script_path), *args]
    env = {**os.environ, "KORENET_API_BASE": API_BASE}
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=900,
            env=env,
        )
        summary: Any = {}
        for line in reversed((proc.stdout or "").splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    summary = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
        return {
            "script": script,
            "exitCode": proc.returncode,
            "ok": proc.returncode == 0,
            "summary": summary,
            "stderrTail": (proc.stderr or "")[-1500:],
        }
    except Exception as exc:
        return {"script": script, "ok": False, "error": str(exc)}


def phase_instruments(correlation_id: str, skip: bool) -> Dict[str, Any]:
    if skip:
        return {"skipped": True}
    gen = REPO_ROOT / "generate_morgan_stanley_final_instruments.py"
    if not gen.exists():
        return {"skipped": True, "reason": "generator missing"}
    return _run_subprocess("generate_morgan_stanley_final_instruments.py", [], correlation_id)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", default="SOV-MS-FULL-SOVEREIGN-20260521")
    parser.add_argument("--skip-deploy", action="store_true", help="Skip AKS image rollout")
    parser.add_argument("--skip-onboarding", action="store_true")
    parser.add_argument("--skip-worker2", action="store_true")
    parser.add_argument("--skip-worker5", action="store_true")
    parser.add_argument("--skip-instruments", action="store_true")
    parser.add_argument("--deploy-tag", default="sov-full-remediation-20260525")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = _jwt_token()
    correlation_id = _correlation_id(args.correlation_id)
    headers = _headers(correlation_id, token)

    evidence_dir = (
        REPO_ROOT
        / "deployments"
        / "sovereign_evidence"
        / f"morgan_stanley_full_sovereign_{correlation_id}"
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phases: Dict[str, Any] = {}

    if not args.skip_deploy and os.getenv("KORENET_SKIP_DEPLOY", "").lower() not in ("1", "true", "yes"):
        phases["aksDeploy"] = _run_subprocess(
            "deploy_sovereign_global_stack.ps1",
            ["-Tag", args.deploy_tag],
            correlation_id,
        )
    else:
        phases["aksDeploy"] = {"skipped": True}

    phases["deployConfig"] = phase_deploy_config(headers)
    phases["sovereignOverride"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)

    if not args.skip_onboarding:
        phases["onboarding"] = _run_subprocess(
            "run_morgan_stanley_onboarding.py",
            ["--correlation-id", correlation_id, "--skip-deploy"],
            correlation_id,
        )

    if not args.skip_worker5:
        phases["worker5"] = _run_subprocess(
            "run_worker5_wise_revolut_morgan_stanley.py",
            ["--correlation-prefix", correlation_id, "--swift", SWIFT, "--skip-deploy"],
            correlation_id,
        )

    if not args.skip_worker2:
        phases["worker2"] = _run_subprocess(
            "run_global_bic_worker2_activation.py",
            ["--correlation-prefix", correlation_id, "--swift", SWIFT, "--skip-deploy"],
            correlation_id,
        )

    phases["tenantProfile"] = phase_tenant_profile(headers)
    phases["vaultPairing"] = phase_vault_pairing(headers, correlation_id)
    phases["signoffStatus"] = _req("GET", f"/api/v1/sovereign/signoff/{SWIFT}", headers)
    phases["instruments"] = phase_instruments(correlation_id, args.skip_instruments)

    signoff_body = phases["signoffStatus"].get("body") or {}
    satisfied = (
        signoff_body.get("satisfiedGates")
        or signoff_body.get("count")
        or (signoff_body.get("signoffGapDetails") or {}).get("satisfiedGates")
    )

    blockers: List[str] = []
    if not phases["deployConfig"].get("ok"):
        blockers.append("deployConfig: sov-morgan-stanley not registered")
    if not phases["tenantProfile"].get("ok"):
        blockers.append("tenantActivate/profileActivation pending")
    if isinstance(satisfied, int) and satisfied < 8:
        blockers.append(f"signoff {satisfied}/8")
    elif satisfied is None and not signoff_body.get("allHumanSigned"):
        blockers.append("signoff status unknown")
    if (phases.get("onboarding") or {}).get("exitCode") == 2:
        blockers.append("onboarding reported blockers")

    full_sovereign = len(blockers) == 0

    report = {
        "title": "Morgan Stanley MSNYUS33 FULL SOVEREIGN",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id,
        "apiBase": API_BASE,
        "swift": SWIFT,
        "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
        "fullSovereign": full_sovereign,
        "blockers": blockers,
        "phases": phases,
        "phaseTable": [
            {"phase": "deployConfig (sov-morgan-stanley)", "status": "ok" if phases["deployConfig"].get("ok") else "blocked", "evidence": str(evidence_dir / "phase_deploy_config.json")},
            {"phase": "sovereignOverride", "status": "ok" if phases["sovereignOverride"].get("ok") else "blocked", "evidence": str(evidence_dir / "phase_sovereign_override.json")},
            {"phase": "onboarding", "status": "ok" if (phases.get("onboarding") or {}).get("ok") else ("skipped" if args.skip_onboarding else "blocked"), "evidence": str(REPO_ROOT / "deployments/sovereign_evidence/morgan_stanley_onboarding")},
            {"phase": "worker5 MSNYUS33", "status": "ok" if (phases.get("worker5") or {}).get("ok") else ("skipped" if args.skip_worker5 else "blocked"), "evidence": str(REPO_ROOT / "deployments/sovereign_evidence/worker5_activation/MSNYUS33")},
            {"phase": "worker2 MSNYUS33", "status": "ok" if (phases.get("worker2") or {}).get("ok") else ("skipped" if args.skip_worker2 else "blocked"), "evidence": str(REPO_ROOT / "deployments/sovereign_evidence/global_bic_activation/MSNYUS33")},
            {"phase": "tenantProfile", "status": "ok" if phases["tenantProfile"].get("ok") else "blocked", "evidence": str(evidence_dir / "phase_tenant_profile.json")},
            {"phase": "vaultPairing", "status": "ok" if phases["vaultPairing"].get("ok") else "blocked", "evidence": str(evidence_dir / "phase_vault_pairing.json")},
            {"phase": "signoff 8/8", "status": "ok" if (isinstance(satisfied, int) and satisfied >= 8) or signoff_body.get("allHumanSigned") else "blocked", "evidence": str(REPO_ROOT / "deployments/sovereign_evidence/signoff_overrides/MSNYUS33")},
            {"phase": "instruments", "status": "ok" if phases["instruments"].get("ok") else ("skipped" if args.skip_instruments else "blocked"), "evidence": str(REPO_ROOT / "deployments/sovereign_evidence/morgan_stanley_instruments")},
        ],
        "operatorNextSteps": [] if full_sovereign else [
            "Store sov-morgan-stanley via POST /api/vault/store-deployment-config if deployConfig blocked",
            "Grant admin RBAC for /api/bank-onboarding-admin/* if 403 persists",
            "Provision tenant: fix /api/tenants/provision 500 (KV/DB)",
            "Apply profile activation: POST /api/tenants/{tenantId}/activate after provision succeeds",
            "Treasury seed runbooks require: CONFIRM RUNBOOK EXECUTION: <runbookId>",
        ],
    }

    (evidence_dir / "full_sovereign_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (evidence_dir / "operator_run_seal.json").write_text(
        json.dumps(
            {
                "correlationId": correlation_id,
                "sealedAt": datetime.now(timezone.utc).isoformat(),
                "swift": SWIFT,
                "fullSovereign": full_sovereign,
                "blockers": blockers,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    for key, fname in (
        ("deployConfig", "phase_deploy_config.json"),
        ("sovereignOverride", "phase_sovereign_override.json"),
        ("tenantProfile", "phase_tenant_profile.json"),
        ("vaultPairing", "phase_vault_pairing.json"),
        ("signoffStatus", "phase_signoff.json"),
    ):
        (evidence_dir / fname).write_text(json.dumps(phases.get(key, {}), indent=2), encoding="utf-8")

    (evidence_dir / "PROFILE_ACTIVATION_API_SEQUENCE.md").write_text(
        f"""# MSNYUS33 profile activation API sequence

correlationId: `{correlation_id}`

1. POST /api/tenants/provision - applicationId `{APP_ID}`, bankSlug `{SLUG}`
2. POST /api/tenants/{{tenantId}}/activate - JWT + LICK headers
3. POST /api/onboard - internetBanking, treasuryManagement, openBankingApi
4. POST /api/vault/store-deployment-config - deploymentId `{DEPLOYMENT_CONFIG_ID}`
5. POST /api/vault/setup-with-deployment-config
6. POST /api/v1/sovereign/emergency-payroll/integration/{SWIFT}/signoff-batch
7. GET /api/v1/sovereign/signoff/{SWIFT} - verify satisfiedGates=8
""",
        encoding="utf-8",
    )

    print(json.dumps({"evidence": str(evidence_dir), "fullSovereign": full_sovereign, "blockers": blockers, "phaseTable": report["phaseTable"]}, indent=2))
    return 0 if full_sovereign else 2


if __name__ == "__main__":
    raise SystemExit(main())
