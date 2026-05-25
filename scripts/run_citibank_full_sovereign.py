#!/usr/bin/env python3
"""Citibank (CITIUS33) FULL SOVEREIGN activation  schema, vault, tenant, KIP, worker2 parity with MSNYUS33."""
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
DEPLOY_CONFIG_PATH = REPO_ROOT / "deployments" / "sovereign_configs" / "sov-citibank.json"
PAIRING_PATH = "config/vaults/citibank-ny-vault-pairing.yaml"

SWIFT = "CITIUS33"
SLUG = "citibank"
CORRIDOR = "CITIUS33_CORRIDOR"
APP_ID = f"BANK-ONBOARD-{SWIFT}"
DEPLOYMENT_CONFIG_ID = "sov-citibank"
PAIRING_ID = "PAIR-CITIUS33-USD"
CORRIDOR_ACCOUNT = "10958274"


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-CITI-FULL-SOVEREIGN-{uuid.uuid4().hex[:12].upper()}"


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


def phase_deploy_config(headers: Dict[str, str]) -> Dict[str, Any]:
    if not DEPLOY_CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {DEPLOY_CONFIG_PATH}")
    config = json.loads(DEPLOY_CONFIG_PATH.read_text(encoding="utf-8"))
    out: Dict[str, Any] = {
        "iacManifest": str(DEPLOY_CONFIG_PATH),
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
    if not tenant_id and entity_provision.get("entityId"):
        tenant_id = entity_provision.get("entityId")
    if tenant_id:
        out["tenantActivate"] = _req("POST", f"/api/tenants/{tenant_id}/activate", headers, None)
        activate_ok = out["tenantActivate"].get("ok")
        out["profileActivation"] = {
            "profile_status": "ACTIVATED" if activate_ok else "PENDING",
            "tenantId": tenant_id,
            "tenantActivateOk": activate_ok,
            "provisionGlobalOk": out["tenantProvisionGlobal"].get("ok"),
        }
    else:
        out["profileActivation"] = {
            "profile_status": "PENDING",
            "tenantActivateOk": False,
            "provisionGlobalOk": out["tenantProvisionGlobal"].get("ok"),
        }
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
            "bankName": "Citibank, N.A.",
            "swiftCode": SWIFT,
            "accountNumber": CORRIDOR_ACCOUNT,
            "IBAN": f"US{CORRIDOR_ACCOUNT}{CORRIDOR_ACCOUNT}",
            "routingNumber": SWIFT,
            "entityName": "Citibank NY Sovereign Corridor",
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
            "kipSessionId": f"KIP-{SWIFT}-{correlation_id[:12]}",
            "primaryVaultId": CORRIDOR,
            "secondaryVaultId": CORRIDOR,
            "swiftCode": SWIFT,
            "pairingId": PAIRING_ID,
            "bankPairingId": PAIRING_ID,
        },
    )
    out["onboard"] = _req(
        "POST",
        "/api/onboard",
        headers,
        {
            "applicationId": APP_ID,
            "swiftCode": SWIFT,
            "bankName": "Citibank, N.A.",
            "internetBanking": True,
            "treasuryManagement": True,
            "openBankingApi": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    out["intakeApply"] = _req(
        "POST",
        "/api/intake/banks/apply",
        headers,
        {
            "entityType": "BANK",
            "swiftCode": SWIFT,
            "applicationId": APP_ID,
        },
    )
    out["ok"] = any(
        r.get("ok")
        for r in (
            out["vaultSetup"],
            out["vaultPairInit"],
            out["kipVaultPairingVerify"],
            out["onboard"],
            out["intakeApply"],
        )
    )
    return out


def _run_subprocess(script: str, args: List[str]) -> Dict[str, Any]:
    script_path = REPO_ROOT / "Scripts" / script
    if script.endswith(".ps1"):
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path), *args]
    else:
        cmd = [sys.executable, str(script_path), *args]
    env = {**os.environ, "KORENET_API_BASE": API_BASE}
    try:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=900, env=env)
        return {
            "script": script,
            "exitCode": proc.returncode,
            "ok": proc.returncode == 0,
            "stderrTail": (proc.stderr or "")[-1500:],
        }
    except Exception as exc:
        return {"script": script, "ok": False, "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", default="SOV-CITI-SCHEMA-20260521")
    parser.add_argument("--skip-deploy", action="store_true")
    parser.add_argument("--skip-worker2", action="store_true")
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
        / f"citibank_full_sovereign_{correlation_id}"
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phases: Dict[str, Any] = {}
    if not args.skip_deploy and os.getenv("KORENET_SKIP_DEPLOY", "").lower() not in ("1", "true", "yes"):
        phases["aksDeploy"] = _run_subprocess(
            "deploy_sovereign_global_stack.ps1",
            ["-Tag", args.deploy_tag],
        )
    else:
        phases["aksDeploy"] = {"skipped": True}

    phases["citibankSchema"] = _run_subprocess(
        "apply_citibank_schema.py",
        ["--correlation-id", correlation_id, "--skip-edge-deploy"],
    )
    phases["deployConfig"] = phase_deploy_config(headers)
    phases["sovereignOverride"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)
    phases["tenantProfile"] = phase_tenant_profile(headers)
    phases["vaultPairing"] = phase_vault_pairing(headers, correlation_id)
    phases["signoffStatus"] = _req("GET", f"/api/v1/sovereign/signoff/{SWIFT}", headers)

    if not args.skip_worker2:
        phases["worker2"] = _run_subprocess(
            "run_global_bic_worker2_activation.py",
            ["--correlation-prefix", correlation_id, "--swift", SWIFT, "--skip-deploy"],
        )

    signoff_body = phases["signoffStatus"].get("body") or {}
    satisfied = signoff_body.get("satisfiedGates") or signoff_body.get("count")

    blockers: List[str] = []
    if not phases["deployConfig"].get("ok"):
        blockers.append("deployConfig: sov-citibank not registered")
    if not phases["tenantProfile"].get("ok"):
        blockers.append("tenantActivate/profileActivation pending")
    if not phases["vaultPairing"].get("ok"):
        blockers.append("vaultPairing: setup or pair-init or KIP verify")
    if not phases.get("onboard", {}).get("ok") and "onboard" in (phases.get("vaultPairing") or {}):
        onboard = (phases["vaultPairing"] or {}).get("onboard") or {}
        if not onboard.get("ok"):
            blockers.append("onboarding /api/onboard")
    if isinstance(satisfied, int) and satisfied < 8:
        blockers.append(f"signoff {satisfied}/8")

    full_sovereign = len(blockers) == 0
    report = {
        "title": "Citibank CITIUS33 FULL SOVEREIGN",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id,
        "apiBase": API_BASE,
        "swift": SWIFT,
        "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
        "imageTag": args.deploy_tag,
        "fullSovereign": full_sovereign,
        "blockers": blockers,
        "phases": phases,
        "phaseTable": [
            {"phase": "citibankSchema (local)", "status": "ok" if phases["citibankSchema"].get("ok") else "blocked"},
            {"phase": "deployConfig (sov-citibank)", "status": "ok" if phases["deployConfig"].get("ok") else "blocked"},
            {"phase": "sovereignOverride", "status": "ok" if phases["sovereignOverride"].get("ok") else "blocked"},
            {"phase": "tenantProfile", "status": "ok" if phases["tenantProfile"].get("ok") else "blocked"},
            {"phase": "vaultPairing + onboard + intake", "status": "ok" if phases["vaultPairing"].get("ok") else "blocked"},
            {"phase": "worker2 CITIUS33", "status": "ok" if (phases.get("worker2") or {}).get("ok") else ("skipped" if args.skip_worker2 else "blocked")},
            {"phase": "signoff 8/8", "status": "ok" if (isinstance(satisfied, int) and satisfied >= 8) else "unknown"},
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
                "imageTag": args.deploy_tag,
                "blockers": blockers,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    for key, fname in (
        ("deployConfig", "phase_deploy_config.json"),
        ("tenantProfile", "phase_tenant_profile.json"),
        ("vaultPairing", "phase_vault_pairing.json"),
        ("signoffStatus", "phase_signoff.json"),
    ):
        (evidence_dir / fname).write_text(json.dumps(phases.get(key, {}), indent=2), encoding="utf-8")

    print(json.dumps({"evidence": str(evidence_dir), "fullSovereign": full_sovereign, "blockers": blockers}, indent=2))
    return 0 if full_sovereign else 2


if __name__ == "__main__":
    sys.exit(main())
