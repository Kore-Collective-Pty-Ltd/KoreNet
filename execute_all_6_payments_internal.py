#!/usr/bin/env python3
"""
Execute all 6 payments from within the AKS cluster using internal gRPC endpoint.
This script runs in the toolbox pod and uses:
- gRPC for all payments via fabric-data.korenet-prod.svc.cluster.local:5001
"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

print("🔐 Loading Azure credentials from /tmp/azure_creds.json...")
with open("/tmp/azure_creds.json", "r") as f:
    azure_creds = json.load(f)

client_id = azure_creds.get("clientId")
client_secret = azure_creds.get("clientSecret")
tenant_id = azure_creds.get("tenantId")

print(f"✅ Loaded credentials (Client ID: {client_id[:20]}...)")


def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    vault_url = "https://koreconfigsa.vault.azure.net"

    print(f"🔑 Authenticating with Azure Key Vault: {vault_url}")
    credential = ClientSecretCredential(
        tenant_id=tenant_id, client_id=client_id, client_secret=client_secret
    )

    client = SecretClient(vault_url=vault_url, credential=credential)
    secret = client.get_secret("KORE-LICK-HMAC-KEY")
    return secret.value


def generate_lick_signature(payload_json, timestamp_ms, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    canonical_string = f"{payload_json}\n{timestamp_ms}"
    signature = hmac.new(
        hmac_key.encode("utf-8"), canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


payments = [
    {
        "id": 1,
        "beneficiary": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "62749749795",
        "branch": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting Pty Ltd",
        "method": "grpc",
    },
    {
        "id": 2,
        "beneficiary": "Corne Kotze",
        "bank": "First National Bank - Fusion Premier",
        "swift": "FIRNZAJJ",
        "account": "63143889898",
        "branch": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze - FNB Fusion Premier",
        "method": "grpc",
    },
    {
        "id": 3,
        "beneficiary": "Dawn Ford",
        "bank": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "account": "3803456114",
        "branch": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford - ABSA Cheque Account",
        "method": "grpc",
    },
    {
        "id": 4,
        "beneficiary": "Blackstone UK Investments Limited",
        "bank": "Wise Payments Limited",
        "swift": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "amount": 5000000.00,
        "currency": "GBP",
        "reference": "International payment to Blackstone UK",
        "method": "grpc",
    },
    {
        "id": 5,
        "beneficiary": "Nkeza trading and projects pty ltd",
        "bank": "Capitec Bank",
        "swift": "CABLZAJJ",
        "account": "1051447178",
        "branch": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading Pty Ltd",
        "method": "grpc",
    },
    {
        "id": 6,
        "beneficiary": "Victor",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "63054171491",
        "branch": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB Account",
        "method": "grpc",
    },
]

print("\n" + "=" * 80)
print("PAYMENT EXECUTION PLAN")
print("=" * 80)
print(f"Total Payments: {len(payments)}")
print(
    f"Total ZAR: R{sum(p['amount'] for p in payments if p['currency'] == 'ZAR'):,.2f}"
)
print(
    f"Total GBP: £{sum(p['amount'] for p in payments if p['currency'] == 'GBP'):,.2f}"
)
print("=" * 80)

print("\n🔐 Fetching LICK HMAC key from Azure Key Vault...")
lick_key = fetch_lick_hmac_key()
if not lick_key:
    print("❌ Failed to fetch LICK HMAC key")
    sys.exit(1)
print("✅ Retrieved LICK HMAC key")

GRPC_ENDPOINT = "fabric-data.korenet-prod.svc.cluster.local:5001"

print(f"\n📡 Using gRPC Endpoint: {GRPC_ENDPOINT}")
print(
    "🔧 Execution Method: All payments via gRPC Fabric with LICK authentication (port 5001)"
)

results = []

for payment in payments:
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} OF {len(payments)}")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    if "iban" in payment:
        print(f"IBAN: {payment['iban']}")
    else:
        print(f"Account: {payment['account']}")
        print(f"Branch Code: {payment['branch']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment['reference']}")
    print(f"Method: gRPC Fabric with LICK signing")
    print("-" * 80)

    timestamp_ms = int(time.time() * 1000)
    idempotency_key = f"payment-{payment['id']}-{timestamp_ms}"

    if payment["currency"] == "GBP":
        payload = {
            "iban": payment["iban"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
            "beneficiaryName": payment["beneficiary"],
        }
        service_method = "fabricdata.FabricData/ExecuteWiseGbpTransfer"
    else:
        payload = {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "beneficiaryName": payment["beneficiary"],
            "beneficiaryAccount": payment["account"],
            "beneficiaryBank": payment["bank"],
            "swiftCode": payment["swift"],
            "branchCode": payment["branch"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
        }
        service_method = "fabricdata.FabricData/ExecuteSaBankTransfer"

    payload_json = json.dumps(payload, sort_keys=True, default=str)
    signature = generate_lick_signature(payload_json, timestamp_ms, lick_key)

    print(f"🔐 Generated LICK signature: {signature[:32]}...")
    print(f"⏰ Timestamp: {timestamp_ms}")
    print(f"📋 Idempotency Key: {idempotency_key}")
    print(f"🎯 gRPC Service: {service_method}")
    print(f"🚀 Executing gRPC transfer request...")

    payload_file = f'/tmp/grpc_payload_{payment["id"]}.json'
    with open(payload_file, "w") as f:
        f.write(payload_json)

    cmd = [
        "grpcurl",
        "-plaintext",
        "-d",
        f"@{payload_file}",
        "-H",
        f"x-lick-ts: {timestamp_ms}",
        "-H",
        f"x-lick-sig: {signature}",
        "-H",
        f"idempotency-key: {idempotency_key}",
        GRPC_ENDPOINT,
        service_method,
    ]

    print(f"📤 Sending request to {GRPC_ENDPOINT}...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    print(f"\n{'='*60}")
    print("📥 PAYMENT EXECUTION RESULT")
    print("=" * 60)
    print(f"Return Code: {result.returncode}")

    if result.returncode == 0:
        print(f"✅ Payment #{payment['id']} SUCCESSFUL")
        try:
            response_data = json.loads(result.stdout)
            print(f"📄 Response: {json.dumps(response_data, indent=2, default=str)}")
            results.append(
                {
                    "payment_id": payment["id"],
                    "beneficiary": payment["beneficiary"],
                    "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                    "method": "gRPC",
                    "service": service_method,
                    "status": "success",
                    "response": response_data,
                }
            )
        except:
            print(f"📄 Response: {result.stdout}")
            results.append(
                {
                    "payment_id": payment["id"],
                    "beneficiary": payment["beneficiary"],
                    "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                    "method": "gRPC",
                    "service": service_method,
                    "status": "success",
                    "response": result.stdout,
                }
            )
    else:
        print(f"❌ Payment #{payment['id']} FAILED")
        if result.stderr:
            print(f"⚠️  Error Output:\n{result.stderr}")
        if result.stdout:
            print(f"📄 Standard Output:\n{result.stdout}")
        results.append(
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary"],
                "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                "method": "gRPC",
                "service": service_method,
                "status": "failed",
                "error": result.stderr or result.stdout,
            }
        )

print("\n" + "=" * 80)
print("EXECUTION SUMMARY")
print("=" * 80)
successful = sum(1 for r in results if r.get("status") == "success")
failed = sum(1 for r in results if r.get("status") == "failed")
print(f"Total Payments: {len(payments)}")
print(f"✅ Successful: {successful}")
print(f"❌ Failed: {failed}")

if successful > 0:
    print(f"\n✅ SUCCESSFUL PAYMENTS:")
    for r in results:
        if r.get("status") == "success":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")

if failed > 0:
    print(f"\n❌ FAILED PAYMENTS:")
    for r in results:
        if r.get("status") == "failed":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")
            print(f"    Error: {r.get('error', 'Unknown error')}")

print("=" * 80)

results_file = "/tmp/payment_results.json"
with open(results_file, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"\n📄 Detailed results saved to: {results_file}")

if failed > 0:
    print(f"\n⚠️  {failed} payment(s) failed. Please review the results above.")
    sys.exit(1)
else:
    print(f"\n🎉 All {successful} payments executed successfully!")
    sys.exit(0)


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
