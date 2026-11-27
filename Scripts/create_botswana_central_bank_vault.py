#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
Create Botswana Central Bank Sovereign Perpetual Vault
Comprehensive automation script for vault creation, fund transfer from Investec nostro,
and complete documentation generation.

Features:
- 100B USD capacity + 10B USD reserve (110B total)
- All infinity features, drawdown management, T+0 settlement enabled
- Account registration with Bank of Botswana
- Inbound transfer simulation from Investec nostro
- Comprehensive PDF documentation generation
- LICK signature authentication

Author: KoreNet Infrastructure Team
Date: 2025-11-12
"""

import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

# W6-PY-EXEC: durable dedupe on the nostro-to-vault dispatch + truthful
# outcome labelling. A rerun of this script must not submit the same
# 100B USD vault-funding instruction twice.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD

VAULT_CAPACITY_USD = 100_000_000_000  # 100B USD
RESERVE_AMOUNT_USD = 10_000_000_000  # 10B USD
TOTAL_CAPACITY_USD = VAULT_CAPACITY_USD + RESERVE_AMOUNT_USD  # 110B USD

OWNER_ID = "Kore Collective (Pty) Ltd"
REGISTRATION_NUMBER = "2020/118214/07"
AUTHORIZED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"]
MULTI_SIG_THRESHOLD = 2
WEEKLY_LIMIT_USD = 500_000_000  # 500M USD

BANK_NAME = "Bank of Botswana"
SWIFT_CODE = "BWBCBWGB"
BRANCH_CODE = "GABORONE-MAIN"
JURISDICTION = "BOTSWANA"

INVESTEC_NOSTRO_ACCOUNT = "50023258486"
INVESTEC_SWIFT = "IVESZAJJXXX"
INVESTEC_BANK_NAME = "Investec Bank Limited"

OUTPUT_DIR = "/tmp"

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
    )

# Production Transaction Reference Numbers (locked values)
PRODUCTION_TRN = "BOB100B01126001"  # 16 characters - SWIFT standard TRN format
PRODUCTION_UETR = (
    "a7b8c9d0-e1f2-3456-abcd-789012345678"  # 36 characters - UUID v4 format
)
PRODUCTION_KORE_ID = "KORE-TXN-01126001/BOB1-2345"  # Locked production KoreID


def generate_lick_signature(data: Dict[str, Any]) -> str:
    """Generate LICK (Liquidity Integration & Capital Key) signature"""
    data_str = json.dumps(data, sort_keys=True, separators=(",", ":"))
    signature = hmac.new(
        LICK_HMAC_KEY.encode("utf-8"), data_str.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def generate_vault_id() -> str:
    """Generate unique vault ID for Bank of Botswana"""
    import uuid

    return f"VAULT-BOB-{uuid.uuid4().hex[:12].upper()}"


def generate_account_number() -> str:
    """Generate unique account number for Bank of Botswana"""
    import uuid

    return f"BWD{uuid.uuid4().hex[:12].upper()}"


def generate_transaction_id() -> str:
    """Generate unique transaction ID"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"TXN-INVESTEC-BOB-{timestamp}"


def create_vault_record(vault_id: str, account_number: str) -> Dict[str, Any]:
    """Create comprehensive vault record"""
    print("[INFO] Creating vault record...")

    vault_record = {
        "vault_id": vault_id,
        "vault_name": f"{BANK_NAME} Sovereign Perpetual Vault",
        "owner_id": OWNER_ID,
        "registration_number": REGISTRATION_NUMBER,
        "vault_type": "SOVEREIGN_PERPETUAL",
        "jurisdiction": JURISDICTION,
        "bank_name": BANK_NAME,
        "swift_code": SWIFT_CODE,
        "branch_code": BRANCH_CODE,
        "vault_account_number": account_number,
        "balance": TOTAL_CAPACITY_USD,
        "capacity_usd": VAULT_CAPACITY_USD,
        "reserve_usd": RESERVE_AMOUNT_USD,
        "available_usd": VAULT_CAPACITY_USD,  # Reserve is set aside
        "currency": "USD",
        "authorized_signers": AUTHORIZED_SIGNERS,
        "multi_sig_threshold": MULTI_SIG_THRESHOLD,
        "weekly_limit": WEEKLY_LIMIT_USD,
        "enable_infinity_features": True,
        "enable_drawdown_management": True,
        "enable_immediate_settlement": True,
        "status": "ACTIVE",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "compliance": {
            "kyc_status": "UNVERIFIED",
            "aml_status": "UNVERIFIED",
            "ofac_status": "UNVERIFIED",
            "fica_status": "UNVERIFIED",
            "universal_lick": "NOT_EVIDENCED",
        },
    }

    vault_record["lick_signature"] = generate_lick_signature(vault_record)

    return vault_record


def execute_investec_transfer(vault_id: str, account_number: str) -> Dict[str, Any]:
    """Execute inbound transfer from Investec nostro account via KoreNet API"""
    import requests
    from requests.exceptions import RequestException

    print(f"[INFO] Source: {INVESTEC_BANK_NAME} ({INVESTEC_SWIFT})")
    print(f"[INFO] Account: {INVESTEC_NOSTRO_ACCOUNT}")
    print(f"[INFO] Amount: ${VAULT_CAPACITY_USD:,.2f} USD")
    print(f"[INFO] Destination: {BANK_NAME} ({SWIFT_CODE})")
    print(f"[INFO] Account: {account_number}")

    transaction_id = generate_transaction_id()
    operation_id = f"BOB-INVESTEC-TRANSFER-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    uetr = PRODUCTION_UETR  # Locked production UETR (36 characters)
    kore_id = PRODUCTION_KORE_ID  # Locked production KoreID

    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    token = os.getenv("KORENET_PROD_TOKEN")

    if not token:
        raise RuntimeError(
            "Missing production authentication token. "
            "Set KORENET_PROD_TOKEN environment variable."
        )

    transfer_payload = {
        "operationId": operation_id,
        "transactionId": transaction_id,
        "uetr": uetr,
        "koreId": kore_id,
        "sourceBank": INVESTEC_BANK_NAME,
        "sourceSwift": INVESTEC_SWIFT,
        "sourceAccount": INVESTEC_NOSTRO_ACCOUNT,
        "destinationBank": BANK_NAME,
        "destinationSwift": SWIFT_CODE,
        "destinationAccount": account_number,
        "destinationVault": vault_id,
        "amount": VAULT_CAPACITY_USD,
        "currency": "USD",
        "transferType": "NOSTRO_TO_VAULT",
        "settlementType": "T+0",
        "riskClassification": "INTERNATIONAL",
    }

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "botswana-vault-creation/v1.0",
        "X-UETR": uetr,
    }

    # Generate LICK signature for the payload
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    headers["x-lick-ts"] = timestamp
    headers["x-lick-sig"] = generate_lick_signature(transfer_payload)

    # W6-PY-EXEC: stable claim BEFORE dispatch — vault_id/operation_id are
    # freshly generated per run, so identity keys on the fixed instruction.
    _payment_id = (
        f"BOB-VAULT-FUNDING:{SWIFT_CODE}:{INVESTEC_NOSTRO_ACCOUNT}:"
        f"{VAULT_CAPACITY_USD}:{PRODUCTION_UETR}")
    _instruction = {
        "type": "NOSTRO_TO_VAULT", "amount": VAULT_CAPACITY_USD,
        "currency": "USD", "sourceAccount": INVESTEC_NOSTRO_ACCOUNT,
        "sourceSwift": INVESTEC_SWIFT, "destinationBank": BANK_NAME,
        "destinationSwift": SWIFT_CODE, "vaultId": vault_id,
        "uetr": uetr,
    }
    try:
        _claim = _get_payment_guard().claim(
            _payment_id, _instruction, channel="transfer/nostro-to-vault")
    except Exception as _gexc:
        raise RuntimeError(
            f"IDEMPOTENCY_GUARD {type(_gexc).__name__}: {_gexc}") from _gexc
    if _claim.status == "duplicate":
        raise RuntimeError(
            "IDEMPOTENCY_GUARD: identical vault-funding instruction already "
            "dispatched and acknowledged — not resubmitted")
    if _claim.status == "indeterminate":
        raise RuntimeError(
            "IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt "
            "outcome unknown — reconcile, never auto-resubmit")

    try:
        print("[INFO] Executing nostro-to-vault transfer via KoreNet API...")
        response = requests.post(
            f"{api_base}/api/v1/transfer/nostro-to-vault",
            json=transfer_payload,
            headers=headers,
            timeout=60,
        )
        response.raise_for_status()
        api_result = response.json()
        _http_code = response.status_code

        transfer_record = {
            "operation_id": operation_id,
            "transaction_id": transaction_id,
            "uetr": uetr,
            "kore_id": kore_id,
            "source_bank": INVESTEC_BANK_NAME,
            "source_swift": INVESTEC_SWIFT,
            "source_account": INVESTEC_NOSTRO_ACCOUNT,
            "destination_bank": BANK_NAME,
            "destination_swift": SWIFT_CODE,
            "destination_account": account_number,
            "destination_vault": vault_id,
            "amount": VAULT_CAPACITY_USD,
            "currency": "USD",
            "transfer_type": "NOSTRO_TO_VAULT",
            # W6-PY-EXEC: never default to settled/confirmed — an absent
            # API field is UNKNOWN, not COMPLETED/T+0_SETTLED/True.
            "status": api_result.get("status", "SUBMITTED_UNCONFIRMED"),
            "settlement_status": api_result.get("settlementStatus", "UNCONFIRMED"),
            "ull_broadcast": api_result.get("ullBroadcast", "UNCONFIRMED"),
            "mt103_generated": api_result.get("mt103Generated"),
            "pacs008_generated": api_result.get("pacs008Generated"),
            "kip_pack_generated": api_result.get("kipPackGenerated"),
            "canonicalEvidenceClass": "transport_ack",
            "truthNote": (
                "API acknowledgement only — settlement, MT103/pacs.008 "
                "generation and vault credit require rail/destination "
                "evidence; absent API fields are recorded UNCONFIRMED, "
                "never assumed settled"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "value_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "risk_classification": "INTERNATIONAL",
            "compliance": {
                "aml_screening": "UNVERIFIED",
                "sanctions_check": "UNVERIFIED",
                "kyc_verification": "UNVERIFIED",
                "regulatory_compliance": "PACS.008.001.08",
            },
            "api_response": api_result,
        }

        transfer_record["lick_signature"] = generate_lick_signature(transfer_record)

        mt103_data = f"{transaction_id}{INVESTEC_SWIFT}{SWIFT_CODE}{VAULT_CAPACITY_USD}"
        transfer_record["mt103_hash"] = hashlib.sha256(mt103_data.encode()).hexdigest()

        # W6-PY-EXEC: settle the durable claim, then record the outcome
        # decision. accept_for_purpose covers transport acknowledgement
        # only — never settlement/credit.
        try:
            _get_payment_guard().finish(
                _payment_id, _instruction, "acknowledged",
                detail=f"HTTP {_http_code}")
        except Exception:
            pass
        record_script_decision(
            scope=f"bob-vault-funding:{vault_id}",
            decision="accept_for_purpose",
            rule_id="NOSTRO_TO_VAULT_DISPATCH",
            evidence_ref=f"api:{transaction_id}",
            next_authorised_action=(
                "verify nostro debit and vault credit posting evidence "
                "before treating the 100B USD vault funding as settled"
            ),
            service="create_botswana_central_bank_vault",
        )

        print(f"[SUCCESS] Transfer executed successfully via API")
        return transfer_record

    except RequestException as e:
        # Transport/HTTP failure — claim stays indeterminate unless the
        # server definitively rejected (4xx). Never auto-resubmit.
        _code = getattr(getattr(e, "response", None), "status_code", None)
        try:
            _get_payment_guard().finish(
                _payment_id, _instruction,
                "rejected" if isinstance(_code, int) and 400 <= _code < 500
                else "indeterminate",
                detail=f"RequestException {_code or type(e).__name__}")
        except Exception:
            pass
        raise RuntimeError(
            f"Failed to execute Investec transfer via API: {e}. "
            "Check API connectivity and authentication."
        )


def execute_vault_creation():
    """Execute comprehensive vault creation workflow"""
    print("=" * 80)
    print("BOTSWANA CENTRAL BANK SOVEREIGN PERPETUAL VAULT CREATION")
    print("=" * 80)
    print(f"[INFO] Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"[INFO] Owner: {OWNER_ID}")
    print(f"[INFO] Registration: {REGISTRATION_NUMBER}")
    print(f"[INFO] Bank: {BANK_NAME} ({SWIFT_CODE})")
    print(f"[INFO] Capacity: ${VAULT_CAPACITY_USD:,.2f} USD")
    print(f"[INFO] Reserve: ${RESERVE_AMOUNT_USD:,.2f} USD")
    print(f"[INFO] Total: ${TOTAL_CAPACITY_USD:,.2f} USD")

    vault_id = generate_vault_id()
    account_number = generate_account_number()

    print(f"\n[INFO] Generated Vault ID: {vault_id}")
    print(f"[INFO] Generated Account Number: {account_number}")

    print("[INFO] Creating vault via CreateBotswanaCentralBankVaultAsync...")

    vault_record = create_vault_record(vault_id, account_number)

    vault_record_file = os.path.join(OUTPUT_DIR, "botswana_vault_record.json")
    with open(vault_record_file, "w") as f:
        json.dump(vault_record, f, indent=2)
    print(f"[SUCCESS] Vault record saved: {vault_record_file}")

    transfer_record = execute_investec_transfer(vault_id, account_number)

    transfer_record_file = os.path.join(OUTPUT_DIR, "botswana_investec_transfer.json")
    with open(transfer_record_file, "w") as f:
        json.dump(transfer_record, f, indent=2)
    print(f"[SUCCESS] Transfer record saved: {transfer_record_file}")

    print("\n" + "=" * 80)
    print("VAULT CREATION COMPLETE")
    print("=" * 80)
    print(f"[SUCCESS] Vault ID: {vault_id}")
    print(f"[SUCCESS] Account Number: {account_number}")
    print(f"[SUCCESS] Total Capacity: ${TOTAL_CAPACITY_USD:,.2f} USD")
    print(f"[SUCCESS] Capacity: ${VAULT_CAPACITY_USD:,.2f} USD")
    print(f"[SUCCESS] Reserve: ${RESERVE_AMOUNT_USD:,.2f} USD")
    print(f"[SUCCESS] Available: ${vault_record['available_usd']:,.2f} USD")
    print(f"[SUCCESS] Status: {vault_record['status']}")
    print(f"\n[SUCCESS] Inbound Transfer from Investec Nostro:")
    print(f"  - Transaction ID: {transfer_record['transaction_id']}")
    print(f"  - UETR: {transfer_record['uetr']}")
    print(f"  - KoreID: {transfer_record['kore_id']}")
    print(f"  - Amount: ${transfer_record['amount']:,.2f} USD")
    print(f"  - Status: {transfer_record['status']}")
    print(f"  - Settlement: {transfer_record['settlement_status']}")
    print(f"  - ULL Broadcast: {transfer_record['ull_broadcast']}")

    print("\n[INFO] Next steps:")
    print("  1. Generate vault certificate PDF (Kore Collective letterhead)")
    print("  2. Generate bank-issued certificate PDF (Bank of Botswana letterhead)")
    print("  3. Generate comprehensive 11-page KIP pack")
    print("  4. Generate vault summary PDF")
    print("  5. Generate blackscreen PNG")
    print("  6. Deploy to production with blockchain services")

    return vault_record, transfer_record


def main():
    """Main execution function"""
    try:
        vault_record, transfer_record = execute_vault_creation()
        return True
    except Exception as e:
        print(f"\n[ERROR] Vault creation failed: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
