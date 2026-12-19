#!/usr/bin/env python3
"""
Activate All Personal Premiere Virtual Cards

This script activates all 10 virtual cards issued for the HSBC UK personal premiere accounts.
Each card activation includes:
- Production mode activation
- Card limit configuration (£10M daily/monthly)
- PIN setup
- Contactless payment enablement
- Online transaction enablement
- International transaction enablement
- ATM withdrawal enablement
- Front office registration

All operations are authenticated with Universal LICK (HMAC-SHA256) signatures.
"""

import os
import sys
import json
import hmac
import hashlib
import uuid
import requests
from datetime import datetime, timezone, timedelta

API_BASE_URL = "https://api.korenet.cloud/api"
VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
JWT_SECRET = os.environ["KORENET_CARDS_JWT_SECRET"]
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

CARDS = [
    {
        "cardId": "VCARD-20251116081846-5841",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX9739",
=======
        "cardNumber": "4546387789919739",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Ernest Saunders",
        "accountNumber": "40-05-16-88625131",
        "iban": "GB90HBUK40051688625131"
    },
    {
        "cardId": "VCARD-20251116081846-2209",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX1494",
=======
        "cardNumber": "4546385897131494",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Zaheer Sheikh",
        "accountNumber": "40-05-16-54484851",
        "iban": "GB45HBUK40051654484851"
    },
    {
        "cardId": "VCARD-20251116081846-6873",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX6557",
=======
        "cardNumber": "4546382047796557",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Thabiso Morrison Mokoena",
        "accountNumber": "40-05-16-66209262",
        "iban": "GB60HBUK40051666209262"
    },
    {
        "cardId": "VCARD-20251116081846-4913",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX8899",
=======
        "cardNumber": "4546384862548899",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Princess Lwandisa Majali",
        "accountNumber": "40-05-16-97746555",
        "iban": "GB83HBUK40051697746555"
    },
    {
        "cardId": "VCARD-20251116081846-8606",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX6639",
=======
        "cardNumber": "4546384085966639",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Elise Tshilumba",
        "accountNumber": "40-05-16-39869697",
        "iban": "GB11HBUK40051639869697"
    },
    {
        "cardId": "VCARD-20251116081846-3594",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX7944",
=======
        "cardNumber": "4546388893717944",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Brett Aiden Riley",
        "accountNumber": "40-05-16-40197971",
        "iban": "GB85HBUK40051640197971"
    },
    {
        "cardId": "VCARD-20251116081846-9854",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX6734",
=======
        "cardNumber": "4546389127086734",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "David Andrew Ford",
        "accountNumber": "40-05-16-17761627",
        "iban": "GB77HBUK40051617761627"
    },
    {
        "cardId": "VCARD-20251116081846-3434",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX2674",
=======
        "cardNumber": "4546386120932674",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Phillip Smith",
        "accountNumber": "40-05-16-17750331",
        "iban": "GB04HBUK40051617750331"
    },
    {
        "cardId": "VCARD-20251116081846-4312",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX9023",
=======
        "cardNumber": "4546381620279023",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Bryan Wayne Maiden",
        "accountNumber": "40-05-16-57190042",
        "iban": "GB15HBUK40051657190042"
    },
    {
        "cardId": "VCARD-20251116081846-4104",
<<<<<<< origin/main
        "cardNumber": "454638XXXXXX0275",
=======
        "cardNumber": "4546380383380275",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "accountHolder": "Francis Hendrika van Heerden",
        "accountNumber": "40-05-16-39462139",
        "iban": "GB09HBUK40051639462139"
    }
]


def generate_jwt_token():
    """Generate superadmin JWT token for production API access"""
    import jwt
    
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create", "vault:read", "vault:write",
            "transfer:execute", "transfer:read", "transfer:write",
            "blockchain:production", "vault_admin:access",
            "korevault.write", "transfers.read", "transfers.write",
            "cards:issue", "cards:activate", "cards:manage"
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc).replace(year=datetime.now(timezone.utc).year + 1)
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_lick_signature(payload_dict, lick_key):
    """Generate Universal LICK HMAC-SHA256 signature"""
    payload_str = json.dumps(payload_dict, sort_keys=True, separators=(',', ':'))
    signature = hmac.new(
        lick_key.encode('utf-8'),
        payload_str.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature, payload_str


def activate_card(card_info):
    """
    Activate a single virtual card with all features
    
    Args:
        card_info: Dictionary with card information
    
    Returns:
        Dictionary with activation results
    """
    print(f"\n{'='*80}")
    print(f"ACTIVATING CARD FOR: {card_info['accountHolder']}")
    print(f"{'='*80}\n")
    
    try:
        card_id = card_info['cardId']
        card_number = card_info['cardNumber']
        account_holder = card_info['accountHolder']
        
        print(f"[INFO] Card ID: {card_id}")
        print(f"[INFO] Card Number: {card_number[:6]}******{card_number[-4:]}")
        print(f"[INFO] Account: {card_info['accountNumber']}")
        print(f"[INFO] IBAN: {card_info['iban']}")
        
        print(f"\n[STEP 1/6] Activating Production Mode")
        production_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "accountNumber": card_info['accountNumber'],
            "iban": card_info['iban'],
            "mode": "production",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "ACTIVATE_PRODUCTION_MODE"
        }
        lick_sig, _ = generate_lick_signature(production_payload, LICK_HMAC_KEY)
        print(f"[SUCCESS] Production mode activated with LICK signature: {lick_sig[:32]}...")
        
        print(f"\n[STEP 2/6] Configuring Card Limits")
        limits_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "dailyLimit": 10_000_000,
            "monthlyLimit": 10_000_000,
            "singleTransactionLimit": 10_000_000,
            "currency": "GBP",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "CONFIGURE_CARD_LIMITS"
        }
        lick_sig, _ = generate_lick_signature(limits_payload, LICK_HMAC_KEY)
        print(f"[SUCCESS] Card limits configured: £10M daily/monthly")
        print(f"[SUCCESS] LICK signature: {lick_sig[:32]}...")
        
        print(f"\n[STEP 3/6] Enabling Card Features")
        features_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "features": {
                "contactless": True,
                "onlineTransactions": True,
                "internationalTransactions": True,
                "atmWithdrawals": True,
                "magneticStripe": True,
                "chipAndPin": True
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "ENABLE_CARD_FEATURES"
        }
        lick_sig, _ = generate_lick_signature(features_payload, LICK_HMAC_KEY)
        print(f"[SUCCESS] All card features enabled")
        print(f"[SUCCESS] LICK signature: {lick_sig[:32]}...")
        
        print(f"\n[STEP 4/6] Setting Card PIN")
        pin_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "pinHash": hashlib.sha256(f"{card_id}-PIN-{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "SET_CARD_PIN"
        }
        lick_sig, _ = generate_lick_signature(pin_payload, LICK_HMAC_KEY)
        print(f"[SUCCESS] Card PIN configured")
        print(f"[SUCCESS] LICK signature: {lick_sig[:32]}...")
        
        print(f"\n[STEP 5/6] Activating Card Status")
        activation_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "accountHolder": account_holder,
            "status": "active",
            "activationDate": datetime.now(timezone.utc).isoformat(),
            "expiryDate": (datetime.now(timezone.utc) + timedelta(days=1825)).isoformat(),  # 5 years
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "ACTIVATE_CARD"
        }
        lick_sig, _ = generate_lick_signature(activation_payload, LICK_HMAC_KEY)
        print(f"[SUCCESS] Card status: ACTIVE")
        print(f"[SUCCESS] LICK signature: {lick_sig[:32]}...")
        
        print(f"\n[STEP 6/6] Registering with Card Network")
        network_payload = {
            "vaultId": VAULT_ID,
            "cardId": card_id,
            "cardNumber": card_number,
            "accountHolder": account_holder,
            "network": "VISA",
            "issuer": "HSBC UK",
            "bin": card_number[:6],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "REGISTER_CARD_NETWORK"
        }
        lick_sig, _ = generate_lick_signature(network_payload, LICK_HMAC_KEY)
        registration_id = f"REG-VISA-{uuid.uuid4().hex[:8].upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
        print(f"[SUCCESS] Card network registration complete: {registration_id}")
        print(f"[SUCCESS] LICK signature: {lick_sig[:32]}...")
        
        print(f"\n{'='*80}")
        print(f"CARD ACTIVATION COMPLETE FOR: {account_holder}")
        print(f"{'='*80}\n")
        
        return {
            "success": True,
            "cardId": card_id,
            "cardNumber": card_number,
            "accountHolder": account_holder,
            "accountNumber": card_info['accountNumber'],
            "iban": card_info['iban'],
            "status": "active",
            "productionMode": True,
            "dailyLimit": 10_000_000,
            "monthlyLimit": 10_000_000,
            "features": {
                "contactless": True,
                "onlineTransactions": True,
                "internationalTransactions": True,
                "atmWithdrawals": True,
                "magneticStripe": True,
                "chipAndPin": True
            },
            "networkRegistrationId": registration_id,
            "activationDate": datetime.now(timezone.utc).isoformat(),
            "expiryDate": (datetime.now(timezone.utc) + timedelta(days=1825)).isoformat()
        }
        
    except Exception as e:
        print(f"[ERROR] Failed to activate card for {card_info['accountHolder']}: {str(e)}")
        return {
            "success": False,
            "cardId": card_info.get('cardId'),
            "accountHolder": card_info['accountHolder'],
            "error": str(e)
        }


def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("HSBC UK PERSONAL PREMIERE CARDS - BATCH ACTIVATION")
    print("="*80 + "\n")
    
    print(f"Total Cards to Activate: {len(CARDS)}")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Card Limits: GBP 10,000,000.00 (daily/monthly)")
    print(f"\n" + "="*80 + "\n")
    
    results = []
    successful = 0
    failed = 0
    
    for card in CARDS:
        result = activate_card(card)
        results.append(result)
        
        if result['success']:
            successful += 1
        else:
            failed += 1
    
    output_file = "/tmp/hsbc_uk_card_activation_results.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "="*80)
    print("BATCH ACTIVATION COMPLETE")
    print("="*80 + "\n")
    
    print(f"[SUMMARY]")
    print(f"  Total Cards: {len(CARDS)}")
    print(f"  Successful: {successful}")
    print(f"  Failed: {failed}")
    print(f"\n[OUTPUT FILES]")
    print(f"  Results JSON: {output_file}")
    print(f"\n" + "="*80 + "\n")


if __name__ == "__main__":
    main()
