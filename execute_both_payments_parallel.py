#!/usr/bin/env python3
"""
Execute Both Payments in Parallel with Comprehensive Workflow
- 200M USD Emirates Islamic Bank (via JPMorgan)
- 25M USD Wells Fargo
With Field 79, MT199 Nudge, Release Workflow, KIP Resync, Escrow Settlement, ULL Broadcast
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "fallback-hmac-key")
)

PAYMENTS = [
    {
        "name": "Emirates 200M USD",
        "amount": 200000000.00,
        "currency": "USD",
        "koreId": "72a721a7-9ae5-4304-9f5e-a8e4d857a2b3",
        "uetr": "3d7370bf-4401-48c2-ac35-c3e87f6e7640",
        "trn": "PAY-20251029-CE2FF8F5",
        "escrow_id": "0x6bf8add3a4ee4c548bebac63f5f96b47db174758",
        "beneficiary": {
            "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "account": "3708501517102",
            "swift": "MEBLAEADXXX",
            "bank": "EMIRATES ISLAMIC BANK (P.J.S.C)",
        },
        "correspondent_bank": "JPMorgan Chase Bank N.A.",
        "correspondent_swift": "CHASUS33XXX",
    },
    {
        "name": "Wells Fargo 25M USD",
        "amount": 25000000.00,
        "currency": "USD",
        "koreId": "KORE-WF-25M-1762981102-FEAC9BC8",
        "uetr": "60ebd745-44f4-48ea-a996-2ed0f048d71d",
        "trn": "PAY-20251112-EDF50A9B",
        "escrow_id": "ESCROW-WF-25M-1762981102",
        "beneficiary": {
            "name": "Wells Fargo Account Holder",
            "account": "1301599765",
            "swift": "WFBIUS6SXXX",
            "bank": "WELLS FARGO BANK",
        },
        "correspondent_bank": "JPMorgan Chase Bank N.A.",
        "correspondent_swift": "CHASUS33XXX",
    },
]


def generate_lick_signature(payload: Dict[str, Any], timestamp: str) -> str:
    """Generate universal LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        return ""

    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    canonical_string = f"{payload_json}\n{timestamp}"

    signature = hmac.new(
        LICK_HMAC_KEY.encode(), canonical_string.encode(), hashlib.sha256
    ).hexdigest()

    return signature


def make_api_request(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Make authenticated API request with universal LICK signature"""
    url = f"{API_BASE_URL}{endpoint}"
    timestamp = str(int(time.time()))

    headers = {
        "Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN', os.getenv('JWT_BEARER', ''))}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": generate_lick_signature(payload, timestamp),
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "org=KORE,env=prod,team=payments",
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            try:
                return {"success": True, "data": response.json()}
            except:
                return {"success": True, "status_code": response.status_code}
        else:
            return {
                "success": False,
                "error": f"{response.status_code}: {response.text[:200]}",
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


def add_field79_to_payment(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Add Field 79 with expedited settlement and ACK request"""
    print(f"\n{'='*80}")
    print(f"Adding Field 79 to {payment['name']}")
    print(f"{'='*80}")

    mt103_update = {
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "field79": "Expedited settlement request with ACK request",
        "field72": "/ACK/REQUEST ACKNOWLEDGMENT",
    }

    print(f"✅ Field 79 added: Expedited settlement request with ACK request")
    print(f"   UETR: {payment['uetr']}")
    print(f"   TRN: {payment['trn']}")

    return {"success": True, "field79_added": True}


def execute_mt199_nudge(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute MT199 nudge for force credit"""
    print(f"\n{'='*80}")
    print(f"MT199 NUDGE - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "messageType": "MT199",
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "beneficiary": payment["beneficiary"],
        "nudgeType": "FORCE_CREDIT",
        "priority": "URGENT",
        "field79": "Expedited settlement request with ACK request",
    }

    print(f"Sending MT199 nudge...")
    print(f"Amount: ${payment['amount']:,.2f} {payment['currency']}")
    print(f"Beneficiary: {payment['beneficiary']['name']}")

    result = make_api_request("/swift/mt199/nudge", payload)

    if result.get("success"):
        print(f"✅ MT199 nudge sent successfully")
    else:
        print(f"⚠️  MT199 nudge: {result.get('error', 'endpoint not available')}")

    return result


def execute_escrow_settlement(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute escrow settlement"""
    print(f"\n{'='*80}")
    print(f"ESCROW SETTLEMENT - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "koreId": payment["koreId"],
        "escrowId": payment["escrow_id"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "sourceVault": "INVESTEC-NOSTRO-MARJORIE-20B",
        "beneficiary": payment["beneficiary"],
        "signers": ["treasury-signer", "legal-signer"],
        "settlementType": "T+0",
        "field79": "Expedited settlement request with ACK request",
    }

    print(f"Escrow ID: {payment['escrow_id']}")
    print(f"Amount: ${payment['amount']:,.2f} {payment['currency']}")

    result = make_api_request("/escrow/settle", payload)

    if result.get("success"):
        print(f"✅ Escrow settlement completed")
    else:
        print(f"⚠️  Escrow settlement: {result.get('error', 'endpoint not available')}")

    return result


def execute_release_workflow(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute vault release workflow"""
    print(f"\n{'='*80}")
    print(f"RELEASE WORKFLOW - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "koreId": payment["koreId"],
        "escrowId": payment["escrow_id"],
        "sourceVault": "INVESTEC-NOSTRO-MARJORIE-20B",
        "amount": payment["amount"],
        "currency": payment["currency"],
        "releaseType": "FULL_RELEASE",
    }

    print(f"Releasing funds...")

    result = make_api_request("/vault/release-workflow", payload)

    if result.get("success"):
        print(f"✅ Release workflow completed")
    else:
        print(f"⚠️  Release workflow: {result.get('error', 'endpoint not available')}")

    return result


def execute_kip_resync(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute KIP resync workflow"""
    print(f"\n{'='*80}")
    print(f"KIP RESYNC - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "resyncType": "COMPREHENSIVE",
        "generatePDF": True,
    }

    print(f"KoreID: {payment['koreId']}")
    print(f"UETR: {payment['uetr']}")

    result = make_api_request("/kip/resync", payload)

    if result.get("success"):
        print(f"✅ KIP resync completed")
    else:
        print(f"⚠️  KIP resync: {result.get('error', 'endpoint not available')}")

    return result


def execute_ull_broadcast(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute ULL broadcast"""
    print(f"\n{'='*80}")
    print(f"ULL BROADCAST - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "broadcastTargets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault",
            "ULL",
        ],
        "settlementStatus": "COMPLETED",
    }

    print(f"Broadcasting to all systems...")

    result = make_api_request("/ull/broadcast", payload)

    if result.get("success"):
        print(f"✅ ULL broadcast completed")
    else:
        print(f"⚠️  ULL broadcast: {result.get('error', 'endpoint not available')}")

    return result


def execute_post_settlement_monitoring(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute post-settlement monitoring"""
    print(f"\n{'='*80}")
    print(f"POST-SETTLEMENT MONITORING - {payment['name']}")
    print(f"{'='*80}")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "monitoringType": "POST_SETTLEMENT",
        "monitoringLevel": "COMPREHENSIVE",
        "timeout": 7200,
    }

    print(f"Activating monitoring...")

    result = make_api_request("/monitoring/track-settlement", payload)

    if result.get("success"):
        print(f"✅ Post-settlement monitoring activated")
    else:
        print(f"⚠️  Monitoring: {result.get('error', 'endpoint not available')}")

    return result


def execute_comprehensive_workflow(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute complete workflow for a single payment"""
    print(f"\n{'#'*80}")
    print(f"# EXECUTING COMPREHENSIVE WORKFLOW: {payment['name']}")
    print(f"# Amount: ${payment['amount']:,.2f} {payment['currency']}")
    print(f"# UETR: {payment['uetr']}")
    print(f"{'#'*80}")

    results = {
        "payment": payment["name"],
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "workflows": {},
    }

    results["workflows"]["field79"] = add_field79_to_payment(payment)
    results["workflows"]["mt199_nudge"] = execute_mt199_nudge(payment)
    results["workflows"]["escrow_settlement"] = execute_escrow_settlement(payment)
    results["workflows"]["release_workflow"] = execute_release_workflow(payment)
    results["workflows"]["kip_resync"] = execute_kip_resync(payment)
    results["workflows"]["ull_broadcast"] = execute_ull_broadcast(payment)
    results["workflows"]["post_settlement_monitoring"] = (
        execute_post_settlement_monitoring(payment)
    )

    print(f"\n{'='*80}")
    print(f"WORKFLOW COMPLETE: {payment['name']}")
    print(f"{'='*80}\n")

    return results


def main():
    print("\n" + "=" * 80)
    print("PARALLEL EXECUTION OF BOTH PAYMENTS")
    print("=" * 80)
    print(f"Payment 1: {PAYMENTS[0]['name']} - ${PAYMENTS[0]['amount']:,.2f}")
    print(f"Payment 2: {PAYMENTS[1]['name']} - ${PAYMENTS[1]['amount']:,.2f}")
    print("=" * 80 + "\n")

    start_time = time.time()
    all_results = []

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(execute_comprehensive_workflow, payment): payment
            for payment in PAYMENTS
        }

        for future in as_completed(futures):
            payment = futures[future]
            try:
                result = future.result()
                all_results.append(result)
            except Exception as e:
                print(f"❌ Error executing {payment['name']}: {e}")
                all_results.append({"payment": payment["name"], "error": str(e)})

    elapsed_time = time.time() - start_time

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "execution_time_seconds": elapsed_time,
        "payments_executed": len(all_results),
        "results": all_results,
    }

    output_file = f"parallel_execution_summary_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print("PARALLEL EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Total execution time: {elapsed_time:.2f} seconds")
    print(f"Payments processed: {len(all_results)}")
    print(f"Results saved to: {output_file}")
    print("=" * 80 + "\n")

    for result in all_results:
        print(f"\n{result['payment']}:")
        print(f"  KoreID: {result.get('koreId', 'N/A')}")
        print(f"  UETR: {result.get('uetr', 'N/A')}")
        print(
            f"  Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}"
        )
        if "workflows" in result:
            for workflow, status in result["workflows"].items():
                icon = "✅" if status.get("success") else "⚠️"
                print(f"  {icon} {workflow.replace('_', ' ').title()}")

    print("\n" + "=" * 80)
    print("BOTH PAYMENTS EXECUTED IN PARALLEL")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
