#!/usr/bin/env python3
"""
Adapter script to send MT199 messages via PACS008 endpoint.
Converts MT199 narrative to PACS008 remittance information.
"""
import os
import json
import requests
from datetime import datetime

KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN")
if not KORENET_PROD_TOKEN:
    print("ERROR: KORENET_PROD_TOKEN not set")
    exit(1)

API_BASE_URL = os.getenv(
    "KORENET_API_URL", "http://korenet-api.korenet-prod.svc.cluster.local:80"
)

mt199_messages = [
    {
        "messageId": "INVESTEC-MT199-3B-001",
        "amount": 3000009999.00,
        "relatedReference": "MJIB-3B-PACS008-1757527277",
        "narrative": [
            "INVESTEC BANK LIMITED (JHB) confirms that MT103 instruction",
            "reference TRNREF20250911ABC12345 was submitted on 2025-09-10",
            "at 10:35:12UTC for USD3,000,009,999.00 to be credited to:",
            "Beneficiary: LINGLAN GROUP LIMITED",
            "Acct No: 124410986388",
            "Receiving Bank: HSBC HONG KONG (HSBCHKHHHKH)",
        ],
    },
    {
        "messageId": "INVESTEC-MT199-99M-002",
        "amount": 99009999.00,
        "relatedReference": "MJIB-PACS008-1757527275",
        "narrative": [
            "INVESTEC BANK LIMITED confirms total three different transmissions",
            "of USD 99,009,999.00 from account 1100603830181",
            "to LINGLAN GROUP LIMITED account 124410986388",
            "at HSBC HONG KONG",
        ],
    },
    {
        "messageId": "INVESTEC-MT199-16B-003",
        "amount": 16900909999.00,
        "relatedReference": "MJIB-16B-PACS008-1757527279",
        "narrative": [
            "INVESTEC BANK LIMITED confirms three separate transmissions",
            "totaling USD 16,900,909,999.00 from account 1100603830181",
            "to LINGLAN GROUP LIMITED account 124410986388",
            "at HSBC HONG KONG",
        ],
    },
]


def send_as_pacs008(mt199_msg):
    """Convert MT199 to PACS008 and send"""
    pacs008_request = {
        "MessageId": mt199_msg["messageId"],
        "Amount": mt199_msg["amount"],
        "Currency": "USD",
        "CreditorIban": "HK124410986388",
        "CreditorName": "LINGLAN GROUP LIMITED",
        "RemittanceInformation": " ".join(mt199_msg["narrative"])
        + " [MT199 Confirmation]",
        "ApprovedExecution": True,
    }

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/pacs/008.001.08",
            json=pacs008_request,
            headers=headers,
            timeout=30,
        )

        return {
            "messageId": mt199_msg["messageId"],
            "status": response.status_code,
            "success": response.status_code == 200,
            "response": (
                response.json() if response.status_code == 200 else response.text
            ),
        }
    except Exception as e:
        return {
            "messageId": mt199_msg["messageId"],
            "status": 0,
            "success": False,
            "error": str(e),
        }


results = []
for msg in mt199_messages:
    print(f"\nSending {msg['messageId']} as PACS008...")
    result = send_as_pacs008(msg)
    results.append(result)
    print(
        f"Result: {result['status']} - {'SUCCESS' if result['success'] else 'FAILED'}"
    )
    if result["success"]:
        print(f"Transaction ID: {result['response'].get('transactionId')}")

output_file = f"mt199_pacs008_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\nResults saved to {output_file}")
print(f"Success: {sum(1 for r in results if r['success'])}/{len(results)}")
