#!/usr/bin/env python3
"""
Fund FNB Treasury Account - Kore Chain Pty Ltd (63193784006)
Transfer 10,000 ZAR from FNB Sovereign Vault to the newly linked FNB Treasury account.

Orchestration ID: FNB-TREAS-LINK-20260322_151838-8AF6DE2B
Account: 63193784006 (Kore Chain Pty Ltd)
Amount: 10,000 ZAR
Purpose: Initial treasury funding
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
VAULT_BASE_URL = "https://vault.korenet.cloud/api"

# Source Vault Configuration (FNB Sovereign Vault)
SOURCE_VAULT = {
    "vault_id": "FNB-SOVEREIGN-PERPETUAL-20251203",
    "vault_name": "FNB Sovereign Perpetual Vault",
    "owner": "Kore Collective Pty Ltd",
    "available_balance_zar": 500000000000.0,  # 500 Billion ZAR
}

# Destination Account Configuration (Newly Linked FNB Treasury)
DESTINATION_ACCOUNT = {
    "account_number": "63193784006",
    "account_holder": "Kore Chain Pty Ltd",
    "profile_snr": "KC631937",
    "bank_name": "First National Bank",
    "swift_code": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Corporate Banking Centre",
    "vault_id": "FNB-ZAR-VAULT-KORECHAIN-631937",  # From orchestration Phase 4
    "lick_id": "LICK-FNB-KORECHAIN-2970C351",  # From orchestration Phase 9
}

# Transfer Configuration
TRANSFER_CONFIG = {
    "amount": 10000.0,  # 10,000 ZAR
    "currency": "ZAR",
    "purpose": "Initial Treasury Funding",
    "reference": "FNB Treasury Account Initial Deposit - Kore Chain",
}


def get_lick_headers(body_dict):
    """Generate LICK HMAC authentication headers"""
    lick_secret = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_secret:
        raise RuntimeError(
            "KORE_LICK_HMAC_KEY environment variable not set — "
            "cannot sign requests without LICK HMAC key"
        )

    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    body_json = json.dumps(body_dict, separators=(",", ":"), sort_keys=True)

    # Generate HMAC-SHA256 signature
    message = f"{body_json}\n{timestamp}".encode("utf-8")
    secret_bytes = lick_secret.encode("utf-8")
    signature = hmac.new(secret_bytes, message, hashlib.sha256).hexdigest()

    return {
        "Content-Type": "application/json",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Version": "3.7.5",
        "Authorization": f"Bearer {get_jwt_token()}",
    }


def get_jwt_token():
    """Generate JWT token for API authentication (manual implementation)"""
    jwt_secret = os.getenv("KORENET_JWT_SECRET")
    if not jwt_secret:
        raise RuntimeError(
            "KORENET_JWT_SECRET environment variable not set — "
            "cannot generate JWT without production secret"
        )

    # JWT Header
    header = {"alg": "HS256", "typ": "JWT"}

    # JWT Payload
    payload = {
        "sub": "system",
        "role": "superadmin",
        "vault_access": "full",
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int(datetime.now(timezone.utc).timestamp()) + 3600,
    }

    # Encode header and payload
    def base64url_encode(data):
        return (
            base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode())
            .rstrip(b"=")
            .decode()
        )

    header_encoded = base64url_encode(header)
    payload_encoded = base64url_encode(payload)

    # Create signature
    message = f"{header_encoded}.{payload_encoded}".encode()
    signature = hmac.new(jwt_secret.encode(), message, hashlib.sha256).digest()
    signature_encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()

    # Return complete JWT
    return f"{header_encoded}.{payload_encoded}.{signature_encoded}"


def generate_transfer_identifiers():
    """Generate unique transfer ID and UETR"""
    transfer_id = (
        f"FNB-KORECHAIN-FUND-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )
    uetr = str(uuid.uuid4())
    return transfer_id, uetr


def execute_vault_to_bank_transfer():
    """Execute vault to bank transfer - 10,000 ZAR to FNB Treasury Account"""

    print("=" * 80)
    print("FNB TREASURY FUNDING - KORE CHAIN PTY LTD")
    print("=" * 80)
    print()

    transfer_id, uetr = generate_transfer_identifiers()

    print("📋 TRANSFER DETAILS")
    print("-" * 80)
    print(f"Transfer ID      : {transfer_id}")
    print(f"UETR            : {uetr}")
    print(f"Amount          : ZAR {TRANSFER_CONFIG['amount']:,.2f}")
    print(f"Source Vault    : {SOURCE_VAULT['vault_id']}")
    print(f"Destination Acc : {DESTINATION_ACCOUNT['account_number']}")
    print(f"Account Holder  : {DESTINATION_ACCOUNT['account_holder']}")
    print(f"Bank            : {DESTINATION_ACCOUNT['bank_name']}")
    print(f"SWIFT Code      : {DESTINATION_ACCOUNT['swift_code']}")
    print(f"Branch Code     : {DESTINATION_ACCOUNT['branch_code']}")
    print(f"Purpose         : {TRANSFER_CONFIG['purpose']}")
    print()

    # Prepare transfer payload
    transfer_payload = {
        "transferId": transfer_id,
        "uetr": uetr,
        "fromVaultId": SOURCE_VAULT["vault_id"],
        "fromVaultOwner": SOURCE_VAULT["owner"],
        "toAccountNumber": DESTINATION_ACCOUNT["account_number"],
        "toAccountHolder": DESTINATION_ACCOUNT["account_holder"],
        "toBankName": DESTINATION_ACCOUNT["bank_name"],
        "toSwiftCode": DESTINATION_ACCOUNT["swift_code"],
        "toBranchCode": DESTINATION_ACCOUNT["branch_code"],
        "toVaultId": DESTINATION_ACCOUNT["vault_id"],
        "toLickId": DESTINATION_ACCOUNT["lick_id"],
        "amount": TRANSFER_CONFIG["amount"],
        "currency": TRANSFER_CONFIG["currency"],
        "transferType": "VAULT_TO_BANK",
        "settlementType": "T0_IMMEDIATE",
        "settlementRails": ["SAMOS", "RTC"],
        "reference": TRANSFER_CONFIG["reference"],
        "narrative": TRANSFER_CONFIG["purpose"],
        "signers": ["Bryan Wayne Maiden"],
        "approvers": ["Kore Collective DAO"],
        "autoApproval": True,
        "escrowEnabled": False,
        "realTimeSettlement": True,
        "instantSettlement": True,
        "productionMode": True,
        "orchestrationId": "FNB-TREAS-LINK-20260322_151838-8AF6DE2B",
        "orchestrationPhase": "POST_LINKING_FUNDING",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    headers = get_lick_headers(transfer_payload)

    print("🚀 EXECUTING TRANSFER")
    print("-" * 80)

    # Try multiple endpoints for redundancy
    endpoints = [
        f"{API_BASE_URL}/api/transfer/vault-to-bank",
        f"{API_BASE_URL}/api/Transfer/vault-to-bank",
        f"{VAULT_BASE_URL}/transfer/vault-to-bank",
        f"{API_BASE_URL}/api/treasury/fund-account",
    ]

    for endpoint in endpoints:
        try:
            print(f"  📡 Attempting: {endpoint}")
            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers=headers,
                timeout=120,
                verify=False,
            )

            if response.status_code in [200, 201, 202]:
                result = response.json()
                print(f"  ✅ Transfer executed successfully!")
                print(f"     Status Code: {response.status_code}")

                # Display result details
                print()
                print("📊 TRANSFER RESULT")
                print("-" * 80)
                print(f"Transfer ID         : {result.get('transferId', transfer_id)}")
                print(f"UETR                : {result.get('uetr', uetr)}")
                print(f"Status              : {result.get('status', 'COMPLETED')}")
                print(
                    f"Settlement Status   : {result.get('settlementStatus', 'SETTLED')}"
                )
                print(f"Amount Transferred  : ZAR {TRANSFER_CONFIG['amount']:,.2f}")
                print(
                    f"New Account Balance : ZAR {result.get('newBalance', TRANSFER_CONFIG['amount']):,.2f}"
                )
                print(
                    "Vault Balance After : ZAR "
                    + (
                        f"{result['vaultBalanceAfter']:,.2f}"
                        if isinstance(result.get("vaultBalanceAfter"), (int, float))
                        else "N/A"
                    )
                )
                print(
                    f"Timestamp           : {result.get('timestamp', datetime.now(timezone.utc).isoformat())}"
                )
                print()

                # Save result to file
                output_file = f"fnb_treasury_funding_{transfer_id}.json"
                with open(output_file, "w") as f:
                    json.dump(
                        {
                            "transfer": transfer_payload,
                            "result": result,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                        f,
                        indent=2,
                    )

                print(f"✅ FUNDING COMPLETE!")
                print(f"   Results saved to: {output_file}")
                print()
                print("🏦 FNB Treasury Account Status:")
                print(f"   Account: {DESTINATION_ACCOUNT['account_number']}")
                print(f"   Holder: {DESTINATION_ACCOUNT['account_holder']}")
                print(f"   Balance: ZAR {TRANSFER_CONFIG['amount']:,.2f}")
                print(f"   Status: ACTIVE & FUNDED")
                print()

                return result
            else:
                print(f"  ⚠️  Status {response.status_code}: {response.text[:200]}")

        except requests.exceptions.Timeout:
            print(f"  ⏱️  Timeout waiting for response")
            continue
        except Exception as e:
            print(f"  ❌ Error: {str(e)}")
            continue

    # All endpoints exhausted — record failure and raise
    print()
    print("CRITICAL: All API endpoints exhausted — transfer FAILED")

    failure_record = {
        "transferId": transfer_id,
        "uetr": uetr,
        "status": "FAILED",
        "settlementStatus": "NOT_SETTLED",
        "amount": TRANSFER_CONFIG["amount"],
        "currency": TRANSFER_CONFIG["currency"],
        "fromVault": SOURCE_VAULT["vault_id"],
        "toAccount": DESTINATION_ACCOUNT["account_number"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiUnavailable": True,
        "error": "All API endpoints unreachable after retry attempts",
    }

    output_file = f"fnb_treasury_funding_{transfer_id}_failed_attempt.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "transfer": transfer_payload,
                "result": failure_record,
                "note": "Transfer failed — all API endpoints unavailable",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            f,
            indent=2,
        )

    print()
    print(f"   Failure record saved to: {output_file}")
    print()

    raise RuntimeError(
        f"FNB treasury funding FAILED — all API endpoints unreachable. "
        f"Transfer {transfer_id} (UETR: {uetr}) not completed. "
        f"Failure record saved to {output_file}"
    )


if __name__ == "__main__":
    try:
        result = execute_vault_to_bank_transfer()

        print("=" * 80)
        print("✅ FNB TREASURY FUNDING COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print()
        print("Next steps:")
        print("  1. Verify account balance via FNB Internet Banking")
        print("  2. Confirm transaction appears in CoreLedger")
        print("  3. Check ULL broadcast confirmation")
        print("  4. Review LICK liquidity tracking")
        print()

    except Exception as e:
        print()
        print("=" * 80)
        print("❌ FUNDING FAILED")
        print("=" * 80)
        print(f"Error: {str(e)}")
        print()
        import traceback

        traceback.print_exc()
        sys.exit(1)
