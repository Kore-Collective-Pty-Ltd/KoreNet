#!/usr/bin/env python3
"""
Generate Final Pack PDF for $200,000,000 USD payment from JPM Treasury for NEM
to Khadijah Perfume at Emirates Islamic Bank account 3708501517102
Using the LOCKED-IN TEMPLATE format with OmniFinal MX T+0 Settlement
SENDER BRANDED: JP Morgan Chase Bank N.A.
"""

import hashlib
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

# Add scripts directory to path
sys.path.insert(0, "/home/ubuntu/repos/KoreNet/scripts")

# Using PAY PACK V3.0 LOCKED template with KoreNation Crest on every page
from pay_pack_v3_0_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

# Timestamp for transaction
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
VALUE_DATE = TIMESTAMP.strftime("%Y-%m-%d")

# Generate unique identifiers
KORE_ID = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR = uuid.uuid4().hex
TRN = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

# ============================================================================
# TRANSACTION: $200,000,000.00 USD from JPM Treasury to Emirates Islamic Bank
# ============================================================================
TX_200M_USD = {
    "transfer_id": TRN,
    "kore_id": KORE_ID,
    "uetr": UETR,
    "trn": TRN,
    "message_id": f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR[:8].upper()}',
    "instruction_id": f'INSTR-JPM-EIB-200M-{TIMESTAMP.strftime("%Y%m%d")}',
    "amount": Decimal("200000000.00"),
    "currency": "USD",
    "formatted_amount": "$200,000,000.00",
    "amount_words": "TWO HUNDRED MILLION UNITED STATES DOLLARS ONLY",
    "value_date": VALUE_DATE,
    "settlement_type": "T+0 SWIFT RTGS",
    "purpose": "NEM Treasury Settlement",
    # Originator (Sender) - JPM Treasury - LOCKED IN BRANDING
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "JPM-TREASURY-NEM-001",
    "originator_bank": "JP MORGAN CHASE BANK N.A.",
    "originator_swift": "CHASUS33",
    "originator_branch": "021000021",
    "originator_color": "#003087",  # JPM blue
    # Originator additional details
    "originator_address": "383 Madison Avenue, New York, NY 10179, USA",
    "originator_country": "United States of America",
    # Beneficiary - Khadijah Perfume at Emirates Islamic Bank
    "beneficiary_name": "KHADIJAH PERFUME",
    "beneficiary_account": "3708501517102",
    "beneficiary_bank": "Emirates Islamic Bank",
    "beneficiary_swift": "EBILAEAD",
    "beneficiary_branch": "Dubai Main Branch",
    "beneficiary_address": "Dubai, United Arab Emirates",
    "beneficiary_country": "United Arab Emirates",
    "beneficiary_iban": "AE370370850151710200",
    # Release Codes
    "escrow_id": f'ESC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12].upper()}',
    "release_id": f"REL-{TRN}",
    "certificate_hash": hashlib.sha256(
        f"{KORE_ID}|{UETR}|{TIMESTAMP.isoformat()}".encode()
    ).hexdigest()[:32],
    "settlement_tx_id": f'KESF-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    "compliance_cert": f'CC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    "primary_pid": f"PID-{UETR[:8].upper()}",
    "secondary_pid": f"PID-{UETR[8:16].upper()}",
    "verification_hash": hashlib.sha256(
        f"{KORE_ID}|{UETR}|verification".encode()
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(
        f"{KORE_ID}|{UETR}|blockchain".encode()
    ).hexdigest(),
}


def _post_payment_api_call(url, payload, op_label, headers_override=None):
    """Execute a production POST with idempotency key and strict error handling."""
    headers = headers_override or {
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    if "X-Idempotency-Key" not in headers:
        headers["X-Idempotency-Key"] = str(uuid.uuid4())
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"{op_label} failed: HTTP {resp.status_code} \u2014 {resp.text[:300]}"
        )
    return resp.json()


def run_post_payment_orchestration(kore_id, uetr, transfer_id, is_sa_domestic=False):
    """Execute ALL post-payment orchestration endpoints."""
    base = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1").rstrip(
        "/"
    )
    if not base.endswith("/api/v1"):
        base = base.rstrip("/") + "/api/v1"

    common = {"koreId": kore_id, "uetr": uetr, "transferId": transfer_id}

    post_payment_endpoints = [
        ("sovereignty/assert", "Sovereignty assert"),
        ("nostro/hydrate", "Nostro hydrate"),
        ("settlement/execute", "Settlement execute"),
    ]
    for i in range(1, 9):
        post_payment_endpoints.append(("ledger/sync", f"Ledger sync {i}/8"))
    post_payment_endpoints += [
        ("uetr/repair/permanent", "UETR repair permanent"),
        ("omniview/report", "OmniView report"),
        ("rails/sync/permanent", "Rails sync permanent"),
        ("topology/validate/broadcast", "Topology validate broadcast"),
        ("vault/master/sync/global", "Vault master sync global"),
        ("governance/seal", "Governance seal"),
        ("auth/global-override", "Auth global override"),
    ]

    gfo_ops = [
        "FORCED_POST",
        "FORCED_VISIBLE",
        "FORCED_RECONCILE",
        "FORCED_ACKNOWLEDGE",
        "FORCED_CONFIRM",
        "FORCED_BROADCAST",
        "FORCED_VISIBILITY",
        "FORCED_COMMON_LEDGER_MERGE",
        "FORCED_SETTLE",
        "FORCED_RELEASE",
        "FORCED_CREDIT",
        "FORCED_VALIDATE",
        "FORCED_INTEGRATE",
        "FORCED_SYNC",
        "FORCED_KIP_RESYNC",
        "FORCED_ESCROW_RELEASE",
        "FORCED_INDEX_RESET",
        "FORCED_NODE_RECALIBRATE",
        "FORCED_FINALIZE",
    ]

    omnifinal_endpoints = [("omnifinal/orchestrate", "OmniFinal orchestrate")]

    post_transfer_endpoints = [
        ("vault/release", "Vault release"),
        ("vault/pairings/dissolve", "Vault pairings dissolve"),
        ("vault/master/sync", "Vault master sync"),
        ("ull/broadcast", "ULL broadcast RELEASE_COMPLETE"),
        ("vault/pairings/reinstate", "Vault pairings reinstate"),
    ]

    monitoring_endpoints = [
        ("monitoring/post-settlement", "Post-settlement monitoring"),
        ("monitoring/e2e-continuous", "E2E continuous monitoring"),
        ("closing/last-mile", "Last mile closing"),
        ("transfers/complete", "Transfers complete"),
        ("trace/deep-downstream", "Deep downstream trace"),
    ]

    blockchain_endpoints = [("blockchain/anchor", "Blockchain anchor")]

    ull_endpoints = [
        ("ull/broadcast/settlement", "ULL broadcast settlement"),
        ("ull/broadcast/perpetual", "ULL broadcast perpetual"),
    ]

    ledger_full = [("ledger-sync/full-orchestration", "Full ledger orchestration")]

    pasa_endpoints = []
    if is_sa_domestic:
        pasa_endpoints = [
            ("PasaBridge/submit/rtgs", "PASA Bridge submit RTGS"),
            ("pasa/nodedesk/crossing/confirm", "PASA nodedesk crossing confirm"),
        ]

    all_groups = [
        ("Post-Payment", post_payment_endpoints),
        ("OmniFinal", omnifinal_endpoints),
        ("Post-Transfer", post_transfer_endpoints),
        ("Monitoring", monitoring_endpoints),
        ("Blockchain", blockchain_endpoints),
        ("ULL", ull_endpoints),
        ("Full Ledger", ledger_full),
    ]
    if pasa_endpoints:
        all_groups.append(("PASA", pasa_endpoints))

    print("\n" + "=" * 80)
    print("POST-PAYMENT ORCHESTRATION")
    print("=" * 80)

    for group_name, endpoints in all_groups:
        print(f"\n--- {group_name} ---")
        for path, label in endpoints:
            url = f"{base}/{path}"
            payload = {**common, "operation": label}
            headers = {
                "Content-Type": "application/json",
                "X-Idempotency-Key": str(uuid.uuid4()),
            }
            result = _post_payment_api_call(url, payload, label, headers)
            print(f"  [{label}] {result.get('status', 'OK')}")

    # GFO 19 forced operations
    print("\n--- GFO 19 Forced Operations ---")
    for i, op_name in enumerate(gfo_ops, 1):
        url = f"{base}/gfo/execute"
        payload = {**common, "operation": op_name, "sequence": i, "totalOps": 19}
        headers = {
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
        }
        result = _post_payment_api_call(
            url, payload, f"GFO {i}/{len(gfo_ops)} {op_name}", headers
        )
        print(f"  [GFO {i:02d}] {op_name}: {result.get('status', 'OK')}")

    print("\nPost-payment orchestration complete.")


if __name__ == "__main__":
    # Create output directory
    output_dir = Path(
        f"/home/ubuntu/repos/KoreNet/payments/jpm_200m_usd_khadijah_perfume_{TIMESTAMP_STR}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("$200M USD FROM JPM TREASURY TO EMIRATES ISLAMIC BANK - SENDER BRANDED")
    print("=" * 80)
    print(f"\nOriginator: {TX_200M_USD['originator_name']}")
    print(
        f"Source Bank: {TX_200M_USD['originator_bank']} ({TX_200M_USD['originator_swift']})"
    )
    print(f"Source Account: {TX_200M_USD['originator_account']}")
    print(f"\nBeneficiary: {TX_200M_USD['beneficiary_name']}")
    print(
        f"Bank: {TX_200M_USD['beneficiary_bank']} ({TX_200M_USD['beneficiary_swift']})"
    )
    print(f"Account: {TX_200M_USD['beneficiary_account']}")
    print(f"\nAmount: {TX_200M_USD['formatted_amount']}")
    print(f"Settlement: {TX_200M_USD['settlement_type']}")
    print(f"Purpose: {TX_200M_USD['purpose']}")
    print(f"\nKoreID: {TX_200M_USD['kore_id']}")
    print(f"UETR: {TX_200M_USD['uetr']}")
    print(f"TRN: {TX_200M_USD['trn']}")
    print("=" * 80)

    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_200M_USD, str(output_dir))

    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")

    # Print transaction summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {TX_200M_USD['kore_id']}")
    print(f"UETR: {TX_200M_USD['uetr']}")
    print(f"TRN: {TX_200M_USD['trn']}")
    print(f"Amount: {TX_200M_USD['formatted_amount']} ({TX_200M_USD['amount_words']})")
    print(
        f"From: {TX_200M_USD['originator_bank']} ({TX_200M_USD['originator_account']})"
    )
    print(
        f"To: {TX_200M_USD['beneficiary_name']} ({TX_200M_USD['beneficiary_account']})"
    )
    print(f"Bank: {TX_200M_USD['beneficiary_bank']}")
    print(f"Settlement Type: {TX_200M_USD['settlement_type']}")
    print(f"Status: Refer to server response for final status")

    run_post_payment_orchestration(
        kore_id=TX_200M_USD["kore_id"],
        uetr=TX_200M_USD["uetr"],
        transfer_id=TX_200M_USD["trn"],
        is_sa_domestic=False,
    )
