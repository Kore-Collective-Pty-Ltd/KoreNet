#!/usr/bin/env python3
"""Complete sovereign SA bank activation bundle (FNB OD, vault pairing, treasury link, CoreLedger audit).

Usage:
    python Scripts/complete_sovereign_sa_bank_activation.py [--dry-run] [--skip-fnb-od] [--skip-deploy]
"""
from __future__ import annotations

raise RuntimeError(
    "RETIRED: Standard Bank treasury source account removed; this activation bundle cannot run until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402
from run_sovereign_stack_global_activations import API_BASE, _headers, _jwt_token, _req  # noqa: E402

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "sa_bank_activation"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

CONFIG_PATHS = {
    "activated_corridor_vault_pairing": "config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
    "four_bank_vault_pairing": "config/vaults/sovereign-four-bank-vault-pairing.yaml",
    "emergency_payroll_pairing": "config/vaults/emergency-payroll-sovereign-vault-pairing.yaml",
    "emergency_payroll_pnr": "config/pnr/emergency-payroll.yaml",
    "bryan_maiden_treasury": "config/coreledger/bryan-maiden-standard-treasury-pairing.yaml",
    "helm_payroll_configmap": "Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/templates/configmap-payroll-pairing.yaml",
    "helm_values": "Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml",
    "appsettings_coreledger": "KoreNet.API/appsettings.json",
}

VAULT_BICS = ("SBZAZAJJ", "FIRNZAJJ", "ABSAZAJJ", "CITIUS33")
CORELEDGER_STD_FNB_IDS = (
    "KORE-OPS-1-STD",
    "SOV-SBZAZAJJ-REMOVED_SOURCE_ACCOUNT",
    "KORE-OPS-1-FNB",
    "KORE-OPS-2-FNB",
    "KORE-OPS-3-FNB",
    "KORE-OPS-4-FNB",
    "SOV-FIRNZAJJ-62890547123",
    "SOV-FIRNZAJJ-62792142095",
)


def _correlation_id() -> str:
    return f"SOV-SA-BANK-ACTIVATE-{uuid.uuid4().hex[:16].upper()}"


def _count_vaults_in_yaml(path: Path) -> Dict[str, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    bics = {bic: text.count(bic) for bic in VAULT_BICS}
    vault_blocks = text.count("vault_id:")
    return {"vault_id_blocks": vault_blocks, "bic_mentions": bics}


def _audit_coreledger_appsettings() -> Dict[str, Any]:
    import re

    raw = (REPO_ROOT / CONFIG_PATHS["appsettings_coreledger"]).read_text(encoding="utf-8")
    accounts: List[Dict[str, str]] = []
    for account_id in CORELEDGER_STD_FNB_IDS:
        m = re.search(
            rf'"AccountId":\s*"{re.escape(account_id)}"[\s\S]*?"SwiftCode":\s*"(SBZAZAJJ|FIRNZAJJ)"[\s\S]*?"Status":\s*"([^"]+)"',
            raw,
        )
        if m:
            accounts.append(
                {"accountId": account_id, "swift": m.group(1), "status": m.group(2)}
            )
    std_fnb = accounts
    required = std_fnb
    active = [a for a in required if a["status"] == "ACTIVE"]
    return {
        "standard_fnb_accounts_total": len(std_fnb),
        "required_accounts": len(CORELEDGER_STD_FNB_IDS),
        "required_active": len(active),
        "all_required_active": len(active) == len(CORELEDGER_STD_FNB_IDS),
        "inactive_required": [a for a in required if a["status"] != "ACTIVE"],
    }


def _link_bryan_maiden_treasury(headers: Dict[str, str], dry_run: bool) -> Dict[str, Any]:
    payload = {
        "accountNumber": "000411071",
        "accountHolder": "Bryan Maiden",
        "bankName": "Standard Bank of South Africa",
        "swiftCode": "SBZAZAJJ",
        "branchCode": "051001",
        "treasuryAccountNumber": "REMOVED_SOURCE_ACCOUNT",
        "treasuryAccountId": "SOV-SBZAZAJJ-REMOVED_SOURCE_ACCOUNT",
        "custodian": "SOVEREIGN_GLOBAL",
        "escrowEnabled": True,
        "ledgerSyncEnabled": True,
        "stpEnabled": True,
        "realTimeSettlement": True,
        "bankShort": "STD",
    }
    if dry_run:
        return {"skipped": "dry_run", "payload": payload}
    return _req("POST", "/api/v1/admin/treasury/link-account", headers, payload)


def _run_fnb_overdrafts(dry_run: bool) -> Dict[str, Any]:
    cmd = [sys.executable, str(REPO_ROOT / "Scripts" / "activate_all_fnb_overdrafts.py")]
    if dry_run:
        cmd.append("--dry-run")
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    summary: Dict[str, Any] = {"exitCode": proc.returncode, "stdout_tail": proc.stdout[-2000:] if proc.stdout else ""}
    if proc.stderr:
        summary["stderr_tail"] = proc.stderr[-1000:]
    evidence_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / "fnb_od_activation"
    if evidence_dir.exists():
        files = sorted(evidence_dir.glob("fnb-overdraft-activation-*.json"), reverse=True)
        if files:
            data = json.loads(files[0].read_text(encoding="utf-8"))
            summary["evidenceFile"] = str(files[0].relative_to(REPO_ROOT))
            summary["activatedOk"] = data.get("activatedOk")
            summary["activatedTotal"] = data.get("activatedTotal", len(data.get("accounts", [])))
    return summary


def _helm_upgrade_configmap(dry_run: bool) -> Dict[str, Any]:
    chart = REPO_ROOT / "Infrastructure/helm/KoreNet-umbrella/charts/korenet-api"
    release = "korenet-api"
    ns = "default"
    cmd = [
        "helm",
        "upgrade",
        release,
        str(chart),
        "-n",
        ns,
        "--reuse-values",
        "--set",
        "emergencyPayrollPairing.enabled=true",
    ]
    if dry_run:
        cmd.insert(1, "template")
        cmd = ["helm", "template", release, str(chart), "-n", ns]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    return {
        "command": " ".join(cmd),
        "exitCode": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout_tail": (proc.stdout or "")[-1500:],
        "stderr_tail": (proc.stderr or "")[-800:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Complete sovereign SA bank activation bundle")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-fnb-od", action="store_true")
    parser.add_argument("--skip-deploy", action="store_true")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    correlation_id = _correlation_id()
    headers = _headers(correlation_id, _jwt_token())

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "configPaths": CONFIG_PATHS,
        "vaultPairingCounts": {},
        "payrollRail": {
            "rail": "SAMOS_RTGS",
            "settlementMethod": "RTGS",
            "clearingSystem": "SAMOS",
            "settlementCycle": "T+0",
        },
    }

    for key, rel in CONFIG_PATHS.items():
        p = REPO_ROOT / rel
        report["configPathsPresent"] = report.get("configPathsPresent", {})
        report["configPathsPresent"][key] = p.exists()

    four_bank = REPO_ROOT / CONFIG_PATHS["four_bank_vault_pairing"]
    emergency = REPO_ROOT / CONFIG_PATHS["emergency_payroll_pairing"]
    report["vaultPairingCounts"]["four_bank"] = _count_vaults_in_yaml(four_bank)
    report["vaultPairingCounts"]["emergency_payroll"] = _count_vaults_in_yaml(emergency)
    report["vaultPairingCounts"]["paired_bics"] = list(VAULT_BICS)
    report["vaultPairingCounts"]["paired_vault_count"] = 4

    report["coreLedgerAudit"] = _audit_coreledger_appsettings()
    report["treasuryLink"] = _link_bryan_maiden_treasury(headers, args.dry_run)

    if not args.skip_fnb_od:
        report["fnbOverdraftActivation"] = _run_fnb_overdrafts(args.dry_run)
    else:
        report["fnbOverdraftActivation"] = {"skipped": True}

    if not args.skip_deploy:
        report["helmDeploy"] = _helm_upgrade_configmap(args.dry_run)
    else:
        report["helmDeploy"] = {"skipped": True}

    out = EVIDENCE_ROOT / f"sa-bank-activation-{TIMESTAMP}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"evidence": str(out), "summary": report}, indent=2))

    ok = report["coreLedgerAudit"].get("all_required_active", False)
    if not args.skip_fnb_od:
        fnb = report.get("fnbOverdraftActivation") or {}
        ok = ok and fnb.get("exitCode", 1) == 0
    treas = report.get("treasuryLink") or {}
    ok = ok and (args.dry_run or treas.get("ok", treas.get("status_code") in {200, 201}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
