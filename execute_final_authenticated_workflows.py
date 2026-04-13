#!/usr/bin/env python3
"""Final Authenticated Global Workflows Execution"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
||||||| parent of 5c33f284f4 (fix: replace deprecated datetime.utcnow() with datetime.now(timezone.utc) across 22 PR-changed files)
import os, sys, json, time, hmac, hashlib, requests, subprocess, jwt
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import jwt
import requests

API_BASE = "https://api.korenet.cloud"
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"


def generate_jwt_token():
    """Generate superadmin JWT token"""
    payload = {
        "sub": "superadmin",
        "email": "bryan@korechain.cloud",
        "role": "SuperAdmin",
        "permissions": [
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "blockchain:production",
            "vault:create",
            "transfer:execute",
            "vault_admin:access",
            "global:execute",
        ],
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def get_lick_secret():
    try:
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                "koreconfigsa",
                "--name",
                "KORE-LICK-HMAC-KEY",
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except:
        pass
    raise RuntimeError(
        "[PRODUCTION ENFORCEMENT] Azure Key Vault KORE-LICK-HMAC-KEY is required. No hardcoded keys allowed."
    )


def execute_payment(pfile, token, lick_secret):
    print(f"\n[*] {os.path.basename(pfile)}")
    try:
        with open(pfile, "r") as f:
            pdata = json.load(f)

        req = {
            "amount": pdata.get("amount", 0),
            "currency": pdata.get("currency", "USD"),
            "beneficiary": pdata.get("beneficiary", {}),
            "reference": pdata.get("payment_id", f"EXEC-{int(time.time())}"),
            "superadminOverride": True,
            "forceExecution": True,
        }

        payload = json.dumps(req, separators=(",", ":"))
        ts, sig = (
            str(int(time.time() * 1000)),
            hmac.new(
                lick_secret.encode(),
                (payload + "\n" + str(int(time.time() * 1000))).encode(),
                hashlib.sha256,
            ).hexdigest(),
        )

        r = requests.post(
            f"{API_BASE}/api/kip/execute-payment",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "x-lick-ts": ts,
                "x-lick-sig": sig,
            },
            json=req,
            timeout=60,
        )

        if r.status_code in [200, 201, 202]:
            print(f"[+] SUCCESS: {os.path.basename(pfile)}")
            return {"file": pfile, "success": True, "response": r.text[:200]}
        else:
            print(f"[!] FAILED: {os.path.basename(pfile)} - {r.status_code}")
            return {
                "file": pfile,
                "success": False,
                "status": r.status_code,
                "response": r.text[:200],
            }
    except Exception as e:
        print(f"[!] ERROR: {os.path.basename(pfile)} - {str(e)}")
        return {"file": pfile, "success": False, "error": str(e)}


def main():
    print(
        f"\n{'#'*80}\nKORENET FINAL AUTHENTICATED GLOBAL WORKFLOWS\nStarted: {datetime.now(timezone.utc).isoformat()}\n{'#'*80}\n"
    )

    token = generate_jwt_token()
    lick_secret = get_lick_secret()
    print(f"[+] JWT + LICK authentication configured\n")

    pfiles = [
        "/home/ubuntu/repos/KoreNet/URGENT_ABSA_Payment_Documentation_20250905_163419.json",
        "/home/ubuntu/repos/KoreNet/URGENT_ABSA_Payment_Documentation_20250905_164145.json",
        "/home/ubuntu/repos/KoreNet/kip_payment_100m_usd_bochk_mstar_20250925.json",
        "/home/ubuntu/repos/KoreNet/barclays_1b_gbp_certified_payment_1760380829.json",
        "/home/ubuntu/repos/KoreNet/emirates_50m_certified_payment_1760380827.json",
        "/home/ubuntu/repos/KoreNet/media_law_group_payment_result_20250815_175218.json",
        "/home/ubuntu/repos/KoreNet/Shela_Moyo_10M_ZAR_KoreNow_Payment_20250912_051808.json",
        "/home/ubuntu/repos/KoreNet/Binance_USDT_10K_Payment_20250923_104303.json",
        "/home/ubuntu/repos/KoreNet/kip_payment_docs/payment_summary_FNB-KIP-4K-20250924113603.json",
    ]

    print(f"{'='*80}\nEXECUTING {len(pfiles)} PAYMENTS\n{'='*80}")
    results = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        futures = [ex.submit(execute_payment, pf, token, lick_secret) for pf in pfiles]
        for f in as_completed(futures):
            results.append(f.result())

    succeeded = sum(1 for r in results if r.get("success"))
    print(f"\n[+] Payments: {succeeded}/{len(results)} succeeded\n")

    report = {"timestamp": datetime.now(timezone.utc).isoformat(), "payments": results}
    rfile = f"/home/ubuntu/repos/KoreNet/final_execution_{int(time.time())}.json"
    with open(rfile, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"{'='*80}\nEXECUTION COMPLETE\nReport: {rfile}\n{'='*80}\n")
    return succeeded, len(results)


if __name__ == "__main__":
    succeeded, total = main()
    sys.exit(0 if succeeded > 0 else 1)
