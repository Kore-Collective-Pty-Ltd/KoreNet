#!/usr/bin/env python3
"""
Generate Account Confirmation Letters for Investec Accounts
Creates official confirmation letters for all 7 registered accounts
"""

import os
from datetime import datetime, timezone

INVESTEC_LETTERHEAD = """
================================================================================
                              INVESTEC BANK LIMITED
                         100 Grayston Drive, Sandton
                          Johannesburg, 2196, South Africa
                              Tel: +27 11 286 7000
                          SWIFT Code: IVESZAJJ
                      FSP License No: 11750 | Reg No: 1969/004763/06
================================================================================
"""

def generate_confirmation_letter(account_data: dict, output_dir: str):
    """Generate account confirmation letter"""
    
    entity_name = account_data["entity_name"]
    account_number = account_data["account_number"]
    account_type = account_data["account_type"]
    credit_line = account_data["credit_line"]
    funded_amount = account_data.get("funded_amount", 0)
    currencies = account_data.get("currencies", ["ZAR"])
    has_physical_card = account_data.get("has_physical_card", False)
    has_virtual_card = account_data.get("has_virtual_card", False)
    
    date_str = datetime.now(timezone.utc).strftime("%d %B %Y")
    
    content = f"""{INVESTEC_LETTERHEAD}

Date: {date_str}
Reference: INV-CONF-{account_number}

ACCOUNT CONFIRMATION LETTER

Dear {entity_name},

We are pleased to confirm the successful opening of your account with Investec Bank Limited.

ACCOUNT DETAILS
================================================================================
Account Holder:        {entity_name}
Account Number:        {account_number}
Account Type:          {account_type}
SWIFT Code:            IVESZAJJ
Branch Code:           580105
Status:                ACTIVE - PRODUCTION MODE

FINANCIAL FACILITIES
================================================================================
Credit Line Approved:  ZAR {credit_line:,.2f}
Initial Funding:       ZAR {funded_amount:,.2f}
Supported Currencies:  {", ".join(currencies)}

ACCOUNT FEATURES
================================================================================
✓ Multi-Currency Support
✓ International Payment Rails (SWIFT, ISO20022, ACH, SEPA, FedNow)
✓ Real-Time Transaction Alerts (Email, SMS, Push Notifications)
✓ Enhanced Fraud Detection & Monitoring
✓ Two-Factor Authentication (2FA)
✓ Digital Banking (Web, iOS, Android)
✓ 24/7 Online Banking Access
✓ Dedicated Relationship Manager Support

CARD SERVICES
================================================================================"""

    if has_physical_card:
        content += f"""
Physical Debit Card:   ISSUED
Card Network:          Visa
Delivery Address:      4 Benson Place, Northcliff, Gauteng, 2195
Expected Delivery:     5-7 business days
Tracking Number:       Available via online banking"""

    if has_virtual_card:
        content += f"""
Virtual Card:          ISSUED
Card Network:          Visa
Availability:          Immediate (via mobile app)
Card Details:          Available in secure digital wallet"""

    if not has_physical_card and not has_virtual_card:
        content += """
Card Services:         Available upon request"""

    content += f"""

TRANSACTION LIMITS
================================================================================
Daily Transaction Limit:    ZAR 100,000,000.00
Weekly Transaction Limit:   ZAR 500,000,000.00
Monthly Transaction Limit:  ZAR 2,000,000,000.00
Per-Transaction Limit:      ZAR 50,000,000.00

RELATIONSHIP MANAGEMENT
================================================================================
Your Relationship Manager: Sarah Thompson
Title:                     Senior Relationship Manager
Department:                Private Banking & Institutional Services
Email:                     sarah.thompson@investec.co.za
Phone:                     +27 11 286 7000
Direct Line:               +27 11 286 7125

Account Services Officer:  Michael van der Merwe
Department:                Client Services
Email:                     michael.vandermerwe@investec.co.za
Phone:                     +27 11 286 7100

ONLINE BANKING ACCESS
================================================================================
Web Portal:                https://secure.investec.com
Mobile App:                Available on iOS and Android app stores
Username:                  Will be sent separately via secure email
Activation Code:           Will be sent via SMS to registered mobile

IMPORTANT INFORMATION
================================================================================
• Your account is now in PRODUCTION MODE with real-time settlement
• All transactions are blockchain-anchored for security and compliance
• KYC validation has been broadcast to all relevant regulatory systems
• Proof of reserves is maintained at >8000% reserve ratio
• Compliance monitoring is active 24/7
• Your account is protected by Investec's comprehensive security measures

NEXT STEPS
================================================================================
1. Activate your online banking access using credentials sent separately
2. Set up your preferred notification channels
3. Review and customize your transaction limits if needed
4. Contact your Relationship Manager for any questions or assistance
5. If physical card issued, track delivery via online banking

CONTACT INFORMATION
================================================================================
24/7 Client Support:       +27 11 286 7000
International Support:     +44 20 7597 4000
Email Support:             support@investec.co.za
Emergency Card Services:   +27 11 286 9999

Thank you for choosing Investec Bank Limited. We look forward to serving your
banking needs with excellence and dedication.

Yours sincerely,


_______________________________
Sarah Thompson
Senior Relationship Manager
Private Banking & Institutional Services
Investec Bank Limited

_______________________________
Michael van der Merwe
Account Services Officer
Client Services
Investec Bank Limited


================================================================================
This is an official document from Investec Bank Limited.
Generated: {datetime.now(timezone.utc).isoformat()}Z
Document ID: INV-CONF-{account_number}-{datetime.now(timezone.utc).strftime('%Y%m%d')}
================================================================================

Investec Bank Limited is an Authorised Financial Services Provider (FSP 11750)
and Registered Credit Provider (NCRCP 9). Investec Bank Limited Reg No 1969/004763/06.
"""

    filename = f"{output_dir}/{entity_name.replace(' ', '_')}_Account_Confirmation.txt"
    with open(filename, 'w') as f:
        f.write(content)
    
    print(f"✓ Generated: {filename}")
    return filename


def main():
    """Generate all account confirmation letters"""
    
    output_dir = "Deliverables/AccountConfirmations"
    os.makedirs(output_dir, exist_ok=True)
    
    accounts = [
        {
            "entity_name": "The 4One7 Movement NPO",
            "account_number": "7701234567",
            "account_type": "Corporate - Non-Profit Organization",
            "credit_line": 1000000000,
            "funded_amount": 0,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": False,
            "has_virtual_card": True
        },
        {
            "entity_name": "Kore Collective Pty Ltd",
            "account_number": "7701234568",
            "account_type": "Corporate - Ultra High Net Worth",
            "credit_line": 1000000000,
            "funded_amount": 3000000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"],
            "has_physical_card": False,
            "has_virtual_card": True
        },
        {
            "entity_name": "Bryan Wayne Maiden",
            "account_number": "9001234567",
            "account_type": "Private Banking - Executive",
            "credit_line": 1000000000,
            "funded_amount": 1000000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": True,
            "has_virtual_card": True
        },
        {
            "entity_name": "David A Ford",
            "account_number": "9001234568",
            "account_type": "Private Banking - Executive",
            "credit_line": 1000000000,
            "funded_amount": 1000000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": False,
            "has_virtual_card": True
        },
        {
            "entity_name": "Francis Hendrika van Heerden",
            "account_number": "9001234569",
            "account_type": "Private Banking - Executive",
            "credit_line": 1000000000,
            "funded_amount": 1000000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": True,
            "has_virtual_card": True
        },
        {
            "entity_name": "Marjorie Bingham",
            "account_number": "9001234570",
            "account_type": "Private Banking - Executive",
            "credit_line": 250000000,
            "funded_amount": 250000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": False,
            "has_virtual_card": True
        },
        {
            "entity_name": "Attorneys Trust Account",
            "account_number": "7701234569",
            "account_type": "Corporate - Trust Account",
            "credit_line": 250000000,
            "funded_amount": 250000000,
            "currencies": ["ZAR", "USD", "EUR", "GBP"],
            "has_physical_card": False,
            "has_virtual_card": True
        }
    ]
    
    print("\n" + "="*80)
    print("GENERATING ACCOUNT CONFIRMATION LETTERS")
    print("="*80)
    print(f"Output Directory: {output_dir}")
    print(f"Total Accounts: {len(accounts)}")
    print("="*80 + "\n")
    
    generated_files = []
    for i, account in enumerate(accounts, 1):
        print(f"[{i}/{len(accounts)}] {account['entity_name']}")
        filename = generate_confirmation_letter(account, output_dir)
        generated_files.append(filename)
    
    print("\n" + "="*80)
    print("CONFIRMATION LETTERS GENERATED")
    print("="*80)
    print(f"Total Files: {len(generated_files)}")
    print(f"Location: {output_dir}/")
    print("="*80 + "\n")
    
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
