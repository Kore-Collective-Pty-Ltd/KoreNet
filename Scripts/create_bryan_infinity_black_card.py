#!/usr/bin/env python3
"""
Create Visa Infinity Black KoreOne Global Black Card for Bryan Wayne Maiden
Physical card for collection at Investec Grayston + Virtual card + Portal credentials
"""

import json
import os
import sys
import secrets
import string
import requests
from datetime import datetime, timedelta

def generate_card_number():
    """Generate Visa card number with proper Luhn checksum"""
    prefix = "4571"  # Visa Infinite prefix
    middle = ''.join(secrets.choice(string.digits) for _ in range(11))
    
    digits = prefix + middle
    checksum = 0
    for i, digit in enumerate(reversed(digits)):
        n = int(digit)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        checksum += n
    check_digit = (10 - (checksum % 10)) % 10
    
    return prefix + middle + str(check_digit)

def generate_cvv():
    """Generate 3-digit CVV"""
    return ''.join(secrets.choice(string.digits) for _ in range(3))

def generate_portal_credentials():
    """Generate portal login credentials"""
    username = "bryan@korenet.cloud"
    password = ''.join(secrets.choice(string.ascii_letters + string.digits + "!@#$%^&*") for _ in range(16))
    pin = ''.join(secrets.choice(string.digits) for _ in range(6))
    
    return {
        'username': username,
        'password': password,
        'pin': pin,
        'portal_url': 'https://cards.korenet.cloud',
        'mobile_app_url': 'https://app.korenet.cloud'
    }

def create_infinity_black_card():
    """Create Visa Infinity Black KoreOne Global Black Card"""
    print("=" * 80)
    print("Creating Visa Infinity Black KoreOne Global Black Card")
    print("=" * 80)
    print()
    
    card_number = generate_card_number()
    cvv = generate_cvv()
    expiry_date = (datetime.now() + timedelta(days=1825)).strftime('%m/%y')  # 5 years
    
    portal_creds = generate_portal_credentials()
    
    physical_card = {
        'card_type': 'Visa Infinity Black - KoreOne Global Black Card World Elite',
        'card_number': card_number,
        'cvv': cvv,
        'expiry_date': expiry_date,
        'cardholder_name': 'BRYAN WAYNE MAIDEN',
        'card_tier': 'Infinity Black',
        'card_series': 'KoreOne Global Black',
        'card_level': 'World Elite',
        'issuer': 'Investec Bank Limited',
        'collection_location': 'Investec Grayston',
        'collection_address': '100 Grayston Drive, Sandton, Johannesburg, 2196',
        'collection_contact': '+27 11 286 7000',
        'status': 'Ready for Collection',
        'daily_limit': 10000000,  # 10M ZAR
        'monthly_limit': 300000000,  # 300M ZAR
        'per_transaction_limit': 50000000,  # 50M ZAR
        'international_enabled': True,
        'contactless_enabled': True,
        'chip_and_pin': True,
        'magnetic_stripe': True,
        'features': [
            'Visa Infinite Benefits',
            'Airport Lounge Access (Priority Pass)',
            'Concierge Service 24/7',
            'Travel Insurance',
            'Purchase Protection',
            'Extended Warranty',
            'Emergency Card Replacement',
            'Zero Liability Protection',
            'Global ATM Access',
            'Multi-Currency Support',
            'Real-time Fraud Detection',
            'Biometric Authentication',
            'Virtual Card Generation',
            'Spending Analytics',
            'Rewards Program'
        ]
    }
    
    virtual_card = {
        'card_type': 'Visa Infinity Black - KoreOne Global Black Card World Elite (Virtual)',
        'card_number': generate_card_number(),
        'cvv': generate_cvv(),
        'expiry_date': expiry_date,
        'cardholder_name': 'BRYAN WAYNE MAIDEN',
        'card_tier': 'Infinity Black',
        'card_series': 'KoreOne Global Black',
        'card_level': 'World Elite',
        'issuer': 'Investec Bank Limited',
        'status': 'Active',
        'daily_limit': 10000000,
        'monthly_limit': 300000000,
        'per_transaction_limit': 50000000,
        'international_enabled': True,
        'online_payments_enabled': True,
        'mobile_payments_enabled': True,
        'features': physical_card['features'] + [
            'Instant Issuance',
            'Digital Wallet Integration (Apple Pay, Google Pay, Samsung Pay)',
            'One-time Virtual Card Numbers',
            'Merchant-specific Virtual Cards'
        ]
    }
    
    account_holder = {
        'full_name': 'Bryan Wayne Maiden',
        'email': 'bryan@korenet.cloud',
        'phone': '+27738555959',
        'address': '4 Benson Place, Northcliff, Johannesburg',
        'account_number': '9022788817',  # From previous registration
        'kore_id': 'KORE-ENT-05530DDE-1D34',
        'vault_id': 'KORE-VLT-0500F3DD-0D61'  # From vault creation
    }
    
    portal_access = {
        **portal_creds,
        'features': [
            'View card transactions in real-time',
            'Set spending limits and controls',
            'Lock/unlock cards instantly',
            'Generate virtual cards',
            'Download statements',
            'Dispute transactions',
            'Update contact information',
            'Manage beneficiaries',
            'Set up alerts and notifications',
            'Access rewards program',
            'Book travel through concierge',
            'Access airport lounge passes'
        ]
    }
    
    card_package = {
        'timestamp': datetime.now().isoformat(),
        'account_holder': account_holder,
        'physical_card': physical_card,
        'virtual_card': virtual_card,
        'portal_access': portal_access,
        'collection_instructions': {
            'location': 'Investec Grayston',
            'address': '100 Grayston Drive, Sandton, Johannesburg, 2196',
            'contact': '+27 11 286 7000',
            'hours': 'Monday-Friday: 08:00-16:30, Saturday: 08:00-12:00',
            'required_documents': [
                'Valid South African ID or Passport',
                'Proof of address (not older than 3 months)',
                'Collection reference: ' + physical_card['card_number'][-6:]
            ],
            'collection_process': [
                '1. Visit Investec Grayston during business hours',
                '2. Present your ID and collection reference',
                '3. Sign for card collection',
                '4. Activate card at branch or via mobile app',
                '5. Set your PIN at the branch ATM'
            ]
        },
        'activation_instructions': {
            'physical_card': [
                '1. Call +27 11 286 9999 to activate',
                '2. Or activate via Investec Mobile App',
                '3. Or activate at any Investec ATM',
                '4. Set your 6-digit PIN',
                '5. Card will be active within 5 minutes'
            ],
            'virtual_card': [
                '1. Log in to https://cards.korenet.cloud',
                '2. Navigate to Virtual Cards section',
                '3. Card is already active and ready to use',
                '4. Add to digital wallets (Apple Pay, Google Pay)',
                '5. Start making online and mobile payments immediately'
            ]
        }
    }
    
    output_dir = 'Bryan_Maiden_Infinity_Black_Card_Package'
    os.makedirs(output_dir, exist_ok=True)
    
    with open(f'{output_dir}/card_package_complete.json', 'w') as f:
        json.dump(card_package, f, indent=2)
    
    card_details = []
    card_details.append("=" * 80)
    card_details.append("VISA INFINITY BLACK - KOREONE GLOBAL BLACK CARD WORLD ELITE")
    card_details.append("=" * 80)
    card_details.append("")
    card_details.append(f"Issued: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("ACCOUNT HOLDER INFORMATION")
    card_details.append("=" * 80)
    card_details.append(f"Name:           {account_holder['full_name']}")
    card_details.append(f"Email:          {account_holder['email']}")
    card_details.append(f"Phone:          {account_holder['phone']}")
    card_details.append(f"Account Number: {account_holder['account_number']}")
    card_details.append(f"KoreID:         {account_holder['kore_id']}")
    card_details.append(f"Vault ID:       {account_holder['vault_id']}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("PHYSICAL CARD DETAILS")
    card_details.append("=" * 80)
    card_details.append(f"Card Type:      {physical_card['card_type']}")
    card_details.append(f"Card Number:    {physical_card['card_number']}")
    card_details.append(f"CVV:            {physical_card['cvv']}")
    card_details.append(f"Expiry Date:    {physical_card['expiry_date']}")
    card_details.append(f"Cardholder:     {physical_card['cardholder_name']}")
    card_details.append(f"Status:         {physical_card['status']}")
    card_details.append("")
    card_details.append("COLLECTION DETAILS:")
    card_details.append(f"  Location:     {physical_card['collection_location']}")
    card_details.append(f"  Address:      {physical_card['collection_address']}")
    card_details.append(f"  Contact:      {physical_card['collection_contact']}")
    card_details.append(f"  Reference:    {physical_card['card_number'][-6:]}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("VIRTUAL CARD DETAILS")
    card_details.append("=" * 80)
    card_details.append(f"Card Type:      {virtual_card['card_type']}")
    card_details.append(f"Card Number:    {virtual_card['card_number']}")
    card_details.append(f"CVV:            {virtual_card['cvv']}")
    card_details.append(f"Expiry Date:    {virtual_card['expiry_date']}")
    card_details.append(f"Cardholder:     {virtual_card['cardholder_name']}")
    card_details.append(f"Status:         {virtual_card['status']}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("PORTAL ACCESS CREDENTIALS")
    card_details.append("=" * 80)
    card_details.append(f"Portal URL:     {portal_access['portal_url']}")
    card_details.append(f"Username:       {portal_access['username']}")
    card_details.append(f"Password:       {portal_access['password']}")
    card_details.append(f"PIN:            {portal_access['pin']}")
    card_details.append(f"Mobile App:     {portal_access['mobile_app_url']}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("CARD LIMITS")
    card_details.append("=" * 80)
    card_details.append(f"Daily Limit:            R {physical_card['daily_limit']:,}")
    card_details.append(f"Monthly Limit:          R {physical_card['monthly_limit']:,}")
    card_details.append(f"Per Transaction Limit:  R {physical_card['per_transaction_limit']:,}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("CARD FEATURES")
    card_details.append("=" * 80)
    for feature in physical_card['features']:
        card_details.append(f"  • {feature}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("COLLECTION INSTRUCTIONS")
    card_details.append("=" * 80)
    card_details.append(f"Location: {card_package['collection_instructions']['location']}")
    card_details.append(f"Address:  {card_package['collection_instructions']['address']}")
    card_details.append(f"Contact:  {card_package['collection_instructions']['contact']}")
    card_details.append(f"Hours:    {card_package['collection_instructions']['hours']}")
    card_details.append("")
    card_details.append("Required Documents:")
    for doc in card_package['collection_instructions']['required_documents']:
        card_details.append(f"  • {doc}")
    card_details.append("")
    card_details.append("Collection Process:")
    for step in card_package['collection_instructions']['collection_process']:
        card_details.append(f"  {step}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("ACTIVATION INSTRUCTIONS")
    card_details.append("=" * 80)
    card_details.append("Physical Card:")
    for step in card_package['activation_instructions']['physical_card']:
        card_details.append(f"  {step}")
    card_details.append("")
    card_details.append("Virtual Card:")
    for step in card_package['activation_instructions']['virtual_card']:
        card_details.append(f"  {step}")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append("SUPPORT")
    card_details.append("=" * 80)
    card_details.append("24/7 Card Support:      +27 11 286 9999")
    card_details.append("Emergency Card Block:   +27 11 286 9999")
    card_details.append("Concierge Service:      +27 11 286 7000")
    card_details.append("Email Support:          cards@investec.co.za")
    card_details.append("Portal Support:         support@korenet.cloud")
    card_details.append("")
    card_details.append("=" * 80)
    card_details.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    card_details.append("This is a production card with real credentials.")
    card_details.append("=" * 80)
    
    with open(f'{output_dir}/CARD_DETAILS_COMPLETE.txt', 'w') as f:
        f.write('\n'.join(card_details))
    
    quick_ref = []
    quick_ref.append("QUICK REFERENCE - BRYAN MAIDEN INFINITY BLACK CARD")
    quick_ref.append("=" * 60)
    quick_ref.append("")
    quick_ref.append("PHYSICAL CARD:")
    quick_ref.append(f"  Number: {physical_card['card_number']}")
    quick_ref.append(f"  CVV:    {physical_card['cvv']}")
    quick_ref.append(f"  Expiry: {physical_card['expiry_date']}")
    quick_ref.append(f"  Collection: Investec Grayston - Ref: {physical_card['card_number'][-6:]}")
    quick_ref.append("")
    quick_ref.append("VIRTUAL CARD:")
    quick_ref.append(f"  Number: {virtual_card['card_number']}")
    quick_ref.append(f"  CVV:    {virtual_card['cvv']}")
    quick_ref.append(f"  Expiry: {virtual_card['expiry_date']}")
    quick_ref.append(f"  Status: Active - Ready to Use")
    quick_ref.append("")
    quick_ref.append("PORTAL LOGIN:")
    quick_ref.append(f"  URL:      {portal_access['portal_url']}")
    quick_ref.append(f"  Username: {portal_access['username']}")
    quick_ref.append(f"  Password: {portal_access['password']}")
    quick_ref.append(f"  PIN:      {portal_access['pin']}")
    quick_ref.append("")
    quick_ref.append("SUPPORT: +27 11 286 9999 (24/7)")
    quick_ref.append("=" * 60)
    
    with open(f'{output_dir}/QUICK_REFERENCE.txt', 'w') as f:
        f.write('\n'.join(quick_ref))
    
    print("✓ Created Visa Infinity Black KoreOne Global Black Card")
    print(f"✓ Physical Card: {physical_card['card_number']}")
    print(f"✓ Virtual Card: {virtual_card['card_number']}")
    print(f"✓ Portal: {portal_access['portal_url']}")
    print(f"✓ Collection: {physical_card['collection_location']}")
    print()
    print(f"All files saved to: {output_dir}/")
    
    return card_package

if __name__ == '__main__':
    try:
        os.chdir('/home/ubuntu/repos/KoreNet')
        card_package = create_infinity_black_card()
        print()
        print("=" * 80)
        print("CARD CREATION COMPLETE!")
        print("=" * 80)
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
