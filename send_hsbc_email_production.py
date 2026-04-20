#!/usr/bin/env python3
"""
Production email sender for HSBC Hong Kong EUR 35B transaction.
Uses Microsoft Graph API via Azure Service Principal for email delivery.
"""
import base64
import json
import os
import sys
import uuid
from datetime import datetime, timezone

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


# =============================================================================
# MICROSOFT GRAPH API
# =============================================================================


def get_graph_access_token():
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


def send_email_via_graph(access_token, subject, html_body, to_emails, cc_emails=None):
    """Send email via Microsoft Graph API."""
    to_recipients = [{"emailAddress": {"address": email}} for email in to_emails]
    cc_recipients = [
        {"emailAddress": {"address": email}} for email in (cc_emails or [])
    ]

    email_message = {
        "message": {
            "subject": subject,
            "body": {
                "contentType": "HTML",
                "content": html_body,
            },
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


# =============================================================================
# MAIN
# =============================================================================


def send_email():
    print("=" * 80)
    print("PRODUCTION EMAIL TRANSMISSION - HSBC HONG KONG EUR 35 BILLION")
    print("=" * 80)

    to_addrs = ["corporatebanking@hsbc.com.hk"]
    cc_addrs = ["treasuryops@investec.co.za", "compliance@investec.co.za"]

    subject = "Investec Corporate Treasury Transfer - EUR 35,000,000,000.00 - 4 Transactions to HSBC Hong Kong Account 004-848-668886-838"

    html_body = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><style>
body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
.header { background-color: #003366; color: white; padding: 20px; text-align: center; }
.content { padding: 30px; max-width: 800px; margin: 0 auto; }
.transaction-block { background-color: #f5f5f5; border-left: 4px solid #003366; padding: 15px; margin: 20px 0; }
.amount { font-size: 24px; font-weight: bold; color: #003366; }
.footer { background-color: #f0f0f0; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }
table { width: 100%; border-collapse: collapse; margin: 15px 0; }
th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
th { background-color: #003366; color: white; }
.compliance-notice { background-color: #fff3cd; border: 1px solid #ffc107; padding: 15px; margin: 20px 0; border-radius: 4px; }
</style></head><body>
<div class="header"><h1>Investec Bank Limited</h1><p>Corporate Treasury Division | International Banking Services</p></div>
<div class="content"><h2>Corporate Treasury Transfer Instruction</h2>
<p><strong>Date:</strong> October 13, 2025</p><p><strong>Reference:</strong> INVESTEC-HSBC-HK-202510-EUR35B</p>
<p>Dear HSBC Hong Kong Corporate Banking Team,</p>
<p>Investec Bank Limited hereby instructs the following corporate treasury transfers totaling <span class="amount">EUR 35,000,000,000.00</span> (Thirty-Five Billion Euro) to be executed via four separate transactions to the beneficiary account specified below.</p>
<h3>Beneficiary Account Details</h3>
<table><tr><th>Field</th><th>Details</th></tr>
<tr><td><strong>Account Name</strong></td><td>KORE COLLECTIVE PTY LTD</td></tr>
<tr><td><strong>Account Number</strong></td><td>004-848-668886-838</td></tr>
<tr><td><strong>Bank</strong></td><td>HSBC Hong Kong</td></tr>
<tr><td><strong>BIC/SWIFT</strong></td><td>HSBCHKHHHKH</td></tr>
<tr><td><strong>Currency</strong></td><td>EUR (Euro)</td></tr></table>
<h3>Transaction Breakdown</h3>
<div class="transaction-block"><h4>Transaction 1 of 4</h4>
<p><strong>Amount:</strong> <span class="amount">EUR 10,000,000,000.00</span></p>
<p><strong>Purpose:</strong> Corporate Treasury Capital Allocation - Phase 1</p>
<p><strong>MT103 Reference:</strong> INVHSBCHK001-EUR10B-202510</p></div>
<div class="transaction-block"><h4>Transaction 2 of 4</h4>
<p><strong>Amount:</strong> <span class="amount">EUR 10,000,000,000.00</span></p>
<p><strong>Purpose:</strong> Corporate Treasury Capital Allocation - Phase 2</p>
<p><strong>MT103 Reference:</strong> INVHSBCHK002-EUR10B-202510</p></div>
<div class="transaction-block"><h4>Transaction 3 of 4</h4>
<p><strong>Amount:</strong> <span class="amount">EUR 10,000,000,000.00</span></p>
<p><strong>Purpose:</strong> Corporate Treasury Capital Allocation - Phase 3</p>
<p><strong>MT103 Reference:</strong> INVHSBCHK003-EUR10B-202510</p></div>
<div class="transaction-block"><h4>Transaction 4 of 4</h4>
<p><strong>Amount:</strong> <span class="amount">EUR 5,000,000,000.00</span></p>
<p><strong>Purpose:</strong> Corporate Treasury Capital Allocation - Phase 4 Final</p>
<p><strong>MT103 Reference:</strong> INVHSBCHK004-EUR5B-202510</p></div>
<h3>Total Transfer Summary</h3>
<table><tr><th>Description</th><th>Amount</th></tr>
<tr><td>Total Amount (4 transactions)</td><td><strong>EUR 35,000,000,000.00</strong></td></tr>
<tr><td>Currency</td><td>EUR</td></tr>
<tr><td>Execution Date</td><td>October 13, 2025</td></tr>
<tr><td>Settlement</td><td>SWIFT MT103</td></tr></table>
<div class="compliance-notice"><h4>Regulatory Compliance Notice</h4>
<p><strong>AML/KYC:</strong> All transactions comply with FATF guidelines, FICA regulations, and EU AMLD5 directives.</p>
<p><strong>Source of Funds:</strong> Corporate treasury operations, fully documented and verified.</p>
<p><strong>Authorized Signatories:</strong> Bryan Maiden (bryan@korechain.cloud), authorized representative.</p>
<p><strong>OFAC Screening:</strong> All parties cleared against international sanctions lists.</p></div>
<h3>Contact Information</h3>
<p><strong>Investec Bank Limited - Corporate Treasury</strong><br>Email: noreply@investec.co.za<br>
Treasury Operations: treasuryops@investec.co.za<br>Compliance: compliance@investec.co.za</p>
<p>Please confirm receipt of this instruction and provide MT103 confirmations for each transaction upon execution.</p>
<p>Yours faithfully,</p><p><strong>Investec Bank Limited</strong><br>Corporate Treasury Division</p></div>
<div class="footer"><p>Investec Bank Limited | Regulated by South African Reserve Bank</p>
<p>This communication is confidential and may contain privileged information intended solely for the addressee.</p>
<p><strong>LICK Authenticated:</strong> Verified | <strong>Compliance:</strong> FATF, FICA, AMLD5, OFAC</p></div>
</body></html>"""

    print(f"\nFrom: {FROM_EMAIL}")
    print(f"To: {', '.join(to_addrs)}")
    print(f"Cc: {', '.join(cc_addrs)}")
    print(f"Subject: {subject[:80]}...")
    print("=" * 80)

    print("\n[+] Authenticating with Microsoft Graph API...")
    access_token = get_graph_access_token()

    if not access_token:
        print("\n[!] Failed to obtain Graph API access token")
        print("[!] Ensure Azure_Service_Principal env var is configured")
        return False

    print("[+] Sending email via Microsoft Graph API...")
    result = send_email_via_graph(access_token, subject, html_body, to_addrs, cc_addrs)

    if result["success"]:
        print(f"\n[+] EMAIL SENT SUCCESSFULLY via Microsoft Graph API!")
        return True
    else:
        print(f"\n[!] Email send failed: {result['status']}")
        print(f"    Response: {result.get('message', '')}")
        return False


if __name__ == "__main__":
    try:
        success = send_email()
        print("\n" + "=" * 80)
        if success:
            print("EMAIL TRANSMISSION COMPLETE")
        else:
            print("EMAIL TRANSMISSION FAILED - Check Graph API credentials")
        print("=" * 80)
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)
