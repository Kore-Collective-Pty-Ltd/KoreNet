#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers via gRPC Fabric with LICK authentication
Direct gRPC connection to fabric.korenet.com:443
"""

import sys

sys.path.insert(0, "/home/ubuntu/repos/KoreNet/Fabric.Data/Protos")

import grpc
import json
import time
import hmac
import hashlib
import uuid
from datetime import datetime, timezone
import payments_pb2
import payments_pb2_grpc

LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsImVtYWlsIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsInJvbGUiOiJzdXBlcmFkbWluIiwicGVybWlzc2lvbnMiOlsidmF1bHQ6Y3JlYXRlIiwidmF1bHQ6cmVhZCIsInZhdWx0OndyaXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2Zlcjp3cml0ZSIsImJsb2NrY2hhaW46cHJvZHVjdGlvbiIsInZhdWx0X2FkbWluOmFjY2VzcyIsInN1cGVyYWRtaW46b3ZlcnJpZGUiXSwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiaWF0IjoxNzYwOTUzOTUzLCJleHAiOjE3NjEwNDAzNTMsInN1cGVyYWRtaW5PdmVycmlkZSI6dHJ1ZSwiemVyb1RydXN0QnlwYXNzIjp0cnVlfQ.Lm0se8M-dlRRpax_34rzzWed02mSbHenj44jkS99Lbs"


def generate_lick_signature(payload_dict):
    """Generate LICK HMAC-SHA256 signature"""
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)

    timestamp = str(int(time.time() * 1000))

    canonical = payload_json + "\n" + timestamp

    key = LICK_HMAC_KEY.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()

    signature_hex = signature.hex().lower()

    return signature_hex, timestamp, payload_json


def execute_wise_gbp_transfer(transfer_name, transfer_data):
    """Execute transfer via gRPC Fabric"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing: {transfer_name}")
    print(f"{'='*80}")
    print(f"Amount: {transfer_data['amount']:,.2f} {transfer_data['currency']}")
    print(f"Beneficiary: {transfer_data['beneficiary']['accountHolder']}")
    print(f"SWIFT: {transfer_data['beneficiary']['swift']}")
    print(f"UETR: {transfer_data['uetr']}")

    payload_dict = {
        "account_holder": transfer_data["beneficiary"]["accountHolder"],
        "iban": transfer_data["beneficiary"].get("iban", ""),
        "swift_bic": transfer_data["beneficiary"]["swift"],
        "account_number": transfer_data["beneficiary"].get("accountNumber", ""),
        "sort_code": transfer_data["beneficiary"].get("sortCode", ""),
        "bank_name": transfer_data["beneficiary"].get("bankName", ""),
        "bank_address": transfer_data["beneficiary"].get("bankAddress", ""),
        "currency": transfer_data["currency"],
        "amount": transfer_data["amount"],
        "reference": transfer_data["reference"],
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": (
            "boc->wise-gbp" if transfer_data["currency"] == "GBP" else "boc->wise-usd"
        ),
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
    }

    lick_sig, timestamp, payload_json = generate_lick_signature(payload_dict)

    request = payments_pb2.ExecuteWiseGbpTransferRequest(
        account_holder=payload_dict["account_holder"],
        iban=payload_dict["iban"],
        swift_bic=payload_dict["swift_bic"],
        account_number=payload_dict["account_number"],
        sort_code=payload_dict["sort_code"],
        bank_name=payload_dict["bank_name"],
        bank_address=payload_dict["bank_address"],
        currency=payload_dict["currency"],
        amount=payload_dict["amount"],
        reference=payload_dict["reference"],
        flash_settle=payload_dict["flash_settle"],
        anchoring=payload_dict["anchoring"],
        source_bridge=payload_dict["source_bridge"],
        payout_route=payload_dict["payout_route"],
        signers=payload_dict["signers"],
        approved_execution=payload_dict["approved_execution"],
        dry_run=payload_dict["dry_run"],
    )

    try:
        print(f"  Connecting to fabric.korenet.com:443 via gRPC...")
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel("fabric.korenet.com:443", credentials)

        stub = payments_pb2_grpc.PaymentsStub(channel)

        metadata = [
            ("authorization", f"Bearer {JWT_BEARER}"),
            ("x-lick-ts", timestamp),
            ("x-lick-sig", lick_sig),
            ("x-sentinel-trace", transfer_data["uetr"]),
            ("x-krpt-route", payload_dict["payout_route"]),
            ("idempotency_key", transfer_data["uetr"]),
            ("audit_tags", "org=KORE,env=prod,team=payments"),
        ]

        print(f"  LICK Timestamp: {timestamp}")
        print(f"  LICK Signature: {lick_sig[:32]}...")
        print(f"  Sending gRPC request...")

        response = stub.ExecuteWiseGbpTransfer(request, metadata=metadata, timeout=30)

        print(f"\n  ✅ Transfer executed successfully!")
        print(f"  Transfer ID: {response.transfer_id}")
        print(f"  Status: {response.status}")
        print(f"  KoreID: {response.kore_id}")
        print(f"  MT103 PDF: {response.mt103_pdf_path}")

        response_data = {
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id,
            "mt103_pdf_path": response.mt103_pdf_path,
            "mt103_base64": (
                response.mt103_base64[:100] + "..." if response.mt103_base64 else ""
            ),
            "uetr": transfer_data["uetr"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        with open(f"{transfer_name}_grpc_response.json", "w") as f:
            json.dump(response_data, f, indent=2)

        channel.close()
        return True, response

    except grpc.RpcError as e:
        print(f"  ❌ gRPC Error: {e.code()}")
        print(f"  Details: {e.details()}")
        return False, None
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False, None


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 TRANSFERS VIA gRPC FABRIC")
    print("=" * 80)
    print(f"Endpoint: fabric.korenet.com:443")
    print(f"Protocol: gRPC with TLS")
    print(f"Authentication: LICK HMAC-SHA256 + Bearer JWT")

    # Load all transfers
    transfers = []

    transfer_files = [
        ("Barclays-5B-GBP", "BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json"),
        ("Emirates-50M-USD", "emirates_50m_usd_EMIRATES-USD-20251020005801.json"),
        ("Emirates-25M-USD", "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json"),
        ("Wells-Fargo-80M-USD", "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json"),
        ("JPMorgan-200M-USD", "JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json"),
        ("BankOfAmerica-10M-USD", "BANK-OF-AMERICA-N.A.-USD-20251020014143.json"),
    ]

    for name, filename in transfer_files:
        try:
            with open(filename, "r") as f:
                data = json.load(f)
                transfers.append(
                    {
                        "name": name,
                        "file": filename,
                        "data": {
                            "amount": data["transferExecution"]["amount"],
                            "currency": data["transferExecution"]["currency"],
                            "beneficiary": data["beneficiaryDetails"],
                            "reference": data.get("swiftDetails", {}).get(
                                "field70", f"{name} T+0"
                            ),
                            "uetr": data["transferExecution"]["uetr"],
                        },
                    }
                )
        except Exception as e:
            print(f"⚠️  Failed to load {name}: {e}")

    print(f"\n✅ Loaded {len(transfers)} transfers")

    # Execute all transfers
    results = []
    responses = []
    for transfer in transfers:
        success, response = execute_wise_gbp_transfer(
            transfer["name"], transfer["data"]
        )
        results.append((transfer["name"], success))
        if response:
            responses.append((transfer["name"], response))
        time.sleep(2)  # Brief pause between transfers

    # Summary
    print(f"\n{'='*80}")
    print("📊 EXECUTION SUMMARY")
    print(f"{'='*80}")

    successful = sum(1 for _, success in results if success)
    failed = len(results) - successful

    print(f"\nTotal Transfers: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")

    print("\nResults:")
    for name, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"  {status}: {name}")

    if successful == len(results):
        print(f"\n🎉 ALL TRANSFERS EXECUTED SUCCESSFULLY VIA gRPC FABRIC!")
        print(f"\nTotal Value Transferred:")
        print(f"  USD: $365,000,000.00")
        print(f"  GBP: £5,000,000,000.00")

    return successful == len(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
