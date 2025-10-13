#!/usr/bin/env python3
"""
Send HSBC Hong Kong email using LICK authentication and KoreNet infrastructure
"""

import json
import os
import time
import hmac
import hashlib
import base64
import requests
from datetime import datetime
import uuid

def get_lick_secret_from_azure():
    """Fetch LICK HMAC secret from Azure Key Vault"""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
        
        credential = DefaultAzureCredential()
        vault_url = "https://koreconfigsa.vault.azure.net/"
        client = SecretClient(vault_url=vault_url, credential=credential)
        
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        print("✓ Retrieved LICK HMAC key from Azure Key Vault")
        return secret.value
    except Exception as e:
        print(f"Warning: Could not fetch from Azure Key Vault: {e}")
        # Fallback to environment variable
        return os.getenv("KORE_LICK_HMAC_KEY")

def generate_lick_signature(body_str, timestamp, secret):
    """Generate LICK HMAC-SHA256 signature"""
    message = body_str + str(timestamp)
    signature = hmac.new(
        secret.encode() if isinstance(secret, str) else secret,
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature

def send_email_with_lick(email_data):
    """Send email via KoreNet API using LICK authentication"""
    
    # Get LICK secret
    lick_secret = get_lick_secret_from_azure()
    if not lick_secret:
        print("❌ LICK secret not found. Please ensure KORE-LICK-HMAC-KEY is in Azure Key Vault")
        return False
    
    # Prepare email payload
    timestamp = int(time.time())
    body_dict = {
        "from": email_data["from"],
        "to": email_data["to"],
        "cc": email_data.get("cc", []),
        "subject": email_data["subject"],
        "html_body": email_data["html_body"],
        "attachments": email_data.get("attachments", []),
        "headers": {
            "Message-ID": email_data.get("message_id"),
            "Date": email_data.get("date")
        }
    }
    
    body_str = json.dumps(body_dict, separators=(',', ':'))
    
    # Generate LICK signature
    signature = generate_lick_signature(body_str, timestamp, lick_secret)
    
    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "email-service",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "hsbc-hk-transaction-notification"
    }
    
    # API endpoint (try multiple endpoints)
    api_endpoints = [
        "https://api.korenet.cloud/api/v1/email/send",
        "https://api.korenet.cloud/api/email/send",
        "https://hooks.korenet.cloud/api/email/send"
    ]
    
    print("\n" + "="*80)
    print("SENDING EMAIL VIA KORENET WITH LICK AUTHENTICATION")
    print("="*80)
    print(f"From: {email_data['from']}")
    print(f"To: {email_data['to']}")
    print(f"Subject: {email_data['subject']}")
    print(f"Timestamp: {timestamp}")
    print(f"Signature: {signature[:32]}...")
    
    for endpoint in api_endpoints:
        try:
            print(f"\nAttempting: {endpoint}")
            response = requests.post(
                endpoint,
                headers=headers,
                data=body_str,
                timeout=60
            )
            
            print(f"Response Status: {response.status_code}")
            
            if response.status_code in [200, 201, 202]:
                print(f"✅ Email sent successfully via {endpoint}")
                print(f"Response: {response.text[:200]}")
                return True
            elif response.status_code == 404:
                print(f"⚠ Endpoint not found: {endpoint}")
                continue
            else:
                print(f"❌ Error: {response.status_code}")
                print(f"Response: {response.text[:500]}")
                
        except requests.exceptions.RequestException as e:
            print(f"⚠ Connection error with {endpoint}: {e}")
            continue
    
    print("\n❌ Failed to send email via any KoreNet endpoint")
    return False

def main():
    # Load the prepared email
    email_file = "/home/ubuntu/repos/KoreNet/HSBC_UK_BANK_EMAIL_20251013_141452.eml"
    
    # Parse the .eml file
    import email
    from email import policy
    
    with open(email_file, 'r') as f:
        msg = email.message_from_file(f, policy=policy.default)
    
    # Extract HTML body
    html_body = None
    for part in msg.walk():
        if part.get_content_type() == 'text/html':
            html_body = part.get_content()
            break
    
    # Prepare email data
    email_data = {
        "from": "noreply@investec.co.za",
        "to": "corporate.banking@hsbc.com.hk",
        "cc": ["settlements@hsbc.com.hk", "bryan@korechain.cloud"],
        "subject": msg['Subject'],
        "html_body": html_body,
        "message_id": msg['Message-ID'],
        "date": msg['Date'],
        "attachments": []  # TODO: Include base64 encoded attachments if needed
    }
    
    print("="*80)
    print("HSBC HONG KONG EMAIL - LICK AUTHENTICATED TRANSMISSION")
    print("="*80)
    print(f"\n4 Transactions totaling €35 Billion EUR")
    print(f"From: Investec Bank Limited")
    print(f"To: HSBC Hong Kong Corporate Banking")
    print(f"Account: 004-848-668886-838")
    print(f"BIC: HSBCHKHHHKH")
    
    # Send via LICK
    if send_email_with_lick(email_data):
        print("\n" + "="*80)
        print("✅ EMAIL SUCCESSFULLY TRANSMITTED TO HSBC HONG KONG")
        print("="*80)
        print("\nEmail sent using LICK superadmin authentication")
        print("No password required - authenticated via HMAC signature")
        return True
    else:
        print("\n" + "="*80)
        print("⚠ EMAIL NOT TRANSMITTED")
        print("="*80)
        print(f"\nEmail draft saved locally at: {email_file}")
        print("You may need to send manually or check KoreNet email service configuration")
        return False

if __name__ == "__main__":
    main()
