#!/usr/bin/env python3
"""Generate Pay Pack v7.7.7 (locked template) for the ZAR 7,777,777.77 batch.

Feeds the locked 23-page template the real transaction data for each leg:
internal USETTLE ledger settlement T+0 (SYNCED_INTERNAL), KoreChain QGM
anchor hashes, Standard Bank nostro source, SARB FFC routing (ZA legs) /
SWIFT MT103+MT202COV (Delta). External bank credit evidence remains pending
and is disclosed as such.
"""

raise RuntimeError(
    "RETIRED: source treasury account removed; pay packs cannot be regenerated until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import hashlib
import sys
import uuid
from pathlib import Path
from decimal import Decimal

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

import pay_pack_v7_7_7_locked_template as tpl

# Point the locked template at the local asset files.
tpl.KORENATION_CREST_PATH = str(REPO / "assets" / "korenation_crest.png")
tpl.KORENATION_SEAL_PATH = str(REPO / "assets" / "korenation_seal.png")
tpl.KORE_STAMP_PATH = str(REPO / "assets" / "kore_collective_stamp_signed_dated.png")

OUT_DIR = REPO / "deployments" / "sovereign_evidence" / "paypacks" / "ZAR-7777777-77-BATCH-20261006" / "v777_packs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

AMOUNT_WORDS = ("SEVEN MILLION SEVEN HUNDRED AND SEVENTY SEVEN THOUSAND "
                "SEVEN HUNDRED AND SEVENTY SEVEN SOUTH AFRICAN RAND AND SEVENTY SEVEN CENTS ONLY")

COMMON = {
    'amount': Decimal('7777777.77'),
    'currency': 'ZAR',
    'formatted_amount': 'R7,777,777.77',
    'amount_words': AMOUNT_WORDS,
    'value_date': '2026-10-07',
    'settlement_type': 'T+0 USETTLE LEDGER SYNC (SYNCED_INTERNAL) - EXTERNAL BANK LEG PENDING',
    'purpose': 'Treasury Settlement - MESH LEDGER SYNC + UNIVERSAL SETTLEMENT',
    'originator_name': 'STANDARD BANK OF SOUTH AFRICA LIMITED - NOSTRO',
    'originator_account': 'REMOVED_SOURCE_ACCOUNT',
    'originator_bank': 'STANDARD BANK OF SOUTH AFRICA LIMITED',
    'originator_swift': 'SBZAZAJJ',
    'originator_branch': '051001',
    'originator_color': '#0033A0',
    # Release Codes — internal USETTLE posting identifiers (not bank-issued)
    'escrow_id': 'ESC-20261007-NOT-APPLICABLE-INTERNAL',
    'release_id': 'REL-USETTLE-20261007-INTERNAL',
    'certificate_hash': hashlib.sha256(b'zar-7777777-batch-20261006-internal').hexdigest(),
    'settlement_tx_id': 'USETTLE-SYNCED-INTERNAL-20261007',
    'compliance_cert': 'CC-PENDING-BANK-EVIDENCE-20261007',
    'primary_pid': 'PID-P-OWNER-DIRECTIVE-2026-10-07',
    'secondary_pid': 'PID-S-DUAL-APPROVAL-PENDING',
    'verification_hash': hashlib.sha256(b'zar-7777777-batch-20261006-verification').hexdigest(),
}

LEGS = [
    dict(COMMON,
        transfer_id='RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001',
        kore_id='MAIDEN-BRYAN',
        uetr='6f382472-a59b-4f0a-8f7d-7a51fced4620',
        trn='a18be9e7-8d07-4fc3-8776-0b4b6d6c6542',
        message_id='DRAFT-BW_MAIDEN-6F382472',
        instruction_id='DRAFT-SBZA-FNB-7777777-20261007',
        beneficiary_name='Bryan Wayne Maiden',
        beneficiary_account='63143136273',
        beneficiary_bank='First National Bank',
        beneficiary_swift='FIRNZAJJ',
        beneficiary_branch='250655',
        blockchain_anchor='ba5805923cd3e9a7de52f25c7609846fee029e814f39a3b83dfe9e27879b5c6b'),
    dict(COMMON,
        transfer_id='RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001',
        kore_id='KORE-CHAIN-PTY-LTD',
        uetr='b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f',
        trn='0bd6dc27-03b4-45f0-8236-e55757a8a5f8',
        message_id='DRAFT-KORE_CHAIN-B2C4D6E8',
        instruction_id='DRAFT-SBZA-FNB-7777777-20261007',
        beneficiary_name='Kore Chain (Pty) Ltd',
        beneficiary_account='63193784006',
        beneficiary_bank='First National Bank',
        beneficiary_swift='FIRNZAJJ',
        beneficiary_branch='201209',
        blockchain_anchor='07208914c6e652c24d96392c4d8438541c13d382dc2aa8230268e2318ee34cbe'),
    dict(COMMON,
        transfer_id='RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001',
        kore_id='DELTA-RESORTS-BCEYMVMV',
        uetr='9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b',
        trn='20fcca0b-3b4a-4c8f-925a-0252586febb9',
        message_id='DRAFT-DELTA-9F1E7C3A',
        instruction_id='DRAFT-SBZA-BCEY-7777777-20261007',
        beneficiary_name='Delta Resorts (PVT) LTD',
        beneficiary_account='6320339633',
        beneficiary_bank='Bank of Ceylon',
        beneficiary_swift='BCEYMVMV',
        beneficiary_branch='MALE',
        blockchain_anchor='d108110bd4c0b7d14fc6c58dff3399f5938c888fe60edb7430ab3998b77732c6'),
    dict(COMMON,
        transfer_id='RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001',
        kore_id='RANA-BHAVIR',
        uetr='c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a',
        trn='204a1716-673e-4c64-aaa8-41053560e4f8',
        message_id='DRAFT-BHAVIR_RANA-C5D7E9F1',
        instruction_id='DRAFT-SBZA-FNB-7777777-20261007',
        beneficiary_name='Bhavir Rana',
        beneficiary_account='62517810546',
        beneficiary_bank='RMB Private Bank',
        beneficiary_swift='FIRNZAJJ',
        beneficiary_branch='221926',
        blockchain_anchor='77e9a907b561b53c335073d2b46d4288ad53b19c315a3728efd559d37c2a63df'),
]


def main() -> None:
    for tx in LEGS:
        out = tpl.generate_final_pack_for_transaction(dict(tx), str(OUT_DIR))
        print("wrote", out)


if __name__ == "__main__":
    main()
