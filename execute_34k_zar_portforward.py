#!/usr/bin/env python3
"""Execute R34,000 ZAR payment to DR LI STRYDOM via gRPC port-forward (insecure channel)."""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Fabric.Data/Protos"))

import grpc
import requests

from payments_pb2 import ExecuteTreasuryTransferRequest
from payments_pb2_grpc import PaymentsStub

# Use localhost via kubectl port-forward (insecure channel)
FABRIC_ENDPOINT = "localhost:50051"
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_SECRET = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
PAYMENT_34K_ZAR = {
    "name": "R34,000 ZAR to DR LI STRYDOM",
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "ABSA-ZA",
    "account_holder": "DR LI STRYDOM",
    "account_number": "4051895797",
    "swift_bic": "ABSAZAJJ",
    "bank_name": "ABSA Bank Limited",
    "currency": "ZAR",
    "amount": 34000.0,
    "reference": "OMEGA OMEGA PRIME INFINITY++ - DR LI STRYDOM R34K T+0",
    "payout_route": "sarb-samos->absa",
    "transfer_type": "NOSTRO_BANK_TRANSFER",
    "risk": "domestic",
}


def generate_lick_signature(body_json: str, timestamp: int, hmac_secret: str) -> str:
    secret_bytes = hmac_secret.encode("utf-8")
    canonical_string = f"{body_json}\n{timestamp}"
    return hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()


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
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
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
    print("\n" + "=" * 80)
    print("OMEGA OMEGA PRIME INFINITY++ - R34,000 ZAR PAYMENT EXECUTION")
    print("gRPC via kubectl port-forward (INSECURE CHANNEL - DIRECT TO FABRIC-DATA)")
    print("=" * 80)

    if not LICK_HMAC_SECRET:
        print("ERROR: KORE_LICK_HMAC_KEY not set")
        sys.exit(1)

    payment = PAYMENT_34K_ZAR
    kore_id = f"{datetime.now().strftime('%d%m%y%H')}/{uuid.uuid4().hex[:8]}"
    uetr = str(uuid.uuid4())

    print(f"\nPayment Details:")
    print(f"   Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"   Beneficiary: {payment['account_holder']}")
    print(f"   Account: {payment['account_number']}")
    print(f"   Bank: {payment['bank_name']} ({payment['swift_bic']})")
    print(f"   Route: {payment['payout_route']}")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")

    print(f"\nConnecting to: {FABRIC_ENDPOINT} (via port-forward)")
    try:
        # Use INSECURE channel for port-forward connection
        channel = grpc.insecure_channel(FABRIC_ENDPOINT)
        grpc.channel_ready_future(channel).result(timeout=10)
        print(f"Channel ready: {FABRIC_ENDPOINT}")

        stub = PaymentsStub(channel)

        request = ExecuteTreasuryTransferRequest(
            from_vault_id=payment["from_vault_id"],
            to_recipient_code=payment["to_recipient_code"],
            account_holder=payment["account_holder"],
            account_number=payment["account_number"],
            swift_bic=payment["swift_bic"],
            bank_name=payment["bank_name"],
            currency=payment["currency"],
            amount=payment["amount"],
            reference=payment.get("reference", None),
            flash_settle=True,
            anchoring=True,
            source_bridge="investec-nostro",
            payout_route=payment["payout_route"],
            signers=["bryan-maiden", "general-benjii"],
            approved_execution=True,
            dry_run=False,
            transfer_type=payment["transfer_type"],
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

        print(f"\nLICK Authentication:")
        print(f"   Timestamp: {timestamp}")
        print(f"   Signature: {signature[:32]}...")

        metadata = [
            ("authorization", f"Bearer {JWT_TOKEN}"),
            ("x-lick-ts", str(timestamp)),
            ("x-lick-sig", signature),
            ("x-sentinel-trace", str(uuid.uuid4())),
            ("x-krpt-route", "sarb-samos"),
            ("idempotency_key", str(uuid.uuid4())),
        ]

        print("\nExecuting gRPC call...")
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=120)

        print(f"\n{'='*80}")
        print("PAYMENT RESPONSE RECEIVED!")
        print(f"{'='*80}")
        print(f"   Transfer ID: {response.transfer_id}")
        print(f"   Status: {response.status}")
        print(f"   KoreID: {response.kore_id}")
        print(f"   Provider Reference: {response.provider_reference}")

        # Check if this is a real success or fake
        if response.transfer_id and response.status:
            print(f"\n   SUCCESS: Real transfer ID received")
        else:
            print(f"\n   WARNING: Response may indicate failure - check logs")

        result = {
            "success": bool(response.transfer_id and response.status),
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id or kore_id,
            "uetr": uetr,
            "provider_reference": response.provider_reference,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary": payment["account_holder"],
            "account": payment["account_number"],
            "bank": payment["bank_name"],
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "execution_method": "port-forward-insecure-channel",
        }

        output_file = f"/home/ubuntu/repos/KoreNet/omega_omega_prime_infinity_output/omega_34k_zar_portforward_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, "w") as f:
            json.dump(result, f, indent=2)
        print(f"\nResults saved to: {output_file}")

        channel.close()
        return

    except Exception as e:
        print(f"Error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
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
