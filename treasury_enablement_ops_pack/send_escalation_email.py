#!/usr/bin/env python3
"""
Send Escalation Email via Microsoft 365 Graph API
Reference: TREAS-EN-INVESTEC-20251229_112629
"""

import os
import json
import requests
from datetime import datetime, timezone

# Email Configuration
EMAIL_CONFIG = {
    "from": "bryan@korenet.cloud",
    "to": ["head.treasury@investec.co.za"],
    "cc": ["treasury.director@investec.co.za", "jarrett.geldenhuys@investec.com"],
    "bcc": ["bryan@korecollective.co.za", "acbops@korenet.cloud"],
    "subject": "URGENT ESCALATION - Treasury Account Enablement - SLA Breach - Kore Collective Pty Ltd - IMMEDIATE ACTION REQUIRED",
}

# Reference
REFERENCE = "TREAS-EN-INVESTEC-20251229_112629"

# Email Body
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

def send_via_korenet_api():
    """Send email via KoreNet API endpoint"""
    api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
    
    current_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    
    payload = {
        "reference": REFERENCE,
        "type": "ESCALATION_EMAIL",
        "priority": "URGENT",
        "from": EMAIL_CONFIG["from"],
        "to": EMAIL_CONFIG["to"],
        "cc": EMAIL_CONFIG["cc"],
        "bcc": EMAIL_CONFIG["bcc"],
        "subject": EMAIL_CONFIG["subject"],
        "body": EMAIL_BODY.format(current_time=current_time),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metadata": {
            "escalationType": "SLA_BREACH",
            "originalRequest": REFERENCE,
            "slaDeadline": "2025-12-29T17:47:00Z",
            "bank": "Investec Bank Limited",
            "account": "7778979940"
        }
    }
    
    headers = {
        "Content-Type": "application/json",
        "X-KoreNet-Reference": REFERENCE,
        "X-KoreNet-Priority": "URGENT"
    }
    
    # Add LICK HMAC authentication if available
    lick_secret = os.getenv("KORE_LICK_HMAC_KEY")
    if lick_secret:
        import hmac
        import hashlib
        timestamp = datetime.now(timezone.utc).isoformat()
        message = f"{REFERENCE}:{timestamp}"
        signature = hmac.new(
            lick_secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        headers["X-LICK-Signature"] = signature
        headers["X-LICK-Timestamp"] = timestamp
    
    try:
        response = requests.post(
            f"{api_url}/treasury-ops/send-email",
            json=payload,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        return {"status": "SENT", "response": response.json()}
    except requests.exceptions.RequestException as e:
        return {"status": "API_UNAVAILABLE", "error": str(e)}

def create_email_record():
    """Create email record for manual sending or audit"""
    current_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    
    record = {
        "reference": REFERENCE,
        "type": "ESCALATION_EMAIL",
        "status": "PREPARED_FOR_SEND",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "email": {
            "from": EMAIL_CONFIG["from"],
            "to": EMAIL_CONFIG["to"],
            "cc": EMAIL_CONFIG["cc"],
            "bcc": EMAIL_CONFIG["bcc"],
            "subject": EMAIL_CONFIG["subject"],
            "body": EMAIL_BODY.format(current_time=current_time)
        },
        "metadata": {
            "escalationType": "SLA_BREACH",
            "bank": "Investec Bank Limited",
            "account": "7778979940",
            "slaDeadline": "2025-12-29T17:47:00Z",
            "slaBreached": True
        }
    }
    
    return record

def main():
    print("=" * 70)
    print("ESCALATION EMAIL SEND - SLA BREACH")
    print("=" * 70)
    print(f"Reference: {REFERENCE}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)
    
    # Attempt to send via KoreNet API
    print("\nAttempting to send via KoreNet API...")
    result = send_via_korenet_api()
    
    if result["status"] == "SENT":
        print(f"[+] Email SENT successfully via KoreNet API")
        print(f"    Response: {result['response']}")
        
        # Save send confirmation
        confirmation = {
            "reference": REFERENCE,
            "status": "SENT",
            "sentAt": datetime.now(timezone.utc).isoformat(),
            "method": "KORENET_API",
            "recipients": {
                "to": EMAIL_CONFIG["to"],
                "cc": EMAIL_CONFIG["cc"],
                "bcc": EMAIL_CONFIG["bcc"]
            }
        }
        
        with open(f"escalation_email_sent_{REFERENCE.split('-')[-1]}.json", "w") as f:
            json.dump(confirmation, f, indent=2)
        
        print(f"\n[+] Send confirmation saved")
        
    else:
        print(f"[-] KoreNet API unavailable: {result.get('error', 'Unknown error')}")
        print("\n[*] Creating email record for manual send via Microsoft 365...")
        
        # Create email record
        record = create_email_record()
        
        record_file = f"escalation_email_manual_send_{REFERENCE.split('-')[-1]}.json"
        with open(record_file, "w") as f:
            json.dump(record, f, indent=2)
        
        print(f"[+] Email record saved: {record_file}")
        
        # Print manual send instructions
        print("\n" + "=" * 70)
        print("MANUAL SEND INSTRUCTIONS")
        print("=" * 70)
        print(f"\n1. Open Microsoft 365 Outlook at https://outlook.office.com")
        print(f"2. Login as: bryan@korenet.cloud")
        print(f"3. Compose new email with:")
        print(f"   TO: {', '.join(EMAIL_CONFIG['to'])}")
        print(f"   CC: {', '.join(EMAIL_CONFIG['cc'])}")
        print(f"   BCC: {', '.join(EMAIL_CONFIG['bcc'])}")
        print(f"   SUBJECT: {EMAIL_CONFIG['subject']}")
        print(f"4. Copy email body from the escalation email file")
        print(f"5. Attach original Treasury Enablement documents")
        print(f"6. Send immediately")
        print("\n" + "=" * 70)
        
        # Update status
        record["status"] = "READY_FOR_MANUAL_SEND"
        record["manualSendInstructions"] = {
            "loginUrl": "https://outlook.office.com",
            "loginAs": "bryan@korenet.cloud",
            "attachments": [
                "01_Treasury_Account_Setup_Letter_20251229_112629.pdf",
                "02_Sole_Signatory_Declaration_20251229_112629.pdf",
                "03_Make_Funds_Usable_Annex_20251229_112629.pdf",
                "04_Bank_Execution_Checklist_20251229_112629.pdf"
            ]
        }
        
        with open(record_file, "w") as f:
            json.dump(record, f, indent=2)
    
    print("\n" + "=" * 70)
    print("ESCALATION EMAIL PROCESS COMPLETE")
    print("=" * 70)
    
    return result

if __name__ == "__main__":
    main()
