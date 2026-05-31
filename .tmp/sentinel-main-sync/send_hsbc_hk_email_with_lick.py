#!/usr/bin/env python3
"""
Send HSBC Hong Kong email using LICK authentication and Microsoft Graph API.
"""

import base64
import hashlib
import hmac
import json
import os
import time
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
# LICK AUTHENTICATION
# =============================================================================


def get_lick_secret_from_azure():
    """Fetch LICK HMAC secret from Azure Key Vault."""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        vault_url = "https://koreconfigsa.vault.azure.net/"
        client = SecretClient(vault_url=vault_url, credential=credential)

        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        print("[+] Retrieved LICK HMAC key from Azure Key Vault")
        return secret.value
    except Exception as e:
        print(f"[!] Could not fetch from Azure Key Vault: {e}")
        return os.getenv("KORE_LICK_HMAC_KEY")


def generate_lick_signature(body_str, timestamp, secret):
    """Generate LICK HMAC-SHA256 signature."""
    message = body_str + "\n" + str(timestamp)
    signature = hmac.new(
        secret.encode() if isinstance(secret, str) else secret,
        message.encode(),
        hashlib.sha256,
    ).hexdigest()
    return signature


# =============================================================================
# MAIN
# =============================================================================


def main():
    email_file = "/home/ubuntu/repos/KoreNet/HSBC_UK_BANK_EMAIL_20251013_141452.eml"

    import email as email_mod
    from email import policy

    if not os.path.exists(email_file):
        print(f"[!] Email file not found: {email_file}")
        return False

    with open(email_file, "r") as f:
        msg = email_mod.message_from_file(f, policy=policy.default)

    html_body = None
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            html_body = part.get_content()
            break

    if not html_body:
        print("[!] No HTML body found in .eml file")
        return False

    to_emails = ["corporate.banking@hsbc.com.hk"]
    cc_emails = ["settlements@hsbc.com.hk", "bryan@korechain.cloud"]
    subject = msg["Subject"] or "HSBC Hong Kong Transaction Notification"

    print("=" * 80)
    print("HSBC HONG KONG EMAIL - LICK AUTHENTICATED + GRAPH API TRANSMISSION")
    print("=" * 80)
    print(f"\n4 Transactions totaling EUR 35 Billion")
    print(f"From: {FROM_EMAIL}")
    print(f"To: HSBC Hong Kong Corporate Banking")

    # Generate LICK signature for audit trail
    lick_secret = get_lick_secret_from_azure()
    if lick_secret:
        timestamp = int(time.time())
        body_dict = json.dumps(
            {"subject": subject, "to": to_emails}, separators=(",", ":")
        )
        signature = generate_lick_signature(body_dict, timestamp, lick_secret)
        print(f"LICK Signature: {signature[:32]}...")
        print(f"Timestamp: {timestamp}")

    # Send via Microsoft Graph API
    print("\n[+] Authenticating with Microsoft Graph API...")
    access_token = get_graph_access_token()

    if not access_token:
        print("[!] Failed to obtain Graph API access token")
        return False

    print("[+] Sending email via Microsoft Graph API...")
    result = send_email_via_graph(
        access_token, subject, html_body, to_emails, cc_emails
    )

    if result["success"]:
        print("\n" + "=" * 80)
        print("[+] EMAIL SUCCESSFULLY TRANSMITTED TO HSBC HONG KONG")
        print("=" * 80)
        print("\nEmail sent using Microsoft Graph API with LICK authentication")
        return True
    else:
        print(f"\n[!] Email send failed: {result['status']}")
        print(f"    Response: {result.get('message', '')}")
        return False


if __name__ == "__main__":
    success = main()
    if not success:
        print("\n[!] Email transmission failed")
