#!/usr/bin/env python3
"""
Omega Omega Prime Infinity UV - Dual Payment Execution via gRPC Fabric
======================================================================
Server-side execution with LICK HMAC authentication for:
1. R2,500,000 ZAR to DR LI STRYDOM at ABSA (4051895797) - T+0 Domestic
2. EUR 45,000 to Stefano Ravera at Revolut (IT94J0366901600659444437565) - T+0 International

Uses gRPC Fabric service with proper LICK signature (hex HMAC-SHA256).
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

# Add proto path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Fabric.Data/Protos"))

import grpc
import requests

from payments_pb2 import ExecuteTreasuryTransferRequest
from payments_pb2_grpc import PaymentsStub

# Configuration - Multiple endpoints to try
FABRIC_ENDPOINTS = [
    "fabric.korenet.cloud:443",
]

# Get credentials from environment
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_SECRET = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()# Payment configurations
PAYMENT_1_ZAR = {
    "name": "Payment 1: R2.5M ZAR to DR LI STRYDOM",
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "ABSA-ZA",
    "account_holder": "DR LI STRYDOM",
    "account_number": "4051895797",
    "swift_bic": "ABSAZAJJ",
    "bank_name": "ABSA Bank Limited",
    "currency": "ZAR",
    "amount": 2500000.0,
    "reference": "OMEGA OMEGA PRIME INFINITY UV - DR LI STRYDOM T+0 Settlement",
    "payout_route": "sarb-samos->absa",
    "transfer_type": "NOSTRO_BANK_TRANSFER",
    "risk": "domestic",
}

PAYMENT_2_EUR = {
    "name": "Payment 2: EUR 45,000 to Stefano Ravera",
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "REVOLUT-IT",
    "account_holder": "Stefano Ravera",
    "account_number": "IT94J0366901600659444437565",  # IBAN
    "iban": "IT94J0366901600659444437565",
    "swift_bic": "REVOITM2",
    "bank_name": "Revolut Bank UAB",
    "bank_address": "Via Dante 7, 20123, Milano (MI), Italy",
    "correspondent_bic": "CHASDEFX",
    "currency": "EUR",
    "amount": 45000.0,
    "reference": "OMEGA OMEGA PRIME INFINITY UV - Stefano Ravera T+0 Settlement",
    "payout_route": "investec->chasdefx->revoitm2",
    "transfer_type": "SWIFT_SEPA_TRANSFER",
    "risk": "international",
}


def generate_lick_signature(body_json: str, timestamp: int, hmac_secret: str) -> str:
    """
    Generate LICK HMAC-SHA256 signature matching Fabric gRPC requirements.
    Canonical string: body_json + newline + timestamp
    Output: lowercase hex digest
    """
    secret_bytes = hmac_secret.encode("utf-8")
    canonical_string = f"{body_json}\n{timestamp}"

    signature = hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()  # Lowercase hex as per runbook

    return signature


def create_grpc_channel(endpoint: str):
    """Create gRPC channel with TLS"""
    credentials = grpc.ssl_channel_credentials()
    channel = grpc.secure_channel(endpoint, credentials)
    return channel


def execute_payment_grpc(channel, payment_config: dict) -> dict:
    """Execute a single payment via gRPC Fabric with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING: {payment_config['name']}")
    print(f"{'='*80}")

    stub = PaymentsStub(channel)

    # Generate identifiers
    kore_id = f"{datetime.now().strftime('%d%m%y%H')}/{uuid.uuid4().hex[:8]}"
    uetr = str(uuid.uuid4())

    # Build request
    request = ExecuteTreasuryTransferRequest(
        from_vault_id=payment_config["from_vault_id"],
        to_recipient_code=payment_config["to_recipient_code"],
        account_holder=payment_config["account_holder"],
        account_number=payment_config["account_number"],
        swift_bic=payment_config["swift_bic"],
        bank_name=payment_config["bank_name"],
        currency=payment_config["currency"],
        amount=payment_config["amount"],
        reference=payment_config.get("reference", ""),
        flash_settle=True,
        anchoring=True,
        source_bridge="investec-nostro",
        payout_route=payment_config["payout_route"],
        signers=["bryan-maiden", "general-benjii"],
        approved_execution=True,
        dry_run=False,
        transfer_type=payment_config["transfer_type"],
    )

    # Build canonical JSON for LICK signature
    timestamp = int(time.time())
    request_dict = {
        "from_vault_id": request.from_vault_id,
        "to_recipient_code": request.to_recipient_code,
        "account_holder": request.account_holder,
        "account_number": request.account_number,
        "swift_bic": request.swift_bic,
        "bank_name": request.bank_name,
        "currency": request.currency,
        "amount": request.amount,
        "reference": request.reference,
        "flash_settle": request.flash_settle,
        "anchoring": request.anchoring,
        "source_bridge": request.source_bridge,
        "payout_route": request.payout_route,
        "signers": list(request.signers),
        "approved_execution": request.approved_execution,
        "dry_run": request.dry_run,
        "transfer_type": request.transfer_type,
    }
    body_json = json.dumps(request_dict, separators=(",", ":"), sort_keys=True)

    # Generate LICK signature
    signature = generate_lick_signature(body_json, timestamp, LICK_HMAC_SECRET)

    print(f"Payment Details:")
    print(f"   Amount: {payment_config['currency']} {payment_config['amount']:,.2f}")
    print(f"   Beneficiary: {payment_config['account_holder']}")
    print(f"   Account: {payment_config['account_number']}")
    print(f"   Bank: {payment_config['bank_name']} ({payment_config['swift_bic']})")
    print(f"   Route: {payment_config['payout_route']}")
    print(f"   Risk: {payment_config['risk']}")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")
    print(f"\nLICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {signature[:32]}...")

    # Build gRPC metadata
    metadata = [
        ("authorization", f"Bearer {JWT_TOKEN}"),
        ("x-lick-ts", str(timestamp)),
        ("x-lick-sig", signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", payment_config["payout_route"].split("->")[0]),
        ("idempotency_key", str(uuid.uuid4())),
        ("content-type", "application/grpc"),
    ]

    try:
        print(f"\nExecuting gRPC call...")
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=120)

        print(f"\nPayment Successful!")
        print(f"   Transfer ID: {response.transfer_id}")
        print(f"   Status: {response.status}")
        print(f"   KoreID: {response.kore_id}")
        print(f"   Provider Reference: {response.provider_reference}")

        return {
            "success": True,
            "payment": payment_config["name"],
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id or kore_id,
            "uetr": uetr,
            "provider_reference": response.provider_reference,
            "mt103_base64": response.mt103_base64,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }
    except grpc.RpcError as e:
        print(f"\nPayment Failed (gRPC Error)!")
        print(f"   Status Code: {e.code()}")
        print(f"   Details: {e.details()}")
        return {
            "success": False,
            "payment": payment_config["name"],
            "error": f"{e.code()}: {e.details()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }
    except Exception as e:
        print(f"\nPayment Failed (Exception)!")
        print(f"   Error: {str(e)}")
        return {
            "success": False,
            "payment": payment_config["name"],
            "error": str(e),
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }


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
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Execute dual payments via gRPC Fabric with LICK authentication"""
    print("\n" + "=" * 80)
    print("OMEGA OMEGA PRIME INFINITY UV - DUAL PAYMENT EXECUTION")
    print("gRPC Fabric with LICK HMAC Authentication (Server-Side)")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(
        f"Execution ID: OMEGA-GRPC-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )
    print("=" * 80)

    # Validate credentials
    if not JWT_TOKEN:
        print("\nERROR: JWT_BEARER environment variable not set")
        print("Please set JWT_BEARER with a valid production token")
        sys.exit(1)

    if not LICK_HMAC_SECRET:
        print("\nERROR: KORE_LICK_HMAC_KEY environment variable not set")
        print("Please set KORE_LICK_HMAC_KEY with the LICK HMAC secret")
        sys.exit(1)

    print(f"\nCredentials loaded:")
    print(
        f"   JWT Token: {JWT_TOKEN[:20]}...{JWT_TOKEN[-10:]}"
        if len(JWT_TOKEN) > 30
        else f"   JWT Token: [set]"
    )
    print(f"   LICK HMAC Key: [set, {len(LICK_HMAC_SECRET)} chars]")

    results = []

    # Try each endpoint until one works
    for endpoint in FABRIC_ENDPOINTS:
        print(f"\n{'='*80}")
        print(f"Connecting to gRPC Fabric: {endpoint}")
        print("=" * 80)

        try:
            channel = create_grpc_channel(endpoint)

            # Test channel connectivity
            try:
                grpc.channel_ready_future(channel).result(timeout=10)
                print(f"Channel ready: {endpoint}")
            except grpc.FutureTimeoutError:
                print(f"Channel timeout: {endpoint}, trying next...")
                channel.close()
                continue

            # Execute Payment 1: ZAR Domestic
            result1 = execute_payment_grpc(channel, PAYMENT_1_ZAR)
            results.append(result1)

            # Execute Payment 2: EUR International
            result2 = execute_payment_grpc(channel, PAYMENT_2_EUR)
            results.append(result2)

            channel.close()
            break  # Success, don't try other endpoints

        except Exception as e:
            print(f"Failed to connect to {endpoint}: {str(e)}")
            continue

    if not results:
        print("\nERROR: Could not connect to any Fabric gRPC endpoint")
        sys.exit(1)

    # Print summary
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)

    for result in results:
        if result.get("success"):
            print(f"\n[SUCCESS] {result['payment']}")
            print(f"   Transfer ID: {result.get('transfer_id', 'N/A')}")
            print(f"   KoreID: {result.get('kore_id', 'N/A')}")
            print(f"   UETR: {result.get('uetr', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            print(f"   Amount: {result['currency']} {result['amount']:,.2f}")
            print(f"   Beneficiary: {result['beneficiary']}")
            print(f"   Account: {result['account']}")
        else:
            print(f"\n[FAILED] {result['payment']}")
            print(f"   Error: {result.get('error', 'Unknown error')}")
            print(f"   KoreID: {result.get('kore_id', 'N/A')}")
            print(f"   UETR: {result.get('uetr', 'N/A')}")

    # Save results
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(
        os.path.dirname(__file__), "omega_omega_prime_infinity_output"
    )
    os.makedirs(output_dir, exist_ok=True)

    results_file = os.path.join(
        output_dir, f"omega_grpc_dual_payments_{timestamp}.json"
    )
    with open(results_file, "w") as f:
        json.dump(
            {
                "execution_id": f"OMEGA-GRPC-{timestamp}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "endpoints_tried": FABRIC_ENDPOINTS,
                "results": results,
                "summary": {
                    "total": len(results),
                    "successful": sum(1 for r in results if r.get("success")),
                    "failed": sum(1 for r in results if not r.get("success")),
                },
            },
            f,
            indent=2,
        )

    print(f"\nResults saved to: {results_file}")
    print("=" * 80)

    # Return appropriate exit code
    all_success = all(r.get("success") for r in results)
    sys.exit(0 if all_success else 1)

    # Submit to production rail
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


if __name__ == "__main__":
    main()
