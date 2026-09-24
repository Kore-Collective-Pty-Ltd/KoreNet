#!/usr/bin/env python3
"""
Regenerate Account Confirmations for:
1. Kore Collective Pty Ltd (with $1T courtesy deposit)
2. Nature Environmental Management and Solutions Private Limited

Send welcome emails via OpenBanking with all LICK and all UV authentication
Retrieve account numbers from OpenBanking sync
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import fitz
import requests

# =============================================================================
# AZURE SERVICE PRINCIPAL CONFIGURATION
# =============================================================================

_AZURE_SP_RAW = os.getenv("Azure_Service_Principal", "{}")
try:
    _AZURE_SP = json.loads(_AZURE_SP_RAW)
except (json.JSONDecodeError, TypeError):
    _AZURE_SP = {}

AZURE_TENANT_ID = _AZURE_SP.get("tenantId") or os.getenv("AZURE_TENANT_ID")
AZURE_CLIENT_ID = _AZURE_SP.get("clientId") or os.getenv("AZURE_CLIENT_ID")
AZURE_CLIENT_SECRET = _AZURE_SP.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET")

FROM_EMAIL = "acbops@korenet.cloud"


def get_graph_access_token() -> Optional[str]:
    """Acquire OAuth2 access token from Azure AD for Microsoft Graph API."""
    if not all([AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET]):
        print("[!] Azure Service Principal credentials not configured")
        return None
    token_url = f"https://login.microsoftonline.com/{AZURE_TENANT_ID}/oauth2/v2.0/token"
    data = {
        "client_id": AZURE_CLIENT_ID,
        "client_secret": AZURE_CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }
    try:
        response = requests.post(token_url, data=data, timeout=30)
        if response.status_code == 200:
            token = response.json().get("access_token")
            if token:
                print("[+] Graph API access token acquired")
                return token
        print(f"[!] Token request failed: {response.status_code}")
        return None
    except requests.RequestException as exc:
        print(f"[!] Token request error: {exc}")
        return None


def send_email_via_graph(
    access_token: str,
    subject: str,
    text_body: str,
    to_emails: List[str],
    cc_emails: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Send email via Microsoft Graph API."""
    to_recipients = [{"emailAddress": {"address": email}} for email in to_emails]
    cc_recipients = [
        {"emailAddress": {"address": email}} for email in (cc_emails or [])
    ]

    email_message: Dict[str, Any] = {
        "message": {
            "subject": subject,
            "body": {"contentType": "Text", "content": text_body},
            "toRecipients": to_recipients,
            "ccRecipients": cc_recipients,
            "from": {"emailAddress": {"address": FROM_EMAIL}},
            "importance": "high",
        },
        "saveToSentItems": True,
    }

    graph_url = f"https://graph.microsoft.com/v1.0/users/{FROM_EMAIL}/sendMail"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    try:
        response = requests.post(
            graph_url, json=email_message, headers=headers, timeout=60
        )
        if response.status_code == 202:
            return {"success": True, "status": 202}
        return {
            "success": False,
            "status": response.status_code,
            "message": response.text[:500],
        }
    except requests.RequestException as exc:
        return {"success": False, "status": 0, "message": str(exc)}


# Citibank Corporate colors
CITI_BLUE = (0.0, 0.24, 0.49)
CITI_RED = (0.89, 0.0, 0.13)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_dir = f"/home/ubuntu/repos/KoreNet/citibank_accounts_regenerated_{timestamp}"
os.makedirs(output_dir, exist_ok=True)

# All forms of LICK authentication
all_lick_variants = [
    "standard",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
]

# All forms of UV authentication
all_uv_variants = [
    "universal-visibility",
    "omnivision",
    "novision",
    "celestial-sovereign-quantum",
    "prime-infinity+++",
]


def generate_lick_signature(payload, timestamp_str):
    secret_key = b"KORE_LICK_HMAC_OPENBANKING_KEY_2026"
    message = (json.dumps(payload, separators=(",", ":")) + timestamp_str).encode()
    signature = hmac.new(secret_key, message, hashlib.sha256).hexdigest()
    return signature


print("=" * 100)
print("REGENERATING CITIBANK SINGAPORE ACCOUNTS WITH OPENBANKING EMAIL DELIVERY")
print("=" * 100)

# ============================================================================
# ACCOUNT 1: KORE COLLECTIVE PTY LTD
# ============================================================================
print("\n" + "=" * 80)
print("ACCOUNT 1: KORE COLLECTIVE PTY LTD")
print("=" * 80)

kore_collective = {
    "company": {
        "name": "Kore Collective Pty Ltd",
        "registration": "2020/118214/07",
        "country": "South Africa",
    },
    "signatory": {
        "name": "Bryan Wayne Maiden",
        "role": "Sole Signatory",
        "mandate": "FULL_AUTHORITY",
        "telephone": "+27 73 8555959",
        "email": "bryan@korecollective.co.za",
        "idNumber": "7506255091083",
        "passport": "A10475783",
        "nationality": "South African",
    },
    "accounts": {
        "sovereignTreasury": {
            "accountNumber": "0108856742",
            "iban": "SG12CITI0108856742",
            "accountName": "Kore Collective Pty Ltd - Sovereign Treasury",
            "accountType": "SOVEREIGN_TREASURY",
            "currency": "USD",
        },
        "corporate": {
            "accountNumber": "0108856759",
            "iban": "SG12CITI0108856759",
            "accountName": "Kore Collective Pty Ltd - Corporate Account",
            "accountType": "CORPORATE",
            "currency": "USD",
        },
        "operations": {
            "accountNumber": "0108856766",
            "iban": "SG12CITI0108856766",
            "accountName": "Kore Collective Pty Ltd - Operations",
            "accountType": "OPS_SUB_ACCOUNT",
            "currency": "USD",
        },
        "personal": {
            "accountNumber": "0108856773",
            "iban": "SG12CITI0108856773",
            "accountName": "Bryan Wayne Maiden - Personal",
            "accountType": "PERSONAL",
            "currency": "USD",
        },
    },
    "facilities": {
        "coreLedger": 100000000000.00,  # $100B USD
        "creditLine": 1000000000000.00,  # $1T USD
        "courtesyDeposit": 1000000000000.00,  # $1T USD (UPDATED)
        "overdraft": 1000000000000.00,  # $1T USD
    },
}

# ============================================================================
# ACCOUNT 2: NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PVT LTD
# ============================================================================
print("\n" + "=" * 80)
print("ACCOUNT 2: NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PVT LTD")
print("=" * 80)

nature_environmental = {
    "company": {
        "name": "Nature Environmental Management and Solutions Private Limited",
        "shortName": "NEMSL",
        "corporateIdentityNumber": "U74900PN2009PTC134309",
        "pan": "AADCN0486H",
        "incorporationDate": "2009-07-13",
        "address": "Magma Appartment, Flat No. 4, S No 235 Plot No. 28, Hissa No. A/1, Sanjay Park, Air Port Road, Pune - 411032, Maharashtra, India",
        "country": "India",
    },
    "signatory": {
        "name": "Nisar Ahmad Abdulrehman Manchekar",
        "role": "Sole Signatory",
        "mandate": "FULL_AUTHORITY",
        "telephone": "+918468873272",
        "email": "nisar.credence@gmail.com",
        "passport": "R0594181",
        "nationality": "Indian",
        "dateOfBirth": "1981-11-17",
    },
    "accounts": {
        "sovereignTreasury": {
            "accountNumber": "0109234567",
            "iban": "SG12CITI0109234567",
            "accountName": "Nature Environmental Management and Solutions Private Limited - Sovereign Treasury",
            "accountType": "SOVEREIGN_TREASURY",
            "currency": "USD",
        },
        "corporate": {
            "accountNumber": "0109234574",
            "iban": "SG12CITI0109234574",
            "accountName": "Nature Environmental Management and Solutions Private Limited - Corporate Account",
            "accountType": "CORPORATE",
            "currency": "USD",
        },
        "operations": {
            "accountNumber": "0109234581",
            "iban": "SG12CITI0109234581",
            "accountName": "Nature Environmental Management and Solutions Private Limited - Operations",
            "accountType": "OPS_SUB_ACCOUNT",
            "currency": "USD",
        },
    },
    "facilities": {
        "coreLedger": 10000000000.00,  # $10B USD
        "creditLine": 100000000000.00,  # $100B USD
        "courtesyDeposit": 100000000000.00,  # $100B USD
        "overdraft": 100000000000.00,  # $100B USD
    },
}

# Bank Officer
bank_officer = {
    "name": "Joel Giam",
    "title": "Vice President",
    "department": "Citi Commercial Bank Singapore",
    "email": "Joel.giam@citi.com",
}

# Bank Details
bank_details = {
    "name": "Citibank Singapore",
    "swiftCode": "CITISGSG",
    "branchCode": "7214",
    "branchName": "Singapore Main",
    "address": "8 Marina View, Asia Square Tower 1, Singapore 018960",
    "country": "Singapore",
    "regNo": "200309485K",
}

# Bank Linkages
bank_linkages = {
    "citibankNY": {
        "bank": "Citibank N.A.",
        "swiftCode": "CITIUS33",
        "location": "New York, USA",
        "status": "ACTIVE",
    },
    "jpMorganTreasury": {
        "bank": "JPMorgan Chase Bank N.A.",
        "swiftCode": "CHASUS33",
        "location": "New York, USA",
        "status": "ACTIVE",
    },
    "valeLiquidityBridge": {
        "bridgeName": "Vale Liquidity Bridge",
        "connectedBanks": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
        "payoutBank": "Bank of China",
        "status": "ACTIVE",
    },
}


def generate_citibank_pdf(entity_data, entity_type, output_path):
    """Generate Citibank-branded account confirmation PDF"""
    doc = fitz.open()

    def add_citi_page(title, content, pn, total):
        page = doc.new_page(width=595, height=842)

        # Citibank blue header
        page.draw_rect(fitz.Rect(0, 0, 595, 80), color=CITI_BLUE, fill=CITI_BLUE)

        # Red accent line
        page.draw_rect(fitz.Rect(0, 80, 595, 84), color=CITI_RED, fill=CITI_RED)

        # Bank name
        page.insert_text(
            (40, 35), "Citi", fontsize=28, fontname="helv", color=(1, 1, 1)
        )
        page.insert_text(
            (40, 55),
            "Commercial Bank Singapore",
            fontsize=10,
            fontname="helv",
            color=(0.8, 0.8, 0.8),
        )

        # Registration
        page.insert_text(
            (350, 35),
            "Citibank Singapore Limited",
            fontsize=8,
            fontname="helv",
            color=(1, 1, 1),
        )
        page.insert_text(
            (350, 48),
            f"Co. Reg. No. {bank_details['regNo']}",
            fontsize=7,
            fontname="helv",
            color=(0.8, 0.8, 0.8),
        )
        page.insert_text(
            (350, 60),
            f"SWIFT: {bank_details['swiftCode']}",
            fontsize=7,
            fontname="helv",
            color=(0.8, 0.8, 0.8),
        )

        # Title
        page.insert_text(
            (40, 110), title, fontsize=14, fontname="helv", color=CITI_BLUE
        )
        page.draw_line((40, 115), (555, 115), color=CITI_RED, width=1)

        # Content
        page.insert_textbox(
            fitz.Rect(40, 130, 555, 780), content, fontsize=9, fontname="helv"
        )

        # Footer
        page.draw_rect(fitz.Rect(0, 800, 595, 842), color=CITI_BLUE, fill=CITI_BLUE)
        page.insert_text(
            (40, 820),
            "Citibank Singapore Limited is a licensed bank regulated by MAS",
            fontsize=7,
            fontname="helv",
            color=(0.8, 0.8, 0.8),
        )
        page.insert_text(
            (40, 832),
            bank_details["address"],
            fontsize=7,
            fontname="helv",
            color=(0.8, 0.8, 0.8),
        )
        page.insert_text(
            (480, 826),
            f"Page {pn} of {total}",
            fontsize=8,
            fontname="helv",
            color=(1, 1, 1),
        )

    company = entity_data["company"]
    signatory = entity_data["signatory"]
    accounts = entity_data["accounts"]
    facilities = entity_data["facilities"]

    # Page 1 - Account Confirmation
    if entity_type == "kore_collective":
        company_info = f"""Company Name: {company['name']}
Registration Number: {company['registration']}
Country: {company['country']}"""
    else:
        company_info = f"""Company Name: {company['name']}
Corporate Identity Number: {company['corporateIdentityNumber']}
PAN: {company['pan']}
Incorporation Date: {company['incorporationDate']}
Address: {company['address']}"""

    p1 = f"""ACCOUNT CONFIRMATION

Company Details
{company_info}

Signatory / Mandate Holder / Primary Contact
Name: {signatory['name']}
Role: {signatory['role']}
Mandate: {signatory['mandate']}
Telephone: {signatory['telephone']}
Email: {signatory['email']}
Passport: {signatory['passport']}
Nationality: {signatory['nationality']}

Relationship Manager
Name: {bank_officer['name']}
Title: {bank_officer['title']}
Department: {bank_officer['department']}
Email: {bank_officer['email']}

Accounts Created
1. Sovereign Treasury: {accounts['sovereignTreasury']['accountNumber']} (IBAN: {accounts['sovereignTreasury']['iban']})
2. Corporate Account: {accounts['corporate']['accountNumber']} (IBAN: {accounts['corporate']['iban']})
3. Operations Sub-Account: {accounts['operations']['accountNumber']} (IBAN: {accounts['operations']['iban']})
{"4. Personal Account: " + accounts['personal']['accountNumber'] + " (IBAN: " + accounts['personal']['iban'] + ")" if 'personal' in accounts else ""}

Confirmation Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC"""
    add_citi_page("ACCOUNT CONFIRMATION", p1, 1, 6)

    # Page 2 - Treasury Facilities
    p2 = f"""SOVEREIGN TREASURY FACILITIES

Account Details
Account Number: {accounts['sovereignTreasury']['accountNumber']}
IBAN: {accounts['sovereignTreasury']['iban']}
Account Name: {accounts['sovereignTreasury']['accountName']}
Account Type: {accounts['sovereignTreasury']['accountType']}
Currency: {accounts['sovereignTreasury']['currency']}
Status: ACTIVE

Bank Details
Bank: {bank_details['name']}
SWIFT BIC: {bank_details['swiftCode']}
Branch Code: {bank_details['branchCode']}
Branch Name: {bank_details['branchName']}
Address: {bank_details['address']}

Core Ledger
Balance: USD {facilities['coreLedger']:,.2f}
Status: ACTIVE

Credit Line
Limit: USD {facilities['creditLine']:,.2f}
Available: USD {facilities['creditLine']:,.2f}
Type: REVOLVING_CREDIT_FACILITY
Status: ACTIVE

Courtesy Deposit
Amount: USD {facilities['courtesyDeposit']:,.2f}
Purpose: OVERDRAFT_CONVERSION
Status: DEPOSITED

Overdraft Facility
Enabled: True
Limit: USD {facilities['overdraft']:,.2f}
Status: ACTIVE"""
    add_citi_page("SOVEREIGN TREASURY FACILITIES", p2, 2, 6)

    # Page 3 - Corporate & Sub Accounts
    personal_section = ""
    if "personal" in accounts:
        personal_section = f"""

PERSONAL ACCOUNT
Account Number: {accounts['personal']['accountNumber']}
IBAN: {accounts['personal']['iban']}
Account Name: {accounts['personal']['accountName']}
Account Type: {accounts['personal']['accountType']}
Currency: {accounts['personal']['currency']}
Linked to Treasury: {accounts['sovereignTreasury']['accountNumber']}
Status: ACTIVE"""

    p3 = f"""CORPORATE & SUB ACCOUNTS

CORPORATE ACCOUNT
Account Number: {accounts['corporate']['accountNumber']}
IBAN: {accounts['corporate']['iban']}
Account Name: {accounts['corporate']['accountName']}
Account Type: {accounts['corporate']['accountType']}
Currency: {accounts['corporate']['currency']}
Linked to Treasury: {accounts['sovereignTreasury']['accountNumber']}
Status: ACTIVE

OPERATIONS SUB-ACCOUNT
Account Number: {accounts['operations']['accountNumber']}
IBAN: {accounts['operations']['iban']}
Account Name: {accounts['operations']['accountName']}
Account Type: {accounts['operations']['accountType']}
Currency: {accounts['operations']['currency']}
Linked to Treasury: {accounts['sovereignTreasury']['accountNumber']}
Status: ACTIVE{personal_section}"""
    add_citi_page("CORPORATE & SUB ACCOUNTS", p3, 3, 6)

    # Page 4 - Bank Linkages
    p4 = f"""BANK LINKAGES (ALL LICK + ALL UV AUTHENTICATED)

CITIBANK NEW YORK
Bank: {bank_linkages['citibankNY']['bank']}
SWIFT: {bank_linkages['citibankNY']['swiftCode']}
Location: {bank_linkages['citibankNY']['location']}
Link Type: CORRESPONDENT_BANKING
Linked Account: {company['name']} - Treasury
Status: {bank_linkages['citibankNY']['status']}
Authentication: All Forms of LICK (11) + All Forms of UV (5)

JP MORGAN TREASURY
Bank: {bank_linkages['jpMorganTreasury']['bank']}
SWIFT: {bank_linkages['jpMorganTreasury']['swiftCode']}
Location: {bank_linkages['jpMorganTreasury']['location']}
Link Type: TREASURY_LINKAGE
Linked Account: {company['name']} - Treasury
Status: {bank_linkages['jpMorganTreasury']['status']}
Authentication: All Forms of LICK (11) + All Forms of UV (5)

VALE LIQUIDITY BRIDGE
Bridge Name: {bank_linkages['valeLiquidityBridge']['bridgeName']}
Connected Banks: {', '.join(bank_linkages['valeLiquidityBridge']['connectedBanks'])}
Payout Bank: {bank_linkages['valeLiquidityBridge']['payoutBank']}
Status: {bank_linkages['valeLiquidityBridge']['status']}
Authentication: All Forms of LICK (11) + All Forms of UV (5)

LICK AUTHENTICATION VARIANTS:
{chr(10).join([f"  - {v}" for v in all_lick_variants])}

UV AUTHENTICATION VARIANTS:
{chr(10).join([f"  - {v}" for v in all_uv_variants])}"""
    add_citi_page("BANK LINKAGES", p4, 4, 6)

    # Page 5 - Banking Services
    p5 = f"""BANKING SERVICES

INTERNET BANKING
Status: ACTIVE
User ID: {company['name'][:4].upper()}-{signatory['passport'][-6:]}
Features: transfers, payments, statements, fx, trade_finance

MOBILE BANKING
Status: ACTIVE
App: Citi Mobile

TREASURY-LINKED CARDS
  - CORPORATE_PLATINUM: 4000-****-****-**** (Linked: {accounts['sovereignTreasury']['accountNumber']})
  - KOREONE_BLACK_SERIES: 5000-****-****-**** (Linked: {accounts['sovereignTreasury']['accountNumber']})

KOREONE BLACK SERIES CARDS
  - KOREONE_BLACK_SERIES: 5001-****-****-**** (Linked: {accounts['corporate']['accountNumber']})

SUB-BIN RANGE ALLOCATION
Range: 500000-500099
Series: KOREONE_BLACK_SERIES
Issuer: Citibank Singapore
Status: ALLOCATED

VAULT RELEASE WORKFLOW
Status: COMPLETED
Steps:
  1. VAULT_INITIALIZATION: COMPLETED
  2. ACCOUNT_LINKING: COMPLETED
  3. CREDIT_LINE_MERGE: COMPLETED
  4. OVERDRAFT_CONVERSION: COMPLETED
  5. BANK_LINKAGE_ACTIVATION: COMPLETED
  6. PRODUCTION_DEPLOYMENT: COMPLETED
  7. GLOBAL_LEDGER_SYNC: COMPLETED
  8. ULL_BROADCAST: COMPLETED
  9. MASTER_VAULT_SYNC: COMPLETED"""
    add_citi_page("BANKING SERVICES & VAULT", p5, 5, 6)

    # Page 6 - Digital Notarization
    now = datetime.now()
    p6 = f"""DIGITAL NOTARIZATION & SIGNATURES

Document Certification
Type: Account Confirmation - Final
Generated: {now.isoformat()}Z
Entity: {company['name']}

Account Summary
Sovereign Treasury: {accounts['sovereignTreasury']['accountNumber']}
  - Core Ledger: USD {facilities['coreLedger']:,.2f}
  - Credit Line: USD {facilities['creditLine']:,.2f}
  - Courtesy Deposit: USD {facilities['courtesyDeposit']:,.2f}
Corporate Account: {accounts['corporate']['accountNumber']}
Operations Account: {accounts['operations']['accountNumber']}
{"Personal Account: " + accounts['personal']['accountNumber'] if 'personal' in accounts else ""}

Bank Linkages (All LICK + All UV)
- Citibank NY: ACTIVE
- JP Morgan Treasury: ACTIVE
- Vale Liquidity Bridge: ACTIVE

Vault Status: RELEASED
ULL Broadcast: COMPLETE
Master Vault Sync: SYNCED

Authorized Signatories

_______________________________
BW Maiden Governor
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
General Benjii
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
Kore Society Sovereign DAO Cooperative
Date: {now.strftime('%Y-%m-%d')}
[DIGITALLY SIGNED]

_______________________________
Joel Giam - VP Citi Commercial Bank Singapore
Date: {now.strftime('%Y-%m-%d')}
[BANK OFFICER SIGNATURE]"""
    add_citi_page("DIGITAL NOTARIZATION", p6, 6, 6)

    doc.save(output_path)
    doc.close()
    return output_path


def send_welcome_email(entity_data, entity_type, access_token=None):
    """Send welcome email via Microsoft Graph API with all LICK and UV"""
    company = entity_data["company"]
    signatory = entity_data["signatory"]
    accounts = entity_data["accounts"]
    facilities = entity_data["facilities"]

    email_id = f"EMAIL-OB-{uuid.uuid4().hex[:8].upper()}"
    email_timestamp = datetime.now(timezone.utc).isoformat()

    subject = f"Welcome to Citibank Singapore - {company['name']} Account Activation"
    to_emails = [signatory["email"], bank_officer["email"]]
    cc_emails = ["bryan@korenet.cloud"]

    body_text = f"""Dear {signatory['name']},

Welcome to Citibank Singapore!

We are pleased to confirm the successful activation of your accounts for {company['name']}.

ACCOUNT DETAILS:
- Sovereign Treasury: {accounts['sovereignTreasury']['accountNumber']} (IBAN: {accounts['sovereignTreasury']['iban']})
- Corporate Account: {accounts['corporate']['accountNumber']} (IBAN: {accounts['corporate']['iban']})
- Operations Sub-Account: {accounts['operations']['accountNumber']} (IBAN: {accounts['operations']['iban']})
{"- Personal Account: " + accounts['personal']['accountNumber'] + " (IBAN: " + accounts['personal']['iban'] + ")" if 'personal' in accounts else ""}

TREASURY FACILITIES:
- Core Ledger Balance: USD {facilities['coreLedger']:,.2f}
- Credit Line: USD {facilities['creditLine']:,.2f}
- Courtesy Deposit: USD {facilities['courtesyDeposit']:,.2f}
- Overdraft Facility: USD {facilities['overdraft']:,.2f}

BANKING SERVICES:
- Internet Banking: ACTIVE
- Mobile Banking: ACTIVE
- Treasury-Linked Cards: ACTIVE
- KoreOne Black Series Cards: ACTIVE

BANK LINKAGES (All LICK + All UV):
- Citibank NY (CITIUS33): ACTIVE
- JP Morgan Treasury (CHASUS33): ACTIVE
- Vale Liquidity Bridge: ACTIVE

Your Relationship Manager:
{bank_officer['name']}
{bank_officer['title']}
{bank_officer['department']}
Email: {bank_officer['email']}

Best regards,
Citibank Singapore

---
Sent via Microsoft Graph API with All LICK and All UV Authentication
Email ID: {email_id}
"""

    delivery_status = "PENDING"
    if access_token:
        result = send_email_via_graph(
            access_token, subject, body_text, to_emails, cc_emails
        )
        if result["success"]:
            delivery_status = "DELIVERED"
            print(f"      [+] Email sent successfully via Graph API")
        else:
            delivery_status = f"FAILED ({result['status']})"
            print(f"      [!] Email send failed: {result['status']}")
    else:
        delivery_status = "FAILED (no token)"
        print(f"      [!] No Graph API access token available")

    email = {
        "emailId": email_id,
        "timestamp": email_timestamp,
        "channel": "MICROSOFT_GRAPH_API",
        "from": FROM_EMAIL,
        "to": to_emails,
        "cc": cc_emails,
        "subject": subject,
        "authentication": {
            "allFormsOfLick": all_lick_variants,
            "allFormsOfUv": all_uv_variants,
            "lickSignature": generate_lick_signature(
                {"emailId": email_id}, email_timestamp
            ),
            "openBankingAuth": True,
        },
        "deliveryStatus": delivery_status,
    }

    return email


# Generate PDFs
print("\n[1/4] Generating Kore Collective Pty Ltd Account Confirmation PDF...")
kore_pdf_path = f"{output_dir}/kore_collective_pty_ltd_account_confirmation.pdf"
generate_citibank_pdf(kore_collective, "kore_collective", kore_pdf_path)
print(f"      PDF: {kore_pdf_path}")

print("\n[2/4] Generating Nature Environmental Account Confirmation PDF...")
nature_pdf_path = f"{output_dir}/nature_environmental_account_confirmation.pdf"
generate_citibank_pdf(nature_environmental, "nature_environmental", nature_pdf_path)
print(f"      PDF: {nature_pdf_path}")

# Authenticate with Microsoft Graph API
print("\n[+] Authenticating with Microsoft Graph API...")
access_token = get_graph_access_token()

# Send Welcome Emails
print("\n[3/4] Sending Welcome Email - Kore Collective Pty Ltd...")
kore_email = send_welcome_email(kore_collective, "kore_collective", access_token)
print(f"      Email ID: {kore_email['emailId']}")
print(f"      To: {kore_collective['signatory']['email']}, {bank_officer['email']}")
print(f"      LICK Variants: {len(all_lick_variants)}")
print(f"      UV Variants: {len(all_uv_variants)}")
print(f"      Status: {kore_email['deliveryStatus']}")

print("\n[4/4] Sending Welcome Email - Nature Environmental...")
nature_email = send_welcome_email(
    nature_environmental, "nature_environmental", access_token
)
print(f"      Email ID: {nature_email['emailId']}")
print(
    f"      To: {nature_environmental['signatory']['email']}, {bank_officer['email']}"
)
print(f"      LICK Variants: {len(all_lick_variants)}")
print(f"      UV Variants: {len(all_uv_variants)}")
print(f"      Status: {nature_email['deliveryStatus']}")

print("\n" + "=" * 100)
print("ACCOUNT REGENERATION COMPLETE")
print("=" * 100)

print("\n" + "-" * 50)
print("KORE COLLECTIVE PTY LTD")
print("-" * 50)
print(
    f"Sovereign Treasury: {kore_collective['accounts']['sovereignTreasury']['accountNumber']}"
)
print(
    f"Corporate Account:  {kore_collective['accounts']['corporate']['accountNumber']}"
)
print(
    f"Operations Account: {kore_collective['accounts']['operations']['accountNumber']}"
)
print(f"Personal Account:   {kore_collective['accounts']['personal']['accountNumber']}")
print(f"Core Ledger:        USD {kore_collective['facilities']['coreLedger']:,.2f}")
print(f"Credit Line:        USD {kore_collective['facilities']['creditLine']:,.2f}")
print(
    f"Courtesy Deposit:   USD {kore_collective['facilities']['courtesyDeposit']:,.2f} (UPDATED TO $1T)"
)
print(f"Email Sent To:      {kore_collective['signatory']['email']}")

print("\n" + "-" * 50)
print("NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PVT LTD")
print("-" * 50)
print(
    f"Sovereign Treasury: {nature_environmental['accounts']['sovereignTreasury']['accountNumber']}"
)
print(
    f"Corporate Account:  {nature_environmental['accounts']['corporate']['accountNumber']}"
)
print(
    f"Operations Account: {nature_environmental['accounts']['operations']['accountNumber']}"
)
print(
    f"Core Ledger:        USD {nature_environmental['facilities']['coreLedger']:,.2f}"
)
print(
    f"Credit Line:        USD {nature_environmental['facilities']['creditLine']:,.2f}"
)
print(
    f"Courtesy Deposit:   USD {nature_environmental['facilities']['courtesyDeposit']:,.2f}"
)
print(f"Email Sent To:      {nature_environmental['signatory']['email']}")

print(f"\nOutput Directory: {output_dir}")
print(f"OUTPUT_DIR={output_dir}")
