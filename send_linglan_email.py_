#!/usr/bin/env python3
"""
Email to HSBC HK for LINGLAN GROUP LIMITED fund release.
Uses Microsoft Graph API via Azure Service Principal for email delivery.
"""
import base64
import glob
import json
import os
import sys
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
    attachments: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Send email via Microsoft Graph API with optional attachments."""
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
    if attachments:
        email_message["message"]["attachments"] = attachments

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


def send_email():
    print("=" * 80)
    print("LINGLAN GROUP LIMITED - HSBC HK FUND RELEASE REQUEST")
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

    # Build Graph API attachments from files
    graph_attachments: List[Dict[str, Any]] = []
    attachment_patterns = [
        "~/attachments/*/1.+Letter_HSHC_LSR_001.pdf",
        "~/attachments/*/2.+Letter_HSHC_LSR_002.pdf",
        "~/attachments/*/3.+Bank+officer+name+card.jpg",
        "~/attachments/*/4.+Investec_Account+Statement_20251009.pdf",
        "~/attachments/*/5.+Investec_remittance_advice_20251009.pdf",
        "~/attachments/*/6.+AOP_Form23_99m.pdf",
        "~/attachments/*/7.+AOP_Form23_3B.pdf",
        "~/attachments/*/8.+AOP_Form23_16B.pdf",
        "~/attachments/*/9.+Investec_Account+Statement_20253009.pdf",
        "~/attachments/*/10.+Investec_remittance_advice_20253009.pdf",
        "~/attachments/*/11.+AOP_Form23_15B.pdf",
        "~/attachments/*/12.+MASTER_CONSOLIDATED_PACK_ALL_PAYMENTS_20251001.pdf",
        "~/attachments/*/13.+DOA-TT-HSBC-50B2025-300925.pdf",
    ]

    attached_count = 0
    attached_files = []
    for pattern in attachment_patterns:
        expanded = os.path.expanduser(pattern)
        files = glob.glob(expanded)

        for filepath in files:
            try:
                filename = os.path.basename(filepath)
                with open(filepath, "rb") as f:
                    file_bytes = f.read()
                content_type = (
                    "application/pdf"
                    if filename.endswith(".pdf")
                    else "application/octet-stream"
                )
                if filename.endswith(".jpg") or filename.endswith(".jpeg"):
                    content_type = "image/jpeg"
                graph_attachments.append(
                    {
                        "@odata.type": "#microsoft.graph.fileAttachment",
                        "name": filename,
                        "contentType": content_type,
                        "contentBytes": base64.b64encode(file_bytes).decode("ascii"),
                    }
                )
                attached_count += 1
                attached_files.append(filename)
                print(f"  [+] Attached: {filename}")
            except Exception as e:
                print(f"  [!] Failed to attach {filepath}: {e}")

    print(f"\nEMAIL DETAILS:")
    print(f"From: {FROM_EMAIL}")
    print(f"To: {', '.join(to_addrs)}")
    print(f"Cc: {', '.join(cc_addrs)}")
    print(f"Subject: {subject}")
    print(f"Attachments: {attached_count} files")
    print("=" * 80)

    print("\n[+] Authenticating with Microsoft Graph API...")
    access_token = get_graph_access_token()

    if not access_token:
        print("\n[!] Failed to obtain Graph API access token")
        print("[!] Ensure Azure_Service_Principal env var is configured")
        return {"success": False}, attached_files

    print("[+] Sending email via Microsoft Graph API...")
    result = send_email_via_graph(
        access_token, subject, body_text, to_addrs, cc_addrs, graph_attachments
    )

    if result["success"]:
        print(f"\n[+] EMAIL SENT SUCCESSFULLY via Microsoft Graph API!")
    else:
        print(f"\n[!] Email send failed: {result['status']}")
        print(f"    Response: {result.get('message', '')}")

    return result, attached_files


if __name__ == "__main__":
    try:
        result, attached_files = send_email()
        print("\n" + "=" * 80)
        if isinstance(result, dict) and result.get("success"):
            print("EMAIL SENT SUCCESSFULLY")
        else:
            print("EMAIL TRANSMISSION FAILED - Check Graph API credentials")
        print("=" * 80)
        print("\nAttached files:")
        for f in attached_files:
            print(f"  - {f}")
        sys.exit(0 if isinstance(result, dict) and result.get("success") else 1)
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
