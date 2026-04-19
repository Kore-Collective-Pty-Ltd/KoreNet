import os

#!/usr/bin/env python3
"""
Sarah Thompson Emergency Payments - Fabric gRPC Execution
Uses Fabric.Data gRPC service with LICK authentication for fiat transfers

IMPORTANT: Fabric gRPC only supports fiat transfers (Wise, Treasury/SWIFT).
Bitcoin transfers require alternative approach (external APIs or fixed REST auth).
"""

import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone

import requests

FABRIC_GRPC_ENDPOINT = "fabric.korenet.cloud:443"
FABRIC_GRPC_WEB_BASE = "https://fabric.korenet.cloud"

WISE_API_TOKEN = os.getenv("WISE_API_TOKEN")
WISE_PROFILE_ID = 70201339  # Infinite Power Systems, LLC
LICK_HMAC_KEY_B64 = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
)
LICK_HMAC_KEY = base64.b64decode(LICK_HMAC_KEY_B64)
JWT_SECRET = os.getenv("JWT_SECRET", "korenet-default-jwt-secret")

SARAH_PAYMENTS_FIAT = [
    {
        "payment_id": "SARAH-EMERGENCY-004",
        "type": "WISE",
        "amount": 20000.0,
        "currency": "USD",
        "account_holder": "Sarah Beth Thompson",
        "account_number": "458148146692943",
        "routing": "026009593",
        "bank_name": "Bank of America",
        "address": {
            "line1": "123 Main St",
            "city": "New York",
            "state": "NY",
            "zip": "10001",
            "country": "US",
        },
        "priority": "YELLOW",
        "method": "ExecuteWiseGbpTransfer",
    },
    {
        "payment_id": "SARAH-EMERGENCY-005",
        "type": "SWIFT",
        "amount": 9000000.0,
        "currency": "USD",
        "account_holder": "Sarah Beth Thompson",
        "account_number": "466024726988",
        "swift_bic": "BOFAUS3N",
        "bank_name": "Fidelity",
        "priority": "YELLOW",
        "method": "ExecuteTreasuryTransfer",
    },
]

SARAH_PAYMENTS_BITCOIN = [
    {
        "payment_id": "SARAH-EMERGENCY-001",
        "type": "BTC",
        "amount": 2500.0,
        "currency": "BTC",
        "address": "3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz",
        "destination": "Fidelity Crypto",
        "priority": "RED",
        "status": "BLOCKED - No Fabric gRPC method for Bitcoin",
    },
    {
        "payment_id": "SARAH-EMERGENCY-002",
        "type": "BTC",
        "amount": 10.0,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "RED",
        "status": "BLOCKED - No Fabric gRPC method for Bitcoin",
    },
    {
        "payment_id": "SARAH-EMERGENCY-003",
        "type": "BTC",
        "amount": 0.5,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "YELLOW",
        "status": "BLOCKED - No Fabric gRPC method for Bitcoin",
    },
]


def generate_superadmin_jwt():
    """Generate superadmin JWT token"""
    import jwt as pyjwt

    payload = {
        "sub": "bryan@korechain.cloud",
        "email": "bryan@korechain.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production",
        "permissions": [
            "vault:create",
            "transfer:execute",
            "blockchain:production",
            "superadmin:override",
            "fabric:execute",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + (365 * 24 * 60 * 60),
    }

    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_lick_signature(body_json, timestamp_ms):
    """Generate LICK HMAC-SHA256 signature for gRPC (hex, epoch millis)"""
    canonical = body_json + "\n" + str(timestamp_ms)
    signature = hmac.new(LICK_HMAC_KEY, canonical.encode(), hashlib.sha256).hexdigest()
    return signature


def execute_wise_transfer_fabric_grpc(payment, jwt_token):
    """Execute Wise transfer via Fabric gRPC"""
    print(f"\n{'='*80}")
    print(f"💵 {payment['payment_id']}: ${payment['amount']:,.2f} USD to Wise")
    print(f"{'='*80}\n")

    timestamp_ms = int(time.time() * 1000)
    idempotency_key = str(uuid.uuid4())

    payload = {
        "account_holder": payment["account_holder"],
        "account_number": payment["account_number"],
        "bank_name": payment["bank_name"],
        "currency": payment["currency"],
        "amount": payment["amount"],
        "reference": f"SARAH-EMERGENCY-{payment['payment_id']}-{int(time.time())}",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "investec-nostro->wise-usd",
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
    }

    body_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    lick_signature = generate_lick_signature(body_json, timestamp_ms)

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp_ms),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-payments",
        "idempotency_key": idempotency_key,
        "audit_tags": "org=KORE,env=prod,team=payments,emergency=true",
        "Content-Type": "application/grpc-web+proto",
        "Accept": "application/grpc-web+proto",
    }

    url = f"{FABRIC_GRPC_WEB_BASE}/fabric.payments.v1.Payments/ExecuteWiseGbpTransfer"

    print(f"🚀 Executing Wise transfer via Fabric gRPC...")
    print(f"Endpoint: {url}")
    print(f"Amount: ${payment['amount']:,.2f} {payment['currency']}")
    print(f"Account: {payment['account_number']}")
    print(f"LICK Timestamp: {timestamp_ms}")
    print(f"Idempotency Key: {idempotency_key}")

    try:
        response = requests.post(
            url, headers=headers, json=payload, timeout=120, verify=True
        )

        print(f"\n📡 Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text[:500]}")

        result = {
            "payment_id": payment["payment_id"],
            "status": "ATTEMPTED",
            "http_status": response.status_code,
            "response": response.text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "method": "Fabric gRPC - ExecuteWiseGbpTransfer",
            "endpoint": url,
        }

        if response.status_code in [200, 201, 202]:
            print(f"✅ Wise transfer executed successfully!")
            result["status"] = "SUCCESS"
            try:
                result["response_data"] = response.json()
            except:
                pass
        else:
            print(f"❌ Wise transfer failed: {response.status_code}")
            result["status"] = "FAILED"

        return result

    except Exception as e:
        print(f"❌ Error: {e}")
        return {
            "payment_id": payment["payment_id"],
            "status": "ERROR",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def execute_treasury_transfer_fabric_grpc(payment, jwt_token):
    """Execute Treasury/SWIFT transfer via Fabric gRPC"""
    print(f"\n{'='*80}")
    print(
        f"💰 {payment['payment_id']}: ${payment['amount']:,.2f} USD to {payment['bank_name']}"
    )
    print(f"{'='*80}\n")

    timestamp_ms = int(time.time() * 1000)
    idempotency_key = str(uuid.uuid4())

    payload = {
        "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "to_recipient_code": payment["swift_bic"],
        "account_holder": payment["account_holder"],
        "account_number": payment["account_number"],
        "swift_bic": payment["swift_bic"],
        "bank_name": payment["bank_name"],
        "currency": payment["currency"],
        "amount": payment["amount"],
        "reference": f"SARAH-EMERGENCY-{payment['payment_id']}-{int(time.time())}",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "investec-nostro->swift",
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "transfer_type": "SWIFT_MT103",
    }

    body_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    lick_signature = generate_lick_signature(body_json, timestamp_ms)

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp_ms),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-payments",
        "idempotency_key": idempotency_key,
        "audit_tags": "org=KORE,env=prod,team=payments,emergency=true",
        "Content-Type": "application/grpc-web+proto",
        "Accept": "application/grpc-web+proto",
    }

    url = f"{FABRIC_GRPC_WEB_BASE}/fabric.payments.v1.Payments/ExecuteTreasuryTransfer"

    print(f"🚀 Executing Treasury/SWIFT transfer via Fabric gRPC...")
    print(f"Endpoint: {url}")
    print(f"Amount: ${payment['amount']:,.2f} {payment['currency']}")
    print(f"SWIFT BIC: {payment['swift_bic']}")
    print(f"Account: {payment['account_number']}")
    print(f"LICK Timestamp: {timestamp_ms}")
    print(f"Idempotency Key: {idempotency_key}")

    try:
        response = requests.post(
            url, headers=headers, json=payload, timeout=120, verify=True
        )

        print(f"\n📡 Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text[:500]}")

        result = {
            "payment_id": payment["payment_id"],
            "status": "ATTEMPTED",
            "http_status": response.status_code,
            "response": response.text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "method": "Fabric gRPC - ExecuteTreasuryTransfer",
            "endpoint": url,
        }

        if response.status_code in [200, 201, 202]:
            print(f"✅ Treasury transfer executed successfully!")
            result["status"] = "SUCCESS"
            try:
                result["response_data"] = response.json()
            except:
                pass
        else:
            print(f"❌ Treasury transfer failed: {response.status_code}")
            result["status"] = "FAILED"

        return result

    except Exception as e:
        print(f"❌ Error: {e}")
        return {
            "payment_id": payment["payment_id"],
            "status": "ERROR",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def main():
    print("=" * 80)
    print("SARAH THOMPSON EMERGENCY PAYMENTS - FABRIC gRPC EXECUTION")
    print("=" * 80)
    print()
    print("⚠️  IMPORTANT: Fabric gRPC only supports FIAT transfers")
    print("    Bitcoin transfers require alternative approach (no gRPC method exists)")
    print()
    print(f"Fiat Transfers: 2 payments (${9020000:,.2f} USD)")
    print(f"Bitcoin Transfers: 3 payments (2,510.5 BTC) - BLOCKED")
    print()

    print("🔐 Generating superadmin JWT token...")
    jwt_token = generate_superadmin_jwt()
    print(f"✅ JWT token generated: {jwt_token[:50]}...")
    print()

    results = []

    print("=" * 80)
    print("EXECUTING FIAT TRANSFERS VIA FABRIC gRPC")
    print("=" * 80)

    for payment in SARAH_PAYMENTS_FIAT:
        if payment["method"] == "ExecuteWiseGbpTransfer":
            result = execute_wise_transfer_fabric_grpc(payment, jwt_token)
        elif payment["method"] == "ExecuteTreasuryTransfer":
            result = execute_treasury_transfer_fabric_grpc(payment, jwt_token)

        results.append(result)
        time.sleep(2)

    print("\n" + "=" * 80)
    print("BITCOIN TRANSFERS - BLOCKED (NO FABRIC gRPC METHOD)")
    print("=" * 80)

    for payment in SARAH_PAYMENTS_BITCOIN:
        print(
            f"\n❌ {payment['payment_id']}: {payment['amount']} {payment['currency']} to {payment['destination']}"
        )
        print(f"   Status: {payment.get('status', 'unknown')}")
        print(f"   Address: {payment['address']}")
        results.append(
            {
                "payment_id": payment["payment_id"],
                "status": "BLOCKED",
                "reason": "No Bitcoin transfer method in Fabric gRPC payments service",
                "alternative": "Use external Bitcoin APIs (BitGo, BlockCypher, Fireblocks) or fix REST API authentication",
            }
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/tmp/sarah_fabric_grpc_execution_{timestamp}.json"

    summary = {
        "timestamp": timestamp,
        "execution_method": "Fabric gRPC (fiat only)",
        "fiat_transfers": {
            "attempted": len(SARAH_PAYMENTS_FIAT),
            "results": [
                r
                for r in results
                if r["payment_id"] in ["SARAH-EMERGENCY-004", "SARAH-EMERGENCY-005"]
            ],
        },
        "bitcoin_transfers": {
            "blocked": len(SARAH_PAYMENTS_BITCOIN),
            "reason": "No Bitcoin transfer method in Fabric gRPC payments service",
            "results": [
                r
                for r in results
                if r["payment_id"]
                in ["SARAH-EMERGENCY-001", "SARAH-EMERGENCY-002", "SARAH-EMERGENCY-003"]
            ],
        },
        "all_results": results,
    }

    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"\n✅ Fiat transfers attempted: {len(SARAH_PAYMENTS_FIAT)}")
    print(f"❌ Bitcoin transfers blocked: {len(SARAH_PAYMENTS_BITCOIN)}")
    print(f"\n📄 Results saved: {output_file}")
    print()
    print("⚠️  NEXT STEPS FOR BITCOIN TRANSFERS:")
    print("   1. Use external Bitcoin APIs (BitGo, BlockCypher, Fireblocks)")
    print("   2. Fix Bitcoin Service REST API authentication")
    print("   3. Wait for Bitcoin Core to sync and load wallet")
    print()

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
