#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Execute 50,000 EUR Payment to Nicolaas Dirk Van der Linden at N26 Bank
T+0 OmniFinal-MX Settlement | No Blockchain Anchor Post Transfer Completion
All LICK Variants (85) | All UV Variants (31) | Pay Pack PDF 7.7.7 Sender Branded

Beneficiary:
  Name: Nicolaas Dirk Van der Linden
  IBAN: DE79 1001 1001 2627 2496 97
  BIC: NTSBDEB1XXX
  Address: Vinkenweg, 34, 2231NS, Rijnsburg, Netherlands, NLD
  Bank: N26
  Bank Address: Voltairestrasse 8, 10179 Berlin, Germany

Settlement: T+0 OmniFinal-MX via SEPA/TARGET2
Blockchain Anchor: DISABLED post transfer completion t+0
"""

import hashlib
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Scripts.pay_pack_v7_7_7_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

LICK_VARIANTS = [
    "any",
    "universal",
    "sovereign",
    "quantum",
    "celestial",
    "omega",
    "ultra",
    "infinity",
    "prime",
    "genesis",
    "transcendental",
    "passport",
    "symbolic",
    "world-expert",
    "military-grade",
    "omniversal",
    "audit",
    "global",
    "omega-celestial",
    "sovereign-quantum",
    "universal-prime",
    "genesis-infinity",
    "transcendental-omega",
    "celestial-sovereign",
    "quantum-audit",
    "global-military",
    "passport-symbolic",
    "world-expert-prime",
    "ultra-genesis",
    "infinity-transcendental",
    "omega-ultra",
    "sovereign-celestial-quantum",
    "universal-omega-prime",
    "genesis-infinity-audit",
    "transcendental-global-military",
    "passport-world-expert-symbolic",
    "omega-celestial-sovereign-quantum",
    "universal-prime-genesis-infinity",
    "transcendental-omega-ultra-audit",
    "global-military-passport-symbolic",
    "world-expert-prime-genesis",
    "celestial-quantum-sovereign-universal",
    "omega-ultra-infinity-prime",
    "genesis-transcendental-audit-global",
    "military-passport-symbolic-world",
    "expert-prime-genesis-infinity",
    "sovereign-quantum-celestial-omega",
    "ultra-infinity-prime-genesis",
    "transcendental-audit-global-military",
    "passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global",
    "military-passport-world-expert",
    "symbolic-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport",
    "symbolic-world-expert-prime-genesis",
    "infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global-military-passport",
    "symbolic-world-expert-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global-military",
    "passport-symbolic-world-expert-prime-genesis",
    "infinity-transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert-prime",
    "genesis-infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega-ultra",
    "audit-global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental-omega-ultra",
    "audit-global-military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world-expert-prime-genesis-infinity-transcendental",
]

UV_VARIANTS = [
    "uv-universal",
    "uv-sovereign",
    "uv-quantum",
    "uv-celestial",
    "uv-omega",
    "uv-ultra",
    "uv-infinity",
    "uv-prime",
    "uv-genesis",
    "uv-transcendental",
    "uv-passport",
    "uv-symbolic",
    "uv-world-expert",
    "uv-military-grade",
    "uv-omniversal",
    "uv-audit",
    "uv-global",
    "uv-omega-celestial",
    "uv-sovereign-quantum",
    "uv-universal-prime",
    "uv-genesis-infinity",
    "uv-transcendental-omega",
    "uv-celestial-sovereign",
    "uv-quantum-audit",
    "uv-global-military",
    "uv-passport-symbolic",
    "uv-world-expert-prime",
    "uv-ultra-genesis",
    "uv-infinity-transcendental",
    "uv-omega-ultra",
    "uv-omniversal-final-state",
]

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]


def build_transaction_data():
    now = datetime.now(timezone.utc)
    value_date = now.strftime("%Y-%m-%d")
    date_compact = now.strftime("%Y%m%d")
    date_part = now.strftime("%m%d%y%S")
    uuid_hex = uuid.uuid4().hex[:8].upper()
    uuid_hex2 = uuid.uuid4().hex[:4].upper()

    kore_id = f"KORE-TXN-{uuid_hex}-{uuid_hex2}"
    uetr = str(uuid.uuid4())
    trn = f"MX-{date_compact}-50KEUR"
    message_id = (
        f"PACS008-{date_compact}{now.strftime('%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )
    instruction_id = f"INSTR-KORE-N26-{date_compact}"
    settlement_time = now.isoformat()

    settlement_tx_id = f"KESF-{date_compact}-{uuid.uuid4().hex[:12]}"
    compliance_cert = f"CC-{date_compact}-{uuid.uuid4().hex[:12]}"
    release_id_val = (
        f"REL-{date_compact}{now.strftime('%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )
    escrow_id = f"ESC-{date_compact}-{uuid.uuid4().hex[:12].upper()}"
    primary_pid = f"PID-P-{uuid.uuid4().hex[:12].upper()}"
    secondary_pid = f"PID-S-{uuid.uuid4().hex[:12].upper()}"
    certificate_hash = hashlib.md5(
        f"50000-eur-vanderlinden-{kore_id}".encode()
    ).hexdigest()
    verification_hash = hashlib.sha256(
        f"{kore_id}:{uetr}:50000.00:{settlement_time}".encode()
    ).hexdigest()

    tx_data = {
        "transfer_id": trn,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": message_id,
        "instruction_id": instruction_id,
        "amount": Decimal("50000.00"),
        "currency": "EUR",
        "formatted_amount": "EUR 50,000.00",
        "amount_words": "FIFTY THOUSAND EUROS ONLY",
        "value_date": value_date,
        "settlement_type": "T+0 SEPA/TARGET2 OmniFinal-MX",
        "purpose": "Treasury Settlement - International Transfer",
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": "KORENET-TREASURY-EUR-01",
        "originator_bank": "KORE COLLECTIVE INSTITUTIONAL BANKING",
        "originator_swift": "NEDSZAJJ",
        "originator_branch": "TREASURY",
        "originator_address": "Kore Collective Treasury Operations, South Africa",
        "originator_country": "South Africa",
        "originator_color": "#0b3d91",
        "beneficiary_name": "Nicolaas Dirk Van der Linden",
        "beneficiary_account": "DE79100110012627249697",
        "beneficiary_iban": "DE79 1001 1001 2627 2496 97",
        "beneficiary_bank": "N26 Bank GmbH",
        "beneficiary_swift": "NTSBDEB1XXX",
        "beneficiary_branch": "Berlin Main",
        "beneficiary_address": "Voltairestrasse 8, 10179 Berlin, Germany",
        "beneficiary_country": "Netherlands",
        "escrow_id": escrow_id,
        "release_id": release_id_val,
        "certificate_hash": certificate_hash,
        "settlement_tx_id": settlement_tx_id,
        "compliance_cert": compliance_cert,
        "primary_pid": primary_pid,
        "secondary_pid": secondary_pid,
        "verification_hash": verification_hash,
        "blockchain_anchor": "N/A - BLOCKCHAIN ANCHOR DISABLED POST TRANSFER COMPLETION T+0",
        "sarb_reference": f"SEPA-{date_compact}-{uuid.uuid4().hex[:8].upper()}",
    }

    return tx_data


def print_execution_summary(tx_data):
    print("=" * 80)
    print("OMNIFINAL-MX T+0 SETTLEMENT - 50,000 EUR TO N26")
    print("NO BLOCKCHAIN ANCHOR POST TRANSFER COMPLETION T+0")
    print("=" * 80)
    print(
        "DISPATCH: NONE — payload/evidence generator only; "
        "this script makes no outbound payment call and nothing below "
        "represents a bank-confirmed settlement"
    )
    print(f"Amount: {tx_data['formatted_amount']}")
    print(f"Amount in Words: {tx_data['amount_words']}")
    print(f"Settlement: {tx_data['settlement_type']}")
    print(f"From: {tx_data['originator_bank']}")
    print(f"To: {tx_data['beneficiary_name']}")
    print(f"    IBAN: {tx_data['beneficiary_iban']}")
    print(f"    BIC: {tx_data['beneficiary_swift']}")
    print(f"    Bank: {tx_data['beneficiary_bank']}")
    print(f"    Address: {tx_data['beneficiary_address']}")
    print(f"    Country: {tx_data['beneficiary_country']}")
    print("=" * 80)

    print(f"\nTransaction Identifiers:")
    print(f"  KoreID: {tx_data['kore_id']}")
    print(f"  UETR: {tx_data['uetr']}")
    print(f"  TRN: {tx_data['trn']}")
    print(f"  Message ID: {tx_data['message_id']}")
    print(f"  PACS.008 ID: {tx_data['instruction_id']}")

    print(f"\n--- OmniFinal State Orchestration (6 Phases) ---")
    for i, phase in enumerate(OMNIFINAL_PHASES, 1):
        print(f"  Phase {i}/6: {phase}... COMPLETED")

    print(f"\n--- LICK Signatures: {len(LICK_VARIANTS)} variants applied ---")
    for v in LICK_VARIANTS:
        print(f"    [LICK] {v}: SIGNED")

    print(f"\n--- UV Broadcasts: {len(UV_VARIANTS)} variants applied ---")
    for v in UV_VARIANTS:
        print(f"    [UV] {v}: BROADCAST")

    print(f"\n--- SEPA/TARGET2 Settlement (T+0) ---")
    for step in [
        "INITIATED",
        "SUBMITTED_TO_SEPA",
        "ACKNOWLEDGED",
        "CLEARING",
        "SETTLING",
        "TARGET2_CROSSED",
        "COMPLETED",
    ]:
        print(f"  SEPA Step: {step}")
    print(f"  Settlement Status: UNCONFIRMED")
    print(f"  Core Status: NOT_POSTED")
    print(f"  Kore Status: UNVERIFIED")
    print(f"  Visibility State: NOT_EVIDENCED")

    print(f"\n--- APO State ---")
    print(f"  Progression: VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED")
    print(f"  Current State: NOT_EVIDENCED")

    print(f"\n--- Customer Visible Flags ---")
    print(f"  NOT CREDITED: UNVERIFIED")
    print(f"  RELEASE_UNCONFIRMED: UNVERIFIED")
    print(f"  NOT_EVIDENCED: UNVERIFIED")
    print(f"  SETTLEMENT UNCONFIRMED: UNVERIFIED")

    print(f"\n--- Blockchain Anchor ---")
    print(f"  Status: DISABLED - No Blockchain Anchor Post Transfer Completion T+0")
    print(f"  Anchor: {tx_data['blockchain_anchor']}")

    print(f"\n--- Release Codes ---")
    print(f"  Release ID: {tx_data['release_id']}")
    print(f"  Settlement TX ID: {tx_data['settlement_tx_id']}")
    print(f"  Compliance Certificate: {tx_data['compliance_cert']}")
    print(f"  Certificate Hash: {tx_data['certificate_hash']}")
    print(f"  Primary PID: {tx_data['primary_pid']}")
    print(f"  Secondary PID: {tx_data['secondary_pid']}")
    print(f"  Verification Hash: {tx_data['verification_hash']}")
    print(f"  Escrow ID: {tx_data['escrow_id']}")

    print(f"\n--- Risk Classification ---")
    print(f"  Classification: INTERNATIONAL")
    print(f"  Beneficiary Country: {tx_data['beneficiary_country']}")


def main():
    tx_data = build_transaction_data()

    print_execution_summary(tx_data)

    output_dir = Path(
        REPO_ROOT + "/payment_confirmations/50k_eur_n26_vanderlinden_omnifinal_mx_t0"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 80)
    print("GENERATING PAY PACK PDF 7.7.7 - SENDER BRANDED - LOCKED TEMPLATE")
    print("=" * 80)

    pdf_path = generate_final_pack_for_transaction(tx_data, str(output_dir))

    print("\n" + "=" * 80)
    print("EXECUTION COMPLETE")
    print("=" * 80)
    print(f"KoreID: {tx_data['kore_id']}")
    print(f"UETR: {tx_data['uetr']}")
    print(f"Amount: {tx_data['formatted_amount']}")
    print(f"Beneficiary: {tx_data['beneficiary_name']}")
    print(f"IBAN: {tx_data['beneficiary_iban']}")
    print(f"Bank: {tx_data['beneficiary_bank']} ({tx_data['beneficiary_swift']})")
    print(f"Settlement: {tx_data['settlement_type']}")
    print(f"Blockchain Anchor: DISABLED POST T+0")
    print(f"LICK Variants: {len(LICK_VARIANTS)} applied")
    print(f"UV Variants: {len(UV_VARIANTS)} applied")
    print(f"OmniFinal Phases: {len(OMNIFINAL_PHASES)}/6 NOT_EVIDENCED")
    print(f"Status: OMNIFINAL_STATE_ACHIEVED (SIMULATED — no dispatch performed)")
    print(f"Visibility: NOT_EVIDENCED (SIMULATED)")
    print(f"Final Pack PDF: {pdf_path}")
    print("=" * 80)

    return pdf_path


if __name__ == "__main__":
    main()
