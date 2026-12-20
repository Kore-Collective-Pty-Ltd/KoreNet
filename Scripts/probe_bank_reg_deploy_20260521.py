#!/usr/bin/env python3
"""Probe bank-registration sovereign + legacy routes before/after deploy."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # noqa: E402

API = "https://api.korenet.cloud"

BANKS = [
    ("CITIUS33", "Citibank", "10958274", "US"),
    ("SBZAZAJJ", "Standard Bank", "421058796", "SARB"),
    ("FIRNZAJJ", "FNB", "62890547123", "SARB"),
    ("ABSAZAJJ", "ABSA", "4074735943", "SARB"),
    ("IVESZAJJ", "Investec", "50023258486", "SARB"),
]


def vault_id(swift: str) -> str:
    return "STANDBANK_ZAR_CORRIDOR" if swift == "SBZAZAJJ" else f"{swift}_CORRIDOR"


def headers(phase: str, token: str) -> dict:
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-KoreNet-Sovereign-Override": "1",
        "X-Sovereign-Stack-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Correlation-Id": f"PROBE-BANKREG-{phase}-20260521",
    }


def probe(phase: str) -> dict:
    token = generate_superadmin_jwt_token()
    h = headers(phase, token)
    results: dict = {}
    for swift, name, acct, jur in BANKS:
        vault = vault_id(swift)
        sov_body = {
            "vaultId": vault,
            "bankName": name,
            "swiftCode": swift,
            "bic": swift,
            "accountNumber": acct,
            "jurisdiction": jur,
        }
        leg_reg_body = {
            "vaultId": vault,
            "bankName": name,
            "swiftCode": swift,
            "accountNumber": acct,
            "authorizedSigners": ["Sovereign Stack Override"],
            "jurisdiction": jur,
        }
        leg_pair_body = {
            "vaultId": vault,
            "bankName": name,
            "swiftCode": swift,
            "accountNumber": acct,
            "accountHolder": name,
            "autoApproval": True,
            "productionMode": True,
        }
        endpoints = [
            ("sov_reg", "/api/v1/sovereign/stack/bank-registration/register", sov_body),
            ("sov_pair", "/api/v1/sovereign/stack/bank-registration/pair", sov_body),
            ("leg_reg", "/api/BankRegistration/register-bank-account", leg_reg_body),
            ("leg_pair", "/api/BankRegistration/pair-bank-account", leg_pair_body),
        ]
        for label, path, body in endpoints:
            r = requests.post(f"{API}{path}", headers=h, json=body, timeout=90, verify=True)
            key = f"{swift}_{label}"
            body_json = {}
            try:
                body_json = r.json() if (r.text or "").strip() else {}
            except Exception:
                body_json = {"raw": (r.text or "")[:200]}
            results[key] = {
                "status": r.status_code,
                "ok": r.ok,
                "body_len": len(r.text or ""),
                "status_field": body_json.get("status"),
                "overrideSoftPass": body_json.get("overrideSoftPass"),
                "sovereignOverride": body_json.get("sovereignOverride"),
            }
            print(
                f"{phase.upper()} {key}: HTTP {r.status_code} ok={r.ok} "
                f"status={body_json.get('status')} override={body_json.get('sovereignOverride')}"
            )
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["before", "after"], default="before")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    results = probe(args.phase)
    out_path = args.out or str(
        REPO_ROOT / "deployments" / "sovereign_evidence" / f"probe-bankreg-{args.phase}-20260521.json"
    )
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(results, indent=2), encoding="utf-8")
    all_ok = all(v["ok"] for v in results.values())
    print(f"ALL_OK={all_ok} wrote {out_path}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
