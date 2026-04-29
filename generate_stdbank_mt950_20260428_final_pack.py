#!/usr/bin/env python3
"""
STANDARD BANK MT950 — SOVEREIGN TREASURY FINAL PACK PDF
========================================================
Source : docs/deposits/standard_bank/mt950_stdbank_20260428_133145.txt
Account: 05100727463 — Kore Collective Pty Ltd — SOVEREIGN_TREASURY
Date   : 2026-04-28
Amount : ZAR 1,000,000,000,000 (Two Sovereign Ledger Deposits of ZAR 500B each)

Generates the full enhanced final pack PDF including:
  - Enhanced Hi-Res Black Screen Swift Terminal
  - PACS.008 Official Customer Copy with QR Code
  - Origin of Funds & Source of Funds
  - Licensing, Certifications & Validations
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal

# Ensure templates package is importable
_repo_root = Path(__file__).parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from templates.final_pack_pdf_template import FinalPackPdfTemplate

# =============================================================================
# PAYMENT DATA — sourced from MT950-STDBANK-20260428-1092AF65
# =============================================================================

TIMESTAMP   = datetime(2026, 4, 28, 13, 31, 45, tzinfo=timezone.utc)
VALUE_DATE  = "2026-04-28"
CURRENCY    = "ZAR"
AMOUNT_1    = Decimal("500000000000")   # ZAR 500 billion — Institutional Vault Deposit
AMOUNT_2    = Decimal("500000000000")   # ZAR 500 billion — Infinity Vault Deposit
TOTAL_AMT   = AMOUNT_1 + AMOUNT_2       # ZAR 1 trillion total credits

TRN         = "MT950-STDBANK-20260428-1092AF65"
TRN_1       = "STDBANK-TRN-74433AC18E8F"
TRN_2       = "STDBANK-TRN-74433AC18E8F-INF"
KORE_ID     = "KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY"
UETR        = "550f8e4a3b2c1d0e9f7a6b5c4d3e2f10"
UETR_36     = "550f8e4a-3b2c-1d0e-9f7a-6b5c4d3e2f10"
ACCT_ORCH   = "ACCT-ORCH-STDBANK-SOVEREIGN-PERPETUAL"

OUTPUT_DIR  = str(_repo_root / "output" / "final_packs")
Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

# =============================================================================
# ORIGINATOR
# =============================================================================

ORIGINATOR = {
    "account_name":   "Kore Collective Pty Ltd",
    "account_number": "05100727463",
    "sort_code":      "051001",
    "swift_bic":      "SBZAZAJJXXX",
}

# =============================================================================
# BENEFICIARY  (Kore Collective — sovereign account receives the funds)
# =============================================================================

BENEFICIARY = {
    "account_name":    "Kore Collective Pty Ltd — Sovereign Treasury",
    "account_number":  "05100727463",
    "sort_code":       "051001",
    "bank_name":       "Standard Bank of South Africa Limited",
    "swift_bic":       "SBZAZAJJXXX",
    "bank_address":    "5 Simmonds Street, Johannesburg, 2001, South Africa",
}

# =============================================================================
# TRANSACTION
# =============================================================================

TRANSACTION = {
    "amount":            TOTAL_AMT,
    "currency":          CURRENCY,
    "formatted_amount":  "ZAR 1,000,000,000,000.00",
    "amount_words":      "One Trillion South African Rand Only",
    "value_date":        VALUE_DATE,
    "settlement_type":   "T+0 IMMEDIATE SETTLEMENT — SOVEREIGN LEDGER",
    "clearing_system":   "SWIFT GPI / SARB RTGS",
    # Origin / source of funds fields
    "origin_country":    "South Africa",
    "origin_jurisdiction": "Republic of South Africa",
    "fund_origin_type":  "Sovereign Treasury Ledger Deposit",
    "source_of_funds":   "Institutional Vault Sovereign Ledger & Infinity Vault Sovereign Ledger",
    "source_category":   "Sovereign Treasury / Institutional",
}

# =============================================================================
# TRANSACTION LINES (individual legs)
# =============================================================================

TRANSACTION_LINES = [
    {
        "trn":     TRN_1,
        "amount":  "ZAR 500,000,000,000.00",
        "type":    "INSTITUTIONAL VAULT SOVEREIGN LEDGER DEPOSIT",
        "source":  "STDBANK-INSTITUTIONAL-SBSA-ZAR-001",
        "ref":     "Kore Collective Pty Ltd — SOVEREIGN TREASURY DEPOSIT",
    },
    {
        "trn":     TRN_2,
        "amount":  "ZAR 500,000,000,000.00",
        "type":    "INFINITY VAULT SOVEREIGN LEDGER DEPOSIT",
        "source":  "STD-VAULT-202508-006",
        "ref":     "Kore Collective Pty Ltd — INFINITY SOVEREIGN DEPOSIT",
    },
]


def generate():
    print("=" * 70)
    print("STANDARD BANK MT950 — SOVEREIGN TREASURY FINAL PACK PDF")
    print(f"TRN      : {TRN}")
    print(f"AMOUNT   : ZAR 1,000,000,000,000.00 (1 Trillion ZAR)")
    print(f"DATE     : {VALUE_DATE}")
    print("=" * 70)

    template = FinalPackPdfTemplate(
        sender_bank_name      = "Standard Bank of South Africa Limited",
        sender_bank_swift     = "SBZAZAJJXXX",
        sender_treasury_label = "SOVEREIGN TREASURY SERVICES",
        originator            = ORIGINATOR,
        beneficiary           = BENEFICIARY,
        transaction           = TRANSACTION,
        kore_id               = KORE_ID,
        uetr                  = UETR,
        uetr_36               = UETR_36,
        account_orchestrator_id = ACCT_ORCH,
        trn                   = TRN,
        output_dir            = OUTPUT_DIR,
    )

    filename = f"STDBANK_MT950_SOVEREIGN_FINAL_PACK_20260428.pdf"
    pdf_path = template.generate(filename=filename)

    print(f"\n[OK] Final Pack PDF generated:")
    print(f"     {pdf_path}")
    return pdf_path


if __name__ == "__main__":
    generate()
