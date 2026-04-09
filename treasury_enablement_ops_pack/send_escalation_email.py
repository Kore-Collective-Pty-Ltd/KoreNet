#!/usr/bin/env python3
"""
Send Escalation Email via Microsoft Graph API
Reference: TREAS-EN-INVESTEC-20251229_112629
"""

import os
import json
import requests
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Email Configuration
EMAIL_CONFIG = {
    "from": "ops@korenet.cloud",
    "to": ["head.treasury@investec.co.za"],
    "cc": ["treasury.director@investec.co.za", "jarrett.geldenhuys@investec.com"],
    "bcc": ["bryan@korecollective.co.za", "acbops@korenet.cloud"],
    "subject": "URGENT ESCALATION - Treasury Account Enablement - SLA Breach - Kore Collective Pty Ltd - IMMEDIATE ACTION REQUIRED",
}

# Reference
REFERENCE = "TREAS-EN-INVESTEC-20251229_112629"

# =============================================================================
# AZURE SERVICE PRINCIPAL CONFIGURATION
# =============================================================================

_AZURE_SP_RAW = os.getenv("Azure_Service_Principal", "{}")
try:
    _AZURE_SP = json.loads(_AZURE_SP_RAW)
except (json.JSONDecodeError, TypeError):
    _AZURE_SP = {}

AZURE_TENANT_ID = _AZURE_SP.get("tenantId") or os.getenv("AZURE_TENANT_ID", "")
AZURE_CLIENT_ID = _AZURE_SP.get("clientId") or os.getenv("AZURE_CLIENT_ID", "")
AZURE_CLIENT_SECRET = _AZURE_SP.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET", "")

FROM_EMAIL = EMAIL_CONFIG["from"]

EMAIL_BODY = """Dear Head of Treasury Operations,

RE: URGENT ESCALATION - TREASURY ACCOUNT ENABLEMENT SLA BREACH
Reference: TREAS-EN-INVESTEC-20251229_112629
Entity: Kore Collective Pty Ltd
Registration: 2020/118214/07
Account: 7778979940

I am writing to escalate the treasury account enablement request submitted on 29 December 2025 at 11:26 UTC which has NOT received acknowledgement within the agreed SLA of 4 business hours.

SLA BREACH DETAILS:
- Request Submitted: 29 December 2025, 11:26 UTC
- SLA Deadline: 29 December 2025, 17:47 UTC (4 business hours)
- Current Time: {current_time}
- Status: SLA BREACH - NO ACKNOWLEDGEMENT RECEIVED

ORIGINAL REQUEST SUMMARY:
- Request Type: Treasury Account Operational Enablement
- Account: 7778979940
- Sole Signatory: Bryan Wayne Maiden (Governor)
- Current Classification: Sovereign Funds
- Required Status: TREASURY-ENABLED OPERATING ACCOUNT
- Currencies: ZAR, USD, EUR, GBP
- Cards Required: Investec Business Debit Card + KoreOne Global Black Works Elite

REQUIRED ACTIONS (STILL PENDING):
1. Reclassify funds from Sovereign Funds to operational treasury funds
2. Enable sole signatory mandate
3. Enable full internet banking (admin + transactional)
4. Enable Treasury Ops visibility
5. Issue Investec Business Debit Card (Virtual + Physical)
6. Issue KoreOne Global Black Works Elite Card
7. Remove maker-checker requirements (unless legally mandated)
8. Assign named Ops owner

OPERATIONAL IMPACT:
The delay in enabling this treasury account is causing significant operational impact:
- Inability to execute time-sensitive treasury operations
- Blocked payment flows affecting business operations
- Compliance and reporting implications
- Reputational risk to both parties
- Potential regulatory reporting requirements

IMMEDIATE ACTION REQUIRED:
1. Acknowledge this escalation within 2 hours
2. Assign dedicated resource to complete enablement immediately
3. Provide timeline for full operational enablement
4. Escalate internally if additional approvals required
5. Provide direct contact for status updates

ESCALATION PATH:
If no response is received within 2 hours, this matter will be escalated to:
- Treasury Director
- Executive Management
- Regulatory notification may be required

Please treat this as a matter of URGENT priority and respond immediately.

Kind regards,

Bryan Wayne Maiden
Governor
Kore Collective Pty Ltd
Registration: 2020/118214/07
Email: bryan@korecollective.co.za
Phone: +27 73 855 5959
"""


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
    bcc_emails: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Send email via Microsoft Graph API."""
    to_recipients = [{"emailAddress": {"address": email}} for email in to_emails]
    cc_recipients = [{"emailAddress": {"address": email}} for email in (cc_emails or [])]
    bcc_recipients = [{"emailAddress": {"address": email}} for email in (bcc_emails or [])]

    email_message: Dict[str, Any] = {
        "message": {
            "subject": subject,
            "body": {"contentType": "Text", "content": text_body},
            "toRecipients": to_recipients,
            "ccRecipients": cc_recipients,
            "bccRecipients": bcc_recipients,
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
        response = requests.post(graph_url, json=email_message, headers=headers, timeout=60)
        if response.status_code == 202:
            return {"success": True, "status": 202}
        return {"success": False, "status": response.status_code, "message": response.text[:500]}
    except requests.RequestException as exc:
        return {"success": False, "status": 0, "message": str(exc)}


def main():
    print("=" * 70)
    print("ESCALATION EMAIL SEND - SLA BREACH - MICROSOFT GRAPH API")
    print("=" * 70)
    print(f"Reference: {REFERENCE}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)

    current_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    body_text = EMAIL_BODY.format(current_time=current_time)

    print(f"\nFrom: {FROM_EMAIL}")
    print(f"To: {', '.join(EMAIL_CONFIG['to'])}")
    print(f"CC: {', '.join(EMAIL_CONFIG['cc'])}")
    print(f"BCC: {', '.join(EMAIL_CONFIG['bcc'])}")
    print(f"Subject: {EMAIL_CONFIG['subject']}")

    print("\n[+] Authenticating with Microsoft Graph API...")
    access_token = get_graph_access_token()

    if not access_token:
        print("\n[!] Failed to obtain Graph API access token")
        print("[!] Ensure Azure_Service_Principal env var is configured")
        print("\n" + "=" * 70)
        print("EXECUTION FAILED - No Graph API credentials")
        print("=" * 70)
        return {"status": "FAILED", "error": "No Graph API credentials"}

    print("[+] Sending escalation email via Microsoft Graph API...")
    result = send_email_via_graph(
        access_token,
        EMAIL_CONFIG["subject"],
        body_text,
        EMAIL_CONFIG["to"],
        EMAIL_CONFIG["cc"],
        EMAIL_CONFIG["bcc"],
    )

    if result["success"]:
        print(f"\n[+] ESCALATION EMAIL SENT SUCCESSFULLY via Microsoft Graph API!")
        status = "SENT"
    else:
        print(f"\n[!] Email send failed: {result['status']}")
        print(f"    Response: {result.get('message', '')}")
        status = f"FAILED ({result['status']})"

    print("\n" + "=" * 70)
    print("ESCALATION EMAIL PROCESS COMPLETE")
    print("=" * 70)

    return {"status": status}

if __name__ == "__main__":
    main()
