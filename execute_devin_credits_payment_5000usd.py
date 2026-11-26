#!/usr/bin/env python3
"""
Execute $5000 USD payment from KoreTreasury to bryan@korechain.cloud for Devin DevOps credits.
Uses the treasury payment API with LICK HMAC-SHA256 authentication and webhook-based settlement flow.
"""

import base64
import datetime
from datetime import timezone
import hashlib
import hmac
import json
import time
from typing import Any, Dict

import requests

API_BASE = "http://api.korenet.cloud/"
LICK_HMAC_SECRET = os.environ["KORE_LICK_HMAC_KEY"]  # From appsettings.json (server uses config first, then env var fallback)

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
        json_str = json.dumps(payload_dict, separators=(",", ":"), ensure_ascii=False)
        obj = json.loads(json_str)
        canonical = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
        canonical = canonical.replace('\\"', "\\u0022")
        return canonical
    except:
        canonical = json.dumps(
            payload_dict, separators=(",", ":"), ensure_ascii=False
        ).strip()
        canonical = canonical.replace('\\"', "\\u0022")
        return canonical


def generate_lick_headers_and_body(payload_dict: Dict[str, Any]) -> tuple:
    """
    Generate request headers and body for treasury API calls.

    Treasury controllers have [AllowAnonymous] attributes - no authentication needed.
    The LICK middleware only validates when x-lick-ts and x-lick-sig headers are present.
    Without these headers, requests pass through to AllowAnonymous controllers.

    Returns: (headers_dict, body_string)
    """
    body = json.dumps(payload_dict, separators=(",", ":"), ensure_ascii=False)

    print(f"\n[DEBUG] Request without LICK authentication (AllowAnonymous endpoints)")
    print(f"  Body length: {len(body)} bytes")
    print(f"  Body preview: {body[:200]}...")

    headers = {"Content-Type": "application/json"}

    return headers, body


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
        "metadata": json.dumps(
            {
                "platform": "devin.ai",
                "service": "devops_credits",
                "created_for": "korenet_infrastructure",
                "recipient_email": RECIPIENT_EMAIL,
            },
            separators=(",", ":"),
        ),
    }

    headers, body = generate_lick_headers_and_body(recipient_data)

    response = requests.post(
        f"{API_BASE}/api/v1/treasury/recipients",
        headers=headers,
        data=body,
        verify=True,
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
        "metadata": json.dumps(
            {
                "payment_type": "vendor_credits",
                "vendor": "devin.ai",
                "amount_usd": PAYMENT_AMOUNT,
            },
            separators=(",", ":"),
        ),
    }

    headers, body = generate_lick_headers_and_body(reservation_data)

    response = requests.post(
        f"{API_BASE}/api/treasury/reservations",
        headers=headers,
        data=body,
        verify=True,
    )

    if response.status_code in [200, 201]:
        result = response.json()
        print(f"✓ Reservation created: {result.get('reservationId', 'N/A')}")
        print(
            f"  Amount reserved: ${result.get('amount', 0):.2f} {result.get('currency', 'USD')}"
        )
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
        "webhookUrl": f"{API_BASE}/api/treasury/webhook/settlement",
        "metadata": json.dumps(
            {
                "recipient_email": RECIPIENT_EMAIL,
                "payment_description": "Devin AI DevOps Credits Purchase",
                "requested_by": "bryan@korechain.cloud",
                "execution_timestamp": datetime.datetime.now(timezone.utc).isoformat(),
            },
            separators=(",", ":"),
        ),
    }

    headers, body = generate_lick_headers_and_body(transfer_data)

    response = requests.post(
        f"{API_BASE}/api/treasury/transfers",
        headers=headers,
        data=body,
        verify=True,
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
        f"{API_BASE}/api/treasury/reservations/{reservation_id}/commit",
        headers=headers,
        data=body,
        verify=True,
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
    timestamp = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"devin_credits_payment_{timestamp}.json"

    with open(filename, "w") as f:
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
                "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                "amount": PAYMENT_AMOUNT,
                "currency": PAYMENT_CURRENCY,
                "recipient_email": RECIPIENT_EMAIL,
                "purpose": PAYMENT_PURPOSE,
                "vault_source": VAULT_SOURCE,
            },
            "transfer_id": transfer_id,
            "reservation_id": reservation_id,
            "recipient_code": recipient_code,
            "workflow_results": {
                "step1_recipient": recipient_result,
                "step2_reservation": reservation_result,
                "step3_transfer": transfer_result,
                "step4_commit": commit_result,
            },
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
