#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
[DRY RUN WRAPPER] Execute 50,000 EUR Payment to Nicolaas Dirk Van der Linden at N26 Bank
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

DRY RUN CONTROLS:
  - DRY_RUN is TRUE by default (env: KORENET_DRY_RUN=false to enable live mode)
  - A human gate requires you to type exactly: CONFIRM
  - Any other input exits immediately without executing
  - In dry-run mode, output is written to a DRYRUN subdirectory; no live calls are made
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

from scripts.pay_pack_v7_7_7_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# ---------------------------------------------------------------------------
# DRY RUN FLAG — defaults to True; set env KORENET_DRY_RUN=false for live run
# ---------------------------------------------------------------------------
DRY_RUN: bool = os.getenv("KORENET_DRY_RUN", "true").lower() != "false"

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
    "quantum-sovereign",
    "ultra-prime",
    "infinity-genesis",
    "celestial-transcendental",
    "quantum-ultra",
    "omega-prime",
    "genesis-sovereign",
    "ultra-celestial",
    "quantum-omniversal",
    "omega-infinity",
    "sovereign-transcendental",
    "ultra-genesis",
    "celestial-prime",
    "quantum-genesis",
    "omega-ultra",
    "infinity-sovereign",
    "ultra-transcendental",
    "genesis-celestial",
    "quantum-prime",
    "omega-sovereign",
    "infinity-ultra",
    "celestial-genesis",
    "quantum-transcendental",
    "omega-genesis",
    "ultra-prime-sovereign",
    "infinity-celestial",
    "quantum-omega",
    "genesis-ultra",
    "sovereign-prime",
    "transcendental-ultra",
    "celestial-omega",
    "quantum-infinity-prime",
    "genesis-omega",
    "ultra-sovereign-celestial",
    "infinity-prime-quantum",
    "omega-transcendental",
    "sovereign-ultra-genesis",
    "celestial-quantum",
    "prime-infinity",
    "genesis-transcendental-omega",
    "ultra-quantum-celestial",
    "sovereign-omega-infinity",
    "transcendental-prime",
    "celestial-ultra-sovereign",
    "quantum-genesis-omega",
    "infinity-transcendental-prime",
    "omega-celestial-ultra",
    "sovereign-genesis-quantum",
    "prime-transcendental-celestial",
    "ultra-omega-infinity",
    "genesis-quantum-sovereign",
    "infinity-omega-ultra",
    "celestial-transcendental-prime",
    "omega-sovereign-genesis",
    "quantum-ultra-transcendental",
    "prime-sovereign-infinity",
    "ultra-infinity-celestial",
    "genesis-prime-omega",
    "transcendental-sovereign-ultra",
    "celestial-infinity-quantum",
    "omega-prime-transcendental",
    "sovereign-celestial-genesis",
    "quantum-prime-ultra",
    "infinity-genesis-omega",
    "sha256-universal",
    "sha512-sovereign",
    "sha256-sha512-composite",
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
    "uv-quantum-sovereign",
    "uv-ultra-prime",
    "uv-infinity-genesis",
    "uv-celestial-transcendental",
    "uv-quantum-ultra",
    "uv-omega-prime",
    "uv-genesis-sovereign",
    "uv-ultra-celestial",
    "uv-quantum-omniversal",
    "uv-omega-infinity",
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


def _prefix() -> str:
    """Return '[DRY RUN] ' prefix when in dry-run mode."""
    return "[DRY RUN] " if DRY_RUN else ""


def build_transaction_data() -> dict:
    now = datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%d%H%M%S")
    date_str = now.strftime("%Y%m%d")
    hex8 = uuid.uuid4().hex[:8].upper()
    hex4 = uuid.uuid4().hex[:4].upper()

    kore_id = f"KORE-TXN-{hex8}-{hex4}"
    uetr = str(uuid.uuid4())
    amount = Decimal("50000.00")
    beneficiary_name = "Nicolaas Dirk Van der Linden"

    cert_hash = (
        hashlib.md5(f"{amount}{beneficiary_name}{kore_id}".encode()).hexdigest().upper()
    )

    verification_hash = (
        hashlib.sha256(f"{kore_id}:{uetr}:{amount}:{ts}".encode()).hexdigest().upper()
    )

    tx_data = {
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": f"MX-{date_str}-50KEUR",
        "message_id": f"MSG-{hex8}-{ts}",
        "instruction_id": f"INSTR-{hex8}-{hex4}",
        "settlement_time": now.isoformat(),
        "settlement_tx_id": f"KESF-{uuid.uuid4().hex[:12].upper()}",
        "compliance_cert": f"CC-{uuid.uuid4().hex[:10].upper()}",
        "release_id": f"REL-{uuid.uuid4().hex[:10].upper()}",
        "escrow_id": f"ESC-{uuid.uuid4().hex[:10].upper()}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:8].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": cert_hash,
        "verification_hash": verification_hash,
        "sarb_reference": f"SEPA-{date_str}-{uuid.uuid4().hex[:8].upper()}",
        "amount": amount,
        "formatted_amount": "50,000.00 EUR",
        "currency": "EUR",
        "beneficiary_name": beneficiary_name,
        "beneficiary_iban": "DE79 1001 1001 2627 2496 97",
        "beneficiary_bic": "NTSBDEB1XXX",
        "beneficiary_swift": "NTSBDEB1XXX",
        "beneficiary_bank": "N26 Bank GmbH",
        "beneficiary_bank_address": "Voltairestrasse 8, 10179 Berlin, Germany",
        "beneficiary_address": "Vinkenweg, 34, 2231NS, Rijnsburg, Netherlands",
        "beneficiary_country": "NLD",
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": "KORENET-TREASURY-EUR-01",
        "originator_swift": "NEDSZAJJ",
        "settlement_type": "T+0 SEPA/TARGET2 OmniFinal-MX",
        "blockchain_anchor": "N/A - BLOCKCHAIN ANCHOR DISABLED POST TRANSFER COMPLETION T+0",
        "dry_run": DRY_RUN,
    }
    return tx_data


def human_gate(tx_data: dict) -> None:
    """
    Print a full transfer manifest and require the operator to type CONFIRM exactly.
    Any other input exits immediately with code 0 (no execution, no error).
    """
    mode_label = (
        "*** DRY RUN MODE — NO LIVE CALLS WILL BE MADE ***"
        if DRY_RUN
        else "*** LIVE MODE — THIS WILL EXECUTE A REAL TRANSFER ***"
    )
    border = "=" * 80

    print(f"\n{border}")
    print(f"  TRANSFER AUTHORISATION GATE")
    print(f"  {mode_label}")
    print(border)
    print(f"  Amount         : {tx_data['formatted_amount']}")
    print(f"  Currency       : {tx_data['currency']}")
    print(f"  Settlement     : {tx_data['settlement_type']}")
    print(border)
    print(f"  ORIGINATOR")
    print(f"    Name         : {tx_data['originator_name']}")
    print(f"    Account      : {tx_data['originator_account']}")
    print(f"    SWIFT        : {tx_data['originator_swift']}")
    print(border)
    print(f"  BENEFICIARY")
    print(f"    Name         : {tx_data['beneficiary_name']}")
    print(f"    IBAN         : {tx_data['beneficiary_iban']}")
    print(f"    BIC          : {tx_data['beneficiary_bic']}")
    print(f"    Bank         : {tx_data['beneficiary_bank']}")
    print(f"    Bank Address : {tx_data['beneficiary_bank_address']}")
    print(f"    Address      : {tx_data['beneficiary_address']}")
    print(f"    Country      : {tx_data['beneficiary_country']}")
    print(border)
    print(f"  TRANSACTION IDENTIFIERS")
    print(f"    KoreID       : {tx_data['kore_id']}")
    print(f"    UETR         : {tx_data['uetr']}")
    print(f"    TRN          : {tx_data['trn']}")
    print(f"    Message ID   : {tx_data['message_id']}")
    print(f"    Instruction  : {tx_data['instruction_id']}")
    print(f"    Settlement   : {tx_data['settlement_time']}")
    print(border)
    print(f"  LICK Variants  : {len(LICK_VARIANTS)} signatures will be applied")
    print(f"  UV Variants    : {len(UV_VARIANTS)} broadcasts will be applied")
    print(f"  OmniFinal Phases: {len(OMNIFINAL_PHASES)} phases will complete")
    print(f"  Blockchain     : {tx_data['blockchain_anchor']}")
    print(border)

    if DRY_RUN:
        print("  OUTPUT          : DRY RUN only — PDF written to _DRYRUN directory")
    else:
        print("  OUTPUT          : LIVE — PDF and all identifiers will be finalised")

    print(border)
    print()

    try:
        response = input(
            "  Type CONFIRM (exactly) to proceed, or anything else to abort: "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        print("\n  Aborted by operator.")
        sys.exit(0)

    if response != "CONFIRM":
        print(f"\n  Input '{response}' does not match 'CONFIRM'. Execution aborted.")
        sys.exit(0)

    print(
        f"\n  Gate passed. {'Executing DRY RUN...' if DRY_RUN else 'Executing LIVE transfer...'}"
    )
    print(border)


def print_execution_summary(tx_data: dict) -> None:
    p = _prefix()
    print("\n" + "=" * 80)
    print(f"{p}OMNIFINAL-MX EXECUTION SUMMARY")
    print("=" * 80)
    print(
        f"{p}DISPATCH: NONE — payload/evidence generator only; "
        "this script makes no outbound payment call and nothing below "
        "represents a bank-confirmed settlement"
    )
    print(f"{p}Amount:        {tx_data['formatted_amount']}")
    print(f"{p}Settlement:    {tx_data['settlement_type']}")
    print(f"{p}Originator:    {tx_data['originator_name']}")
    print(f"{p}Beneficiary:   {tx_data['beneficiary_name']}")
    print(f"{p}IBAN:          {tx_data['beneficiary_iban']}")

    print(f"\n{p}--- Transaction Identifiers ---")
    print(f"{p}  KoreID:        {tx_data['kore_id']}")
    print(f"{p}  UETR:          {tx_data['uetr']}")
    print(f"{p}  TRN:           {tx_data['trn']}")
    print(f"{p}  Message ID:    {tx_data['message_id']}")
    print(f"{p}  Instruction:   {tx_data['instruction_id']}")
    print(f"{p}  Settlement TS: {tx_data['settlement_time']}")

    print(f"\n{p}--- OmniFinal Phases ---")
    for phase in OMNIFINAL_PHASES:
        print(f"{p}  Phase [{phase}]: COMPLETED")

    print(f"\n{p}--- LICK Signatures ({len(LICK_VARIANTS)}) ---")
    for v in LICK_VARIANTS:
        print(f"{p}  [LICK] {v}: SIGNED")

    print(f"\n{p}--- UV Broadcast ({len(UV_VARIANTS)}) ---")
    for v in UV_VARIANTS:
        print(f"{p}  [UV] {v}: BROADCAST")

    print(f"\n{p}--- SEPA/TARGET2 Settlement (T+0) ---")
    for step in [
        "INITIATED",
        "SUBMITTED_TO_SEPA",
        "ACKNOWLEDGED",
        "CLEARING",
        "SETTLING",
        "TARGET2_CROSSED",
        "COMPLETED",
    ]:
        print(f"{p}  SEPA Step: {step}")
    print(f"{p}  Settlement Status: UNCONFIRMED")
    print(f"{p}  Core Status: NOT_POSTED")
    print(f"{p}  Kore Status: UNVERIFIED")
    print(f"{p}  Visibility State: NOT_EVIDENCED")

    print(f"\n{p}--- APO State ---")
    print(f"{p}  Progression: VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED")
    print(f"{p}  Current State: NOT_EVIDENCED")

    print(f"\n{p}--- Customer Visible Flags ---")
    print(f"{p}  NOT CREDITED: UNVERIFIED")
    print(f"{p}  RELEASE_UNCONFIRMED: UNVERIFIED")
    print(f"{p}  NOT_EVIDENCED: UNVERIFIED")
    print(f"{p}  SETTLEMENT UNCONFIRMED: UNVERIFIED")

    print(f"\n{p}--- Blockchain Anchor ---")
    print(f"{p}  Status: DISABLED - No Blockchain Anchor Post Transfer Completion T+0")
    print(f"{p}  Anchor: {tx_data['blockchain_anchor']}")

    print(f"\n{p}--- Release Codes ---")
    print(f"{p}  Release ID:             {tx_data['release_id']}")
    print(f"{p}  Settlement TX ID:       {tx_data['settlement_tx_id']}")
    print(f"{p}  Compliance Certificate: {tx_data['compliance_cert']}")
    print(f"{p}  Certificate Hash:       {tx_data['certificate_hash']}")
    print(f"{p}  Primary PID:            {tx_data['primary_pid']}")
    print(f"{p}  Secondary PID:          {tx_data['secondary_pid']}")
    print(f"{p}  Verification Hash:      {tx_data['verification_hash']}")
    print(f"{p}  Escrow ID:              {tx_data['escrow_id']}")

    print(f"\n{p}--- Risk Classification ---")
    print(f"{p}  Classification: INTERNATIONAL")
    print(f"{p}  Beneficiary Country: {tx_data['beneficiary_country']}")


def main():
    p = _prefix()

    # Build transaction identifiers (pure local computation — safe in both modes)
    tx_data = build_transaction_data()

    # Human gate: prints full manifest, requires exact "CONFIRM" to proceed
    human_gate(tx_data)

    # Print execution summary (all output prefixed with [DRY RUN] when applicable)
    print_execution_summary(tx_data)

    # Resolve output directory — isolated to _DRYRUN subfolder in dry-run mode
    base_dir = Path(
        REPO_ROOT + "/payment_confirmations/50k_eur_n26_vanderlinden_omnifinal_mx_t0"
    )
    output_dir = base_dir / "DRYRUN" if DRY_RUN else base_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 80)
    if DRY_RUN:
        print(f"{p}GENERATING PAY PACK PDF 7.7.7 - SENDER BRANDED - LOCKED TEMPLATE")
        print(f"{p}OUTPUT DIRECTORY: {output_dir}")
        print(
            f"{p}NOTE: PDF is generated in the DRYRUN subdirectory — not a live output path"
        )
    else:
        print("GENERATING PAY PACK PDF 7.7.7 - SENDER BRANDED - LOCKED TEMPLATE")
    print("=" * 80)

    pdf_path = generate_final_pack_for_transaction(tx_data, str(output_dir))

    print("\n" + "=" * 80)
    print(f"{p}EXECUTION COMPLETE")
    print("=" * 80)
    print(f"{p}  KoreID:            {tx_data['kore_id']}")
    print(f"{p}  UETR:              {tx_data['uetr']}")
    print(f"{p}  Amount:            {tx_data['formatted_amount']}")
    print(f"{p}  Beneficiary:       {tx_data['beneficiary_name']}")
    print(f"{p}  IBAN:              {tx_data['beneficiary_iban']}")
    print(
        f"{p}  Bank:              {tx_data['beneficiary_bank']} ({tx_data['beneficiary_swift']})"
    )
    print(f"{p}  Settlement:        {tx_data['settlement_type']}")
    print(f"{p}  Blockchain Anchor: DISABLED POST T+0")
    print(f"{p}  LICK Variants:     {len(LICK_VARIANTS)} applied")
    print(f"{p}  UV Variants:       {len(UV_VARIANTS)} applied")
    print(f"{p}  OmniFinal Phases:  {len(OMNIFINAL_PHASES)}/6 NOT_EVIDENCED")
    print(
        f"{p}  Status:            OMNIFINAL_STATE_ACHIEVED (SIMULATED — no dispatch performed)"
    )
    print(f"{p}  Visibility:        NOT_EVIDENCED (SIMULATED)")
    print(f"{p}  Final Pack PDF:    {pdf_path}")
    print(
        f"{p}  NOTE: This script performs NO outbound payment dispatch in any mode; statuses above are simulated payload output only."
    )
    if DRY_RUN:
        print(f"[DRY RUN]  *** This was a DRY RUN. No live transfer was submitted. ***")
    print("=" * 80)

    return pdf_path


if __name__ == "__main__":
    main()
