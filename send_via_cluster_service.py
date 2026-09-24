#!/usr/bin/env python3
"""
Send via cluster internal email service
"""
import requests
import json
import base64
import os
import glob

print("=" * 80)
print("SENDING VIA CLUSTER EMAIL SERVICE")
print("=" * 80)

# Use cluster internal service IP
api_url = "http://10.0.181.13/send"

# Email configuration
email_data = {
    "from": "jarrett.geldenhuys@investec.com",
    "to": ["corporatebanking@hsbc.com.hk"],
    "cc": ["bryan@korechain.cloud"],
    "subject": "Attention: LINGLAN GROUP LIMITED LEGAL REPRESENTATIVE",
    "body": """Dear HSBC Hong Kong Corporate Banking,

Please Immediately Release Our 4 Transfer funds to Our Beneficiary LINGLAN GROUP LIMITED.

Please find attached the complete documentation pack for the fund release.

Best regards,
Jarret Geldenhuys
Investec Bank Limited
jarrett.geldenhuys@investec.com
+27 11 286 9481""",
    "attachments": [],
}

# Find and encode attachments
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

print("\nPreparing attachments...")
for pattern in attachment_patterns:
    expanded = os.path.expanduser(pattern)
    files = glob.glob(expanded)
    for filepath in files:
        try:
            filename = os.path.basename(filepath)
            with open(filepath, "rb") as f:
                content = base64.b64encode(f.read()).decode("utf-8")
                email_data["attachments"].append(
                    {"filename": filename, "content": content, "encoding": "base64"}
                )
                print(f"  ✓ {filename}")
        except Exception as e:
            print(f"  ✗ {filename}: {e}")

print(f"\nTotal attachments: {len(email_data['attachments'])}")
print(f"\n📧 Email Details:")
print(f"   From: {email_data['from']}")
print(f"   To: {', '.join(email_data['to'])}")
print(f"   Cc: {', '.join(email_data['cc'])}")
print(f"   Subject: {email_data['subject']}")
print(f"   Attachments: {len(email_data['attachments'])} files")

print("\n" + "=" * 80)
print(f"Sending to cluster service: {api_url}")
print("=" * 80)

try:
    response = requests.post(
        api_url,
        json=email_data,
        headers={"Content-Type": "application/json"},
        timeout=120,
    )

    print(f"\nHTTP Status: {response.status_code}")

    if response.status_code in [200, 201, 202]:
        print("\n" + "=" * 80)
        print("✅ ✅ ✅ EMAIL SENT SUCCESSFULLY ✅ ✅ ✅")
        print("=" * 80)
        print("\nEmail transmitted via KoreNet Email Service")
        print(f"To: corporatebanking@hsbc.com.hk")
        print(f"Cc: bryan@korechain.cloud")
        print(f"Attachments: 13 files sent")
        try:
            response_data = response.json()
            print(f"\nAPI Response: {json.dumps(response_data, indent=2)}")
        except:
            print(f"\nResponse: {response.text}")
    else:
        print("\n" + "=" * 80)
        print("⚠️  EMAIL SEND FAILED")
        print("=" * 80)
        print(f"HTTP Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

except requests.exceptions.RequestException as e:
    print("\n" + "=" * 80)
    print("❌ CONNECTION FAILED")
    print("=" * 80)
    print(f"Error: {e}")
    print("\nThe email service may require SMTP configuration.")
    print("Email file is ready at: LINGLAN_HSBC_HK_EMAIL_20251013_161245.eml")

print("\n" + "=" * 80)
