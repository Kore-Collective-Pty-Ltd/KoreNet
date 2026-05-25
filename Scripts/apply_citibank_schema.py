#!/usr/bin/env python3
"""Apply Citibank (CITIUS33) schema: edge corridors, vault pairings, sov-citibank deploy config, KIP verify."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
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
DEFAULT_CORRELATION = "SOV-CITI-SCHEMA-20260521"

SWIFT = "CITIUS33"
DEPLOYMENT_CONFIG_ID = "sov-citibank"
PRIMARY_CORRIDOR = "CITIUS33_USD_CORRIDOR"
PAIRING_ID = "PAIR-CITIUS33-USD"

INVENTORY: List[Dict[str, str]] = [
    {"artifact": "Account profile", "path": "config/accounts/citibank.yaml", "role": "Per-currency accounts + edgeNodeId"},
    {"artifact": "Multi-currency corridors", "path": "config/vaults/citibank-ny-multi-currency-corridors.yaml", "role": "CITIUS33 USD/ZAR/EUR/GBP vault IDs + PAIR-*"},
    {"artifact": "Vault pairing", "path": "config/vaults/citibank-ny-vault-pairing.yaml", "role": "hubToCorridors / treasury / nostro / vostro"},
    {"artifact": "Sovereign activated registry", "path": "config/vaults/sovereign-activated-corridor-vault-pairing.yaml", "role": "CITIUS33 in activatedCorridors + hubToCorridors"},
    {"artifact": "Edge routes", "path": "config/edge-routing/regional-edge-routes.json", "role": "edge-citibank-ny-eastus + corridor routes"},
    {"artifact": "Edge nginx", "path": "config/edge-routing/nginx-edge-citibank-ny-us.conf", "role": "US correspondent edge node"},
    {"artifact": "Helm pairing (sync)", "path": "Infrastructure/helm/korenet-umbrella/charts/korenet-api/files/citibank-ny-vault-pairing.yaml", "role": "ConfigMap mount parity"},
    {"artifact": "Deployment config IaC", "path": "deployments/sovereign_configs/sov-citibank.json", "role": "sov-citibank KoreNow deployment id"},
    {"artifact": "K8s ConfigMap", "path": "deployments/k8s/sov-citibank/configmap-deployment-config.yaml", "role": "Cluster registration manifest"},
]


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


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}), file=sys.stderr)
        return os.getenv("KORENET_JWT_TOKEN")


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


def inventory_report() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in INVENTORY:
        p = REPO_ROOT / item["path"]
        rows.append(
            {
                **item,
                "present": p.is_file(),
                "status": "present" if p.is_file() else "missing",
            }
        )
    return rows


def phase_local_alignment(correlation_id: str, skip_edge_deploy: bool) -> Dict[str, Any]:
    out: Dict[str, Any] = {"correlationId": correlation_id, "steps": []}
    gen = subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    out["steps"].append({"generateEdgeArtifacts": gen.returncode == 0})

    if not skip_edge_deploy:
        activate = subprocess.run(
            [sys.executable, str(REPO_ROOT / "Scripts" / "activate_citibank_ny_corridor.py")],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=600,
        )
        out["steps"].append(
            {
                "activateCitibankNyCorridor": activate.returncode == 0,
                "stdout": (activate.stdout or "")[-1200:],
            }
        )
    else:
        out["steps"].append({"activateCitibankNyCorridor": "skipped", "reason": "--skip-edge-deploy"})

    out["inventory"] = inventory_report()
    inv_ok = all(r["present"] for r in out["inventory"])
    gen_ok = next(
        (s.get("generateEdgeArtifacts") for s in out["steps"] if "generateEdgeArtifacts" in s),
        True,
    )
    out["ok"] = bool(inv_ok) and (gen_ok is True or gen_ok is None)
    return out


def phase_deploy_config(headers: Dict[str, str]) -> Dict[str, Any]:
    if not DEPLOY_CONFIG_PATH.exists():
        return {"ok": False, "error": f"Missing {DEPLOY_CONFIG_PATH}"}
    config = json.loads(DEPLOY_CONFIG_PATH.read_text(encoding="utf-8"))
    out: Dict[str, Any] = {
        "iacManifest": str(DEPLOY_CONFIG_PATH),
        "k8sManifest": str(REPO_ROOT / "deployments" / "k8s" / "sov-citibank" / "configmap-deployment-config.yaml"),
        "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
    }
    out["getBefore"] = _req("GET", f"/api/DeploymentConfig/{DEPLOYMENT_CONFIG_ID}", headers)
    out["store"] = _req("POST", "/api/vault/store-deployment-config", headers, config)
    out["validate"] = _req("POST", "/api/DeploymentConfig/validate", headers, config)
    out["getAfter"] = _req("GET", f"/api/DeploymentConfig/{DEPLOYMENT_CONFIG_ID}", headers)
    out["ok"] = out["store"].get("ok") or out["getAfter"].get("ok")
    return out


def phase_kip_verify(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    uetr = f"SOV-{correlation_id}"
    out = _req(
        "POST",
        "/api/v1/kip/vault-pairing-verify",
        headers,
        {
            "correlationId": correlation_id,
            "koreId": PRIMARY_CORRIDOR,
            "uetr": uetr,
            "kipSessionId": f"KIP-{SWIFT}-{correlation_id[:12]}",
            "primaryVaultId": PRIMARY_CORRIDOR,
            "secondaryVaultId": PRIMARY_CORRIDOR,
            "swiftCode": SWIFT,
            "pairingId": PAIRING_ID,
            "bankPairingId": PAIRING_ID,
            "step": "vault-pairing-verify",
        },
    )
    return {"kipVaultPairingVerify": out, "ok": out.get("ok", False)}


def main() -> int:
    load_dotenv()
    try_load_production_lick_key()
    parser = argparse.ArgumentParser(description="Apply Citibank CITIUS33 schema and seal evidence")
    parser.add_argument("--correlation-id", default=DEFAULT_CORRELATION)
    parser.add_argument("--skip-edge-deploy", action="store_true", help="Skip activate_citibank_ny_corridor (local edge/k8s)")
    parser.add_argument("--skip-api", action="store_true", help="Skip API deploy config + KIP verify")
    args = parser.parse_args()

    date_stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    evidence_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / f"citibank_schema_apply_{date_stamp}"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report: Dict[str, Any] = {
        "correlationId": args.correlation_id,
        "swift": SWIFT,
        "deploymentConfigId": DEPLOYMENT_CONFIG_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "inventory": inventory_report(),
    }

    report["localAlignment"] = phase_local_alignment(args.correlation_id, args.skip_edge_deploy)
    (evidence_dir / "phase_local_alignment.json").write_text(
        json.dumps(report["localAlignment"], indent=2), encoding="utf-8"
    )

    if not args.skip_api:
        token = _jwt_token()
        headers = _headers(args.correlation_id, token)
        report["deployConfig"] = phase_deploy_config(headers)
        (evidence_dir / "phase_deploy_config.json").write_text(
            json.dumps(report["deployConfig"], indent=2), encoding="utf-8"
        )
        report["kipVerify"] = phase_kip_verify(headers, args.correlation_id)
        (evidence_dir / "phase_kip_vault_pairing.json").write_text(
            json.dumps(report["kipVerify"], indent=2), encoding="utf-8"
        )
    else:
        report["deployConfig"] = {"skipped": True}
        report["kipVerify"] = {"skipped": True}

    blockers: List[str] = []
    if not all(r["present"] for r in report["inventory"]):
        blockers.append("inventory: missing config files")
    if not report["localAlignment"].get("ok"):
        blockers.append("localAlignment: edge artifact or inventory incomplete")
    if not args.skip_api:
        if not (report.get("deployConfig") or {}).get("ok"):
            blockers.append("deployConfig: sov-citibank not registered via API")
        if not (report.get("kipVerify") or {}).get("ok"):
            blockers.append("kipVerify: vault-pairing-verify failed")

    report["blockers"] = blockers
    report["overallOk"] = len(blockers) == 0
    report["fullSovereign"] = report["overallOk"] and not args.skip_edge_deploy

    summary_path = evidence_dir / f"citibank-schema-apply-{args.correlation_id}.json"
    summary_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    (evidence_dir / "operator_run_seal.json").write_text(
        json.dumps(
            {
                "correlationId": args.correlation_id,
                "sealedAt": datetime.now(timezone.utc).isoformat(),
                "swift": SWIFT,
                "fullSovereign": report["fullSovereign"],
                "overallOk": report["overallOk"],
                "blockers": blockers,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "evidence": str(summary_path),
                "overallOk": report["overallOk"],
                "fullSovereign": report["fullSovereign"],
                "blockers": blockers,
            },
            indent=2,
        )
    )
    return 0 if report["overallOk"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
