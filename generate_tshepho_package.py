#!/usr/bin/env python3
"""
Generate ZIP package for Tshepho Johnny Madisa KoreOne Global Black Card
"""

import json
import os
import zipfile
from datetime import datetime

# Load the card issuance result
with open('/home/ubuntu/repos/KoreNet/docs/cards/tshepho_madisa_card_issuance_20251117_135711.json', 'r') as f:
    issuance_data = json.load(f)

card_data = issuance_data['result']['data']
card_id = card_data['cardKoreId']
last4 = card_data['last4']
holder_name = card_data['holderKoreId']
holder_email = card_data['metadata']['holderEmail']

# Create package directory
package_dir = f'/home/ubuntu/repos/KoreNet/docs/cards/packages'
os.makedirs(package_dir, exist_ok=True)

# Create card details JSON
card_details = {
    "cardId": card_id,
    "cardProduct": "KoreOne Global Black",
    "cardSeries": "Black Series",
    "network": "MasterCard",
    "holderName": holder_name,
    "holderEmail": holder_email,
    "last4": last4,
    "expiryMonth": card_data['expiryMonth'],
    "expiryYear": card_data['expiryYear'],
    "currency": card_data['currency'],
    "status": "Active",
    "issuedAt": card_data['createdAt'],
    "vaultPairing": {
        "vaultId": "BARC-INSTITUTIONAL-7C2D4E6F",
        "vaultName": "Barclays Institutional Vault",
        "isPrimaryFunding": True
    },
    "features": {
        "contactless": True,
        "atmWithdrawal": True,
        "internationalTransactions": True,
        "onlineTransactions": True,
        "chipAndPin": True,
        "virtualCard": False
    },
    "limits": {
        "daily": 100000.00,
        "monthly": 1000000.00,
        "perTransaction": 50000.00,
        "currency": "USD"
    },
    "portalAccess": {
        "portalUrl": "https://cards.korenet.cloud",
        "username": holder_email,
        "initialPassword": os.environ["KORENET_PORTAL_INITIAL_PASSWORD"],
        "passwordChangeRequired": True,
        "apiBaseUrl": "https://korecard.korenet.cloud/v1",
        "rateLimit": "1000 requests/hour",
        "scopes": ["cards:read", "cards:manage", "transactions:read", "balance:read"]
    }
}

# Create README
readme_content = f"""# KoreOne Global Black Card - {holder_name}

## Card Details
- **Card ID:** {card_id}
- **Last 4 Digits:** {last4}
- **Network:** MasterCard
- **Status:** Active
- **Issued:** {card_data['createdAt']}

## Cardholder Information
- **Name:** {holder_name}
- **Email:** {holder_email}

## Vault Pairing
- **Vault ID:** BARC-INSTITUTIONAL-7C2D4E6F
- **Vault Name:** Barclays Institutional Vault
- **Primary Funding Source:** Yes

## Portal Access
- **Portal URL:** https://cards.korenet.cloud
- **Username:** {holder_email}
- **Initial Password:** (issued separately via Key Vault)
- **Password Change Required:** Yes (on first login)

## API Access
- **API Base URL:** https://korecard.korenet.cloud/v1
- **Rate Limit:** 1000 requests/hour
- **Scopes:** cards:read, cards:manage, transactions:read, balance:read

## Card Features
- ✅ Contactless payments
- ✅ ATM withdrawals
- ✅ International transactions
- ✅ Online transactions
- ✅ Chip and PIN

## Spending Limits
- **Daily Limit:** $100,000 USD
- **Monthly Limit:** $1,000,000 USD
- **Per Transaction:** $50,000 USD

## Activation Instructions
1. Visit the card management portal: https://cards.korenet.cloud
2. Log in with your email address and initial password
3. You will be prompted to change your password on first login
4. Set up your PIN and security preferences
5. Configure spending limits and controls
6. Enable MFA for enhanced security

## Support
For assistance, contact KoreNet Support at support@korenet.cloud
"""

# Create ZIP package
zip_filename = f'{package_dir}/KoreOne_Black_{holder_name.replace(" ", "_")}_{last4}.zip'

with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
    # Add card details JSON
    zipf.writestr('card_details.json', json.dumps(card_details, indent=2))
    
    # Add README
    zipf.writestr('README.md', readme_content)
    
    # Add issuance record
    zipf.writestr('issuance_record.json', json.dumps(issuance_data, indent=2))

print(f"✅ Package created: {zip_filename}")
print(f"   Size: {os.path.getsize(zip_filename)} bytes")
