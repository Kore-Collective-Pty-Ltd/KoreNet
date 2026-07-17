#!/usr/bin/env python3
"""
Email transmission via Microsoft Graph API.
Replaces previous SendGrid/SMTP relay attempts with Graph API.
"""
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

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


print("=" * 80)
print("PRODUCTION EMAIL TRANSMISSION - MICROSOFT GRAPH API")
print("=" * 80)

to_addrs = ["corporatebanking@hsbc.com.hk"]
cc_addrs = ["bryan@korechain.cloud"]
subject = "Attention: LINGLAN GROUP LIMITED LEGAL REPRESENTATIVE"

body_text = """Dear HSBC Hong Kong Corporate Banking,

Please Immediately Release Our 4 Transfer funds to Our Beneficiary LINGLAN GROUP LIMITED.

Please find attached the complete documentation pack for the fund release.

Best regards,
Jarret Geldenhuys
Investec Bank Limited
jarrett.geldenhuys@investec.com
+27 11 286 9481"""

print(f"\nFrom: {FROM_EMAIL}")
print(f"To: {', '.join(to_addrs)}")
print(f"Cc: {', '.join(cc_addrs)}")
print(f"Subject: {subject}")
print("=" * 80)

print("\n[+] Authenticating with Microsoft Graph API...")
access_token = get_graph_access_token()

if not access_token:
    print("\n[!] Failed to obtain Graph API access token")
    print("[!] Ensure Azure_Service_Principal env var is configured")
else:
    print("[+] Sending email via Microsoft Graph API...")
    result = send_email_via_graph(access_token, subject, body_text, to_addrs, cc_addrs)

    if result["success"]:
        print(f"\n[+] EMAIL SENT SUCCESSFULLY via Microsoft Graph API!")
    else:
        print(f"\n[!] Email send failed: {result['status']}")
        print(f"    Response: {result.get('message', '')}")

print("\n" + "=" * 80)
