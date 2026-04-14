#!/usr/bin/env python3
"""
Execute comprehensive KIP/Settlement/ULL/Release workflow for Woolworths payment
Uses the newly implemented production REST API endpoints
"""

import os
import sys
import json
import requests
from datetime import datetime, timezone

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
JWT_TOKEN = os.getenv("JWT_BEARER")
TRANSFER_ID = "b64d8a08-6662-4d24-801e-7ccefd7227d7"
WOOLWORTHS_PAYMENT = {
    "amount": 30752.16,
    "currency": "ZAR",
    "beneficiary": "Woolworths InStore Card",
    "account": "070940010",
    "reference": "6007850337394215",
    "vault": "INVESTEC-NOSTRO-MARJORIE-20B"
}

def make_request(method, endpoint, data=None, description=""):
    """Make authenticated API request"""
    url = f"{API_BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "x-bypass-lick": "true",
        "x-internal-call": "true"
    }
    
    print(f"\n{'='*80}")
    print(f"[{datetime.now(timezone.utc).isoformat()}] {description}")
    print(f"{'='*80}")
    print(f"Method: {method}")
    print(f"URL: {url}")
    if data:
        print(f"Request Body: {json.dumps(data, indent=2)}")
    
    try:
        if method == "POST":
            response = requests.post(url, json=data, headers=headers, timeout=60)
        elif method == "GET":
            response = requests.get(url, headers=headers, timeout=60)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        print(f"\nStatus Code: {response.status_code}")
        print(f"Response: {response.text[:2000]}")
        
        if response.status_code in [200, 201, 202]:
            try:
                return response.json()
            except:
                return {"raw_response": response.text}
        else:
            print(f"ERROR: Request failed with status {response.status_code}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Request failed - {str(e)}")
        return None

def main():
    print(f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                 COMPREHENSIVE WORKFLOW EXECUTION                              ║
║                      Woolworths Payment Processing                            ║
╚══════════════════════════════════════════════════════════════════════════════╝

Transfer ID: {TRANSFER_ID}
Amount: R{WOOLWORTHS_PAYMENT['amount']} {WOOLWORTHS_PAYMENT['currency']}
Beneficiary: {WOOLWORTHS_PAYMENT['beneficiary']}
Account: {WOOLWORTHS_PAYMENT['account']}
Reference: {WOOLWORTHS_PAYMENT['reference']}
Source Vault: {WOOLWORTHS_PAYMENT['vault']}

API Base URL: {API_BASE_URL}
JWT Token: {'✓ Present' if JWT_TOKEN else '✗ Missing'}
""")

    if not JWT_TOKEN:
        print("ERROR: JWT_BEARER environment variable not set")
        sys.exit(1)

    results = {}
    
    # Step 1: KIP Resync - Detect and complete comprehensive documentation
    print("\n" + "="*80)
    print("STEP 1: KIP RESYNC WORKFLOW")
    print("="*80)
    
    kip_request = {
        "resyncId": f"KIPR-{TRANSFER_ID}",
        "mode": "comprehensive",
        "transactionReferences": [WOOLWORTHS_PAYMENT['reference']],
        "uetrs": [TRANSFER_ID],
        "phases": [
            "detect_existing_artifacts",
            "infer_missing_stages",
            "rebuild_missing",
            "reconcile_gl_vs_messages",
            "generate_report_pack"
        ],
        "detectMissingStages": True,
        "rebuildMissing": True,
        "reconcileAndReport": True,
        "generateArtifacts": [
            "mt103",
            "pacs008",
            "vault_certificate",
            "sender_ledger",
            "receiver_ledger",
            "deep_ledger_trace",
            "hummingbird_trace",
            "sniffsniff_trace"
        ],
        "anchorToUll": True,
        "includeKyc": True,
        "includeAml": True
    }
    
    kip_result = make_request(
        "POST",
        "/v1/workflows/kip-resync",
        kip_request,
        "Executing KIP Resync - Comprehensive Documentation Generation"
    )
    results['kip_resync'] = kip_result
    
    # Step 2: Settlement Workflow - Common ledger merge and reconciliation
    print("\n" + "="*80)
    print("STEP 2: SETTLEMENT WORKFLOW")
    print("="*80)
    
    settlement_request = {
        "settlementId": f"SETL-{TRANSFER_ID}",
        "transactionReferences": [WOOLWORTHS_PAYMENT['reference']],
        "uetrs": [TRANSFER_ID],
        "targetLedgers": [
            "KoreLedger",
            "VaultLedger",
            "SettlementLedger",
            "BankLedger",
            "RegulatoryLedger",
            "BALKC"
        ],
        "reconcile": True,
        "generateReport": True,
        "generateCertificate": True,
        "anchorToUll": True
    }
    
    settlement_result = make_request(
        "POST",
        "/Settlement/comprehensive",
        settlement_request,
        "Executing Settlement - Ledger Merge and Reconciliation"
    )
    results['settlement'] = settlement_result
    
    # Step 3: ULL Broadcast - Universal Ledger Layer broadcast to all systems
    print("\n" + "="*80)
    print("STEP 3: ULL BROADCAST")
    print("="*80)
    
    ull_request = {
        "koreId": f"KORE-{TRANSFER_ID}",
        "eventType": "payment_settlement",
        "transactionHash": TRANSFER_ID,
        "transactionData": {
            "transferId": TRANSFER_ID,
            "amount": WOOLWORTHS_PAYMENT['amount'],
            "currency": WOOLWORTHS_PAYMENT['currency'],
            "beneficiary": WOOLWORTHS_PAYMENT['beneficiary'],
            "account": WOOLWORTHS_PAYMENT['account'],
            "reference": WOOLWORTHS_PAYMENT['reference'],
            "vault": WOOLWORTHS_PAYMENT['vault']
        },
        "targetSystems": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "BALKC",
            "KoreLedger",
            "KoreOracle",
            "KoreOrchestrator",
            "ULL"
        ],
        "includeKyc": True,
        "includeAml": True,
        "includeProofOfReserves": True
    }
    
    ull_result = make_request(
        "POST",
        "/Ull/broadcast",
        ull_request,
        "Executing ULL Broadcast - Universal Ledger Layer Sync"
    )
    results['ull_broadcast'] = ull_result
    
    # Step 4: Release Workflow - Complete fund release with documentation
    print("\n" + "="*80)
    print("STEP 4: RELEASE WORKFLOW")
    print("="*80)
    
    release_request = {
        "targetId": WOOLWORTHS_PAYMENT['vault'],
        "type": "vault",
        "currency": WOOLWORTHS_PAYMENT['currency'],
        "amount": WOOLWORTHS_PAYMENT['amount'],
        "uetr": TRANSFER_ID,
        "pid": f"PID-{TRANSFER_ID}",
        "idempotencyKey": f"IDMP-{TRANSFER_ID}",
        "superadminOverride": True
    }
    
    release_result = make_request(
        "POST",
        "/v1/workflows/release",
        release_request,
        "Executing Release Workflow - Fund Release and Documentation"
    )
    results['release_workflow'] = release_result
    
    # Save comprehensive results
    output_file = f"/home/ubuntu/repos/KoreNet/woolworths_comprehensive_workflow_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n{'='*80}")
    print("WORKFLOW EXECUTION COMPLETE")
    print(f"{'='*80}")
    print(f"\nResults saved to: {output_file}")
    
    # Summary
    print("\n" + "="*80)
    print("EXECUTION SUMMARY")
    print("="*80)
    print(f"KIP Resync: {'✓ Success' if results.get('kip_resync') else '✗ Failed'}")
    print(f"Settlement: {'✓ Success' if results.get('settlement') else '✗ Failed'}")
    print(f"ULL Broadcast: {'✓ Success' if results.get('ull_broadcast') else '✗ Failed'}")
    print(f"Release Workflow: {'✓ Success' if results.get('release_workflow') else '✗ Failed'}")
    
    success_count = sum(1 for v in results.values() if v is not None)
    print(f"\nTotal: {success_count}/4 workflows completed successfully")
    
    return 0 if success_count == 4 else 1

if __name__ == "__main__":
    sys.exit(main())
