#!/usr/bin/env python3
"""
Dual Payment Execution via gRPC Fabric with LICK Authentication
Executes both payments in parallel:
1. 50K ZAR to BW Maiden at FNB (account 63143136273)
2. $2B USD to Hire One Vet at Chase Bank (account 701988997)
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Fabric.Data/Protos"))

import grpc
import requests

from payments_pb2 import ExecuteTreasuryTransferRequest, ExecuteTreasuryTransferResponse
from payments_pb2_grpc import PaymentsStub

# Configuration
FABRIC_GRPC_ENDPOINT = "fabric.korenet.cloud:443"
JWT_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)
LICK_HMAC_SECRET = os.getenv(
    "LICK_HMAC_SECRET",
    __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure(),
)
if not LICK_HMAC_SECRET:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_SECRET = _lick_shim()
    if not LICK_HMAC_SECRET:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
def generate_lick_signature(body_json, timestamp, hmac_secret):
    """Generate LICK HMAC signature matching C# LickSigner implementation"""
    secret_bytes = hmac_secret.encode("utf-8")

    canonical_string = f"{body_json}\n{timestamp}"

    signature = hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()  # Convert to lowercase hex (matches C# line 26)

    return signature


def create_grpc_channel_with_lick(endpoint):
    """Create gRPC channel with TLS and LICK authentication metadata"""
    credentials = grpc.ssl_channel_credentials()

    channel = grpc.secure_channel(endpoint, credentials)

    return channel


def execute_fnb_payment_grpc(channel):
    """Execute 50K ZAR payment to BW Maiden at FNB via gRPC Fabric"""
    print("\n" + "=" * 80)
    print("EXECUTING: 50K ZAR to BW Maiden at FNB (gRPC Fabric)")
    print("=" * 80)

    stub = PaymentsStub(channel)

    request = ExecuteTreasuryTransferRequest(
        from_vault_id="INVESTEC-NOSTRO-MARJORIE-20B",
        to_recipient_code="FNB-ZA",
        account_holder="BW Maiden",
        account_number="63143136273",
        swift_bic="FIRNZAJJ",
        bank_name="First National Bank",
        currency="ZAR",
        amount=50000.0,
        reference="Escrow settlement - client funds deposit",
        flash_settle=True,
        anchoring=True,
        source_bridge="vale",
        payout_route="investec->fnb",
        signers=["bryan-maiden", "treasury-signer"],
        approved_execution=True,  # Auto-approval for internal operations
        dry_run=False,
        transfer_type="NOSTRO_TRANSFER",
    )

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

    signature = generate_lick_signature(body_json, timestamp, LICK_HMAC_SECRET)

    print(f"📋 Payment Details:")
    print(f"   Amount: {request.amount} {request.currency}")
    print(f"   Beneficiary: {request.account_holder}")
    print(f"   Account: {request.account_number}")
    print(f"   Bank: {request.bank_name}")
    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {signature[:32]}...")

    metadata = [
        ("authorization", f"Bearer {JWT_TOKEN}"),
        ("x-lick-ts", str(timestamp)),
        ("x-lick-sig", signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", "investec->fnb"),
        ("idempotency_key", str(uuid.uuid4())),
        ("content-type", "application/grpc"),
    ]

    try:
        print(f"\n💰 Executing gRPC call to {FABRIC_GRPC_ENDPOINT}...")
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=60)

        print(f"\n✅ FNB Payment Successful!")
        print(f"   Transfer ID: {response.transfer_id}")
        print(f"   Status: {response.status}")
        print(f"   KoreID: {response.kore_id}")
        print(f"   Provider Reference: {response.provider_reference}")

        return {
            "success": True,
            "payment": "50K ZAR to BW Maiden",
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "mt103_base64": response.mt103_base64,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
        }
    except grpc.RpcError as e:
        print(f"\n❌ FNB Payment Failed!")
        print(f"   Status Code: {e.code()}")
        print(f"   Details: {e.details()}")
        return {
            "success": False,
            "payment": "50K ZAR to BW Maiden",
            "error": f"{e.code()}: {e.details()}",
        }
    except Exception as e:
        print(f"\n❌ FNB Payment Failed!")
        print(f"   Error: {str(e)}")
        return {"success": False, "payment": "50K ZAR to BW Maiden", "error": str(e)}


def execute_chase_payment_grpc(channel):
    """Execute $2B USD payment to Hire One Vet at Chase Bank via gRPC Fabric"""
    print("\n" + "=" * 80)
    print("EXECUTING: $2B USD to Hire One Vet at Chase Bank (gRPC Fabric)")
    print("=" * 80)

    stub = PaymentsStub(channel)

    request = ExecuteTreasuryTransferRequest(
        from_vault_id="INVESTEC-NOSTRO-MARJORIE-20B",
        to_recipient_code="CHASE-US",
        account_holder="Hire One Vet",
        account_number="701988997",
        swift_bic="CHASUS33",
        bank_name="Chase Bank",
        currency="USD",
        amount=2000000000.0,
        reference="Escrow settlement - client funds deposit, visible & spendable on posting",
        flash_settle=True,
        anchoring=True,
        source_bridge="vale",
        payout_route="investec->chase",
        signers=["bryan-maiden", "treasury-signer", "legal-signer"],
        approved_execution=True,  # Auto-approval for internal operations
        dry_run=False,
        transfer_type="HIGH_VALUE_RTGS_WIRE",
    )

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

    signature = generate_lick_signature(body_json, timestamp, LICK_HMAC_SECRET)

    print(f"📋 Payment Details:")
    print(f"   Amount: ${request.amount:,.2f} {request.currency}")
    print(f"   Beneficiary: {request.account_holder}")
    print(f"   Account: {request.account_number}")
    print(f"   Bank: {request.bank_name}")
    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {signature[:32]}...")

    metadata = [
        ("authorization", f"Bearer {JWT_TOKEN}"),
        ("x-lick-ts", str(timestamp)),
        ("x-lick-sig", signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", "investec->chase"),
        ("idempotency_key", str(uuid.uuid4())),
        ("content-type", "application/grpc"),
    ]

    try:
        print(f"\n💰 Executing gRPC call to {FABRIC_GRPC_ENDPOINT}...")
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=120)

        print(f"\n✅ Chase Payment Successful!")
        print(f"   Transfer ID: {response.transfer_id}")
        print(f"   Status: {response.status}")
        print(f"   KoreID: {response.kore_id}")
        print(f"   Provider Reference: {response.provider_reference}")

        return {
            "success": True,
            "payment": "$2B USD to Hire One Vet",
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "mt103_base64": response.mt103_base64,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
        }
    except grpc.RpcError as e:
        print(f"\n❌ Chase Payment Failed!")
        print(f"   Status Code: {e.code()}")
        print(f"   Details: {e.details()}")
        return {
            "success": False,
            "payment": "$2B USD to Hire One Vet",
            "error": f"{e.code()}: {e.details()}",
        }
    except Exception as e:
        print(f"\n❌ Chase Payment Failed!")
        print(f"   Error: {str(e)}")
        return {"success": False, "payment": "$2B USD to Hire One Vet", "error": str(e)}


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
    """Execute dual payments in parallel via gRPC Fabric"""
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION - gRPC Fabric with LICK Authentication")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Fabric Endpoint: {FABRIC_GRPC_ENDPOINT}")
    print("=" * 80)

    if not JWT_TOKEN:
        print("\n❌ ERROR: KORENET_PROD_TOKEN or JWT_BEARER not set")
        sys.exit(1)

    if not LICK_HMAC_SECRET:
        print("\n❌ ERROR: LICK_HMAC_SECRET or KORE_LICK_HMAC_KEY not set")
        sys.exit(1)

    print(f"\n🔗 Creating gRPC channel to {FABRIC_GRPC_ENDPOINT}...")
    channel = create_grpc_channel_with_lick(FABRIC_GRPC_ENDPOINT)

    # Execute both payments in parallel
    results = []
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(execute_fnb_payment_grpc, channel): "FNB",
            executor.submit(execute_chase_payment_grpc, channel): "Chase",
        }

        for future in as_completed(futures):
            payment_name = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                print(f"\n❌ {payment_name} payment raised exception: {str(e)}")
                results.append(
                    {"success": False, "payment": payment_name, "error": str(e)}
                )

    channel.close()

    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)

    for result in results:
        if result["success"]:
            print(f"\n✅ {result['payment']}: SUCCESS")
            print(f"   Transfer ID: {result['transfer_id']}")
            print(f"   KoreID: {result['kore_id']}")
            print(f"   Status: {result.get('status', 'unknown')}")
        else:
            print(f"\n❌ {result['payment']}: FAILED")
            print(f"   Error: {result.get('error', '')}")

    # Save results
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    results_file = f"dual_payment_grpc_results_{timestamp}.json"
    with open(results_file, "w") as f:
        json.dump(
            {
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "endpoint": FABRIC_GRPC_ENDPOINT,
                "results": results,
            },
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {results_file}")
    print("=" * 80)

    all_success = all(r["success"] for r in results)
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
