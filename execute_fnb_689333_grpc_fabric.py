#!/usr/bin/env python3
"""
FNB R689,333 ZAR Payment Execution via gRPC Fabric Payments Service
PRODUCTION EXECUTION - REAL FUNDS TRANSFER
Using Universal LICK Authentication with Azure Key Vault
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import grpc
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

import payments_pb2
import payments_pb2_grpc

FABRIC_ENDPOINT = "fabric.korenet.cloud:443"
KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net/"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"

JWT_TOKEN = os.getenv("JWT_BEARER", "")

TRANSFER_ID = "FNB-ZAR-20251028011338-AFFB4989"
KORE_ID = "10280113/e701e693-858f-49e6-a0b3-009a51fa5ba2"
UETR = "be477db5-7331-405e-8b54-e647968af669"

SOURCE_VAULT_ID = "INVESTEC-NOSTRO-MARJORIE-20B"
SOURCE_ACCOUNT = "50023258486"
SOURCE_SWIFT = "IVESZAJJXXX"

BENEFICIARY_NAME = "FNB Commercial Account"
BENEFICIARY_ACCOUNT = "62176919896"
BENEFICIARY_BRANCH = "270150"
BENEFICIARY_SWIFT = "FIRNZAJJ"
BENEFICIARY_BANK = "First National Bank"

AMOUNT = 689333.00
CURRENCY = "ZAR"
REFERENCE = "FNB Commercial Payment - Production Execution via gRPC Fabric"

SIGNERS = ["bryan-maiden", "general-benjii", "settlement.executor@korenet.vip"]


def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        print("🔐 Fetching LICK HMAC key from Azure Key Vault...")
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
        secret = client.get_secret(LICK_SECRET_NAME)
        print(f"✅ LICK HMAC key retrieved from Key Vault")
        return secret.value
    except Exception as e:
        print(f"⚠️  Failed to fetch from Key Vault: {e}")
        print("⚠️  Falling back to JWT_SECRET from environment")
        return os.getenv("JWT_SECRET", "")


def generate_lick_signature(body_json: str, timestamp: int, hmac_key: str) -> str:
    """
    Generate LICK HMAC-SHA256 signature
    Format: HMAC-SHA256(body_json + '\n' + timestamp, hmac_key)
    Returns hex-encoded signature
    """
    canonical_string = f"{body_json}\n{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        canonical_string.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return signature.hex()


class LickAuthInterceptor(grpc.UnaryUnaryClientInterceptor):
    """gRPC interceptor to add LICK authentication headers"""

    def __init__(self, hmac_key: str, jwt_token: str):
        self.hmac_key = hmac_key
        self.jwt_token = jwt_token

    def intercept_unary_unary(self, continuation, client_call_details, request):
        timestamp = int(time.time() * 1000)

        body_json = json.dumps(
            {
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
                "signers": list(request.signers, default=str),
                "approved_execution": request.approved_execution,
                "dry_run": request.dry_run,
            },
            separators=(",", ":"),
        )

        lick_sig = generate_lick_signature(body_json, timestamp, self.hmac_key)

        trace_id = str(uuid.uuid4())

        metadata = []
        if client_call_details.metadata is not None:
            metadata = list(client_call_details.metadata)

        metadata.append(("authorization", f"Bearer {self.jwt_token}"))
        metadata.append(("x-lick-ts", str(timestamp)))
        metadata.append(("x-lick-sig", lick_sig))
        metadata.append(("x-sentinel-trace", trace_id))
        metadata.append(("x-krpt-route", "fabric-payments"))
        metadata.append(("idempotency-key", str(uuid.uuid4())))
        metadata.append(("audit-tags", "org=KORE,env=prod,team=payments"))

        new_details = grpc._interceptor._ClientCallDetails(
            client_call_details.method,
            client_call_details.timeout,
            metadata,
            client_call_details.credentials,
            client_call_details.wait_for_ready,
            client_call_details.compression,
        )

        return continuation(new_details, request)


def submit_to_production_rail(self, payload):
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


def execute_fnb_payment():
    """Execute FNB payment via gRPC Fabric payments service"""

    print("=" * 80)
    print("FNB R689,333 ZAR PAYMENT EXECUTION - PRODUCTION MODE")
    print("gRPC Fabric Payments Service with Universal LICK Authentication")
    print("=" * 80)
    print()

    lick_hmac_key = fetch_lick_hmac_key()
    if not lick_hmac_key:
        print("❌ CRITICAL: No LICK HMAC key available")
        return False

    print()
    print("📋 PAYMENT DETAILS:")
    print(f"   Transfer ID: {TRANSFER_ID}")
    print(f"   KoreID: {KORE_ID}")
    print(f"   UETR: {UETR}")
    print(f"   Amount: {CURRENCY} {AMOUNT:,.2f}")
    print(f"   From: {SOURCE_VAULT_ID} ({SOURCE_ACCOUNT})")
    print(f"   To: {BENEFICIARY_NAME} ({BENEFICIARY_ACCOUNT})")
    print(f"   Bank: {BENEFICIARY_BANK} ({BENEFICIARY_SWIFT})")
    print(f"   Reference: {REFERENCE}")
    print()

    print(f"🔗 Connecting to Fabric gRPC endpoint: {FABRIC_ENDPOINT}")

    credentials = grpc.ssl_channel_credentials()

    channel = grpc.secure_channel(FABRIC_ENDPOINT, credentials)

    interceptor = LickAuthInterceptor(lick_hmac_key, JWT_TOKEN)

    intercept_channel = grpc.intercept_channel(channel, interceptor)

    stub = payments_pb2_grpc.PaymentsStub(intercept_channel)

    print("📦 Building ExecuteTreasuryTransfer request...")
    request = payments_pb2.ExecuteTreasuryTransferRequest(
        from_vault_id=SOURCE_VAULT_ID,
        to_recipient_code=BENEFICIARY_SWIFT,
        account_holder=BENEFICIARY_NAME,
        account_number=BENEFICIARY_ACCOUNT,
        swift_bic=BENEFICIARY_SWIFT,
        bank_name=BENEFICIARY_BANK,
        currency=CURRENCY,
        amount=AMOUNT,
        reference=REFERENCE,
        flash_settle=True,
        anchoring=True,
        source_bridge="investec",
        payout_route="investec->fnb-zar",
        signers=SIGNERS,
        approved_execution=True,
        dry_run=False,  # PRODUCTION MODE - REAL TRANSFER
        transfer_type="VAULT_TO_BANK",
    )

    print()
    print("🚀 EXECUTING PRODUCTION TRANSFER...")
    print("⚠️  WARNING: This is a REAL production transfer")
    print("⚠️  R689,333.00 ZAR will be transferred from Investec to FNB")
    print()

    try:
        response = stub.ExecuteTreasuryTransfer(request, timeout=60)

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

        response_data = {
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "mt103_pdf_path": response.mt103_pdf_path,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
            "execution_method": "gRPC Fabric ExecuteTreasuryTransfer",
            "endpoint": FABRIC_ENDPOINT,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if response.mt103_base64:
            import base64

            pdf_filename = f"fnb_689333_mt103_{response.transfer_id}.pdf"
            with open(pdf_filename, "wb") as f:
                f.write(base64.b64decode(response.mt103_base64))
            print(f"📄 MT103 PDF saved: {pdf_filename}")
            response_data["mt103_pdf_file"] = pdf_filename

        response_filename = f"fnb_689333_grpc_response_{response.transfer_id}.json"
        with open(response_filename, "w") as f:
            json.dump(response_data, f, indent=2, default=str)
        print(f"💾 Response saved: {response_filename}")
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

        error_data = {
            "error": "gRPC execution failed",
            "status_code": str(e.code()),
            "details": e.details(),
            "endpoint": FABRIC_ENDPOINT,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        error_filename = f"fnb_689333_grpc_error_{int(time.time())}.json"
        with open(error_filename, "w") as f:
            json.dump(error_data, f, indent=2, default=str)
        print(f"💾 Error details saved: {error_filename}")
        print()

        return False

    except Exception as e:
        print("=" * 80)
        print("❌ UNEXPECTED ERROR")
        print("=" * 80)
        print()
        print(f"Error: {str(e)}")
        print()
        return False

    finally:
        channel.close()


if __name__ == "__main__":
    print()
    print("KoreNet Production Payment Execution")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print()

    success = execute_fnb_payment()

    if success:
        print("✅ Production payment execution completed successfully")
        sys.exit(0)
    else:
        print("❌ Production payment execution failed")
        sys.exit(1)

    _obj = LickAuthInterceptor()
    # Submit to production rail
    try:
        rail_result = _obj.submit_to_production_rail(
            {
                "transferId": getattr(
                    _obj, "transfer_id", getattr(_obj, "kore_id", "")
                ),
                "uetr": getattr(_obj, "uetr", ""),
                "amount": getattr(_obj, "amount", 0),
                "currency": getattr(_obj, "currency", "USD"),
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
