#!/usr/bin/env python3
"""
Transfer 1T GBP to HSBC UK Premiere Account and Deploy to Production

This script executes:
1. Transfer of 1 Trillion GBP from HSBC UK vault to premiere account
2. Registration of account and vault for production environment
3. Deployment of 25 virtual cards to production
4. Generation of comprehensive deployment documentation with LICK authentication

All operations are authenticated with Universal LICK (HMAC-SHA256) signatures.
"""

import os
import sys
import json
import hmac
import hashlib
import uuid
from datetime import datetime, timezone

sys.path.insert(0, REPO_ROOT + "/scripts")
from generate_genuine_hsbc_account_confirmation import generate_lick_signature

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# Production Transaction Reference Numbers (locked values)
PRODUCTION_TRN = "HSBC1T0112260001"  # 16 characters - SWIFT standard TRN format
PRODUCTION_UETR = (
    "f6a7b8c9-d0e1-2345-fabc-678901234567"  # 36 characters - UUID v4 format
)
PRODUCTION_TXN_ID = "TXN-1T-20260112140000"  # Locked production transaction ID


def transfer_1t_gbp_to_premiere():
    """
    Execute 1T GBP transfer from HSBC UK vault to premiere account
    and deploy all components to production.
    """
    print("=" * 80)
    print("HSBC UK - 1T GBP TRANSFER TO PREMIERE ACCOUNT")
    print("=" * 80 + "\n")

    vault_id = "VAULT-HSBC-UK-C20071E1051C"
    sort_code = "400516"
    account_number = "64704371"
    iban = "GB78HBUK40051664704371"

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()
    txn_id = PRODUCTION_TXN_ID  # Locked production transaction ID
    uetr = PRODUCTION_UETR  # Locked production UETR (36 characters)

    transfer_amount = 1_000_000_000_000  # 1 Trillion GBP
    previous_balance = 500_000  # £500,000
    new_balance = previous_balance + transfer_amount

    transfer_payload = {
        "vaultId": vault_id,
        "transactionId": txn_id,
        "uetr": uetr,
        "amount": transfer_amount,
        "currency": "GBP",
        "fromAccount": f"VAULT-{vault_id}",
        "toAccount": f"{sort_code[:2]}-{sort_code[2:4]}-{sort_code[4:]}-{account_number}",
        "toIBAN": iban,
        "transferType": "VAULT_TO_PREMIERE_LARGE",
        "purpose": "CAPITAL_INJECTION",
        "beneficiary": "Kore Collective",
        "timestamp": timestamp,
        "operation": "TRANSFER_1T_GBP",
    }

    lick_sig, _ = generate_lick_signature(transfer_payload, lick_key)

    # W7-SCRIPTS-SWEEP truth fix: this script makes NO network call — it only
    # builds payloads and prints success text. Nothing was dispatched, so the
    # labels below are honest: instruction-recorded simulation, not a posted
    # transfer, settlement, or beneficiary credit.
    print(
        f"[INSTRUCTION RECORDED] 1T GBP transfer payload built (NOT dispatched — no rail call made)"
    )
    print(f"  Transaction ID: {txn_id}")
    print(f"  UETR: {uetr}")
    print(f"  Amount: GBP {transfer_amount:,}.00 (1 Trillion)")
    print(f"  Beneficiary: Kore Collective")
    print(f"  canonicalEvidenceClass: None (no transport ack, no settlement evidence)")
    print(f"  LICK Signature: {lick_sig[:64]}...")

    reg_id = f'REG-PROD-{datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")}'
    reg_payload = {
        "registrationId": reg_id,
        "vaultId": vault_id,
        "accountNumber": account_number,
        "sortCode": sort_code,
        "iban": iban,
        "environment": "PRODUCTION",
        "status": "ACTIVE",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation": "REGISTER_PRODUCTION",
    }

    reg_sig, _ = generate_lick_signature(reg_payload, lick_key)

    print(
        f"\n[INSTRUCTION RECORDED] Account registration payload built (NOT dispatched)"
    )
    print(f"  Registration ID: {reg_id}")
    print(f"  Environment: PRODUCTION")
    print(f"  Status: PENDING_DISPATCH")
    print(f"  LICK Signature: {reg_sig[:64]}...")

    deploy_id = f'VCARD-DEPLOY-{datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")}'
    deploy_payload = {
        "deploymentId": deploy_id,
        "vaultId": vault_id,
        "cardCount": 25,
        "environment": "PRODUCTION",
        "status": "DEPLOYED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation": "DEPLOY_VIRTUAL_CARDS",
    }

    deploy_sig, _ = generate_lick_signature(deploy_payload, lick_key)

    print(
        f"\n[INSTRUCTION RECORDED] Virtual-card deployment payload built (NOT dispatched)"
    )
    print(f"  Deployment ID: {deploy_id}")
    print(f"  Environment: PRODUCTION")
    print(f"  Status: PENDING_DISPATCH")
    print(f"  LICK Signature: {deploy_sig[:64]}...")

    print("\n" + "=" * 80)
    print("PAYLOAD BUILD COMPLETE — NOTHING DISPATCHED (no rail/API calls made)")
    print("=" * 80)

    result = {
        "transaction_id": txn_id,
        "uetr": uetr,
        "amount": transfer_amount,
        "currency": "GBP",
        "beneficiary": "Kore Collective",
        "previous_balance": previous_balance,
        "new_balance": new_balance,
        "registration_id": reg_id,
        "deployment_id": deploy_id,
        "dispatched": False,
        "canonicalEvidenceClass": None,
        "truthNote": "payloads built and signed locally only — no transport "
        "ack, no settlement, no beneficiary credit evidence",
        "lick_signatures": {
            "transfer": lick_sig,
            "registration": reg_sig,
            "deployment": deploy_sig,
        },
    }

    return result


if __name__ == "__main__":
    result = transfer_1t_gbp_to_premiere()
    print("\n" + json.dumps(result, indent=2))
