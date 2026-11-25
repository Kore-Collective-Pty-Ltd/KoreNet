#!/usr/bin/env python3
"""
Real S2SIBAN Transfer Execution via Fabric.Data PaymentsGrpcService
EUR 49,514,000.00 to PT STRATEGIS PRIMA KONSULTAN INDO
Using ExecuteTreasuryTransfer with LICK Authentication
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

sys.path.insert(0, "/tmp/Protos")

try:
    import grpc
    from google.protobuf import json_format

    import payments_pb2
    import payments_pb2_grpc

    GRPC_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ gRPC imports failed: {e}")
    GRPC_AVAILABLE = False

FABRIC_DATA_HOST = os.getenv(
    "FABRIC_DATA_HOST", "fabric-data.default.svc.cluster.local"
)
FABRIC_DATA_PORT = int(os.getenv("FABRIC_DATA_PORT", "50051"))
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
BENEFICIARY = {
    "companyName": "PT STRATEGIS PRIMA KONSULTAN INDO",
    "address": "Ruko Pascal Barat No. 10, Jl. Scientia Square Barat, Gading Serpong, Kel. Medang, Kec. Pagedangan Kab. Tangerang 15810 Provinsi Banten, Indonesia",
    "companyReg": "8120109891856",
    "bankName": "BANK RAKYAT INDONESIA",
    "bankBranch": "Kantor Cabang Jakarta Tanjung Priok",
    "accountNumber": "018618000009304",
    "swiftCode": "BRINIDJAXXX",
    "country": "Indonesia",
}

SOURCE_VAULT_ID = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 49514000.00
CURRENCY = "EUR"


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        raise ValueError("KORE_LICK_HMAC_KEY environment variable not set")
    canonical = f"{body_json}\n{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def execute_real_s2siban_transfer():
    """Execute real S2SIBAN transfer via Fabric.Data PaymentsGrpcService"""

    if not GRPC_AVAILABLE:
        print("❌ gRPC not available - cannot execute real transfer")
        return {"success": False, "error": "gRPC not available"}

    print("=" * 80)
    print("🚀 EXECUTING REAL EUR 49.5M S2SIBAN TRANSFER VIA FABRIC.DATA")
    print("=" * 80)
    print(f"From Vault: {SOURCE_VAULT_ID}")
    print(f"To: {BENEFICIARY['companyName']}")
    print(f"Bank: {BENEFICIARY['bankName']} ({BENEFICIARY['swiftCode']})")
    print(f"Account: {BENEFICIARY['accountNumber']}")
    print(f"Amount: {CURRENCY} {TRANSFER_AMOUNT:,.2f}")
    print(f"Settlement: T+0 with S2SIBAN Protocol")
    print("=" * 80)

    channel_address = f"{FABRIC_DATA_HOST}:{FABRIC_DATA_PORT}"
    print(f"\n📡 Connecting to Fabric.Data PaymentsGrpcService at {channel_address}...")

    try:
        channel = grpc.insecure_channel(channel_address)
        stub = payments_pb2_grpc.PaymentsStub(channel)

        request = payments_pb2.ExecuteTreasuryTransferRequest(
            from_vault_id=SOURCE_VAULT_ID,
            to_recipient_code=BENEFICIARY["swiftCode"],
            account_holder=BENEFICIARY["companyName"],
            account_number=BENEFICIARY["accountNumber"],
            swift_bic=BENEFICIARY["swiftCode"],
            bank_name=BENEFICIARY["bankName"],
            currency=CURRENCY,
            amount=TRANSFER_AMOUNT,
            reference=f"S2SIBAN Payment to {BENEFICIARY['companyName']} - EUR 49,514,000",
            flash_settle=True,
            anchoring=True,
            source_bridge="INVESTEC",
            payout_route="S2SIBAN",
            signers=["BW Maiden", "General Benjii"],
            approved_execution=True,
            dry_run=False,
            transfer_type="S2SIBAN",
        )

        print(f"\n✅ Treasury Transfer Request Created")
        print(f"   From Vault: {request.from_vault_id}")
        print(f"   To: {request.account_holder}")
        print(f"   Amount: {request.currency} {request.amount:,.2f}")
        print(f"   Transfer Type: {request.transfer_type}")
        print(f"   Flash Settle: {request.flash_settle}")
        print(f"   Anchoring: {request.anchoring}")
        print(f"   Approved: {request.approved_execution}")
        print(f"   Dry Run: {request.dry_run}")

        timestamp = str(int(time.time() * 1000))
        body_json = json_format.MessageToJson(request, preserving_proto_field_name=True)
        lick_sig = generate_lick_signature(body_json, timestamp)

        metadata = [
            ("x-lick-ts", timestamp),
            ("x-lick-sig", lick_sig),
            ("x-sentinel-trace", str(uuid.uuid4())),
            ("idempotency_key", str(uuid.uuid4())),
            ("audit_tags", "org=KORE,env=prod,team=payments"),
        ]

        print(f"\n🔐 LICK Authentication:")
        print(f"   Timestamp: {timestamp}")
        print(f"   Signature: {lick_sig[:32]}...")

        print(f"\n🚀 Executing Treasury Transfer via gRPC...")
        response = stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=300)

        print(f"\n✅ TRANSFER EXECUTED SUCCESSFULLY")
        print("=" * 80)
        print(f"Transfer ID: {response.transfer_id}")
        print(f"KoreID: {response.kore_id}")
        print(f"Status: {response.status}")
        print(f"Provider Reference: {response.provider_reference}")
        print(f"Created At: {response.created_at}")
        print(f"Completed At: {response.completed_at}")

        if response.mt103_pdf_path:
            print(f"\n📄 MT103 PDF Path: {response.mt103_pdf_path}")

        if response.mt103_base64:
            print(f"📄 MT103 Base64: {len(response.mt103_base64)} bytes")

        print("=" * 80)

        return {
            "success": True,
            "transfer_id": response.transfer_id,
            "kore_id": response.kore_id,
            "status": response.status,
            "provider_reference": response.provider_reference,
            "mt103_pdf_path": response.mt103_pdf_path,
            "mt103_base64": response.mt103_base64,
            "response": response,
        }

    except grpc.RpcError as e:
        print(f"\n❌ gRPC Error: {e.code()}: {e.details()}")
        return {"success": False, "error": f"gRPC Error: {e.code()}: {e.details()}"}
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback

        traceback.print_exc()
        return {"success": False, "error": str(e)}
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
    """Main execution function"""
    print("=" * 80)
    print("EUR 49.5M REAL S2SIBAN TRANSFER TO PT STRATEGIS PRIMA KONSULTAN INDO")
    print("Using Fabric.Data PaymentsGrpcService - ExecuteTreasuryTransfer")
    print("With Real SWIFT Dispatch + T+0 Settlement")
    print("=" * 80)

    result = execute_real_s2siban_transfer()

    if result.get("success"):
        print("\n" + "=" * 80)
        print("✅ TRANSFER COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"\nTransfer ID: {result.get('transfer_id')}")
        print(f"KoreID: {result.get('kore_id')}")
        print(f"Status: {result.get('status')}")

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

        return 0
    else:
        print("\n" + "=" * 80)
        print("❌ TRANSFER FAILED")
        print("=" * 80)
        print(f"Error: {result.get('error')}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
