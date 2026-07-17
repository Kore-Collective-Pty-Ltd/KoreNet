#!/usr/bin/env python3
"""
Generate ZIP package for Bryan W Maiden KoreOne Global Black Card
"""

import json
import os
import zipfile
from datetime import datetime

# Load the card issuance result
with open('/home/ubuntu/repos/KoreNet/docs/cards/bryan_maiden_card_issuance_20251117_131654.json', 'r') as f:
    result = json.load(f)

card_data = result['data']
recipient = "Bryan W Maiden"
card_id = card_data['cardKoreId']
last4 = card_data['last4']

# Create output directory
output_dir = '/home/ubuntu/repos/KoreNet/docs/cards/packages'
os.makedirs(output_dir, exist_ok=True)

print("=" * 80)
print("KoreOne Global Black Card - Package Generation for Bryan W Maiden")
print("=" * 80)
print()

# Create individual card details JSON
card_details = {
    "recipient": recipient,
    "card_id": card_id,
    "product": "KoreOne Global Black Card (Black Series)",
    "network": "MasterCard",
    "last_4_digits": last4,
    "expiry": f"{card_data['expiryMonth']}/{card_data['expiryYear']}",
    "currency": card_data['currency'],
    "balance": card_data['balance'],
    "status": "Active - Paired to Barclays Institutional Vault",
    "issued_at": card_data['metadata']['issuedAt'],
    "issued_by": card_data['metadata']['issuedBy'],
    "holder_email": card_data['metadata']['holderEmail'],
    "production_mode": True,
    "vault_pairing": {
        "vault_id": "BARC-INSTITUTIONAL-7C2D4E6F",
        "is_primary_funding": True,
        "vault_name": "Barclays Institutional Vault"
    },
    "card_features": {
        "3d_secure": True,
        "contactless": True,
        "online_transactions": True,
        "international_transactions": True,
        "atm_withdrawals": True
    },
    "vault_integration": {
        "ledger_sync": True,
        "balance_sync": True,
        "auto_topup": False
    }
}

# Create README for the package
readme_content = f"""KoreOne Global Black Card (Black Series)
{'=' * 80}

Recipient: {recipient}
Card ID: {card_id}
Last 4 Digits: {last4}
Network: MasterCard
Expiry: {card_data['expiryMonth']}/{card_data['expiryYear']}
Currency: {card_data['currency']}
Status: Active - Paired to Barclays Institutional Vault

Issued: {card_data['metadata']['issuedAt']}
Issued By: {card_data['metadata']['issuedBy']}
Email: {card_data['metadata']['holderEmail']}

Vault Pairing:
- Vault ID: BARC-INSTITUTIONAL-7C2D4E6F
- Vault Name: Barclays Institutional Vault
- Primary Funding Source: Yes

Card Features:
- 3D Secure Authentication: Enabled
- Contactless Payments: Enabled
- Online Transactions: Enabled
- International Transactions: Enabled
- ATM Withdrawals: Enabled

Vault Integration:
- Ledger Sync: Enabled
- Balance Sync: Enabled
- Auto Top-up: Disabled (can be configured)

Card Management:
- Card is active and ready for use
- Paired to Barclays institutional vault as primary funding source
- All security features enabled
- Configure spending limits via KoreNet portal

For support, contact: support@korenet.cloud
Card Management Portal: https://cards.korenet.cloud

This card was issued in production mode and is active with vault pairing.
"""

# Create ZIP package
safe_name = recipient.replace(' ', '_').replace('.', '')
zip_filename = f"{output_dir}/KoreOne_Black_{safe_name}_{last4}.zip"

with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
    # Add card details JSON
    zipf.writestr(f'card_details_{last4}.json', json.dumps(card_details, indent=2))
    
    # Add README
    zipf.writestr('README.txt', readme_content)
    
    # Add full issuance record
    zipf.writestr('issuance_record.json', json.dumps(result, indent=2))

print(f"✅ Package created: {zip_filename}")
print(f"   Size: {os.path.getsize(zip_filename)} bytes")
print()
print("=" * 80)
print("✅ Bryan W Maiden card package generated successfully!")
print("=" * 80)
