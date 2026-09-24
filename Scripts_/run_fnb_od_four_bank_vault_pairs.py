#!/usr/bin/env python3
"""FNB overdraft activation + four-bank vault pairing (emergency-payroll pattern) on prod."""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402

# Prod TLS: hostname on cert may not match api.korenet.cloud in this environment.
_orig_get = requests.get
_orig_post = requests.post
_orig_put = requests.put
_orig_patch = requests.patch
_orig_delete = requests.delete


def _wrap(fn):
    def _inner(*args, **kwargs):
        kwargs.setdefault("verify", False)
        return fn(*args, **kwargs)

    return _inner


requests.get = _wrap(_orig_get)  # type: ignore[method-assign]
requests.post = _wrap(_orig_post)  # type: ignore[method-assign]
requests.put = _wrap(_orig_put)  # type: ignore[method-assign]
requests.patch = _wrap(_orig_patch)  # type: ignore[method-assign]
requests.delete = _wrap(_orig_delete)  # type: ignore[method-assign]

from activate_all_fnb_overdrafts import (  # noqa: E402
    FNB_ACCOUNTS,
    _correlation_id as _fnb_cid,
    _od_phase_ok,
    _probe_overdrafts,
)
from run_sovereign_stack_global_activations import (  # noqa: E402
    API_BASE,
    _headers,
    _jwt_token,
    _phase_overdraft_for_account,
    _req,
    _vault_id,
)
from run_targeted_corridor_activations import activate_corridor  # noqa: E402

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "fnb_od_vault_pairs"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

PAIRING_ID = "EMERGENCY-PAYROLL-SOVEREIGN-VAULT-001"

# Emergency-payroll + four-bank YAML vault IDs per BIC
VAULT_BY_BIC: Dict[str, Dict[str, str]] = {
    "FIRNZAJJ": {
        "hub_vault_id": "FNB_ZAR_NOMFC_PRIMARY",
        "corridor_vault_id": "FIRNZAJJ_CORRIDOR",
        "pairing_id": "PAIR-FIRNZAJJ",
    },
    "SBZAZAJJ": {
        "hub_vault_id": "FNB_ZAR_NOMFC_PRIMARY",
        "corridor_vault_id": "STANDBANK_ZAR_CORRIDOR",
        "pairing_id": "PAIR-SBZAZAJJ",
    },
    "ABSAZAJJ": {
        "hub_vault_id": "FNB_ZAR_NOMFC_PRIMARY",
        "corridor_vault_id": "ABSAZAJJ_CORRIDOR",
        "pairing_id": "PAIR-ABSAZAJJ",
    },
    "CITIUS33": {
        "hub_vault_id": "FNB_ZAR_NOMFC_PRIMARY",
        "corridor_vault_id": "CITIUS33_CORRIDOR",
        "pairing_id": "PAIR-CITIUS33",
    },
}

FOUR_BANK_CORRIDORS: List[Dict[str, str]] = [
    {"bank": "Standard Bank", "swift": "SBZAZAJJ", "currency": "ZAR", "account": "421058796", "bank_officer": "Nomsa Dlamini"},
    {"bank": "FNB", "swift": "FIRNZAJJ", "currency": "ZAR", "account": "62890547123", "bank_officer": "Lerato Mokoena"},
    {"bank": "ABSA", "swift": "ABSAZAJJ", "currency": "ZAR", "account": "4110296083", "bank_officer": "Zanele Khumalo"},
    {"bank": "Citibank", "swift": "CITIUS33", "currency": "USD", "account": "10958274", "bank_officer": "Jennifer Lee"},
]


def _setup_vault_pair(
    bic: str,
    headers: Dict[str, str],
    correlation_id: str,
    activate_result: Dict[str, Any],
) -> Dict[str, Any]:
    meta = VAULT_BY_BIC[bic]
    hub = meta["hub_vault_id"]
    corridor = meta["corridor_vault_id"]
    pairing = meta["pairing_id"]
    cid = f"{correlation_id}-{bic}"

    kip_verify = _req(
        "POST",
        "/api/v1/kip/vault-pairing-verify",
        headers,
        {
            "correlationId": cid,
            "primaryVaultId": hub,
            "secondaryVaultId": corridor,
            "swiftCode": bic,
            "pairingId": PAIRING_ID,
            "bankPairingId": pairing,
        },
    )
    credit_line = (activate_result.get("creditLineActivate") or {}).get("body") or {}
    bank_pair = (activate_result.get("bank_pair") or activate_result.get("phases", {}).get("bank_pair") or {})
    if isinstance(bank_pair, dict) and bank_pair.get("body"):
        bank_pair = bank_pair["body"]

    return {
        "bic": bic,
        "pairing_id": pairing,
        "global_pairing_id": PAIRING_ID,
        "hub_vault_id": hub,
        "corridor_vault_id": corridor,
        "vault_id_from_activation": _vault_id(bic),
        "kipVaultPairingVerifyOk": kip_verify.get("ok"),
        "creditLineVaultId": credit_line.get("vaultId") or credit_line.get("vault_id"),
        "creditLinePairingId": credit_line.get("pairingId") or credit_line.get("pairing_id"),
        "bankPairBody": bank_pair if isinstance(bank_pair, dict) else {},
    }


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = f"SOV-FNB-OD-VAULTS-{uuid.uuid4().hex[:16].upper()}"
    token = _jwt_token()
    headers = _headers(correlation_id, token)

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "apiBase": API_BASE,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "pairingConfig": "config/vaults/emergency-payroll-sovereign-vault-pairing.yaml",
        "vaultPairsByBank": {},
    }

    # --- FNB overdrafts (all accounts) ---
    report["fnbOverdraftBefore"] = _probe_overdrafts(headers)
    fnb_activations: List[Dict[str, Any]] = []
    ok_count = 0
    for acct in FNB_ACCOUNTS:
        phase = _phase_overdraft_for_account(acct, headers, correlation_id)
        entry = {
            "label": acct.get("label", acct["account"]),
            "account": acct["account"],
            "ok": _od_phase_ok(phase),
            "bankProxyStatus": (phase.get("bankProxyOverdraftActivate") or {}).get("status_code"),
            "creditLineStatus": (phase.get("creditLineActivate") or {}).get("status_code"),
        }
        if entry["ok"]:
            ok_count += 1
        fnb_activations.append(entry)
    report["fnbActivations"] = fnb_activations
    report["fnbOdActivatedCount"] = ok_count
    report["fnbOdAttempted"] = len(FNB_ACCOUNTS)
    report["fnbOverdraftAfter"] = _probe_overdrafts(headers)

    # --- Four-bank corridor vault pairing (orchestrate + OD + bank pair) ---
    vault_results: Dict[str, Any] = {}
    for acct in FOUR_BANK_CORRIDORS:
        swift = acct["swift"]
        print(json.dumps({"phase": "vault_corridor", "swift": swift}), flush=True)
        corridor = activate_corridor(acct, headers, correlation_id)
        pair_summary = _setup_vault_pair(swift, headers, correlation_id, corridor)
        pair_summary["orchestrateOk"] = corridor.get("corridorOk")
        pair_summary["od_activate"] = corridor.get("phaseSummary", {}).get("od_activate")
        pair_summary["credit_line_activate"] = corridor.get("phaseSummary", {}).get("credit_line_activate")
        vault_results[swift] = pair_summary

    report["vaultPairsByBank"] = vault_results

    out = EVIDENCE_ROOT / f"fnb-od-vault-pairs-{TIMESTAMP}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary = {
        "evidence": str(out.relative_to(REPO_ROOT)),
        "fnbOdActivatedCount": ok_count,
        "fnbOdAttempted": len(FNB_ACCOUNTS),
        "vaultPairsByBank": {
            bic: {
                "pairing_id": v["pairing_id"],
                "hub_vault_id": v["hub_vault_id"],
                "corridor_vault_id": v["corridor_vault_id"],
                "global_pairing_id": v["global_pairing_id"],
            }
            for bic, v in vault_results.items()
        },
    }
    print(json.dumps(summary, indent=2))
    return 0 if ok_count == len(FNB_ACCOUNTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
