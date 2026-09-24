#!/usr/bin/env python3
"""
Generate individual ZIP packages for KoreOne Global Black Card recipients - Batch 2
"""

import json
import os
import zipfile
from datetime import datetime

# Load the card issuance results
batch2_file = '/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_batch2_issuance_20251117_130231.json'
with open(batch2_file, 'r') as f:
    issuance_data = json.load(f)

# Create output directory
output_dir = '/home/ubuntu/repos/KoreNet/docs/cards/packages'
os.makedirs(output_dir, exist_ok=True)

print("=" * 80)
print("KoreOne Global Black Card - Individual Package Generation - Batch 2")
print("=" * 80)
print()

for idx, result in enumerate(issuance_data['results'], 1):
    recipient = result['recipient']
    card_data = result['data']
    card_id = card_data['cardKoreId']
    last4 = card_data['last4']
    
    print(f"[{idx}/4] Generating package for {recipient}...")
    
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
        "status": "Issued - Pending Activation",
        "issued_at": card_data['metadata']['issuedAt'],
        "issued_by": card_data['metadata']['issuedBy'],
        "holder_email": card_data['metadata']['holderEmail'],
        "production_mode": True,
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
Status: Issued - Pending Activation

Issued: {card_data['metadata']['issuedAt']}
Issued By: {card_data['metadata']['issuedBy']}
Email: {card_data['metadata']['holderEmail']}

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

Next Steps:
1. Activate your card via the KoreNet mobile app or web portal
2. Set your PIN and security preferences
3. Configure spending limits and controls
4. Link to your preferred funding vault

For support, contact: support@korenet.cloud
Card Management Portal: https://cards.korenet.cloud

This card was issued in production mode and is ready for activation.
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
    
    print(f"  ✅ Package created: {zip_filename}")
    print(f"     Size: {os.path.getsize(zip_filename)} bytes")
    print()

print("=" * 80)
print(f"✅ All 4 card packages generated successfully!")
print(f"📁 Output directory: {output_dir}")
print("=" * 80)
