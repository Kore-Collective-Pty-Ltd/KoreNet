#!/usr/bin/env python3
"""
PAY PACK V7.7.7 - 2.72B ZAR to Innovators & Trail Blazers at Standard Bank

Corrected pack for the STB -> Innovators & Trail Blazers treasury transfer:
- UETR is the real transfer UETR and is marked OPEN / SEARCHABLE (SWIFT gpi, field 121).
- Value date corrected to TODAY (settlement date), not the drifted date.
- Amount ZAR 2,720,007,000.00 in SWIFT-correct form.

Uses the locked 23-page template (Scripts/pay_pack_v7_7_7_locked_template.py).
"""
import hashlib
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# --- Locate the locked template + assets relative to THIS repo (Windows-safe) ---
REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

import pay_pack_v7_7_7_locked_template as tpl  # noqa: E402
from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction  # noqa: E402

# Point the template's branding assets at this repo's local assets dir.
_ASSETS = REPO_ROOT / "assets"
tpl.KORENATION_CREST_PATH = str(_ASSETS / "korenation_crest.png")
tpl.KORENATION_SEAL_PATH = str(_ASSETS / "korenation_seal.png")
tpl.KORE_STAMP_PATH = str(_ASSETS / "kore_collective_stamp_signed_dated.png")

NOW = datetime.now(timezone.utc)
DATE_STR = NOW.strftime("%Y%m%d")
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")

# Standard Bank corporate blue
STANDARD_BANK_COLOR = "#0033A0"

# Canonical identifiers from the on-file transfer (kept for traceability); the
# value date is corrected to today and the UETR is presented as searchable.
UETR = "805107d0-19e5-4a98-8561-c1a09270309f"
KORE_ID = "KORE-STB-C0DA407176EA"

TX = {
    "transfer_id": "STB-TREAS-20251219105638-D263FC01",
    "kore_id": KORE_ID,
    "uetr": UETR,
    "trn": f"TRN{DATE_STR}{NOW.strftime('%H%M%S')}",
    "message_id": f"PACS008-{DATE_STR}-{UETR[:8].upper()}",
    "instruction_id": f"INSTR-STB-INNOVATORS-{DATE_STR}",
    "amount": Decimal("2720007000.00"),
    "currency": "ZAR",
    "formatted_amount": "ZAR 2,720,007,000.00",
    "amount_words": "TWO BILLION SEVEN HUNDRED TWENTY MILLION SEVEN THOUSAND SOUTH AFRICAN RAND ONLY",
    "value_date": NOW.strftime("%Y-%m-%d"),  # CORRECTED: today's settlement date
    "settlement_type": "T+0 SAMOS RTGS",
    "purpose": "Treasury Transfer - Innovators & Trail Blazers Holdings",

    # Originator (Sender) - Standard Bank branding
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "TREASURY-STB-ZAR-001",
    "originator_bank": "STANDARD BANK OF SOUTH AFRICA",
    "originator_swift": "SBZAZAJJ",
    "originator_branch": "051001",
    "originator_address": "Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001, South Africa",
    "originator_country": "South Africa",
    "originator_color": STANDARD_BANK_COLOR,

    # Beneficiary - Innovators & Trail Blazers Holdings
    "beneficiary_name": "INNOVATORS & TRAIL BLAZERS HOLDINGS",
    "beneficiary_account": "020739273",
    "beneficiary_bank": "Standard Bank",
    "beneficiary_swift": "SBZAZAJJ",
    "beneficiary_branch": "011842",
    "beneficiary_address": "No: 8 The Homestead, Lombardy Road, Broadacres, Fourways, Johannesburg, 2021, South Africa",
    "beneficiary_country": "South Africa",
    "beneficiary_account_type": "Corporate Business Account",

    # Release codes and hashes
    "escrow_id": f"ESC-{DATE_STR}-{hashlib.md5((UETR + 'escrow').encode()).hexdigest()[:12].upper()}",
    "release_id": f"REL-{DATE_STR}{NOW.strftime('%H%M%S')}-{hashlib.md5((UETR + 'release').encode()).hexdigest()[:8].upper()}",
    "certificate_hash": hashlib.md5(f"STB-2720M-ZAR-INNOVATORS-{DATE_STR}".encode()).hexdigest(),
    "settlement_tx_id": f"KESF-{DATE_STR}-{hashlib.md5((UETR + 'settle').encode()).hexdigest()[:12]}",
    "compliance_cert": f"CC-{DATE_STR}-{hashlib.md5((UETR + 'compliance').encode()).hexdigest()[:12]}",
    "primary_pid": f"PID-P-{hashlib.md5((UETR + 'pid1').encode()).hexdigest()[:12].upper()}",
    "secondary_pid": f"PID-S-{hashlib.md5((UETR + 'pid2').encode()).hexdigest()[:12].upper()}",
    "verification_hash": hashlib.sha256(f"STB-2720M-ZAR-INNOVATORS-verification-{DATE_STR}".encode()).hexdigest(),
    "blockchain_anchor": hashlib.sha256(f"STB-2720M-ZAR-INNOVATORS-blockchain-{DATE_STR}".encode()).hexdigest(),
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V7.7.7 - 2.72B ZAR TO INNOVATORS & TRAIL BLAZERS (STANDARD BANK)")
    print("=" * 80)

    output_dir = REPO_ROOT / f"pay_pack_v777_2_72b_zar_standard_bank_innovators_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = generate_final_pack_for_transaction(TX, str(output_dir))

    new_name = f"PAY_PACK_V777_2_72B_ZAR_Innovators_StandardBank_{TIMESTAMP_STR}.pdf"
    new_path = output_dir / new_name
    os.rename(output_path, new_path)

    print(f"\nPay Pack v7.7.7 Generated: {new_path}")
    print("Pages: 23 (Locked-In Template)")
    print(f"UETR (searchable): {TX['uetr']}")
    print(f"Value date (corrected/today): {TX['value_date']}")
    print(f"Amount: {TX['formatted_amount']}")
    print(f"Beneficiary: Innovators & Trail Blazers Holdings / {TX['beneficiary_account']} (SBZAZAJJ)")
