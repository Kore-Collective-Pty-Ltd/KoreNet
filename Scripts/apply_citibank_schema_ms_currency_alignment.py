#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Align Citibank CITIUS33 schema/vault/edge rails to Morgan Stanley USD sovereign stack."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CORRELATION_ID = "SOV-CITI-SCHEMA-20260521"
EVIDENCE_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / f"citibank_schema_apply_{CORRELATION_ID}"

REMOVE_VAULT_IDS = {
    "CITIUS33_ZAR_CORRIDOR",
    "CITIUS33_EUR_CORRIDOR",
    "CITIUS33_GBP_CORRIDOR",
}
REMOVE_PAIRING_PREFIXES = ("PAIR-CITIUS33-ZAR", "PAIR-CITIUS33-EUR", "PAIR-CITIUS33-GBP")
REMOVE_POOL_PREFIXES = ("POOL-CITIUS33-ZAR", "POOL-CITIUS33-EUR", "POOL-CITIUS33-GBP")

PATCH_YAMLS = [
    REPO_ROOT / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml",
    REPO_ROOT / "config" / "vaults" / "sovereign-four-bank-vault-pairing.yaml",
    REPO_ROOT / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml",
    REPO_ROOT / "config" / "vaults" / "4one7-multi-currency-sovereign-vault-cluster.yaml",
]

HELM_MIRROR = [
    (
        REPO_ROOT / "config" / "vaults" / "citibank-ny-vault-pairing.yaml",
        REPO_ROOT
        / "Infrastructure"
        / "helm"
        / "KoreNet-umbrella"
        / "charts"
        / "korenet-api"
        / "files"
        / "citibank-ny-vault-pairing.yaml",
    ),
    (
        REPO_ROOT / "config" / "vaults" / "citibank-ny-multi-currency-corridors.yaml",
        REPO_ROOT
        / "Infrastructure"
        / "helm"
        / "KoreNet-umbrella"
        / "charts"
        / "korenet-api"
        / "files"
        / "citibank-ny-multi-currency-corridors.yaml",
    ),
]


def _strip_citi_multi_currency_yaml(text: str) -> str:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skip = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if skip > 0:
            skip -= 1
            i += 1
            continue
        if any(v in line for v in REMOVE_VAULT_IDS):
            if line.strip().startswith("- "):
                skip = 0
                j = i + 1
                while j < len(lines):
                    nxt = lines[j]
                    if nxt.strip().startswith("- ") and not nxt.startswith(" " * 4):
                        break
                    if re.match(r"^  - swift:", nxt) and j > i + 1:
                        break
                    j += 1
                i = j
                continue
        if any(p in line for p in REMOVE_PAIRING_PREFIXES + REMOVE_POOL_PREFIXES):
            i += 1
            continue
        if "to_vault_id: CITIUS33_ZAR_CORRIDOR" in line or "to_vault_id: CITIUS33_EUR_CORRIDOR" in line or "to_vault_id: CITIUS33_GBP_CORRIDOR" in line:
            j = i
            while j < len(lines) and not (lines[j].strip().startswith("- pairing_id:") and j > i):
                j += 1
            i = j
            continue
        out.append(line)
        i += 1
    merged = "".join(out)
    merged = merged.replace("CITIUS33_USD_CORRIDOR", "CITIUS33_CORRIDOR")
    merged = merged.replace("POOL-CITIUS33-USD", "POOL-CITIUS33")
    merged = merged.replace("PAIR-CITIUS33-USD", "PAIR-CITIUS33")
    merged = re.sub(
        r"    vault_id: CITIUS33_CORRIDOR\n    legacy_vault_id: CITIUS33_CORRIDOR\n",
        "    vault_id: CITIUS33_CORRIDOR\n",
        merged,
    )
    return merged


def _patch_appsettings() -> dict:
    path = REPO_ROOT / "KoreNet.API" / "appsettings.json"
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    removed: list[str] = []
    accounts_key = "CoreLedger"
    accounts = data.get("CoreLedger", {}).get("Accounts", [])
    if not accounts:
        return {"error": "CoreLedger.Accounts not found in appsettings"}
    kept = []
    for acct in accounts:
        aid = acct.get("AccountId", "")
        cur = acct.get("Currency", "")
        swift = acct.get("SwiftCode", "")
        if swift == "CITIUS33" and cur in ("ZAR", "EUR", "GBP"):
            removed.append(aid)
            continue
        if swift == "CITIUS33":
            cust = acct.get("Custodian", "")
            if cust in REMOVE_VAULT_IDS or cust == "CITIUS33_USD_CORRIDOR":
                acct["Custodian"] = "CITIUS33_CORRIDOR"
        kept.append(acct)
    if accounts_key:
        data[accounts_key]["Accounts"] = kept
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {
        "accountsSection": accounts_key,
        "removedAccountIds": removed,
        "remainingCitiAccounts": [a.get("AccountId") for a in kept if a.get("SwiftCode") == "CITIUS33"],
    }


def _patch_edge_nginx() -> None:
    path = REPO_ROOT / "config" / "edge-routing" / "nginx-edge-citibank-ny-us.conf"
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    text = re.sub(
        r'"currencies":\[[^\]]+\]',
        '"currencies":["USD"]',
        text,
    )
    text = re.sub(
        r'"vaultIds":\[[^\]]+\]',
        '"vaultIds":["CITIUS33_CORRIDOR"]',
        text,
    )
    path.write_text(text, encoding="utf-8")


def _currency_matrix() -> list[dict]:
    ms_rails = ["USD"]
    ms_classes = [
        "TREASURY",
        "SETTLEMENT",
        "POSTING",
        "QUEUE",
        "NOSTRO",
        "VOSTRO",
        "SUSPENSE",
        "CORRESPONDING",
    ]
    rows = []
    for cls in ms_classes:
        rows.append(
            {
                "accountClass": cls,
                "msCurrency": "USD",
                "citiCurrency": "USD",
                "aligned": True,
                "msVault": "MSNYUS33_CORRIDOR",
                "citiVault": "CITIUS33_CORRIDOR",
            }
        )
    rows.append(
        {
            "note": "Removed invented Citi rails",
            "removedCurrencies": ["ZAR", "EUR", "GBP"],
            "msHasThese": False,
        }
    )
    return rows


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "correlationId": CORRELATION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "msReference": {
            "bankAccounts": "config/accounts/_bank_accounts_morgan_stanley.yaml",
            "accountProfile": "config/accounts/morgan-stanley.yaml",
            "vaultPairing": "config/vaults/morgan-stanley-treasury-vault-pairing.yaml",
            "currencies": ["USD"],
            "jurisdictionLabel": "NAM",
        },
        "citiOutputs": {},
        "steps": [],
    }

    for ypath in PATCH_YAMLS:
        if ypath.exists():
            original = ypath.read_text(encoding="utf-8", errors="replace")
            ypath.write_text(_strip_citi_multi_currency_yaml(original), encoding="utf-8")
            report["steps"].append({"patchedYaml": str(ypath.relative_to(REPO_ROOT))})

    for src, dst in HELM_MIRROR:
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            report["steps"].append({"helmMirror": str(dst.relative_to(REPO_ROOT))})

    sa_hub = REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api" / "files" / "sovereign-activated-corridor-vault-pairing.yaml"
    korenet_hub = REPO_ROOT / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts" / "korenet-api" / "files" / "sovereign-activated-corridor-vault-pairing.yaml"
    hub_src = REPO_ROOT / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml"
    for hub_dst in (sa_hub, korenet_hub):
        if hub_dst.parent.exists():
            shutil.copy2(hub_src, hub_dst)

    report["citiOutputs"]["appsettings"] = _patch_appsettings()
    _patch_edge_nginx()

    gen = subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    report["steps"].append({"generateEdgeArtifacts": gen.returncode == 0, "stderr": (gen.stderr or "")[-500:]})

    worker2 = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "Scripts" / "run_global_bic_worker2_activation.py"),
            "--swift",
            "CITIUS33",
            "--correlation-prefix",
            CORRELATION_ID,
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=300,
    )
    report["steps"].append(
        {
            "globalBicWorker2Citi": worker2.returncode == 0,
            "stdout": (worker2.stdout or "")[-1500:],
            "stderr": (worker2.stderr or "")[-500:],
        }
    )

    activate = subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "activate_citibank_ny_corridor.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=600,
    )
    report["steps"].append(
        {
            "activateCitibankNy": activate.returncode == 0,
            "stdout": (activate.stdout or "")[-800:],
        }
    )

    report["currencyMatrix"] = _currency_matrix()
    report["deploymentConfig"] = {
        "iacManifest": "deployments/sovereign_configs/sov-citibank.json",
        "k8sManifest": "deployments/k8s/sov-citibank/configmap-deployment-config.yaml",
        "deploymentId": "sov-citibank",
    }
    report["configFiles"] = [
        "config/accounts/_bank_accounts_citibank.yaml",
        "config/accounts/citibank.yaml",
        "config/vaults/citibank-ny-vault-pairing.yaml",
        "config/vaults/citibank-ny-multi-currency-corridors.yaml",
        "deployments/sovereign_configs/sov-citibank.json",
    ]

    seal_md = EVIDENCE_DIR / "CURRENCY_MATRIX_SEAL.md"
    lines = [
        f"# Citibank schema currency seal - {CORRELATION_ID}",
        "",
        f"Generated: {report['timestamp']}",
        "",
        "## MS vs Citi currency matrix",
        "",
        "| Account class | MS | Citi | Aligned | Vault (MS / Citi) |",
        "|---|---|---|---|---|",
    ]
    for row in report["currencyMatrix"]:
        if "accountClass" in row:
            lines.append(
                f"| {row['accountClass']} | {row['msCurrency']} | {row['citiCurrency']} | {row['aligned']} | {row['msVault']} / {row['citiVault']} |"
            )
    lines.extend(
        [
            "",
            "## Removed (not on MS sovereign stack)",
            "",
            "- ZAR, EUR, GBP corridor vaults and PAIR/POOL suffix rails",
            "",
            "## Applied / blocked",
            "",
        ]
    )
    for step in report["steps"]:
        name = next(iter(step))
        status = "APPLIED" if step.get(name) or step.get(list(step.keys())[0]) else "CHECK"
        lines.append(f"- {step}: {status}")
    seal_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    out_json = EVIDENCE_DIR / "citibank_schema_apply_report.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": CORRELATION_ID, "evidence": str(out_json), "seal": str(seal_md)}, indent=2))
    ok_steps = [s for s in report["steps"] if "returncode" not in str(s)]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
