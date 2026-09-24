#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers with Universal LICK authentication
Format: payload|timestamp|nonce|signerId
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests

# LICK HMAC KEY from Azure Key Vault
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Production JWT secret
JWT_SECRET = os.environ["JWT_SECRET"]


def generate_production_jwt():
    """Generate production JWT with superadmin roles"""
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "nbf": datetime.now(timezone.utc),
        "jti": f"prod-universal-lick-{int(time.time())}",
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


def generate_universal_lick_signature(payload_dict, signer_id="bryan-maiden"):
    """
    Generate Universal LICK signature
    Format: payload|timestamp|nonce|signerId
    """
    # Compact JSON (no spaces)
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)

    # Unix timestamp in seconds (not milliseconds)
    timestamp = str(int(time.time()))

    # Generate nonce (UUID without hyphens)
    nonce = uuid.uuid4().hex

    # Universal LICK canonical format: payload|timestamp|nonce|signerId
    canonical = f"{payload_json}|{timestamp}|{nonce}|{signer_id}"

    # HMAC-SHA256 with UTF-8 key
    key = LICK_HMAC_KEY.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()

    # Base64 encode signature (as per UniversalLickService.cs line 358)
    import base64

    signature_b64 = base64.b64encode(signature).decode("utf-8")

    return signature_b64, timestamp, nonce, payload_json


def execute_transfer_with_universal_lick(transfer_name, transfer_data):
    """Execute transfer with Universal LICK authentication"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing: {transfer_name}")
    print(f"{'='*80}")
    print(f"Amount: {transfer_data['amount']:,.2f} {transfer_data['currency']}")
    print(f"Beneficiary: {transfer_data['beneficiary']['accountHolder']}")
    print(f"SWIFT: {transfer_data['beneficiary']['swift']}")
    print(f"UETR: {transfer_data['uetr']}")

    # Build payload
    payload = {
        "fromVaultId": "INF-01-SOV",
        "toVaultId": transfer_data.get("toVaultId", "BENEFICIARY-VAULT"),
        "amount": transfer_data["amount"],
        "currency": transfer_data["currency"],
        "beneficiary": transfer_data["beneficiary"],
        "reference": transfer_data.get("reference", None),
        "uetr": transfer_data["uetr"],
        "settlementMode": "T+0",
        "escrowEnabled": True,
        "blockchainAnchoring": True,
    }

    signer_id = "bryan-maiden"
    lick_sig, timestamp, nonce, payload_json = generate_universal_lick_signature(
        payload, signer_id
    )
    jwt_token = generate_production_jwt()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        "x-sentinel-trace": transfer_data["uetr"],
        "x-korenet-client": "swift-transfer-universal-lick/v3.0",
        "idempotency-key": transfer_data["uetr"],
    }

    try:
        # Use mTLS certificates
        print(f"  Using Universal LICK authentication with mTLS certificates")
        print(f"  Signer: {signer_id}")
        print(f"  Timestamp: {timestamp}")
        print(f"  Nonce: {nonce[:16]}...")

        response = requests.post(
            "https://api.korenet.cloud/api/transfer/vault-to-vault",
            headers=headers,
            json=payload,
            cert=("wildcardcloudcert-cert.pem", "wildcardcloudcert-key.pem"),
            timeout=30,
        )

        print(f"\n  Status: {response.status_code}")
        print(f"  Response: {response.text[:500]}")

        if response.status_code == 200 or response.status_code == 201:
            print(f"  ✅ Transfer executed successfully!")
            return True
        else:
            print(f"  ⚠️  Transfer failed: {response.status_code}")
            return False

    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 TRANSFERS WITH UNIVERSAL LICK AUTHENTICATION")
    print("=" * 80)

    # Load all transfers
    transfers = []

    transfer_files = [
        (
            "Barclays-5B-GBP",
            "BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json",
            "BARCLAYS-SUISSE-FOUNDATION-5B",
        ),
        (
            "Emirates-50M-USD",
            "emirates_50m_usd_EMIRATES-USD-20251020005801.json",
            "EMIRATES-ISLAMIC-50M",
        ),
        (
            "Emirates-25M-USD",
            "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json",
            "EMIRATES-ISLAMIC-25M",
        ),
        (
            "Wells-Fargo-80M-USD",
            "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json",
            "WELLS-FARGO-IRON-HORSE-80M",
        ),
        (
            "JPMorgan-200M-USD",
            "JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json",
            "JPMORGAN-200M",
        ),
        (
            "BankOfAmerica-10M-USD",
            "BANK-OF-AMERICA-N.A.-USD-20251020014143.json",
            "BANK-OF-AMERICA-10M",
        ),
    ]

    for name, filename, vault_id in transfer_files:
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
                            "toVaultId": vault_id,
                        },
                    }
                )
        except Exception as e:
            print(f"⚠️  Failed to load {name}: {e}")

    print(f"\n✅ Loaded {len(transfers)} transfers")
    print(f"\n🔐 Universal LICK Authentication Format:")
    print(f"   Format: payload|timestamp|nonce|signerId")
    print(f"   Algorithm: HMAC-SHA256")
    print(f"   Encoding: Base64")
    print(f"   Signer: bryan-maiden")

    # Execute all transfers
    results = []
    for transfer in transfers:
        success = execute_transfer_with_universal_lick(
            transfer["name"], transfer.get("data", None)
        )
        results.append((transfer["name"], success))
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
        print(f"\n🎉 ALL TRANSFERS EXECUTED SUCCESSFULLY!")
        print(f"\nTotal Value Transferred:")
        print(f"  USD: $365,000,000.00")
        print(f"  GBP: £5,000,000,000.00")


if __name__ == "__main__":
    main()
