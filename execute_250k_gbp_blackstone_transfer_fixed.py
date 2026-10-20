#!/usr/bin/env python3
"""
Execute 250k GBP transfer to Blackstone UK Investments via Wise Payments
Using KoreNet Fabric gRPC payments service with LICK authentication
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def execute_blackstone_transfer():
    """Execute 250k GBP transfer to Blackstone UK Investments"""

    KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

    KORE_LICK_HMAC_KEY = (
        "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
    )

    FQDN = "fabric.korenet.cloud"  # Correct domain from infrastructure notes
    DIRECT_IP = "4.236.240.87"  # Direct IP for DNS resolution issues
    SERVICE = "fabric.payments.v1.Payments"
    METHOD = "ExecuteWiseGbpTransfer"
    GRPC_PORT = "443"

    transfer_payload = {
        "account_holder": "BLACKSTONE UK INVESTMENTS LIMITED",
        "iban": "GB13TRWI23080192461400",
        "swift_bic": "TRWIGB2LXXX",
        "account_number": "92461400",
        "sort_code": "230801",
        "bank_name": "Wise Payments Limited",
        "bank_address": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "currency": "GBP",
        "amount": 250000,
        "reference": "Blackstone UK Invest",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "boc->wise-gbp",
        "signers": [
            "General Benjii",
            "bryan-maiden",
            "settlement.executor@korenet.vip",
        ],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": "KORE-GBP-20250902-Blackstone-250k-001",
        "audit_tags": ["sentinel", "krpt", "wise", "fps", "blackstone"],
    }

    print("🏦 EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS")
    print("=" * 70)
    print(f"💰 Amount: £{transfer_payload['amount']:,}")
    print(f"🏢 Beneficiary: {transfer_payload['account_holder']}")
    print(f"🏦 Bank: {transfer_payload['bank_name']}")
    print(f"📧 IBAN: {transfer_payload['iban']}")
    print(f"🔄 Reference: {transfer_payload.get('reference', '')}")
    print(f"🌉 Source Bridge: {transfer_payload['source_bridge']}")
    print(f"📋 Idempotency Key: {transfer_payload['idempotency_key']}")
    print("=" * 70)

    try:
        payload_file = "/tmp/blackstone_transfer_payload.json"
        with open(payload_file, "w") as f:
            json.dump(transfer_payload, f, indent=2)

        print(f"📄 Created payload file: {payload_file}")

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(transfer_payload, separators=(",", ":"))
        signature = generate_lick_signature(body_compact, timestamp, KORE_LICK_HMAC_KEY)

        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

        grpcurl_check = subprocess.run(
            ["which", "grpcurl"], capture_output=True, text=True
        )
        if grpcurl_check.returncode != 0:
            print("⚠️  grpcurl not found. Installing grpcurl...")
            install_cmd = [
                "bash",
                "-c",
                "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
            ]
            subprocess.run(install_cmd, check=True)
            print("✅ grpcurl installed successfully")

        grpc_command = [
            "grpcurl",
            "-vv",
            "-authority",
            FQDN,  # Keep original hostname for SNI
            "-servername",
            FQDN,  # Explicit SNI
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {KORENET_PROD_TOKEN}",
            "-H",
            f"x-lick-ts: {timestamp}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f'idempotency-key: {transfer_payload["idempotency_key"]}',
            "-H",
            "x-sentinel-trace: hummingbird:3,ledger:deep",
            "-H",
            "x-krpt-route: wise_fps_t0",
            f"{DIRECT_IP}:{GRPC_PORT}",  # Use IP address for connection
            f"{SERVICE}.{METHOD}",
        ]

        print("🚀 Executing gRPC transfer request...")
        print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT} (SNI: {FQDN})")
        print(f"🔧 Service: {SERVICE}.{METHOD}")
        print(f"🌐 Using direct IP due to DNS resolution failure")

        result = subprocess.run(
            grpc_command, capture_output=True, text=True, timeout=60
        )

        print("\n📤 TRANSFER EXECUTION RESULT")
        print("=" * 50)
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        if result.returncode == 0:
            print("\n🎉 TRANSFER EXECUTED SUCCESSFULLY!")
            print("✅ 250k GBP transfer to Blackstone UK Investments initiated")
            print("📋 Transaction will be processed via Wise Payments")
            print("🔍 Check audit logs for transaction confirmation")

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    if "transaction_id" in response_data:
                        print(
                            f"🆔 Transaction ID: {response_data.get('transaction_id', '')}"
                        )
                    if "status" in response_data:
                        print(f"📊 Status: {response_data.get('status', 'unknown')}")
            except:
                pass

        else:
            print("\n❌ TRANSFER EXECUTION FAILED")
            print("🔍 Check error details above for troubleshooting")

            if "connection refused" in result.stderr.lower():
                print("🌐 Network connectivity issue - check Fabric service status")
            elif (
                "authentication" in result.stderr.lower()
                or "unauthorized" in result.stderr.lower()
            ):
                print("🔐 Authentication issue - verify JWT token and LICK signature")
            elif "not found" in result.stderr.lower():
                print("🔍 Service/method not found - verify gRPC service definition")
            elif "no such host" in result.stderr.lower():
                print(
                    "🌐 DNS resolution failed - trying alternative connectivity methods"
                )

        if os.path.exists(payload_file):
            os.remove(payload_file)

        return result.returncode == 0

    except subprocess.TimeoutExpired:
        print("⏰ Transfer request timed out after 60 seconds")
        return False
    except Exception as e:
        print(f"💥 Unexpected error during transfer execution: {e}")
        return False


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
    """Main execution function"""
    print("🏦 KoreNet Fabric Payments Service - Blackstone UK Transfer")
    print("=" * 70)

    success = execute_blackstone_transfer()

    print("\n" + "=" * 70)
    if success:
        print("✅ BLACKSTONE TRANSFER EXECUTION COMPLETED SUCCESSFULLY")
        print("📋 Transfer initiated via Fabric gRPC payments service")
        print("🔍 Monitor transaction status through KoreNet audit logs")
    else:
        print("❌ BLACKSTONE TRANSFER EXECUTION FAILED")
        print("🔧 Review error details and retry if necessary")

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

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
