#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import sys
import uuid
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction


def main() -> int:
    runbook = "RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601"
    correlation_id = "21e4bea6-f391-454e-9568-45d71166e397"
    seed = f"{runbook}|{correlation_id}".encode("utf-8")
    digest = hashlib.sha256(seed).hexdigest()

    tx = {
        "transfer_id": "LBT-20260601-29900000",
        "kore_id": f"KORE-TXN-{digest[:8].upper()}-{digest[8:12].upper()}",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{runbook}:{correlation_id}")),
        "trn": "OD5Z3XWTW4P",
        "message_id": f"PACS008-20260601-{digest[12:20].upper()}",
        "instruction_id": "INSTR-FNB-FNB-20260601-299M",
        "amount": Decimal("29900000.00"),
        "currency": "ZAR",
        "formatted_amount": "R29,900,000.00",
        "amount_words": "TWENTY NINE MILLION NINE HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY",
        "value_date": "2026-06-01",
        "settlement_type": "T+0 LOCAL BOOK TRANSFER",
        "purpose": "Fuel Investment",
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": "62792142095",
        "originator_bank": "First National Bank",
        "originator_swift": "FIRNZAJJ",
        "originator_branch": "250655",
        "originator_color": "#003087",
        "beneficiary_name": "ENLOPROX (PTY) LTD",
        "beneficiary_account": "62791811998",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "220629",
        "beneficiary_country": "South Africa",
        "escrow_id": f"ESC-20260601-{digest[20:32].upper()}",
        "release_id": f"REL-20260601-{digest[32:40].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": f"KESF-20260601-{digest[40:52]}",
        "compliance_cert": f"CC-20260601-{digest[52:64]}",
        "primary_pid": f"PID-P-{digest[0:12].upper()}",
        "secondary_pid": f"PID-S-{digest[12:24].upper()}",
        "verification_hash": hashlib.sha256(f"{runbook}|verify".encode("utf-8")).hexdigest(),
        "blockchain_anchor": hashlib.sha256(f"{runbook}|anchor".encode("utf-8")).hexdigest(),
    }

    out_dir = Path("artifacts/pay_pack_v7_7_7/29_9m")
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = generate_final_pack_for_transaction(tx, str(out_dir))
    print(pdf_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
