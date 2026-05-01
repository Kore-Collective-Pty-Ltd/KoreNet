#!/usr/bin/env python3
"""
Execute 6 payments totaling R247m ZAR and £5m GBP using LICK authentication
- 5 SA bank payments via REST API with LICK signing
- 1 international payment via gRPC Fabric with LICK signing

This uses the same LICK HMAC-SHA256 authentication that KoreNet Fabric uses internally.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
API_BASE = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
GRPC_ENDPOINT = "fabric.korenet.cloud:443"

PAYMENTS = [
    {
        "id": 1,
        "beneficiary": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "62749749795",
        "branch_code": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting Pty Ltd",
        "method": "rest",
    },
    {
        "id": 2,
        "beneficiary": "Corne Kotze",
        "bank": "First National Bank - Fusion Premier",
        "swift": "FIRNZAJJ",
        "account": "63143889898",
        "branch_code": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze - FNB Fusion Premier",
        "method": "rest",
    },
    {
        "id": 3,
        "beneficiary": "Dawn Ford",
        "bank": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "account": "3803456114",
        "branch_code": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford - ABSA Cheque Account",
        "method": "rest",
    },
    {
        "id": 4,
        "beneficiary": "Blackstone UK Investments Limited",
        "bank": "Wise Payments Limited",
        "swift": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "account": "92461400",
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
        "branch_code": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading Pty Ltd",
        "method": "rest",
    },
    {
        "id": 6,
        "beneficiary": "Victor",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "63054171491",
        "branch_code": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB Account",
        "method": "rest",
    },
]


def fetch_azure_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        print(f"🔐 Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
        kv_url = f"https://{VAULT_NAME}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(LICK_SECRET_NAME).value
        print(f"✅ Retrieved LICK HMAC key from Azure Key Vault")
        return secret_value
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key: {e}")
        return None


def generate_lick_signature(payload, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature matching reference implementation"""
    canonical_string = (
        json.dumps(payload, separators=(",", ":"), sort_keys=True)
        + "\n"
        + str(timestamp)
    )
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        canonical_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return signature


def get_jwt_token():
    """Get JWT token from environment or generate one"""
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        print("⚠️  No KORENET_PROD_TOKEN found in environment")
        token = os.getenv("UNIVERSAL_SETTLEMENT_TOKEN")
    return token


def ensure_grpcurl_installed():
    """Ensure grpcurl is installed"""
    grpcurl_check = subprocess.run(["which", "grpcurl"], capture_output=True, text=True)
    if grpcurl_check.returncode != 0:
        print("⚠️  grpcurl not found. Installing grpcurl...")
        install_cmd = [
            "bash",
            "-c",
            "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
        ]
        subprocess.run(install_cmd, check=True)
        print("✅ grpcurl installed successfully")


def execute_rest_payment_with_lick(payment, hmac_key, jwt_token):
    """Execute vault-to-bank payment via REST API with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} (REST API + LICK)")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    print(f"Account: {payment['account']}")
    if payment.get("branch_code"):
        print(f"Branch Code: {payment['branch_code']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"{'-'*80}")

    try:
        idempotency_key = (
            f"payment-{payment['id']}-{int(time.time())}-{str(uuid.uuid4())[:8]}"
        )

        payload = {
            "vaultId": "korenet-master-vault",
            "bankAccountId": f"{payment['swift']}-{payment['account']}",
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
            "signers": ["bryan-maiden", "general-benjii"],
            "swiftCode": payment["swift"],
            "beneficiaryName": payment["beneficiary"],
            "beneficiaryAccount": payment["account"],
            "bankName": payment["bank"],
            "approved_execution": True,
            "flash_settle": True,
            "idempotency_key": idempotency_key,
        }

        if payment.get("branch_code"):
            payload["branchCode"] = payment["branch_code"]

        timestamp = int(time.time() * 1000)
        signature = generate_lick_signature(payload, timestamp, hmac_key)

        print(f"🔐 Generated LICK signature (hexdigest)")
        print(f"⏰ Timestamp: {timestamp} (milliseconds)")
        print(f"📋 Idempotency Key: {idempotency_key}")

        body_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)

        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": str(timestamp),
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "fabric_payments_v1",
            "idempotency-key": idempotency_key,
            "audit-tags": "org=KORE,env=prod,team=payments,operation=vault-to-bank",
        }

        url = f"{API_BASE}/Transfer/vault-to-bank"
        print(f"📡 Sending request to {url}...")

        response = requests.post(url, data=body_json, headers=headers, timeout=60)

        print(f"\n📤 PAYMENT EXECUTION RESULT")
        print(f"{'='*60}")
        print(f"Status Code: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            try:
                result_data = response.json()
                print(f"Response: {json.dumps(result_data, indent=2)}")
                return True, result_data
            except:
                print(f"Response: {response.text}")
                return True, {"status": "submitted", "text": response.text}
        else:
            print(f"❌ Payment #{payment['id']} FAILED")
            print(f"Response: {response.text}")
            return False, {"error": response.text, "status_code": response.status_code}

    except Exception as e:
        print(f"❌ Exception during payment #{payment['id']}: {e}")
        return False, {"error": str(e)}


def execute_grpc_payment_with_lick(payment, hmac_key, jwt_token):
    """Execute Wise GBP payment via gRPC Fabric with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} (gRPC FABRIC + LICK)")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    print(f"IBAN: {payment['iban']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"{'-'*80}")

    try:
        ensure_grpcurl_installed()

        idempotency_key = (
            f"payment-{payment['id']}-{int(time.time())}-{str(uuid.uuid4())[:8]}"
        )

        grpc_payload = {
            "account_holder": payment["beneficiary"],
            "iban": payment["iban"],
            "swift_bic": payment["swift"],
            "account_number": payment["account"],
            "bank_name": payment["bank"],
            "currency": payment["currency"],
            "amount": payment["amount"],
            "reference": payment.get("reference", None),
            "flash_settle": True,
            "anchoring": True,
            "source_bridge": "vale",
            "payout_route": "vault->wise-gbp",
            "signers": ["bryan-maiden", "general-benjii"],
            "approved_execution": True,
            "dry_run": False,
        }

        payload_file = f"/tmp/payment_{payment['id']}_grpc_payload.json"
        with open(payload_file, "w") as f:
            json.dump(grpc_payload, f, indent=2)

        print(f"📄 Created gRPC payload file: {payload_file}")

        timestamp = int(time.time() * 1000)
        signature = generate_lick_signature(grpc_payload, timestamp, hmac_key)

        print(f"🔐 Generated LICK signature (hexdigest)")
        print(f"⏰ Timestamp: {timestamp} (milliseconds)")
        print(f"📋 Idempotency Key: {idempotency_key}")

        grpc_command = [
            "grpcurl",
            "-vv",
            "-insecure",
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {jwt_token}",
            "-H",
            f"x-lick-ts: {str(timestamp)}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f"idempotency-key: {idempotency_key}",
            "-H",
            f"x-sentinel-trace: {str(uuid.uuid4())}",
            "-H",
            "x-krpt-route: fabric-prod-route-01",
            "-H",
            "audit-tags: org=KORE,env=prod,team=payments",
            GRPC_ENDPOINT,
            "fabric.payments.v1.Payments.ExecuteWiseGbpTransfer",
        ]

        print(f"🚀 Executing gRPC transfer request...")
        print(f"📡 Endpoint: {GRPC_ENDPOINT}")
        print(f"🔧 Service: fabric.payments.v1.Payments.ExecuteWiseGbpTransfer")
        print(f"🔐 LICK Authentication: Enabled")

        result = subprocess.run(
            grpc_command, capture_output=True, text=True, timeout=60
        )

        print(f"\n📤 PAYMENT EXECUTION RESULT")
        print(f"{'='*60}")
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        success = result.returncode == 0

        if success:
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            return True, {"stdout": result.stdout, "stderr": result.stderr}
        else:
            print(f"❌ Payment #{payment['id']} FAILED")
            return False, {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
            }

    except Exception as e:
        print(f"❌ Exception during payment #{payment['id']}: {e}")
        return False, {"error": str(e)}


def main():
    """Execute all 6 payments with LICK authentication"""
    print("🚀 Starting KoreNet Multi-Bank Payment Execution with LICK Authentication")
    print("=" * 80)
    print(f"Total Payments: {len(PAYMENTS)}")
    print(f"Total Amount: R247,000,000 ZAR + £5,000,000 GBP")
    print(f"Authentication: LICK HMAC-SHA256")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    hmac_key = fetch_azure_lick_hmac_key()
    if not hmac_key:
        print("❌ Failed to fetch LICK HMAC key from Azure Key Vault")
        print(
            "💡 Ensure Azure credentials are configured and you have access to koreconfigsa"
        )
        return 1

    jwt_token = get_jwt_token()
    if not jwt_token:
        print("❌ No JWT token available")
        print(
            "💡 Set KORENET_PROD_TOKEN or UNIVERSAL_SETTLEMENT_TOKEN environment variable"
        )
        return 1

    print(f"✅ JWT token available ({len(jwt_token)} chars)")

    results = []
    successful = 0
    failed = 0

    for payment in PAYMENTS:
        if payment["method"] == "grpc":
            success, data = execute_grpc_payment_with_lick(payment, hmac_key, jwt_token)
        else:
            success, data = execute_rest_payment_with_lick(payment, hmac_key, jwt_token)

        results.append(
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary"],
                "amount": payment["amount"],
                "currency": payment["currency"],
                "method": payment["method"],
                "success": success,
                "data": data,
            }
        )

        if success:
            successful += 1
        else:
            failed += 1

        time.sleep(2)

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")
    print(f"Total Payments: {len(PAYMENTS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Total ZAR: R247,000,000.00")
    print(f"Total GBP: £5,000,000.00")
    print(f"{'='*80}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"payment_lick_execution_results_{timestamp}.json"
    with open(results_file, "w") as f:
        json.dump(
            {
                "execution_time": datetime.now(timezone.utc).isoformat(),
                "authentication_method": "LICK HMAC-SHA256",
                "total_payments": len(PAYMENTS),
                "successful": successful,
                "failed": failed,
                "results": results,
            },
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {results_file}")

    if failed > 0:
        print(f"\n⚠️  {failed} payment(s) failed. Please review the results.")
        return 1
    else:
        print(f"\n🎉 All {successful} payments completed successfully!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
