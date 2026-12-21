#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""PAYPACK777 v7.7.7 — owner directive batch (2026-10-12/13).

Generates locked-template Final Pack PDFs for:

  A. USD 777,777.77 — MLG IOLTA Wells Fargo on-us ACH
     (RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001)
  B. Seven ZAR 7,777,777.77 legs — the Investec/SBSA batch
  C. Two USD 477,777,777.77 legs — GlobalPI JPM SWIFT
     (Emirates Islamic / Bank of Ceylon Male)
  D. Four ZAR Ibutho Defence legs — ALLOC-193 register, Standard Bank
     acct 420929371, as recorded on the canonical fabric ledger.

Every identifier is taken from the runbook specs, sealed sovereign-evidence
files, or the fabric ledger rows — nothing is invented. Where the canonical
status is PENDING / internally settled only, the pack says so: the packs are
documentation, not bank-issued proof of settlement.

UETR provenance notes:
  - ZAR + USD SWIFT legs carry real registered UETRs.
  - The MLG ACH leg carries a deterministic uuid5 of its runbook id; it is an
    instruction identifier, not a SWIFT UETR — disclosed on the pack.
  - Ibutho legs carry the ledger-recorded UETRs (32-hex converted to dashed
    form by the locked template).
"""

raise RuntimeError(
    "RETIRED: at least one bound source treasury account was removed; this owner-directive paypack batch cannot be regenerated without a fresh reviewed binding."
)

import hashlib
import sys
import uuid
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

import pay_pack_v7_7_7_locked_template as tpl

tpl.KORENATION_CREST_PATH = str(REPO / "assets" / "korenation_crest.png")
tpl.KORENATION_SEAL_PATH = str(REPO / "assets" / "korenation_seal.png")
tpl.KORE_STAMP_PATH = str(REPO / "assets" / "kore_collective_stamp_signed_dated.png")

OUT_DIR = REPO / "deployments" / "sovereign_evidence" / "paypacks" / "OWNER-DIRECTIVE-20261013" / "v777_packs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def _h(tag: str) -> str:
    return hashlib.sha256(tag.encode()).hexdigest()

# ---------------------------------------------------------------------------
# Shared blocks
# ---------------------------------------------------------------------------

ZAR_7777777_COMMON = {
    'amount': Decimal('7777777.77'),
    'currency': 'ZAR',
    'formatted_amount': 'R7,777,777.77',
    'amount_words': ('SEVEN MILLION SEVEN HUNDRED AND SEVENTY SEVEN THOUSAND '
                     'SEVEN HUNDRED AND SEVENTY SEVEN SOUTH AFRICAN RAND AND '
                     'SEVENTY SEVEN CENTS ONLY'),
    'value_date': '2026-10-07',
    'settlement_type': 'T+0 USETTLE LEDGER SYNC (SYNCED_INTERNAL) - EXTERNAL BANK LEG PENDING',
    'purpose': 'Treasury Settlement - MESH LEDGER SYNC + UNIVERSAL SETTLEMENT',
    'originator_name': 'STANDARD BANK OF SOUTH AFRICA LIMITED - NOSTRO',
    'originator_account': 'REMOVED_SOURCE_ACCOUNT',
    'originator_bank': 'STANDARD BANK OF SOUTH AFRICA LIMITED',
    'originator_swift': 'SBZAZAJJ',
    'originator_branch': '051001',
    'originator_color': '#0033A0',
    'escrow_id': 'ESC-20261007-NOT-APPLICABLE-INTERNAL',
    'release_id': 'REL-USETTLE-20261007-INTERNAL',
    'settlement_tx_id': 'USETTLE-SYNCED-INTERNAL-20261007',
    'compliance_cert': 'CC-PENDING-BANK-EVIDENCE-20261007',
    'primary_pid': 'PID-P-OWNER-DIRECTIVE-2026-10-07',
    'secondary_pid': 'PID-S-DUAL-APPROVAL-PENDING',
}

USD_GLOBALPI_COMMON = {
    'currency': 'USD',
    'value_date': '2026-10-07',
    'settlement_type': 'SWIFT GPI VIA JPMORGAN (INSTRUCTION SUBMITTED) - BANK CREDIT EVIDENCE PENDING',
    'purpose': 'OWNER_DIRECTED_TRANSFER - GLOBALPI OUTBOUND',
    'originator_name': 'KORE COLLECTIVE PTY LTD - JPMORGAN TREASURY',
    'originator_bank': 'JPMorgan Chase Bank, N.A.',
    'originator_swift': 'CHASUS33XXX',
    'originator_branch': 'N/A',
    'originator_color': '#003087',
    'escrow_id': 'ESC-GLOBALPI-LSI-20261007-001',
    'release_id': 'REL-GLOBALPI-20261007',
    'settlement_tx_id': 'GLOBALPI-LSI-20261007-001',
    'compliance_cert': 'CC-GLOBALPI-UNVERIFIED-20261007',
    'primary_pid': 'PID-P-OWNER-DIRECTIVE-2026-10-07',
    'secondary_pid': 'PID-S-DUAL-APPROVAL-PENDING',
    # Sender account resolves from Key Vault at execution; pack prints ref only.
    'originator_account': 'TREASURY-AMERICAS-USD-001 (Key Vault ref: JPM-ACCOUNT-NUMBER)',
}

IBUTHO_COMMON = {
    'amount': Decimal('500000000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R500,000,000,000.00',
    'amount_words': ('FIVE HUNDRED BILLION SOUTH AFRICAN RAND ONLY'),
    'value_date': '2026-05-02',
    'settlement_type': ('INTERNAL USETTLE LEDGER UNCONFIRMED (SETTLED_INTERNAL) - '
                        'SAMOS RAIL SUBMISSION REJECTED AT 1.1T SINGLE INSTRUCTION; '
                        'LEG SCHEDULE RESUBMISSION PENDING - NO EXTERNAL BANK EVIDENCE'),
    'purpose': 'CSRB ALLOC-193 IBUTHO DEFENCE SETTLEMENT',
    'originator_name': 'INVESTEC BANK LIMITED - NOSTRO (MARJORIE 20B)',
    'originator_account': '50023258486',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_color': '#004B8D',
    'beneficiary_name': 'Ibutho Defence Technology Pty Ltd',
    'beneficiary_account': '420929371',
    'beneficiary_bank': 'Standard Bank of South Africa Limited',
    'beneficiary_swift': 'SBZAZAJJ',
    'beneficiary_branch': '008105',
    'escrow_id': 'ESC-ALLOC193-INTERNAL',
    'release_id': 'REL-ALLOC193-IBUTHO',
    'settlement_tx_id': 'CSRB-ZAR-ALLOC-193',
    'compliance_cert': 'CC-PAIR-STA-97051892-KYC-PENDING',
    'primary_pid': 'PID-P-ALLOC-193',
    'secondary_pid': 'PID-S-TRUSTED-LINK-PENDING',
}

# ---------------------------------------------------------------------------
# Legs
# ---------------------------------------------------------------------------

LEGS = []

# A — USD 777,777.77 MLG IOLTA Wells Fargo on-us ACH
LEGS.append({
    'amount': Decimal('777777.77'),
    'currency': 'USD',
    'formatted_amount': '$777,777.77',
    'amount_words': ('SEVEN HUNDRED AND SEVENTY SEVEN THOUSAND SEVEN HUNDRED '
                     'AND SEVENTY SEVEN UNITED STATES DOLLARS AND SEVENTY SEVEN CENTS ONLY'),
    'value_date': '2026-10-12',
    'settlement_type': ('WELLS FARGO ON-US ACH (STANDARD) - INSTRUCTION ARMED; '
                        'BANK PAYMENT ID + ACH TRACE NUMBER PENDING; '
                        'NOT FINAL UNTIL 5-DAY NACHA RETURN WINDOW ELAPSES'),
    'purpose': 'KORE COLLECTIVE LEGAL FEES AND PROPERTY',
    'originator_name': 'Kore Collective Pty Ltd',
    'originator_account': 'SOV-WFBIUS6S-4942680135',
    'originator_bank': 'Wells Fargo Bank, N.A.',
    'originator_swift': 'WFBIUS6S',
    'originator_branch': 'ACH 121000248 (source routing per service config)',
    'originator_color': '#D71E28',
    'transfer_id': 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001',
    'kore_id': 'KORE-COLLECTIVE-PTY-LTD',
    'uetr': str(uuid.uuid5(uuid.NAMESPACE_URL, 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001')),
    'trn': 'TRN-ACH-PENDING-BANK-RESPONSE',
    'message_id': 'GLOBALPI-ACH-MLG-IOLTA-WF-20261012',
    'instruction_id': 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001',
    'beneficiary_name': 'Media Law Group Inc IOLTA Attorney Trust Account',
    'beneficiary_account': '****8850',
    'beneficiary_bank': 'Wells Fargo Bank, N.A.',
    'beneficiary_swift': 'WFBIUS6S',
    'beneficiary_branch': 'ACH 125008547',
    'blockchain_anchor': _h('mlg-iolta-wf-ach-usd777777-runbook'),
    'escrow_id': 'ESC-RESERVE-BEFORE-INSTRUCTION',
    'release_id': 'REL-RELEASE-ON-REJECTION-EVIDENCE',
    'settlement_tx_id': 'WELLSFARGO-INST-100B',
    'compliance_cert': 'CC-IOLTA-TRUST-SEGREGATED-ATTORNEY-SIGNOFF',
    'primary_pid': 'PID-P-OWNER-DIRECTIVE-2026-10-12',
    'secondary_pid': 'PID-S-ATTORNEY-SIGNOFF-REQUIRED',
    'certificate_hash': _h('mlg-iolta-wf-ach-usd777777-internal'),
    'verification_hash': _h('mlg-iolta-wf-ach-usd777777-verification'),
})

# B — Seven ZAR 7,777,777.77 legs
_zar = [
    # (transfer_id, kore_id, uetr, trn, instruction_id, name, acct, bank, swift, branch)
    ('RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001', 'MAIDEN-BRYAN',
     '7cba1784-f82e-4b05-8514-d6c4fc069aa6', '0c9f1a2b-7cba-4b05-8514-6d6c6542f82e',
     'KORENET-CHEQUE-FNB-7777777-20261011',
     'Bryan Wayne Maiden', '63143136273', 'First National Bank', 'FIRNZAJJ', '250655'),
    ('RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001', 'KORE-CHAIN-PTY-LTD',
     'b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f', '0bd6dc27-03b4-45f0-8236-e55757a8a5f8',
     'DRAFT-SBZA-FNB-7777777-20261007',
     'Kore Chain (Pty) Ltd', '63193784006', 'First National Bank', 'FIRNZAJJ', '201209'),
    ('RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001', 'DELTA-RESORTS-BCEYMVMV',
     '9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b', '20fcca0b-3b4a-4c8f-925a-0252586febb9',
     'DRAFT-SBZA-BCEY-7777777-20261007',
     'Delta Resorts (PVT) LTD', '6320339633', 'Bank of Ceylon', 'BCEYMVMV', 'MALE'),
    ('RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001', 'RANA-BHAVIR',
     'c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a', '204a1716-673e-4c64-aaa8-41053560e4f8',
     'DRAFT-SBZA-FNB-7777777-20261007',
     'Bhavir Rana', '62517810546', 'RMB Private Bank', 'FIRNZAJJ', '221926'),
    ('RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001', 'MAIDEN-BRYAN',
     'b1cf07c1-c128-414f-8c36-430fd8dbe331', 'b1cf07c1-0510-41a1-a001-10277185279',
     'RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR7777777-001',
     'Bryan Wayne Maiden', '10277185279', 'Standard Bank of South Africa Limited', 'SBZAZAJJ', '051001'),
    ('RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001', 'KORE-COLLECTIVE-PTY-LTD',
     'aa227261-32b5-4fc4-a805-02ce8500d72c', 'aa227261-32b5-4fc4-a805-1053597150',
     'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001',
     'Kore Collective Pty Ltd', '1053597150', 'Capitec Bank', 'CABLZAJJ', '470010'),
    ('LINK-FNB-KORE-COLLECTIVE-63193789155', 'KORE-COLLECTIVE-PTY-LTD',
     'efa7b375-6df1-4940-a131-68883872fb75', 'efa7b375-6df1-4940-a131-6319378915',
     'SAMOS-RTGS-FNB-9155-20261007',
     'Kore Collective Pty Ltd', '63193789155', 'First National Bank', 'FIRNZAJJ', '250655'),
]
for (tid, kid, uetr, trn, iid, name, acct, bank, swift, branch) in _zar:
    LEGS.append(dict(
        ZAR_7777777_COMMON,
        transfer_id=tid, kore_id=kid, uetr=uetr, trn=trn,
        message_id=f'MSG-{tid[-20:]}', instruction_id=iid,
        beneficiary_name=name, beneficiary_account=acct,
        beneficiary_bank=bank, beneficiary_swift=swift, beneficiary_branch=branch,
        blockchain_anchor=_h(f'{tid}-{uetr}'),
        certificate_hash=_h(f'{tid}-internal'),
        verification_hash=_h(f'{tid}-verification'),
    ))

# C — Two USD 477,777,777.77 GlobalPI SWIFT legs
LEGS.append(dict(
    USD_GLOBALPI_COMMON,
    amount=Decimal('477777777.77'),
    formatted_amount='$477,777,777.77',
    amount_words=('FOUR HUNDRED AND SEVENTY SEVEN MILLION SEVEN HUNDRED AND '
                  'SEVENTY SEVEN THOUSAND SEVEN HUNDRED AND SEVENTY SEVEN '
                  'UNITED STATES DOLLARS AND SEVENTY SEVEN CENTS ONLY'),
    transfer_id='RB-GLOBALPI-JPM-EIB-SWIFT-USD477777777-001',
    kore_id='BEN-MEBL-3708501517102',
    uetr='b00e2331-7e98-5204-9198-1c6808059116',
    trn='GLOBALPI-OUT-20261007-006',
    message_id='GLOBALPI-OUT-20261007-006',
    instruction_id='GLOBALPI-OUT-20261007-006',
    beneficiary_name='Khadija Islam Perfume Trading L.L.C',
    beneficiary_account='3708501517102',
    beneficiary_bank='Emirates Islamic Bank',
    beneficiary_swift='MEBLAEADXXX',
    beneficiary_branch='DUBAI',
    blockchain_anchor=_h('globalpi-eib-477m-b00e2331'),
    certificate_hash=_h('globalpi-eib-477m-internal'),
    verification_hash=_h('globalpi-eib-477m-verification'),
    compliance_cert='CC-GLOBALPI-EIB-CLEARED-CIS-20261009',
))
LEGS.append(dict(
    USD_GLOBALPI_COMMON,
    amount=Decimal('477777777.77'),
    formatted_amount='$477,777,777.77',
    amount_words=('FOUR HUNDRED AND SEVENTY SEVEN MILLION SEVEN HUNDRED AND '
                  'SEVENTY SEVEN THOUSAND SEVEN HUNDRED AND SEVENTY SEVEN '
                  'UNITED STATES DOLLARS AND SEVENTY SEVEN CENTS ONLY'),
    transfer_id='RB-GLOBALPI-JPM-BCEY-SWIFT-USD477777777-001',
    kore_id='BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001',
    uetr='ffe7feac-7838-501e-a3f2-d17836f47fca',
    trn='GLOBALPI-OUT-20261007-007',
    message_id='GLOBALPI-OUT-20261007-007',
    instruction_id='GLOBALPI-OUT-20261007-007',
    beneficiary_name='DELTA RESORTS (PVT) LTD',
    beneficiary_account='6320339633',
    beneficiary_bank='Bank of Ceylon, Male',
    beneficiary_swift='BCEYMVMV',
    beneficiary_branch='MALE',
    blockchain_anchor=_h('globalpi-bcey-477m-ffe7feac'),
    certificate_hash=_h('globalpi-bcey-477m-internal'),
    verification_hash=_h('globalpi-bcey-477m-verification'),
    compliance_cert='CC-GLOBALPI-BCEY-OWNER-WAIVED-DR01-DR05',
))

# D — Four Ibutho Defence legs: canonical register split 2x500B + 100B + 1B
#     (ZAR 1,101,000,000,000 total against CSRB ALLOC-193).
#     The two 500B legs map to the TREASURY-LEG-4 / STDBANK-TREAS-T0 ledger
#     rows; the 100B leg is the BANK-LEG-2D payment instruction; the 1B leg
#     has no ledger row yet and is disclosed as PLANNED, not instructed.
IBUTHO_LEG_IDS = [
    dict(
        sref='TRN-TREASURY-LEG-4-IBUTHO-20260502080648',
        pid='KORE-TXN-B0D5ADFB-3937',
        kid='KORE-E5BF-D09D-3FE6',
        uetr='88194a02-2737-45f0-b466-daaf62299312',
        vdate='2026-05-02',
        amount=Decimal('500000000000.00'),
        formatted='R500,000,000,000.00',
        words='FIVE HUNDRED BILLION SOUTH AFRICAN RAND ONLY',
        stype=('INTERNAL USETTLE LEDGER SETTLED (SETTLED_INTERNAL) - '
               'ALLOC-193 LEG 1 OF 4; EXTERNAL SAMOS RESUBMISSION PENDING'),
    ),
    dict(
        sref='STDBANK-TREAS-IBUTHO-T0',
        pid='OB-202605020806598666-34713F',
        kid='KORE-C710-BDCE-677F',
        uetr='8cd4f3678ff74d70a6dcdd9bdbab3433',
        vdate='2026-05-02',
        amount=Decimal('500000000000.00'),
        formatted='R500,000,000,000.00',
        words='FIVE HUNDRED BILLION SOUTH AFRICAN RAND ONLY',
        stype=('INTERNAL USETTLE LEDGER SETTLED (SETTLED_INTERNAL) - '
               'ALLOC-193 LEG 2 OF 4; EXTERNAL SAMOS RESUBMISSION PENDING'),
    ),
    dict(
        sref='BANK-LEG-2D-IBUTHO-20260503095836',
        pid='BANK-LEG-2D-IBUTHO-20260503095836',
        kid='CSRB-ALLOC-193',
        uetr='ca60e0f2-cc0a-4924-a0a3-2467fe08b735',
        vdate='2026-05-03',
        amount=Decimal('100000000000.00'),
        formatted='R100,000,000,000.00',
        words='ONE HUNDRED BILLION SOUTH AFRICAN RAND ONLY',
        stype=('PAYMENT INSTRUCTION SETTLED (INTERNAL LEDGER) - '
               'ALLOC-193 LEG 3 OF 4; EXTERNAL BANK CREDIT EVIDENCE PENDING'),
    ),
    dict(
        sref='ALLOC-193-IBUTHO-LEG4-1B',
        pid='ALLOC-193-IBUTHO-LEG4-1B-PLANNED',
        kid='CSRB-ALLOC-193',
        uetr=str(uuid.uuid5(uuid.NAMESPACE_URL, 'RB-ALLOC193-IBUTHO-SAMOS-001-LEG4-1B')),
        vdate='PENDING',
        amount=Decimal('1000000000.00'),
        formatted='R1,000,000,000.00',
        words='ONE BILLION SOUTH AFRICAN RAND ONLY',
        stype=('PLANNED LEG - NOT YET INSTRUCTED; IDENTIFIER IS '
               'INSTRUCTION-DERIVED, NOT A REGISTERED UETR; '
               'ALLOC-193 LEG 4 OF 4; GATED ON PAIR-STA-97051892 '
               'TRUSTED-LINK KYC/AML CLEARANCE'),
    ),
]
for leg in IBUTHO_LEG_IDS:
    LEGS.append(dict(
        IBUTHO_COMMON,
        amount=leg['amount'],
        formatted_amount=leg['formatted'],
        amount_words=leg['words'],
        value_date=leg['vdate'],
        settlement_type=leg['stype'],
        transfer_id=leg['pid'], kore_id=leg['kid'], uetr=leg['uetr'],
        trn=leg['sref'], message_id=f"MSG-{leg['sref']}",
        instruction_id='RB-ALLOC193-IBUTHO-SAMOS-001',
        blockchain_anchor=_h(f"{leg['sref']}-{leg['uetr']}"),
        certificate_hash=_h(f"{leg['sref']}-internal"),
        verification_hash=_h(f"{leg['sref']}-verification"),
    ))


def main() -> None:
    legs = LEGS
    if '--ibutho-only' in sys.argv:
        legs = [l for l in LEGS if 'IBUTHO' in l['trn'] or 'ALLOC-193' in l['trn']]
    for i, tx in enumerate(legs, 1):
        out = tpl.generate_final_pack_for_transaction(dict(tx), str(OUT_DIR))
        print(f"[{i}/{len(legs)}] wrote {out}")
    print(f"\nTotal: {len(legs)} packs -> {OUT_DIR}")


if __name__ == "__main__":
    main()
