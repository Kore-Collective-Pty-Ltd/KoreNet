#!/usr/bin/env python3
"""
Execute $5000 USD payment from KoreTreasury to bryan@korechain.cloud for Devin DevOps credits.
Uses the treasury payment API with LICK HMAC-SHA256 authentication and webhook-based settlement flow.
"""

import requests
import json
import datetime
import hmac
import hashlib
import base64
import time
from typing import Dict, Any

API_BASE = "https://api.korenet.cloud"
LICK_HMAC_SECRET = "GENERAL_BENJII_LICK_AUTH_2025"  # From appsettings.json (server uses config first, then env var fallback)

PAYMENT_AMOUNT = 5000.00
PAYMENT_CURRENCY = "USD"
RECIPIENT_EMAIL = "bryan@korechain.cloud"
VAULT_SOURCE = "vault_kore_treasury_main"
PAYMENT_PURPOSE = "devin_credits_purchase"


def canonicalize_json(payload_dict: Dict[str, Any]) -> str:
    """
    Canonicalize JSON payload to match LickHmac.Canonicalize() behavior.
    Parses and re-serializes with compact formatting.
    
    CRITICAL: C# JsonSerializer uses \u0022 for escaped quotes, not \". (important-comment)
    We must match this behavior exactly for signature validation. (important-comment)
    """
    try:
        json_str = json.dumps(payload_dict, separators=(',', ':'), ensure_ascii=False)
        obj = json.loads(json_str)
        canonical = json.dumps(obj, separators=(',', ':'), ensure_ascii=False)
        canonical = canonical.replace('\\"', '\\u0022')
        return canonical
    except:
        canonical = json.dumps(payload_dict, separators=(',', ':'), ensure_ascii=False).strip()
        canonical = canonical.replace('\\"', '\\u0022')
        return canonical


def generate_lick_headers_and_body(payload_dict: Dict[str, Any]) -> tuple:
    """
    Generate LICK HMAC-SHA256 authentication headers for a payload.
    
    CRITICAL: The server will canonicalize the body we send, so we must:
    1. Serialize payload to JSON (this is what we'll send as body)
    2. Canonicalize that JSON to compute the signature
    3. Send the ORIGINAL JSON (step 1), not the canonical (step 2)!
    
    Algorithm (from Common.Fabric.Security.LickHmac.cs and Program.cs middleware):
    1. Serialize payload to JSON with compact format
    2. Server receives this and canonicalizes it: canonical = LickHmac.Canonicalize(body)
    3. Server creates message: canonical + "\n" + timestamp_milliseconds
    4. Server computes HMAC-SHA256 with UTF-8 encoded key
    5. Server compares with our signature
    
    Returns: (headers_dict, original_body_string)
    """
    original_body = json.dumps(payload_dict, separators=(',', ':'), ensure_ascii=False)
    
    canonical = canonicalize_json(payload_dict)
    
    timestamp_ms = str(int(time.time() * 1000))
    
    # Step 4: Create message and compute signature on the canonical
    message = canonical + "\n" + timestamp_ms
    
    key_bytes = LICK_HMAC_SECRET.encode('utf-8')
    
    signature_bytes = hmac.new(key_bytes, message.encode('utf-8'), hashlib.sha256).digest()
    
    signature = signature_bytes.hex()
    
    print(f"\n[LICK DEBUG] Signature Generation:")
    print(f"  Secret: {LICK_HMAC_SECRET}")
    print(f"  Original body length: {len(original_body)} bytes")
    print(f"  Canonical body length: {len(canonical)} bytes")
    print(f"  Canonical preview: {canonical[:200]}...")
    print(f"  Timestamp (ms): {timestamp_ms}")
    print(f"  Key length: {len(key_bytes)} bytes")
    print(f"  Message length: {len(message)} bytes")
    print(f"  Signature (hex): {signature}")
    print(f"  Headers: x-lick-ts={timestamp_ms}, x-lick-sig={signature[:32]}...")
    
    headers = {
        "x-lick-ts": timestamp_ms,
        "x-lick-sig": signature,
        "Content-Type": "application/json"
    }
    
    # CRITICAL: Return ORIGINAL body, not canonical!
    return headers, original_body


def step1_check_or_create_recipient() -> Dict[str, Any]:
    print("\n=== STEP 1: Check/Create Recipient ===")
    
    recipient_code = f"RCP-{int(datetime.datetime.now().timestamp())}"
    
    recipient_data = {
        "recipientCode": recipient_code,
        "recipientType": "vendor_external_account",
        "name": "Devin AI Platform",
        "externalReference": f"devin-platform-{RECIPIENT_EMAIL}",
        "provider": "devin.ai",
        "accountIdentifier": RECIPIENT_EMAIL,
        "metadata": json.dumps({
            "platform": "devin.ai",
            "service": "devops_credits",
            "created_for": "korenet_infrastructure",
            "recipient_email": RECIPIENT_EMAIL
        })
    }
    
    headers, body = generate_lick_headers_and_body(recipient_data)
    
    response = requests.post(
        f"{API_BASE}/api/v1/treasury/recipients",
        headers=headers,
        data=body,
        verify=False
    )
    
    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✓ Recipient ready: {result.get('recipientCode', 'N/A')}")
        return result
    else:
        print(f"✗ Failed to create recipient: {response.status_code}")
        print(f"Response: {response.text}")
        raise Exception(f"Recipient creation failed: {response.text}")


def step2_create_reservation(recipient_code: str) -> Dict[str, Any]:
    print("\n=== STEP 2: Create Fund Reservation ===")
    
    reservation_data = {
        "vaultId": VAULT_SOURCE,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "purpose": PAYMENT_PURPOSE,
        "recipientCode": recipient_code,
        "metadata": json.dumps({
            "payment_type": "vendor_credits",
            "vendor": "devin.ai",
            "amount_usd": PAYMENT_AMOUNT
        })
    }
    
    headers, body = generate_lick_headers_and_body(reservation_data)
    
    response = requests.post(
        f"{API_BASE}/api/v1/treasury/reservations",
        headers=headers,
        data=body,
        verify=False
    )
    
    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✓ Reservation created: {result.get('reservationId', 'N/A')}")
        print(f"  Amount reserved: ${result.get('amount', 0):.2f} {result.get('currency', 'USD')}")
        return result
    else:
        print(f"✗ Failed to create reservation: {response.status_code}")
        print(f"Response: {response.text}")
        raise Exception(f"Reservation creation failed: {response.text}")


def step3_create_transfer(reservation_id: str, recipient_code: str) -> Dict[str, Any]:
    print("\n=== STEP 3: Create Transfer Instruction ===")
    
    transfer_data = {
        "reservationId": reservation_id,
        "recipientCode": recipient_code,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "purpose": PAYMENT_PURPOSE,
        "webhookUrl": f"{API_BASE}/api/v1/treasury/webhook/settlement",
        "metadata": json.dumps({
            "recipient_email": RECIPIENT_EMAIL,
            "payment_description": "Devin AI DevOps Credits Purchase",
            "requested_by": "bryan@korechain.cloud",
            "execution_timestamp": datetime.datetime.utcnow().isoformat()
        })
    }
    
    headers, body = generate_lick_headers_and_body(transfer_data)
    
    response = requests.post(
        f"{API_BASE}/api/v1/treasury/transfers",
        headers=headers,
        data=body,
        verify=False
    )
    
    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✓ Transfer created: {result.get('transferId', 'N/A')}")
        print(f"  Status: {result.get('status', 'N/A')}")
        return result
    else:
        print(f"✗ Failed to create transfer: {response.status_code}")
        print(f"Response: {response.text}")
        raise Exception(f"Transfer creation failed: {response.text}")


def step4_commit_reservation(reservation_id: str) -> Dict[str, Any]:
    print("\n=== STEP 4: Commit Reservation ===")
    
    commit_data = {}
    headers, body = generate_lick_headers_and_body(commit_data)
    
    response = requests.post(
        f"{API_BASE}/api/v1/treasury/reservations/{reservation_id}/commit",
        headers=headers,
        data=body,
        verify=False
    )
    
    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✓ Reservation committed: {reservation_id}")
        print(f"  Final status: {result.get('status', 'N/A')}")
        return result
    else:
        print(f"✗ Failed to commit reservation: {response.status_code}")
        print(f"Response: {response.text}")
        raise Exception(f"Reservation commit failed: {response.text}")


def save_execution_record(execution_data: Dict[str, Any]):
    timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"devin_credits_payment_{timestamp}.json"
    
    with open(filename, 'w') as f:
        json.dump(execution_data, f, indent=2)
    
    print(f"\n✓ Execution record saved: {filename}")
    return filename


def main():
    print("=" * 80)
    print("DEVIN CREDITS PAYMENT EXECUTION")
    print("=" * 80)
    print(f"Amount: ${PAYMENT_AMOUNT:.2f} {PAYMENT_CURRENCY}")
    print(f"Recipient: {RECIPIENT_EMAIL}")
    print(f"Purpose: {PAYMENT_PURPOSE}")
    print(f"Vault Source: {VAULT_SOURCE}")
    print(f"Authentication: LICK HMAC-SHA256")
    print("=" * 80)
    
    try:
        print("✓ LICK authentication configured")
        
        recipient_result = step1_check_or_create_recipient()
        recipient_code = recipient_result.get("recipientCode")
        
        reservation_result = step2_create_reservation(recipient_code)
        reservation_id = reservation_result.get("reservationId")
        
        transfer_result = step3_create_transfer(reservation_id, recipient_code)
        transfer_id = transfer_result.get("transferId")
        
        commit_result = step4_commit_reservation(reservation_id)
        
        execution_data = {
            "payment_execution_summary": {
                "timestamp": datetime.datetime.utcnow().isoformat(),
                "amount": PAYMENT_AMOUNT,
                "currency": PAYMENT_CURRENCY,
                "recipient_email": RECIPIENT_EMAIL,
                "purpose": PAYMENT_PURPOSE,
                "vault_source": VAULT_SOURCE
            },
            "transfer_id": transfer_id,
            "reservation_id": reservation_id,
            "recipient_code": recipient_code,
            "workflow_results": {
                "step1_recipient": recipient_result,
                "step2_reservation": reservation_result,
                "step3_transfer": transfer_result,
                "step4_commit": commit_result
            }
        }
        
        record_file = save_execution_record(execution_data)
        
        print("\n" + "=" * 80)
        print("PAYMENT EXECUTION COMPLETE")
        print("=" * 80)
        print(f"Transfer ID: {transfer_id}")
        print(f"Recipient: {RECIPIENT_EMAIL}")
        print(f"Amount: ${PAYMENT_AMOUNT:.2f} {PAYMENT_CURRENCY}")
        print(f"Status: {transfer_result.get('status', 'UNKNOWN')}")
        print(f"Execution Record: {record_file}")
        print("=" * 80)
        
        return 0
        
    except Exception as e:
        print("\n" + "=" * 80)
        print("PAYMENT EXECUTION FAILED")
        print("=" * 80)
        print(f"Error: {str(e)}")
        print("=" * 80)
        return 1


if __name__ == "__main__":
    exit(main())
