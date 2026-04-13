#!/usr/bin/env python3
"""
KoreNet Complete Global Workflows Execution
Execute all incomplete payments + global workflows via production API
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
||||||| parent of 5c33f284f4 (fix: replace deprecated datetime.utcnow() with datetime.now(timezone.utc) across 22 PR-changed files)
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List

import requests

API_BASE = "https://api.korenet.cloud"

PAYMENT_FILES = [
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


def get_lick_secret():
    """Get LICK secret from Azure Key Vault"""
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


def generate_lick_signature(payload: str, secret: str) -> tuple:
    """Generate LICK HMAC-SHA256 signature"""
    timestamp = str(int(time.time() * 1000))
    canonical = payload + "\n" + timestamp
    signature = hmac.new(
        secret.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
    return timestamp, signature


def execute_payment(payment_file: str, lick_secret: str) -> Dict:
    """Execute a single payment"""
    print(f"\n[*] Executing: {os.path.basename(payment_file)}")

    try:
        with open(payment_file, "r") as f:
            payment_data = json.load(f)

        exec_request = {
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "beneficiary": payment_data.get("beneficiary", {}),
            "reference": payment_data.get(
                "payment_id", payment_data.get("transferId", f"EXEC-{int(time.time())}")
            ),
            "superadminOverride": True,
            "forceExecution": True,
            "productionMode": True,
        }

        payload_json = json.dumps(exec_request, separators=(",", ":"))
        timestamp, signature = generate_lick_signature(payload_json, lick_secret)

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-superadmin-override": "true",
        }

        response = requests.post(
            f"{API_BASE}/api/kip/execute-payment",
            headers=headers,
            json=exec_request,
            timeout=60,
        )

        result = {
            "file": payment_file,
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 202],
        }

        try:
            result["response"] = response.json()
        except:
            result["response"] = response.text[:200]

        if result["success"]:
            print(f"[+] SUCCESS: {os.path.basename(payment_file)}")
        else:
            print(
                f"[!] FAILED: {os.path.basename(payment_file)} - {response.status_code}"
            )

        return result

    except Exception as e:
        print(f"[!] ERROR: {os.path.basename(payment_file)} - {str(e)}")
        return {"file": payment_file, "success": False, "error": str(e)}


def execute_all_payments(lick_secret: str) -> List[Dict]:
    """Execute all payments in parallel"""
    print(f"\n{'='*80}")
    print(f"EXECUTING {len(PAYMENT_FILES)} GLOBAL PAYMENTS IN PARALLEL")
    print(f"{'='*80}")

    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [
            executor.submit(execute_payment, pf, lick_secret) for pf in PAYMENT_FILES
        ]
        for future in as_completed(futures):
            results.append(future.result())

    succeeded = sum(1 for r in results if r.get("success"))
    print(
        f"\n[+] Payment Execution Complete: {succeeded}/{len(PAYMENT_FILES)} succeeded"
    )

    return results


def execute_global_workflow(endpoint: str, description: str, lick_secret: str) -> Dict:
    """Execute a global workflow operation"""
    print(f"\n[*] {description}...")

    try:
        payload = json.dumps(
            {"globalExecution": True, "superadminOverride": True}, separators=(",", ":")
        )
        timestamp, signature = generate_lick_signature(payload, lick_secret)

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-superadmin-override": "true",
        }

        response = requests.post(
            f"{API_BASE}{endpoint}",
            headers=headers,
            json={"globalExecution": True, "superadminOverride": True},
            timeout=120,
        )

        result = {
            "operation": description,
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 202],
        }

        try:
            result["response"] = response.json()
        except:
            result["response"] = response.text[:200]

        if result["success"]:
            print(f"[+] {description} completed")
        else:
            print(f"[!] {description} failed - {response.status_code}")

        return result

    except Exception as e:
        print(f"[!] {description} error: {str(e)}")
        return {"operation": description, "success": False, "error": str(e)}


def execute_global_release(lick_secret: str) -> List[Dict]:
    """Execute global release workflow"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL RELEASE WORKFLOW")
    print(f"{'='*80}")

    operations = [
        ("/api/vault/release-all-global", "Release all vault funds"),
        ("/api/vault/dissolve-all-pairings", "Dissolve vault pairings"),
        ("/api/vault/sync-master-global", "Sync with master vault"),
        ("/api/ull/broadcast-all", "Broadcast to ULL"),
        ("/api/vault/reinstate-all-pairings", "Reinstate pairings"),
        ("/api/ledger/sync-global", "Sync ledgers"),
    ]

    results = []
    for endpoint, desc in operations:
        result = execute_global_workflow(endpoint, desc, lick_secret)
        results.append(result)
        time.sleep(2)

    return results


def execute_global_resync(lick_secret: str) -> Dict:
    """Execute global KIP resync"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL KIP RESYNC")
    print(f"{'='*80}")

    return execute_global_workflow(
        "/api/kip/resync-global", "Global KIP Resync", lick_secret
    )


def execute_global_card_operations(lick_secret: str) -> List[Dict]:
    """Execute global card operations"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL CARD OPERATIONS")
    print(f"{'='*80}")

    operations = [
        ("/api/cards/resync-all-global", "Card resync global"),
        ("/api/cards/load-all-global", "Card load global"),
        ("/api/cards/initialize-all-global", "Card initialize global"),
    ]

    results = []
    for endpoint, desc in operations:
        result = execute_global_workflow(endpoint, desc, lick_secret)
        results.append(result)
        time.sleep(2)

    return results


def main():
    """Execute complete global workflow"""
    print(f"\n{'#'*80}")
    print("KORENET COMPLETE GLOBAL WORKFLOWS EXECUTION")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"API: {API_BASE}")
    print(f"{'#'*80}")

    lick_secret = get_lick_secret()
    print(f"\n[+] LICK authentication configured")

    payment_results = execute_all_payments(lick_secret)
    release_results = execute_global_release(lick_secret)
    resync_result = execute_global_resync(lick_secret)
    card_results = execute_global_card_operations(lick_secret)

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payments": payment_results,
        "global_release": release_results,
        "global_resync": resync_result,
        "card_operations": card_results,
    }

    report_file = (
        f"/home/ubuntu/repos/KoreNet/complete_global_execution_{int(time.time())}.json"
    )
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")
    succeeded_payments = sum(1 for p in payment_results if p.get("success"))
    print(f"Payments: {succeeded_payments}/{len(payment_results)} succeeded")
    succeeded_release = sum(1 for r in release_results if r.get("success"))
    print(f"Release Operations: {succeeded_release}/{len(release_results)} succeeded")
    print(f"KIP Resync: {'✓' if resync_result.get('success') else '✗'}")
    succeeded_cards = sum(1 for c in card_results if c.get("success"))
    print(f"Card Operations: {succeeded_cards}/{len(card_results)} succeeded")
    print(f"\nReport: {report_file}")
    print(f"{'='*80}\n")

    return report_file


if __name__ == "__main__":
    try:
        report_file = main()
        print(f"[+] Global workflows execution complete!")
        print(f"[+] Report: {report_file}")
    except Exception as e:
        print(f"\n[!] Fatal error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
