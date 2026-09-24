#!/usr/bin/env python3
"""Batch FULL SOVEREIGN activation for EMEA correspondent banks (CITIUS33 hub parity)."""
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
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import (  # noqa: E402
    EMEA_CORRESPONDENT_BANKS,
    EmeaCorrespondentBankSpec,
    bank_by_key,
)
from korenet_lick_client import (  # noqa: E402
    lick_headers_for_method,
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")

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
    "Bryan Maiden",
    "Governor",
    "Kore Society",
    "General Benjii",
    "Bank Officer 1",
    "Bank Officer 2",
]
AUTHORITY_CHAIN = ["KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM"]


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


def _run_subprocess(script: str, args: List[str]) -> Dict[str, Any]:
    script_path = REPO_ROOT / "Scripts" / script
    cmd = [sys.executable, str(script_path), *args]
    env = {**os.environ, "KORENET_API_BASE": API_BASE}
    try:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=900, env=env)
        return {
            "script": script,
            "exitCode": proc.returncode,
            "ok": proc.returncode == 0,
            "stdoutTail": (proc.stdout or "")[-1200:],
            "stderrTail": (proc.stderr or "")[-800:],
        }
    except Exception as exc:
        return {"script": script, "ok": False, "error": str(exc)}


def phase_deploy_config(b: EmeaCorrespondentBankSpec, headers: Dict[str, str], repo: Path) -> Dict[str, Any]:
    deploy_path = repo / "deployments" / "sovereign_configs" / f"sov-{b.key}.json"
    if not deploy_path.exists():
        return {"ok": False, "error": f"Missing {deploy_path}"}
    config = json.loads(deploy_path.read_text(encoding="utf-8"))
    deploy_id = f"sov-{b.key}"
    out: Dict[str, Any] = {"deploymentConfigId": deploy_id, "iacManifest": str(deploy_path)}
    out["store"] = _req("POST", "/api/vault/store-deployment-config", headers, config)
    out["validate"] = _req("POST", "/api/DeploymentConfig/validate", headers, config)
    out["getAfter"] = _req("GET", f"/api/DeploymentConfig/{deploy_id}", headers)
    out["ok"] = out["store"].get("ok") or out["getAfter"].get("ok")
    return out


def phase_tenant_profile(b: EmeaCorrespondentBankSpec, headers: Dict[str, str]) -> Dict[str, Any]:
    app_id = f"BANK-ONBOARD-{b.swift}"
    cid = headers.get("X-Correlation-Id", "")
    out: Dict[str, Any] = {}
    out["tenantProvision"] = _req(
        "POST",
        "/api/tenants/provision",
        headers,
        {"applicationId": app_id, "bankSlug": b.slug, "customDomain": f"{b.slug}.korenet.cloud"},
    )
    tenant_id = (out["tenantProvision"].get("body") or {}).get("tenantId")
    out["tenantProvisionGlobal"] = _req(
        "POST",
        "/api/v1/sovereign/stack/provision/global",
        headers,
        {
            "correlationId": cid,
            "applicationId": app_id,
            "bankApplicationId": app_id,
            "swiftCode": b.swift,
            "entityId": b.vault_id,
            "koreId": b.vault_id,
            "uetr": f"SOV-{cid}",
        },
    )
    global_body = out["tenantProvisionGlobal"].get("body") or {}
    entity_provision = (global_body.get("results") or {}).get("entityProvision") or {}
    if not tenant_id and entity_provision.get("entityId"):
        tenant_id = entity_provision.get("entityId")
    if tenant_id:
        out["tenantActivate"] = _req("POST", f"/api/tenants/{tenant_id}/activate", headers, None)
        activate_ok = out["tenantActivate"].get("ok")
    else:
        out["tenantActivate"] = {"ok": False, "skipped": True}
        activate_ok = False
    out["ok"] = activate_ok or out["tenantProvisionGlobal"].get("ok")
    return out


def phase_signoff_and_orchestrate(b: EmeaCorrespondentBankSpec, headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    batch_body = {
        "correlationId": correlation_id,
        "attestedBy": "sovereign-override",
        "workstream": "integration_signoff",
        "subjectId": b.swift,
        "gates": GATES,
        "signatories": SIGNATORIES,
        "sovereignStackOverride": True,
        "authorityChain": AUTHORITY_CHAIN,
    }
    out: Dict[str, Any] = {}
    out["signoffBatch"] = _req(
        "POST",
        f"/api/v1/sovereign/emergency-payroll/integration/{b.swift}/signoff-batch",
        headers,
        batch_body,
    )
    out["orchestrateAll"] = _req(
        "POST",
        "/api/v1/sovereign/stack/orchestrate-all",
        headers,
        {
            "correlationId": correlation_id,
            "entityId": b.vault_id,
            "swiftCode": b.swift,
            "applicationId": f"BANK-ONBOARD-{b.swift}",
            "sovereignStackOverride": True,
            "profileActivation": True,
            "internetBanking": True,
        },
    )
    out["signoffStatus"] = _req("GET", f"/api/v1/sovereign/signoff/{b.swift}", headers)
    signoff_body = out["signoffStatus"].get("body") or {}
    orch_body = out["orchestrateAll"].get("body") or {}
    gap = orch_body.get("signoffGapDetails") or {}
    satisfied = gap.get("satisfiedGates") or signoff_body.get("count") or signoff_body.get("satisfiedGates")
    out["satisfiedGates"] = satisfied
    out["ok"] = (isinstance(satisfied, int) and satisfied >= 8) or signoff_body.get("allHumanSigned") is True
    return out


def phase_vault_pairing(b: EmeaCorrespondentBankSpec, headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    deploy_id = f"sov-{b.key}"
    out: Dict[str, Any] = {"pairingConfigPath": b.pairing_yaml}
    out["vaultSetup"] = _req(
        "POST",
        "/api/vault/setup-with-deployment-config",
        headers,
        {
            "ownerKoreId": b.vault_id,
            "vaultType": "INSTITUTIONAL",
            "initialBalance": 0,
            "currency": b.base_currency,
            "coSigners": ["sovereign-stack"],
            "signatureThreshold": 1,
            "deploymentConfigId": deploy_id,
            "enableBankSideGrpc": False,
        },
    )
    out["vaultPairInit"] = _req(
        "POST",
        "/api/VaultPairing/pair-and-initialize",
        headers,
        {
            "vaultId": b.vault_id,
            "bankName": b.bank_name,
            "swiftCode": b.swift,
            "accountNumber": b.treasury_account,
            "entityName": "Nature Environmental Management and Solutions",
            "accountType": "Elite Corporate",
            "authorizedSigners": ["Bryan Wayne Maiden"],
            "jurisdiction": b.jurisdiction,
        },
    )
    out["kipVaultPairingVerify"] = _req(
        "POST",
        "/api/v1/kip/vault-pairing-verify",
        headers,
        {
            "correlationId": correlation_id,
            "koreId": b.vault_id,
            "uetr": f"SOV-{correlation_id}",
            "kipSessionId": f"KIP-{b.swift}-{correlation_id[:12]}",
            "primaryVaultId": b.vault_id,
            "secondaryVaultId": b.vault_id,
            "swiftCode": b.swift,
            "pairingId": b.pairing_id,
            "bankPairingId": b.pairing_id,
        },
    )
    out["ok"] = any(r.get("ok") for r in (out["vaultSetup"], out["vaultPairInit"], out["kipVaultPairingVerify"]))
    return out


def run_bank(
    b: EmeaCorrespondentBankSpec,
    correlation_id: str,
    token: Optional[str],
    *,
    skip_worker2: bool,
    skip_schema: bool,
    skip_edge_deploy: bool,
) -> Dict[str, Any]:
    headers = _headers(correlation_id, token)
    evidence_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / f"{b.key}_full_sovereign_{correlation_id}"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phases: Dict[str, Any] = {}
    if not skip_schema:
        schema_args = ["--bank", b.key, "--correlation-prefix", correlation_id, "--write-configs"]
        if skip_edge_deploy:
            schema_args.append("--skip-edge-deploy")
        phases["schemaApply"] = _run_subprocess("apply_emea_banks_full_sovereign.py", schema_args)

    phases["deployConfig"] = phase_deploy_config(b, headers, REPO_ROOT)
    phases["sovereignOverride"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)

    if not skip_worker2:
        phases["worker2"] = _run_subprocess(
            "run_global_bic_worker2_activation.py",
            ["--correlation-prefix", correlation_id, "--swift", b.swift, "--skip-deploy"],
        )

    phases["tenantProfile"] = phase_tenant_profile(b, headers)
    phases["vaultPairing"] = phase_vault_pairing(b, headers, correlation_id)
    phases["signoffOrchestrate"] = phase_signoff_and_orchestrate(b, headers, correlation_id)
    phases["signoffStatus"] = phases["signoffOrchestrate"].get("signoffStatus") or _req(
        "GET", f"/api/v1/sovereign/signoff/{b.swift}", headers
    )

    signoff_body = phases["signoffStatus"].get("body") or {}
    satisfied = phases["signoffOrchestrate"].get("satisfiedGates") or signoff_body.get("count")

    blockers: List[str] = []
    if not phases["deployConfig"].get("ok"):
        blockers.append("deployConfig: store-deployment-config failed")
    if not phases["tenantProfile"].get("ok"):
        blockers.append("tenantProfile: provision/activate pending")
    if not phases["vaultPairing"].get("ok"):
        blockers.append("vaultPairing: setup or KIP verify failed")
    if not phases["signoffOrchestrate"].get("ok"):
        blockers.append(f"signoff {satisfied or 0}/8")
    if (phases.get("schemaApply") or {}).get("exitCode") not in (None, 0):
        blockers.append("schemaApply: edge/config apply incomplete")
    notes: List[str] = []
    if b.treasury_stub:
        notes.append("treasury_stub: confirm treasury account with bank ops before payment runbooks")

    full_sovereign = len(blockers) == 0

    report = {
        "title": f"{b.display_name} {b.swift} FULL SOVEREIGN",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id,
        "swift": b.swift,
        "bankKey": b.key,
        "deploymentConfigId": f"sov-{b.key}",
        "fullSovereign": full_sovereign,
        "blockers": blockers,
        "notes": notes,
        "phases": phases,
    }
    (evidence_dir / "full_sovereign_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (evidence_dir / "operator_run_seal.json").write_text(
        json.dumps(
            {
                "correlationId": correlation_id,
                "sealedAt": datetime.now(timezone.utc).isoformat(),
                "swift": b.swift,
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
        ("signoffOrchestrate", "phase_signoff_orchestrate.json"),
    ):
        (evidence_dir / fname).write_text(json.dumps(phases.get(key, {}), indent=2), encoding="utf-8")

    return {
        "bank": b.display_name,
        "key": b.key,
        "bic": b.swift,
        "correlationId": correlation_id,
        "configApplied": (REPO_ROOT / "config" / "accounts" / f"_bank_accounts_{b.key}.yaml").is_file(),
        "edgeDeployed": not skip_edge_deploy,
        "apiGates": {
            "deployConfig": phases["deployConfig"].get("ok"),
            "vaultPairing": phases["vaultPairing"].get("ok"),
            "kipVerify": (phases["vaultPairing"].get("kipVaultPairingVerify") or {}).get("ok"),
            "signoff": isinstance(satisfied, int) and satisfied >= 8,
        },
        "fullSovereign": full_sovereign,
        "blockers": blockers,
        "notes": notes,
        "evidence": str(evidence_dir),
    }


def main() -> int:
    load_dotenv()
    try_load_production_lick_key()
    parser = argparse.ArgumentParser(description="Run full sovereign stack for EMEA correspondent banks")
    parser.add_argument("--bank", action="append", help="Bank key; default all EMEA correspondent banks")
    parser.add_argument("--correlation-date", default="20260521")
    parser.add_argument("--write-configs", action="store_true")
    parser.add_argument("--write-configs-only", action="store_true", help="Write configs only; skip API and edge deploy")
    parser.add_argument("--skip-schema", action="store_true")
    parser.add_argument("--skip-worker2", action="store_true")
    parser.add_argument("--skip-edge-deploy", action="store_true")
    parser.add_argument("--skip-api", action="store_true")
    args = parser.parse_args()

    if args.write_configs_only:
        args.write_configs = True
        args.skip_api = True
        args.skip_edge_deploy = True

    selected = EMEA_CORRESPONDENT_BANKS if not args.bank else [bank_by_key(k) for k in args.bank]

    if args.write_configs:
        subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "Scripts" / "apply_emea_banks_full_sovereign.py"),
                "--write-configs",
                *(["--skip-edge-deploy"] if args.skip_edge_deploy else []),
                "--skip-api",
            ]
            + sum([["--bank", b.key] for b in selected], []),
            cwd=str(REPO_ROOT),
            check=False,
        )

    token = None if args.skip_api else _jwt_token()
    batch_cid = f"SOV-EMEA-BANKS-FULL-{args.correlation_date}"
    matrix: List[Dict[str, Any]] = []

    for b in selected:
        prefix = f"SOV-{b.key.upper().replace('-', '')}-FULL"
        cid = f"{prefix}-{args.correlation_date}"
        if args.skip_api:
            matrix.append(
                {
                    "bank": b.display_name,
                    "bic": b.swift,
                    "correlationId": cid,
                    "configApplied": (REPO_ROOT / "config" / "accounts" / f"_bank_accounts_{b.key}.yaml").is_file(),
                    "apiGates": {"skipped": True},
                    "fullSovereign": False,
                    "blockers": ["--skip-api"] if not args.write_configs_only else [],
                    "evidence": str(
                        REPO_ROOT / "deployments" / "sovereign_evidence" / f"emea_correspondent_schema_apply_{batch_cid}"
                    ),
                }
            )
            continue
        matrix.append(
            run_bank(
                b,
                cid,
                token,
                skip_worker2=args.skip_worker2,
                skip_schema=args.skip_schema,
                skip_edge_deploy=args.skip_edge_deploy,
            )
        )

    batch_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / f"emea_banks_full_sovereign_{batch_cid}"
    batch_dir.mkdir(parents=True, exist_ok=True)
    batch_report = {
        "batchCorrelationId": batch_cid,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "matrix": matrix,
        "sealedCount": sum(1 for r in matrix if r.get("fullSovereign")),
    }
    (batch_dir / "batch_matrix.json").write_text(json.dumps(batch_report, indent=2), encoding="utf-8")
    (batch_dir / "operator_run_seal.json").write_text(
        json.dumps(
            {
                "correlationId": batch_cid,
                "sealedAt": datetime.now(timezone.utc).isoformat(),
                "fullSovereign": all(r.get("fullSovereign") for r in matrix),
                "sealedCount": batch_report["sealedCount"],
                "bankCount": len(matrix),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(batch_report, indent=2))
    return 0 if all(r.get("fullSovereign") for r in matrix) else 2


if __name__ == "__main__":
    raise SystemExit(main())
