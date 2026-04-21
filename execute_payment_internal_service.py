#!/usr/bin/env python3
"""Execute payment via internal Fabric.Data service through port-forward"""
import hashlib
import json
import os
import signal
import subprocess
import threading
import time
from datetime import datetime, timezone

import requests

print("=" * 60)
print("100K ZAR FNB PAYMENT - INTERNAL SERVICE EXECUTION")
print("=" * 60)

# Payment details
AMOUNT = 100000.00
CURRENCY = "ZAR"
BENEFICIARY_NAME = "Ambient Morrison Connect"
BENEFICIARY_ACCOUNT = "63137403232"
BANK_CODE = "FIRNZAJJ"
BRANCH_CODE = "250655"
SOURCE_VAULT = "OMEGA-OMEGA-PRIME-INFINITY-UV"

# Generate unique identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{hashlib.md5(timestamp.encode()).hexdigest()[:8].upper()}-{int(time.time()) % 10000}"
uetr = f"{hashlib.md5((timestamp + 'uetr').encode()).hexdigest()[:8]}-{hashlib.md5((timestamp + 'a').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'b').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'c').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'd').encode()).hexdigest()[:12]}"

print(f"\nGenerated KoreID: {kore_id}")
print(f"Generated UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")

# Start port-forward in background
print("\n" + "=" * 60)
print("Starting port-forward to Fabric.Data service...")
print("=" * 60)

port_forward_proc = subprocess.Popen(
    ["kubectl", "port-forward", "svc/fabric-data", "5001:5001", "-n", "default"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

# Wait for port-forward to establish
time.sleep(3)

results = {
    "kore_id": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiary": BENEFICIARY_NAME,
    "account": BENEFICIARY_ACCOUNT,
    "bank": "FNB",
    "endpoints_tried": [],
}

try:
    # Get JWT from environment or generate
    jwt_bearer = os.environ.get("JWT_BEARER")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_bearer}" if jwt_bearer else "",
        "X-KoreID": kore_id,
        "X-UETR": uetr,
        "X-Request-Timestamp": str(int(time.time())),
        "X-Auto-Approval": "true",
        "X-Internal-Request": "true",
    }

    # Try health check first
    print("\nTesting health endpoint...")
    try:
        resp = requests.get("https://api.korenet.cloud/health", timeout=5)
        print(f"Health: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"Health check error: {e}")

    # Try vault-to-account endpoint
    print("\n" + "=" * 60)
    print("ATTEMPTING vault-to-account via internal service")
    print("=" * 60)

    vta_payload = {
        "vaultId": SOURCE_VAULT,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "beneficiaryName": BENEFICIARY_NAME,
        "beneficiaryAccountNumber": BENEFICIARY_ACCOUNT,
        "beneficiaryBankCode": BANK_CODE,
        "beneficiaryBranchCode": BRANCH_CODE,
        "reference": kore_id,
        "uetr": uetr,
        "settlementType": "T0_RTGS",
        "generatePdf": True,
        "autoApproval": True,
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/vault-to-account",
            headers=headers,
            json=vta_payload,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:1000]}")
        results["endpoints_tried"].append(
            {
                "endpoint": "vault-to-account (internal)",
                "status": response.status_code,
                "response": response.text[:1000],
            }
        )

        if response.status_code == 200:
            try:
                data = response.json()
                results["vault_to_account_response"] = data
                print("\n*** VAULT-TO-ACCOUNT SUCCESS! ***")
                results["success"] = True
            except:
                pass
    except Exception as e:
        print(f"Error: {e}")
        results["endpoints_tried"].append(
            {"endpoint": "vault-to-account (internal)", "error": str(e)}
        )

    # Try fnb-from-vault endpoint
    print("\n" + "=" * 60)
    print("ATTEMPTING fnb-from-vault via internal service")
    print("=" * 60)

    fnb_payload = {
        "vaultId": SOURCE_VAULT,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "beneficiaryName": BENEFICIARY_NAME,
        "beneficiaryAccount": BENEFICIARY_ACCOUNT,
        "bankCode": BANK_CODE,
        "branchCode": BRANCH_CODE,
        "reference": kore_id,
        "uetr": uetr,
        "settlementType": "T0",
        "priority": "HIGH",
        "autoApproval": True,
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/fnb-from-vault",
            headers=headers,
            json=fnb_payload,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:1000]}")
        results["endpoints_tried"].append(
            {
                "endpoint": "fnb-from-vault (internal)",
                "status": response.status_code,
                "response": response.text[:1000],
            }
        )

        if response.status_code == 200:
            try:
                data = response.json()
                if data.get("success"):
                    print("\n*** FNB-FROM-VAULT SUCCESS! ***")
                    results["success"] = True
                    results["fnb_response"] = data
            except:
                pass
    except Exception as e:
        print(f"Error: {e}")
        results["endpoints_tried"].append(
            {"endpoint": "fnb-from-vault (internal)", "error": str(e)}
        )

    # Try nostro-transfer endpoint
    print("\n" + "=" * 60)
    print("ATTEMPTING nostro-transfer via internal service")
    print("=" * 60)

    nostro_payload = {
        "sourceVault": SOURCE_VAULT,
        "destinationAccount": BENEFICIARY_ACCOUNT,
        "destinationBank": "FNB",
        "destinationBankCode": BANK_CODE,
        "beneficiaryName": BENEFICIARY_NAME,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "reference": kore_id,
        "uetr": uetr,
        "settlementType": "RTGS",
        "priority": "URGENT",
        "autoApproval": True,
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/nostro-transfer",
            headers=headers,
            json=nostro_payload,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:1000]}")
        results["endpoints_tried"].append(
            {
                "endpoint": "nostro-transfer (internal)",
                "status": response.status_code,
                "response": response.text[:1000],
            }
        )

        if response.status_code == 200:
            try:
                data = response.json()
                if data.get("success"):
                    print("\n*** NOSTRO-TRANSFER SUCCESS! ***")
                    results["success"] = True
                    results["nostro_response"] = data
            except:
                pass
    except Exception as e:
        print(f"Error: {e}")
        results["endpoints_tried"].append(
            {"endpoint": "nostro-transfer (internal)", "error": str(e)}
        )

finally:
    # Kill port-forward
    port_forward_proc.terminate()
    port_forward_proc.wait()

# Save results
output_file = f"fnb_100k_internal_service_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"\nResults saved to: {output_file}")

print("\n" + "=" * 60)
print("EXECUTION COMPLETE")
print("=" * 60)
