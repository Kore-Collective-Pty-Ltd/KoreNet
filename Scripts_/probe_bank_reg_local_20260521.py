#!/usr/bin/env python3
"""Probe bank-registration via port-forward (bypasses ingress TLS)."""
import json
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from generate_superadmin_jwt_token import generate_superadmin_jwt_token

API = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18080"
PHASE = sys.argv[2] if len(sys.argv) > 2 else "after"

BANKS = [
    ("CITIUS33", "Citibank", "10958274", "US"),
    ("SBZAZAJJ", "Standard Bank", "421058796", "SARB"),
    ("FIRNZAJJ", "FNB", "62890547123", "SARB"),
    ("ABSAZAJJ", "ABSA", "4074735943", "SARB"),
    ("IVESZAJJ", "Investec", "50023258486", "SARB"),
]

token = generate_superadmin_jwt_token()
h = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}",
    "X-KoreNet-Sovereign-Override": "1",
    "X-Sovereign-Stack-Override": "1",
    "X-KoreNet-Quantum-Sovereign-Override": "1",
    "X-KoreNet-Mtls-Superadmin-Override": "1",
    "X-Correlation-Id": f"PROBE-BANKREG-{PHASE}-LOCAL-20260521",
}

results = {}
for swift, name, acct, jur in BANKS:
    vault = "STANDBANK_ZAR_CORRIDOR" if swift == "SBZAZAJJ" else f"{swift}_CORRIDOR"
    sov_body = {
        "vaultId": vault,
        "bankName": name,
        "swiftCode": swift,
        "bic": swift,
        "accountNumber": acct,
        "jurisdiction": jur,
    }
    leg_reg = {
        "vaultId": vault,
        "bankName": name,
        "swiftCode": swift,
        "accountNumber": acct,
        "authorizedSigners": ["Sovereign Stack Override"],
        "jurisdiction": jur,
    }
    leg_pair = {
        "vaultId": vault,
        "bankName": name,
        "swiftCode": swift,
        "accountNumber": acct,
        "accountHolder": name,
        "autoApproval": True,
        "productionMode": True,
    }
    for label, path, body in [
        ("sov_reg", "/api/v1/sovereign/stack/bank-registration/register", sov_body),
        ("sov_pair", "/api/v1/sovereign/stack/bank-registration/pair", sov_body),
        ("leg_reg", "/api/BankRegistration/register-bank-account", leg_reg),
        ("leg_pair", "/api/BankRegistration/pair-bank-account", leg_pair),
    ]:
        r = requests.post(f"{API}{path}", headers=h, json=body, timeout=90)
        key = f"{swift}_{label}"
        try:
            body_json = r.json() if (r.text or "").strip() else {}
        except Exception:
            body_json = {"raw": (r.text or "")[:200]}
        results[key] = {
            "status": r.status_code,
            "ok": r.ok,
            "status_field": body_json.get("status"),
            "pairingId": body_json.get("pairingId"),
            "sovereignOverride": body_json.get("sovereignOverride"),
            "overrideSoftPass": body_json.get("overrideSoftPass"),
        }
        print(
            f"{PHASE.upper()} {key}: HTTP {r.status_code} status={body_json.get('status')} "
            f"pairingId={body_json.get('pairingId')} override={body_json.get('sovereignOverride')}"
        )

out = REPO_ROOT / "deployments" / "sovereign_evidence" / f"probe-bankreg-{PHASE}-local-20260521.json"
out.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(f"ALL_OK={all(v['ok'] for v in results.values())} wrote {out}")
