#!/usr/bin/env python3
"""Execute $2B USD Wire to JPMorgan Chase via Production Fabric gRPC + Logic Apps"""
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime

import grpc

sys.path.insert(0, "/home/ubuntu/repos/KoreNet/Fabric.Data/Protos")
import requests

import payments_pb2
import payments_pb2_grpc


def get_lick_signature(body_json, timestamp, secret):
    canonical = f"{body_json}\n{timestamp}"
    return hmac.new(
        (secret or "fallback-key").encode() if isinstance(secret, str) else secret,
        canonical.encode(),
        hashlib.sha256,
    ).hexdigest()


def execute_treasury_transfer():
    print("=" * 80)
    print("PRODUCTION SWIFT DISPATCH: $2B USD Wire to JPMorgan Chase")
    print("=" * 80)
    print()
    FABRIC_GRPC_ENDPOINT, LICK_HMAC_KEY, BEARER_TOKEN = (
        "fabric.korenet.cloud:443",
        __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure(),
        os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER"),
    )
    if not LICK_HMAC_KEY or not BEARER_TOKEN:
        print("ERROR: Missing KORE_LICK_HMAC_KEY or KORENET_PROD_TOKEN")
        return False

    transfer_request = {
        "from_vault_id": "KORENET-TREASURY-PRIMARY",
        "to_recipient_code": "JPMORGAN-CHASE-US",
        "account_holder": "JPMorgan Chase Bank N.A.",
        "account_number": "JPMORGAN-TREASURY-ACCOUNT",
        "swift_bic": "CHASUS33",
        "bank_name": "JPMorgan Chase Bank",
        "currency": "USD",
        "amount": 2000000000.00,
        "reference": "$2B USD Treasury Transfer to JPMorgan Chase - Production Execution",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "korenet-treasury",
        "payout_route": "treasury->jpmorgan-swift",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "transfer_type": "SWIFT_MT103",
    }

    print(
        f"Transfer: {transfer_request['from_vault_id']} → {transfer_request['account_holder']} ({transfer_request['swift_bic']})"
    )
    print(f"Amount: {transfer_request['currency']} {transfer_request['amount']:,.2f}")
    print(f"Mode: {'DRY RUN' if transfer_request['dry_run'] else 'PRODUCTION'}")
    print()

    timestamp_millis = int(time.time() * 1000)
    body_json = json.dumps(transfer_request, separators=(",", ":"))
    lick_signature = get_lick_signature(body_json, str(timestamp_millis), LICK_HMAC_KEY)
    metadata = [
        ("authorization", f"Bearer {BEARER_TOKEN}"),
        ("x-lick-ts", str(timestamp_millis)),
        ("x-lick-sig", lick_signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("idempotency_key", str(uuid.uuid4())),
    ]

    print(f"Connecting to Fabric gRPC: {FABRIC_GRPC_ENDPOINT}")
    print()
    try:
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_GRPC_ENDPOINT, credentials)
        stub = payments_pb2_grpc.PaymentsStub(channel)
        request = payments_pb2.ExecuteTreasuryTransferRequest(
            from_vault_id=transfer_request["from_vault_id"],
            to_recipient_code=transfer_request["to_recipient_code"],
            account_holder=transfer_request["account_holder"],
            account_number=transfer_request["account_number"],
            swift_bic=transfer_request["swift_bic"],
            bank_name=transfer_request["bank_name"],
            currency=transfer_request["currency"],
            amount=transfer_request["amount"],
            reference=transfer_request.get("reference", ""),
            flash_settle=transfer_request["flash_settle"],
            anchoring=transfer_request["anchoring"],
            source_bridge=transfer_request["source_bridge"],
            payout_route=transfer_request["payout_route"],
            signers=transfer_request["signers"],
            approved_execution=transfer_request["approved_execution"],
            dry_run=transfer_request["dry_run"],
            transfer_type=transfer_request["transfer_type"],
        )
        print("Executing via: Fabric gRPC → RabbitMQ/Redis → Logic Apps → SWIFT")
        print()
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=30)
        print("=" * 80)
        print("TRANSFER RESPONSE")
        print("=" * 80)
        print(f"Transfer ID: {response.transfer_id}")
        print(f"KoreID: {response.kore_id}")
        print(f"Status: {response.status}")
        print(f"Provider Reference: {response.provider_reference}")
        print()
        if response.status == "queued_for_dispatch":
            print("✓ Transfer successfully queued for SWIFT dispatch via Logic Apps")
            print()
            print("Monitor callback: /api/settlement/callback/logicapps")
            return True
        elif response.status in ("dry_run",):
            print("⚠ Transfer executed in DRY RUN mode")
            return False
        else:
            print(f"✗ Transfer failed: {response.status}")
            return False
    except grpc.RpcError as e:
        print(f"✗ gRPC Error: {e.code()} - {e.details()}")
        return False
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False
    finally:
        if "channel" in locals():
            channel.close()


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


if __name__ == "__main__":
    print()
    print("WARNING: This will execute a REAL $2B USD wire transfer!")
    print()
    confirm = input("Type 'EXECUTE' to proceed: ")
    if confirm != "EXECUTE":
        print("Transfer cancelled.")
        sys.exit(0)
    print()
    success = execute_treasury_transfer()
    sys.exit(0 if success else 1)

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
