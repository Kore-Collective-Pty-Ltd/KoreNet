#!/usr/bin/env python3
"""
FNB R689,333 ZAR Payment Execution via Internal Fabric gRPC
Server-side execution via port-forwarded Fabric service
"""

import os
import sys

import grpc

# Add proto path
sys.path.insert(0, "Fabric.Data/Protos")

import hashlib
import hmac

import requests

import payments_pb2
import payments_pb2_grpc


def execute_fnb_payment():
    """Execute FNB payment via internal Fabric gRPC"""

    print("=" * 80)
    print("FNB R689,333 ZAR PAYMENT EXECUTION - PRODUCTION MODE")
    print("Internal Fabric gRPC Service (Server-side Execution)")
    print("=" * 80)
    print()

    # Payment details
    TRANSFER_ID = "FNB-ZAR-20251028011338-AFFB4989"
    KORE_ID = "10280113/e701e693-858f-49e6-a0b3-009a51fa5ba2"

    print("📋 PAYMENT DETAILS:")
    print(f"   Transfer ID: {TRANSFER_ID}")
    print(f"   KoreID: {KORE_ID}")
    print(f"   Amount: ZAR 689,333.00")
    print(f"   From: INVESTEC-NOSTRO-MARJORIE-20B")
    print(f"   To: FNB Commercial Account 62176919896")
    print(f"   Bank: First National Bank (FIRNZAJJ)")
    print()

    # Create gRPC channel (insecure for internal cluster communication)
    channel = grpc.insecure_channel("localhost:50051")
    stub = payments_pb2_grpc.PaymentsStub(channel)

    # Build request
    request = payments_pb2.ExecuteTreasuryTransferRequest(
        from_vault_id="INVESTEC-NOSTRO-MARJORIE-20B",
        to_recipient_code="FIRNZAJJ",
        account_holder="FNB Commercial Account",
        account_number="62176919896",
        swift_bic="FIRNZAJJ",
        bank_name="First National Bank",
        currency="ZAR",
        amount=689333.00,
        reference="FNB Commercial Payment - Production Execution",
        flash_settle=True,
        anchoring=True,
        source_bridge="investec",
        payout_route="investec->fnb-zar",
        signers=["bryan-maiden", "general-benjii", "settlement.executor@korenet.vip"],
        approved_execution=True,
        dry_run=False,
        transfer_type="nostro-transfer",
    )

    print("🚀 EXECUTING PRODUCTION TRANSFER...")
    print("⚠️  WARNING: This is a REAL production transfer")
    print("⚠️  R689,333.00 ZAR will be transferred from Investec to FNB")
    print()

    try:
        # Execute transfer
        response = stub.ExecuteTreasuryTransfer(request, timeout=120)

        print("=" * 80)
        print("✅ PAYMENT EXECUTION SUCCESSFUL")
        print("=" * 80)
        print()
        print(f"Transfer ID: {response.transfer_id}")
        print(f"Status: {response.status}")
        print(f"KoreID: {response.kore_id}")
        print(f"Provider Reference: {response.provider_reference}")
        print(f"Created At: {response.created_at}")
        print(f"Completed At: {response.completed_at}")
        print()

        if response.mt103_base64:
            print(
                f"✅ MT103 PDF generated (base64 length: {len(response.mt103_base64)})"
            )

            # Save MT103 PDF
            import base64

            pdf_data = base64.b64decode(response.mt103_base64)
            pdf_filename = f"fnb_689333_mt103_{response.transfer_id}.pdf"
            with open(pdf_filename, "wb") as f:
                f.write(pdf_data)
            print(f"💾 MT103 PDF saved: {pdf_filename}")

        print()
        return True

    except grpc.RpcError as e:
        print("=" * 80)
        print("❌ PAYMENT EXECUTION FAILED")
        print("=" * 80)
        print()
        print(f"Status Code: {e.code()}")
        print(f"Details: {e.details()}")
        print()
        return False

    finally:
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
    success = execute_fnb_payment()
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
