#!/usr/bin/env python3
"""
Spartan Global Barclays Bank Account Registration with Full Authentication
Uses JWT + LICK HMAC authentication for production registration
"""

import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests

VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
ROUTING_NUMBER = "200000"
IBAN = os.getenv("IBAN", "PENDING-ASSIGNMENT")
ACCOUNT_NUMBER = os.getenv("ACCOUNT_NUMBER", "PENDING-ASSIGNMENT")
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]
JURISDICTION = "Barclays"

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", "")

API_URL = "https://api.korenet.cloud/api/BankRegistration/register-bank-account"


def generate_jwt_token():
    """Generate superadmin JWT token"""
    payload = {
        "sub": "superadmin@korenet.cloud",
        "email": "superadmin@korenet.cloud",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


def generate_lick_signature(payload_json, timestamp):
    """Generate LICK HMAC signature"""
    canonical = f"{payload_json}\n{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def register_bank_account():
    """Register Spartan Global Barclays account with full authentication"""

    print("=" * 70)
    print("Spartan Global Barclays Account Registration (Authenticated)")
    print("=" * 70)

    if not JWT_SECRET or not LICK_HMAC_KEY:
        print("❌ ERROR: Missing required environment variables")
        print("   Please set: JWT_SECRET_KEY and KORE_LICK_HMAC_KEY")
        print("   Fetch from Azure Key Vault: koreconfigsa")
        return False

    if IBAN == "PENDING-ASSIGNMENT" or ACCOUNT_NUMBER == "PENDING-ASSIGNMENT":
        print("⚠️  WARNING: Account number and IBAN are pending assignment by Barclays")
        print("⚠️  Registration will proceed with available values")

    print(f"Vault ID: {VAULT_ID}")
    print(f"Bank: {BANK_NAME}")
    print(f"SWIFT: {SWIFT_CODE}")
    print(f"Sort Code: {ROUTING_NUMBER}")
    print(f"Account: {ACCOUNT_NUMBER}")
    print(f"IBAN: {IBAN}")
    print(f"Authorized Signers: {', '.join(AUTHORIZED_SIGNERS)}")
    print(f"Jurisdiction: {JURISDICTION}")
    print("=" * 70)

    jwt_token = generate_jwt_token()
    print("\n✓ Generated superadmin JWT token")

    payload = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": ROUTING_NUMBER,
        "iban": IBAN,
        "accountNumber": ACCOUNT_NUMBER,
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION,
    }

    timestamp = str(int(time.time() * 1000))
    payload_json = json.dumps(payload, separators=(",", ":"))
    lick_signature = generate_lick_signature(payload_json, timestamp)
    print("✓ Generated LICK HMAC signature")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "bank-registration/v1.0",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
    }

    print(f"\n→ Calling API: {API_URL}")
    print(f"→ Payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(API_URL, json=payload, headers=headers, timeout=30)

        print(f"\n← Response Status: {response.status_code}")
        print(f"← Response Body: {response.text}")

        if response.status_code == 200:
            result = response.json()
            print("\n✅ Bank account registration successful!")
            print(f"✅ Pairing ID: {result.get('pairingId', 'N/A')}")

            output_file = "docs/kyc/spartan_global/bank_account_pairing_result.json"
            with open(output_file, "w") as f:
                json.dump(
                    {
                        "success": True,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "vault_id": VAULT_ID,
                        "bank": BANK_NAME,
                        "pairing_id": result.get("pairingId"),
                        "response": result,
                    },
                    f,
                    indent=2,
                )
            print(f"✅ Result saved to: {output_file}")

            return True
        else:
            print(f"\n❌ API request failed with status {response.status_code}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Request failed: {e}")
        return False


if __name__ == "__main__":
    success = register_bank_account()
    sys.exit(0 if success else 1)
