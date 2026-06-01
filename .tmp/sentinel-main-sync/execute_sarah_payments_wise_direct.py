import os

#!/usr/bin/env python3
"""
Sarah Thompson Emergency Payments - Direct Wise API Execution
Executes fiat transfers directly via Wise API, bypassing KoreNet infrastructure issues

IMPORTANT: This script only handles fiat transfers. Bitcoin transfers require external
API credentials (BitGo, BlockCypher, Fireblocks) which are not available.
"""

import json
import time
import uuid
from datetime import datetime, timezone

import requests

WISE_API_TOKEN = os.getenv("WISE_API_TOKEN")
WISE_API_BASE = "https://api.transferwise.com"
WISE_PROFILE_ID = 70201339  # Infinite Power Systems, LLC

FIAT_PAYMENTS = [
    {
        "payment_id": "SARAH-EMERGENCY-004",
        "amount": 20000.0,
        "currency": "USD",
        "account_holder": "Sarah Beth Thompson",
        "account_number": "458148146692943",
        "routing": "026009593",
        "bank_name": "Bank of America",
        "address": {
            "line1": "123 Main St",
            "city": "New York",
            "state": "NY",
            "zip": "10001",
            "country": "US",
        },
        "priority": "YELLOW",
    }
]

BITCOIN_PAYMENTS = [
    {
        "payment_id": "SARAH-EMERGENCY-001",
        "amount": 2500.0,
        "currency": "BTC",
        "address": "3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz",
        "destination": "Fidelity Crypto",
        "priority": "RED",
        "status": "BLOCKED - No external API credentials available",
    },
    {
        "payment_id": "SARAH-EMERGENCY-002",
        "amount": 10.0,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "RED",
        "status": "BLOCKED - No external API credentials available",
    },
    {
        "payment_id": "SARAH-EMERGENCY-003",
        "amount": 0.5,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "YELLOW",
        "status": "BLOCKED - No external API credentials available",
    },
]

SWIFT_PAYMENT = {
    "payment_id": "SARAH-EMERGENCY-005",
    "amount": 9000000.0,
    "currency": "USD",
    "account_holder": "Sarah Beth Thompson",
    "account_number": "466024726988",
    "swift_bic": "BOFAUS3N",
    "bank_name": "Fidelity",
    "priority": "YELLOW",
    "status": "BLOCKED - Requires SWIFT provider (not available via Wise)",
}


def create_wise_recipient(payment):
    """Create Wise recipient for wire transfer"""
    print(f"\n📝 Creating Wise recipient for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    recipient_payload = {
        "currency": payment["currency"],
        "type": "wire",
        "profile": WISE_PROFILE_ID,
        "ownedByCustomer": False,
        "accountHolderName": payment["account_holder"],
        "legalType": "PRIVATE",
        "details": {
            "address": {
                "country": payment["address"]["country"],
                "city": payment["address"]["city"],
                "postCode": payment["address"]["zip"],
                "firstLine": payment["address"]["line1"],
                "state": payment["address"]["state"],
            },
            "accountNumber": payment["account_number"],
            "routingNumber": payment["routing"],
            "accountType": "CHECKING",
            "bankName": payment["bank_name"],
        },
    }

    try:
        response = requests.post(
            f"{WISE_API_BASE}/v1/accounts",
            headers=headers,
            json=recipient_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        if response.status_code in [200, 201]:
            recipient_data = response.json()
            print(f"✅ Recipient created: {recipient_data.get('id')}")
            return recipient_data
        else:
            print(f"❌ Failed to create recipient: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating recipient: {e}")
        return None


def create_wise_quote(payment):
    """Create Wise quote for transfer"""
    print(f"\n💰 Creating Wise quote for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    quote_payload = {
        "sourceCurrency": payment["currency"],
        "targetCurrency": payment["currency"],
        "sourceAmount": payment["amount"],
        "profile": WISE_PROFILE_ID,
    }

    try:
        response = requests.post(
            f"{WISE_API_BASE}/v3/profiles/{WISE_PROFILE_ID}/quotes",
            headers=headers,
            json=quote_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        if response.status_code in [200, 201]:
            quote_data = response.json()
            print(f"✅ Quote created: {quote_data.get('id')}")
            return quote_data
        else:
            print(f"❌ Failed to create quote: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating quote: {e}")
        return None


def execute_wise_transfer(payment, quote_id, recipient_id):
    """Execute Wise transfer"""
    print(f"\n🚀 Executing Wise transfer for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    transfer_payload = {
        "targetAccount": recipient_id,
        "quoteUuid": quote_id,
        "customerTransactionId": str(uuid.uuid4()),
        "details": {
            "reference": f"SARAH-EMERGENCY-{payment['payment_id']}-{int(time.time())}",
            "transferPurpose": "EMERGENCY_PAYMENT",
            "sourceOfFunds": "BUSINESS_OPERATIONS",
        },
    }

    try:
        response = requests.post(
            f"{WISE_API_BASE}/v1/transfers",
            headers=headers,
            json=transfer_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        if response.status_code in [200, 201]:
            transfer_data = response.json()
            print(f"✅ Transfer created: {transfer_data.get('id')}")
            return transfer_data
        else:
            print(f"❌ Failed to create transfer: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating transfer: {e}")
        return None


def main():
    print("=" * 80)
    print("SARAH THOMPSON EMERGENCY PAYMENTS - DIRECT WISE API EXECUTION")
    print("=" * 80)
    print()
    print("⚠️  INFRASTRUCTURE STATUS:")
    print("    - KoreNet API: Not accessible")
    print("    - Fabric gRPC: Not accessible")
    print("    - Bitcoin Core: Not synced (63%)")
    print("    - External Bitcoin APIs: No credentials available")
    print()
    print("✅ AVAILABLE: Wise API (direct access)")
    print()
    print(f"Fiat Transfers: 1 payment (${20000:,.2f} USD)")
    print(
        f"SWIFT Transfers: 1 payment (${9000000:,.2f} USD) - BLOCKED (requires SWIFT provider)"
    )
    print(f"Bitcoin Transfers: 3 payments (2,510.5 BTC) - BLOCKED (no API credentials)")
    print()

    results = []

    print("=" * 80)
    print("EXECUTING WISE TRANSFER")
    print("=" * 80)

    for payment in FIAT_PAYMENTS:
        print(f"\n{'='*80}")
        print(f"💵 {payment['payment_id']}: ${payment['amount']:,.2f} USD")
        print(f"{'='*80}")

        recipient = create_wise_recipient(payment)
        if not recipient:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to create Wise recipient",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            continue

        quote = create_wise_quote(payment)
        if not quote:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to create Wise quote",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            continue

        transfer = execute_wise_transfer(payment, quote.get("id"), recipient.get("id"))
        if transfer:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "SUCCESS",
                    "transfer_id": transfer.get("id"),
                    "quote_id": quote.get("id"),
                    "recipient_id": recipient.get("id"),
                    "amount": payment["amount"],
                    "currency": payment["currency"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        else:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to execute Wise transfer",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    print("\n" + "=" * 80)
    print("BLOCKED PAYMENTS")
    print("=" * 80)

    print(
        f"\n❌ {SWIFT_PAYMENT['payment_id']}: ${SWIFT_PAYMENT['amount']:,.2f} USD to {SWIFT_PAYMENT['bank_name']}"
    )
    print(f"   Status: {SWIFT_PAYMENT.get('status', 'unknown')}")
    print(f"   SWIFT BIC: {SWIFT_PAYMENT['swift_bic']}")
    results.append(
        {
            "payment_id": SWIFT_PAYMENT["payment_id"],
            "status": "BLOCKED",
            "reason": "Requires SWIFT provider - not available via Wise API",
            "alternative": "Use KoreNet Fabric ExecuteTreasuryTransfer or external SWIFT provider",
        }
    )

    for payment in BITCOIN_PAYMENTS:
        print(
            f"\n❌ {payment['payment_id']}: {payment['amount']} {payment['currency']} to {payment['destination']}"
        )
        print(f"   Status: {payment.get('status', 'unknown')}")
        print(f"   Address: {payment['address']}")
        results.append(
            {
                "payment_id": payment.get("payment_id", None),
                "status": "BLOCKED",
                "reason": "No external Bitcoin API credentials available (BitGo, BlockCypher, Fireblocks)",
                "alternative": "Provide external API credentials or wait for Bitcoin Core to sync",
            }
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/tmp/sarah_wise_direct_execution_{timestamp}.json"

    summary = {
        "timestamp": timestamp,
        "execution_method": "Direct Wise API",
        "wise_transfers": {
            "attempted": len(FIAT_PAYMENTS),
            "results": [r for r in results if r["payment_id"] == "SARAH-EMERGENCY-004"],
        },
        "swift_transfers": {
            "blocked": 1,
            "reason": "Requires SWIFT provider",
            "results": [r for r in results if r["payment_id"] == "SARAH-EMERGENCY-005"],
        },
        "bitcoin_transfers": {
            "blocked": len(BITCOIN_PAYMENTS),
            "reason": "No external API credentials available",
            "results": [
                r
                for r in results
                if r["payment_id"]
                in ["SARAH-EMERGENCY-001", "SARAH-EMERGENCY-002", "SARAH-EMERGENCY-003"]
            ],
        },
        "all_results": results,
    }

    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)

    success_count = len([r for r in results if r.get("status") == "SUCCESS"])
    failed_count = len([r for r in results if r.get("status") == "FAILED"])
    blocked_count = len([r for r in results if r.get("status") == "BLOCKED"])

    print(f"\n✅ Successful: {success_count}")
    print(f"❌ Failed: {failed_count}")
    print(f"🚫 Blocked: {blocked_count}")
    print(f"\n📄 Results saved: {output_file}")
    print()
    print("⚠️  NEXT STEPS:")
    print(
        "   1. For SWIFT transfer ($9M): Provide SWIFT provider credentials or use KoreNet Fabric"
    )
    print(
        "   2. For Bitcoin transfers (2,510.5 BTC): Provide external API credentials (BitGo/BlockCypher/Fireblocks)"
    )
    print("   3. Generate comprehensive KIP Report Pack PDFs for completed transfers")
    print()

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
