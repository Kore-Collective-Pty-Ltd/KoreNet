#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Execute REAL Workflows for Both Payments in Parallel
- 200M USD Emirates Islamic Bank (via JPMorgan)
- 25M USD Wells Fargo

Workflows: MT199 nudge, Escrow settlement, Release workflow, KIP resync, ULL broadcast, Post-settlement monitoring
Authentication: Production JWT Bearer token
Mode: PRODUCTION (no simulations)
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

results = {}

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_BEARER = os.getenv("JWT_BEARER", "")
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
PAYMENTS = [
    {
        "name": "Emirates 200M USD",
        "amount": 200000000.00,
        "currency": "USD",
        "koreId": "72a721a7-9ae5-4304-9f5e-a8e4d857a2b3",
        "uetr": "3d7370bf-4401-48c2-ac35-c3e87f6e7640",
        "trn": "PAY-20251029-CE2FF8F5",
        "escrow_id": "0x6bf8add3a4ee4c548bebac63f5f96b47db174758",
        "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "beneficiary": {
            "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "account": "3708501517102",
            "swift": "MEBLAEADXXX",
            "bank": "EMIRATES ISLAMIC BANK (P.J.S.C)",
        },
        "correspondent_bank": "JPMorgan Chase Bank N.A.",
        "correspondent_swift": "CHASUS33XXX",
        "field_79": "Expedited settlement request with ACK request",
    },
    {
        "name": "Wells Fargo 25M USD",
        "amount": 25000000.00,
        "currency": "USD",
        "koreId": "KORE-WF-25M-1762981102-FEAC9BC8",
        "uetr": "60ebd745-44f4-48ea-a996-2ed0f048d71d",
        "trn": "PAY-20251112-EDF50A9B",
        "escrow_id": "ESCROW-WF-25M-1762981102",
        "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "beneficiary": {
            "name": "Wells Fargo Account Holder",
            "account": "1301599765",
            "swift": "WFBIUS6SXXX",
            "bank": "WELLS FARGO BANK",
        },
        "correspondent_bank": "JPMorgan Chase Bank N.A.",
        "correspondent_swift": "CHASUS33XXX",
        "field_79": "Expedited settlement request with ACK request",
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


def make_authenticated_request(
    endpoint: str, payload: Dict[str, Any], method: str = "POST"
) -> Dict[str, Any]:
    """Make authenticated API request with JWT and LICK signing"""
    timestamp = str(int(time.time() * 1000))
    signature = generate_lick_signature(payload, timestamp)

    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "production",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "org=KORE,env=prod,team=payments",
    }

    try:
        url = f"{API_BASE_URL}/{endpoint}"
        if method == "POST":
            response = requests.post(url, json=payload, headers=headers, timeout=60)
        else:
            response = requests.get(url, headers=headers, timeout=60)

        return {
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 202],
            "data": response.json() if response.content else {},
            "error": (
                None
                if response.status_code in [200, 201, 202]
                else f"HTTP {response.status_code}"
            ),
        }
    except requests.exceptions.RequestException as e:
        return {"status_code": 0, "success": False, "data": {}, "error": str(e)}


def execute_mt199_nudge(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute MT199 nudge for force credit"""
    print(f"📨 [{payment['name']}] Sending MT199 nudge...")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "beneficiaryBank": payment["beneficiary"]["swift"],
        "beneficiaryAccount": payment["beneficiary"]["account"],
        "beneficiaryName": payment["beneficiary"]["name"],
        "field79": payment["field_79"],
        "field72": "/ACK/REQUEST ACKNOWLEDGMENT",
        "forceCredit": True,
        "priority": "URGENT",
        "settlementMethod": "T+0_IMMEDIATE",
    }

    result = make_authenticated_request("swift/mt199/nudge", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] MT199 nudge sent successfully")
    else:
        print(
            f"❌ [{payment['name']}] MT199 nudge failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_escrow_settlement(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute escrow settlement with T+0"""
    print(f"🔒 [{payment['name']}] Executing escrow settlement...")

    payload = {
        "koreId": payment["koreId"],
        "escrowId": payment["escrow_id"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "vaultId": payment["vault_id"],
        "beneficiaryAccount": payment["beneficiary"]["account"],
        "beneficiaryName": payment["beneficiary"]["name"],
        "settlementType": "T+0_FLASH",
        "releaseConditions": ["bank_credit_confirmation", "treasury_approval"],
        "authorizedSigners": ["bryan-maiden", "general-benjii"],
        "useKoreOrchestrator": True,
        "useKoreRouter": True,
        "useEscrowSmartContract": True,
    }

    result = make_authenticated_request("escrow/settlement/execute", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] Escrow settlement executed")
    else:
        print(
            f"❌ [{payment['name']}] Escrow settlement failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_release_workflow(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute post-payment release workflow"""
    print(f"🔓 [{payment['name']}] Executing release workflow...")

    payload = {
        "koreId": payment["koreId"],
        "vaultId": payment["vault_id"],
        "escrowId": payment["escrow_id"],
        "releaseType": "FULL",
        "workflow": [
            "release_funds",
            "dissolve_pairings",
            "sync_master_vault",
            "broadcast_ull",
            "reinstate_pairings",
        ],
        "preserveAccounts": [
            "INVESTEC-NOSTRO-MARJORIE-20B",
            "BOC-ESCROW-MARJORIE-20B-USD",
        ],
    }

    result = make_authenticated_request("vault/release/workflow", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] Release workflow completed")
    else:
        print(
            f"❌ [{payment['name']}] Release workflow failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_kip_resync(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute KIP resync workflow"""
    print(f"🔄 [{payment['name']}] Executing KIP resync...")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "forceRebuild": True,
        "missingStages": [
            "INITIATION",
            "COMPLIANCE",
            "VAULT_OPS",
            "DISPATCH",
            "SETTLEMENT",
            "POSTING",
            "PROTECTIONS",
        ],
        "generatePdf": True,
        "includeAllTraces": True,
    }

    result = make_authenticated_request("kip/resync", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] KIP resync completed")
    else:
        print(
            f"❌ [{payment['name']}] KIP resync failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_ull_broadcast(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute ULL broadcast to all systems"""
    print(f"📡 [{payment['name']}] Broadcasting to ULL...")

    payload = {
        "koreId": payment["koreId"],
        "eventType": "SETTLEMENT_COMPLETE",
        "eventData": {
            "uetr": payment["uetr"],
            "trn": payment["trn"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": "UNCONFIRMED",
        },
        "targetSystems": [
            "KORENETWORK",
            "KOREPULSE",
            "KOREGUARD",
            "KOREROUTER",
            "KORESETTLEMENT",
            "MASTERVAULT",
            "ULL",
        ],
    }

    result = make_authenticated_request("ull/broadcast", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] ULL broadcast completed")
    else:
        print(
            f"❌ [{payment['name']}] ULL broadcast failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_post_settlement_monitoring(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute post-settlement monitoring"""
    print(f"👁️ [{payment['name']}] Starting post-settlement monitoring...")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "monitoringDuration": 7200,  # 2 hours
        "escalationThreshold": 120,  # 2 minutes
        "checkInterval": 30,  # 30 seconds
        "notifyOnStatus": ["UNCONFIRMED", "FAILED", "PENDING_MANUAL"],
    }

    result = make_authenticated_request("monitoring/post-settlement", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] Post-settlement monitoring started")
    else:
        print(
            f"❌ [{payment['name']}] Post-settlement monitoring failed: {result.get('error', 'Unknown error')}"
        )

    return result


def generate_consolidated_pdf(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Generate consolidated PDF pack with all documentation"""
    print(f"📄 [{payment['name']}] Generating consolidated PDF pack...")

    payload = {
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "trn": payment["trn"],
        "pid": f"PID-{payment['koreId'][:8]}",
        "includeTransactionCore": True,
        "includeMessagingEvidence": True,
        "includeVaultEvidence": True,
        "includeComplianceApprovals": True,
        "includeLedgerNotifications": True,
        "includeTraces": True,
        "includeConfirmations": True,
        "includeAssuranceAnchors": True,
        "deepLedgerLevels": [3, 4],
        "hummingbirdLevels": [2, 3, 4, 5],
        "sniffsniffLevels": [2, 3, 4, 5],
        "includeDeepDownstreamTrace": True,
        "outputFormat": "PDF",
        "letterheadTemplate": "KORE_COLLECTIVE",
        "includeDigitalNotarization": True,
    }

    result = make_authenticated_request("postpaymentreport/generate", payload)

    if result["success"]:
        print(f"✅ [{payment['name']}] Consolidated PDF generated")
    else:
        print(
            f"❌ [{payment['name']}] PDF generation failed: {result.get('error', 'Unknown error')}"
        )

    return result


def execute_comprehensive_workflow(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute complete workflow for a single payment"""
    print(f"\n{'='*80}")
    print(f"🚀 EXECUTING REAL WORKFLOWS: {payment['name']}")
    print(f"   Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"   KoreID: {payment['koreId']}")
    print(f"   UETR: {payment['uetr']}")
    print(f"   TRN: {payment['trn']}")
    print(f"{'='*80}\n")

    workflow_results = {
        "payment": payment["name"],
        "koreId": payment["koreId"],
        "uetr": payment["uetr"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workflows": {},
    }

    workflow_results["workflows"]["mt199_nudge"] = execute_mt199_nudge(payment)
    time.sleep(1)

    workflow_results["workflows"]["escrow_settlement"] = execute_escrow_settlement(
        payment
    )
    time.sleep(1)

    workflow_results["workflows"]["release_workflow"] = execute_release_workflow(
        payment
    )
    time.sleep(1)

    workflow_results["workflows"]["kip_resync"] = execute_kip_resync(payment)
    time.sleep(1)

    workflow_results["workflows"]["ull_broadcast"] = execute_ull_broadcast(payment)
    time.sleep(1)

    workflow_results["workflows"]["post_settlement_monitoring"] = (
        execute_post_settlement_monitoring(payment)
    )
    time.sleep(1)

    workflow_results["workflows"]["consolidated_pdf"] = generate_consolidated_pdf(
        payment
    )

    all_success = all(
        result.get("success", False)
        for result in workflow_results["workflows"].values()
    )

    workflow_results["overall_status"] = "SUCCESS" if all_success else "PARTIAL_SUCCESS"

    print(f"\n{'='*80}")
    print(
        f"{'✅' if all_success else '⚠️'} [{payment['name']}] Workflow Status: {workflow_results['overall_status']}"
    )
    print(f"{'='*80}\n")

    return workflow_results


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("🚀 EXECUTING REAL WORKFLOWS FOR BOTH PAYMENTS IN PARALLEL")
    print("=" * 80)
    print(f"Mode: PRODUCTION")
    print(f"Authentication: JWT Bearer + LICK HMAC-SHA256")
    print(f"Payments: {len(PAYMENTS)}")
    print("=" * 80 + "\n")

    if not JWT_BEARER:
        print("❌ ERROR: JWT_BEARER token not found in environment")
        return {"error": "Missing JWT_BEARER token"}

    all_results = []
    start_time = time.time()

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
                all_results.append(
                    {
                        "payment": payment["name"],
                        "error": str(e),
                        "overall_status": "FAILED",
                    }
                )

    execution_time = time.time() - start_time

    summary = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_time_seconds": round(execution_time, 2),
        "total_payments": len(PAYMENTS),
        "successful_payments": len(
            [r for r in all_results if r.get("overall_status") == "SUCCESS"]
        ),
        "results": all_results,
    }

    output_file = f"real_workflows_execution_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print("🎉 REAL WORKFLOWS EXECUTION COMPLETED")
    print("=" * 80)
    print(f"Total Execution Time: {execution_time:.2f} seconds")
    print(
        f"Successful Payments: {summary['successful_payments']}/{summary['total_payments']}"
    )
    print(f"Results saved to: {output_file}")
    print("=" * 80 + "\n")

    return summary


if __name__ == "__main__":
    main()
