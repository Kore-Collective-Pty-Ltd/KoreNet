#!/usr/bin/env python3
"""
Generate portal login credentials for all 18 KoreOne Global Black Card holders
"""

import hashlib
import json
import os
import secrets
from datetime import datetime, timezone

# Get all card issuance results
batch1_file = "/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_issuance_20251117_123639.json"
batch2_file = "/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_batch2_issuance_20251117_130231.json"
bryan_file = "/home/ubuntu/repos/KoreNet/docs/cards/bryan_maiden_card_issuance_20251117_131654.json"
batch3_file = "/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_batch3_issuance_20251117_133617.json"

all_cardholders = []

# Load Batch 1 - structure has results array with success/data at top level
with open(batch1_file, "r") as f:
    batch1 = json.load(f)
    for result in batch1["results"]:
        if result["success"]:
            card_data = result["data"]
            all_cardholders.append(
                {
                    "name": result["recipient"],
                    "email": card_data["metadata"]["holderEmail"],
                    "card_id": card_data["cardKoreId"],
                    "last4": card_data["last4"],
                    "batch": "Batch 1",
                }
            )

# Load Batch 2 - structure has results array with result/success nested
with open(batch2_file, "r") as f:
    batch2 = json.load(f)
    for result in batch2["results"]:
        if result["result"]["success"]:
            card_data = result["result"]["data"]
            all_cardholders.append(
                {
                    "name": result["recipient"],
                    "email": result["email"],
                    "card_id": card_data["cardKoreId"],
                    "last4": card_data["last4"],
                    "batch": "Batch 2",
                }
            )

# Load Bryan Maiden - structure has success/data at top level
with open(bryan_file, "r") as f:
    bryan = json.load(f)
    if bryan["success"]:
        card_data = bryan["data"]
        all_cardholders.append(
            {
                "name": "Bryan W Maiden",
                "email": card_data["metadata"]["holderEmail"],
                "card_id": card_data["cardKoreId"],
                "last4": card_data["last4"],
                "batch": "Bryan Maiden",
            }
        )

# Load Batch 3 - structure has results array with result/success nested
with open(batch3_file, "r") as f:
    batch3 = json.load(f)
    for result in batch3["results"]:
        if result["result"]["success"]:
            card_data = result["result"]["data"]
            all_cardholders.append(
                {
                    "name": result["recipient"],
                    "email": result["email"],
                    "card_id": card_data["cardKoreId"],
                    "last4": card_data["last4"],
                    "batch": "Batch 3",
                }
            )

print("=" * 80)
print("KoreOne Global Black Card - Portal Credentials Generation")
print("=" * 80)
print()
print(f"Total Cardholders: {len(all_cardholders)}")
print()

# Generate portal credentials for each cardholder
portal_credentials = []

for idx, holder in enumerate(all_cardholders, 1):
    # Generate initial password
    initial_password = "REDACTED_ROTATE"

    # Generate password hash (SHA256 for demonstration)
    password_hash = hashlib.sha256(initial_password.encode()).hexdigest()

    # Generate API key for programmatic access
    api_key = f"kore_live_{secrets.token_urlsafe(32)}"

    credential = {
        "cardholder_name": holder["name"],
        "email": holder["email"],
        "card_id": holder["card_id"],
        "card_last4": holder["last4"],
        "batch": holder["batch"],
        "portal_access": {
            "portal_url": "https://cards.korenet.cloud",
            "username": holder["email"],
            "initial_password": initial_password,
            "password_hash": password_hash,
            "password_change_required": True,
            "mfa_enabled": False,
            "mfa_setup_required": True,
        },
        "api_access": {
            "api_key": api_key,
            "api_base_url": "https://korecard.korenet.cloud/v1",
            "rate_limit": "1000 requests/hour",
            "scopes": [
                "cards:read",
                "cards:manage",
                "transactions:read",
                "balance:read",
            ],
        },
        "onboarding_status": {
            "account_created": True,
            "password_changed": False,
            "pin_set": False,
            "mfa_configured": False,
            "card_activated": True,
            "first_login": False,
        },
    }

    portal_credentials.append(credential)

    print(f"[{idx}/{len(all_cardholders)}] {holder['name']}")
    print(f"  Email: {holder['email']}")
    print(f"  Card: {holder['card_id']} (****{holder['last4']})")
    print(f"  Portal: https://cards.korenet.cloud")
    print(f"  Username: {holder['email']}")
    print(f"  Initial Password: {initial_password}")
    print()

# Save portal credentials
output_file = (
    "/home/ubuntu/repos/KoreNet/docs/cards/portal_credentials_all_cardholders.json"
)
output_data = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "total_cardholders": len(all_cardholders),
    "portal_url": "https://cards.korenet.cloud",
    "api_base_url": "https://korecard.korenet.cloud/v1",
    "credentials": portal_credentials,
}

with open(output_file, "w") as f:
    json.dump(output_data, f, indent=2)

print("=" * 80)
print(f"✅ Portal credentials generated for all {len(all_cardholders)} cardholders")
print(f"📄 Saved to: {output_file}")
print("=" * 80)
print()
print("Portal Access Instructions:")
print("1. Visit https://cards.korenet.cloud")
print("2. Login with email and initial password: KoreOne2024!")
print("3. Change password on first login")
print("4. Set up MFA (Multi-Factor Authentication)")
print("5. Set card PIN")
print("6. Configure spending limits and preferences")
print()
print("API Access:")
print("- Each cardholder has a unique API key for programmatic access")
print("- API Base URL: https://korecard.korenet.cloud/v1")
print("- Rate Limit: 1000 requests/hour")
print("- Scopes: cards:read, cards:manage, transactions:read, balance:read")
print()
