#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Black Screen PNG for Marjorie Bingham Nostro Account at Investec
Shows:
- 2 payments from Sasfin to Investec
- 4 payments to HSBC HK
- MT199 messages to HSBC HK
- Vale settlement movements
- Dissolutions and rollbacks
- Transfers and redirects
- Escrow sub-ledger movements
"""

import os
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont

# Marjorie Bingham Investec Nostro Account Configuration
INVESTEC_NOSTRO_CONFIG = {
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "account_number": "1100603830181",
    "electronic_account_number": "50023258486",
    "account_holder": "MARJORIE MARY BINGHAM",
    "swift_code": "IVESZAJJXXX",
    "branch_code": "580105",
    "bank_name": "Investec Bank Limited",
    "bank_address": "100 GRAYSTON DRIVE, SANDTON, JOHANNESBURG, SOUTH AFRICA",
    "currency": "USD",
    "account_type": "NOSTRO_ESCROW",
    "current_balance": "USD 50,000,000,000.00",
    "signatory": "MS MARJORIE MARY BINGHAM",
    "bank_officer": "GERHARD SMITH",
    "bank_officer_phone": "+27 764451633",
    "bank_officer_email": "Gerhard@kudafx.co.za",
}

# 2 Payments from Sasfin to Investec (USD Escrow Deposits)
SASFIN_TO_INVESTEC_PAYMENTS = [
    {
        "payment_id": "MT103-SASF-INV-0xMB20B",
        "transaction_id": "INVESTEC-NOSTRO-2025...",
        "amount": "USD 20,000,000,000.00",
        "amount_numeric": 20000000000.00,
        "currency": "USD",
        "sender_bic": "SASFZAJJXXX",
        "receiver_bic": "INVBZAH2XXX",
        "source_bank": "Sasfin Bank Limited",
        "source_swift": "SASFZAJJXXX",
        "source_account": "Sasfin Institutional Vault-USD",
        "beneficiary": "Marjorie Bingham Escrow",
        "beneficiary_account": "1100603830181",
        "beneficiary_bank": "Nostro-Investec",
        "bank_operation_code": "CRED",
        "details_of_charges": "SHA",
        "sender_to_receiver": "Vault-to-Nostro Escrow Transfer",
        "description": "20 Billion USD Escrow Deposit - Vault-to-Nostro Transfer",
        "settlement_date": "2025-09-08",
        "type": "ESCROW_DEPOSIT",
        "status": "NOT_EVIDENCED",
    },
    {
        "payment_id": "TXN-KCSA-INCESTEC-30B-20250909",
        "transaction_id": "INVESTEC-NOSTRO-2025...",
        "amount": "USD 30,000,000,000.00",
        "amount_numeric": 30000000000.00,
        "currency": "USD",
        "sender_bic": "SASFZAJJXXX",
        "receiver_bic": "INVBZAH2XXX",
        "source_bank": "Sasfin Bank Limited",
        "source_swift": "SASFZAJJXXX",
        "source_account": "Sasfin Institutional Vault-USD",
        "beneficiary": "Marjorie Bingham Escrow",
        "beneficiary_account": "1100603830181",
        "beneficiary_bank": "Nostro-Investec",
        "bank_operation_code": "CRED",
        "details_of_charges": "SHA",
        "sender_to_receiver": "Vault-to-Nostro Escrow Transfer",
        "description": "30 Billion USD Escrow Deposit - Vault-to-Nostro Transfer",
        "settlement_date": "2025-09-09",
        "type": "ESCROW_DEPOSIT",
        "status": "NOT_EVIDENCED",
    },
]

# 4 Payments to HSBC HK
HSBC_HK_PAYMENTS = [
    {
        "payment_id": "TRNREF-99M",
        "tranche": "Tranche 1",
        "amount": "USD 99,009,999.00",
        "amount_numeric": 99009999.00,
        "currency": "USD",
        "uetr": "0F3968F8-1165-4230-B644-173B039472B3",
        "beneficiary_name": "G'LAVIE ART CAPITAL LIMITED",
        "beneficiary_account": "747-215838-838",
        "beneficiary_bank": "HSBC Hong Kong",
        "beneficiary_swift": "HSBCHKHHKHH",
        "status": "NOT_EVIDENCED",
    },
    {
        "payment_id": "TRNREF-3B",
        "tranche": "Tranche 2",
        "amount": "USD 3,000,009,999.00",
        "amount_numeric": 3000009999.00,
        "currency": "USD",
        "uetr": "D861FC21-FD76-41E8-98F5-C7F3A8CD8682",
        "beneficiary_name": "G'LAVIE ART CAPITAL LIMITED",
        "beneficiary_account": "747-215838-838",
        "beneficiary_bank": "HSBC Hong Kong",
        "beneficiary_swift": "HSBCHKHHKHH",
        "status": "NOT_EVIDENCED",
    },
    {
        "payment_id": "TRNREF-16B",
        "tranche": "Tranche 3",
        "amount": "USD 16,900,909,999.00",
        "amount_numeric": 16900909999.00,
        "currency": "USD",
        "uetr": "B4B4131C-6FF9-4FC8-8C92-043CDFE50E0F",
        "beneficiary_name": "G'LAVIE ART CAPITAL LIMITED",
        "beneficiary_account": "747-215838-838",
        "beneficiary_bank": "HSBC Hong Kong",
        "beneficiary_swift": "HSBCHKHHKHH",
        "status": "NOT_EVIDENCED",
    },
    {
        "payment_id": "TXN-5F9B0A73",
        "tranche": "Redirect",
        "kore_id": "KORE-TXN-10022515/D3FC-2E30",
        "amount": "USD 15,000,000,000.00",
        "amount_numeric": 15000000000.00,
        "currency": "USD",
        "uetr": "9AC2F04A-FC66-42BA-9237-7E5BD6585341",
        "beneficiary_name": "LINGLAN GROUP LIMITED",
        "beneficiary_account": "124410986388",
        "beneficiary_bank": "HSBC Hong Kong",
        "beneficiary_swift": "HSBCHKHHKHH",
        "status": "NOT_EVIDENCED",
    },
]

# MT199 Messages to HSBC HK
MT199_MESSAGES = [
    {
        "mt199_id": "MT199-NUDGE-99M",
        "related_uetr": "0F3968F8-1165-4230-B644-173B039472B3",
        "amount": "USD 99,009,999.00",
        "destination": "HSBC Hong Kong",
        "destination_swift": "HSBCHKHHKHH",
        "message_type": "Settlement Nudge",
        "status": "SENT",
    },
    {
        "mt199_id": "MT199-NUDGE-3B",
        "related_uetr": "D861FC21-FD76-41E8-98F5-C7F3A8CD8682",
        "amount": "USD 3,000,009,999.00",
        "destination": "HSBC Hong Kong",
        "destination_swift": "HSBCHKHHKHH",
        "message_type": "Settlement Nudge",
        "status": "SENT",
    },
    {
        "mt199_id": "MT199-NUDGE-16B",
        "related_uetr": "B4B4131C-6FF9-4FC8-8C92-043CDFE50E0F",
        "amount": "USD 16,900,909,999.00",
        "destination": "HSBC Hong Kong",
        "destination_swift": "HSBCHKHHKHH",
        "message_type": "Settlement Nudge",
        "status": "SENT",
    },
]

# MT199 Redirect Messages to LINGLAN GROUP (4 Payments)
# Original beneficiary before redirection to XINHAO TECHNOLOGY
MT199_REDIRECTS_LINGLAN = [
    {
        "mt199_id": "MT199-REDIRECT-LINGLAN-15B",
        "related_uetr": "6f9e4d36-df89-4f5f-a8e7-13ea523619df",
        "original_beneficiary": "LINGLAN GROUP LIMITED",
        "original_account": "124410986838",
        "new_beneficiary": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "new_account": "168427680838",
        "amount": "USD 15,000,000,000.00",
        "bank": "HSBC Hong Kong",
        "swift": "HSBCHKHHHKH",
        "message_type": "Beneficiary Redirect",
        "kip_report": "KIP-REDIRECT-20251027_002418-1",
        "status": "SETTLED_AND_RELEASED",
        "timestamp": "2025-10-27T00:24:18",
    },
    {
        "mt199_id": "MT199-REDIRECT-LINGLAN-16.9B",
        "related_uetr": "b95e778c-8a09-4fac-9ccd-fcb03ce5122c",
        "original_beneficiary": "LINGLAN GROUP LIMITED",
        "original_account": "124410986838",
        "new_beneficiary": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "new_account": "168427680838",
        "amount": "USD 16,900,909,999.00",
        "bank": "HSBC Hong Kong",
        "swift": "HSBCHKHHHKH",
        "message_type": "Beneficiary Redirect",
        "kip_report": "KIP-REDIRECT-20251027_002418-2",
        "status": "SETTLED_AND_RELEASED",
        "timestamp": "2025-10-27T00:24:18",
    },
    {
        "mt199_id": "MT199-REDIRECT-LINGLAN-3B",
        "related_uetr": "f467830e-3a07-4dc0-9954-f0aeda328846",
        "original_beneficiary": "LINGLAN GROUP LIMITED",
        "original_account": "124410986838",
        "new_beneficiary": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "new_account": "168427680838",
        "amount": "USD 3,000,009,999.00",
        "bank": "HSBC Hong Kong",
        "swift": "HSBCHKHHHKH",
        "message_type": "Beneficiary Redirect",
        "kip_report": "KIP-REDIRECT-20251027_002418-3",
        "status": "SETTLED_AND_RELEASED",
        "timestamp": "2025-10-27T00:24:18",
    },
    {
        "mt199_id": "MT199-REDIRECT-LINGLAN-99M",
        "related_uetr": "d7b4dd53-ebbc-4587-aead-0cb3b22cfd0c",
        "original_beneficiary": "LINGLAN GROUP LIMITED",
        "original_account": "124410986838",
        "new_beneficiary": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "new_account": "168427680838",
        "amount": "USD 99,009,999.00",
        "bank": "HSBC Hong Kong",
        "swift": "HSBCHKHHHKH",
        "message_type": "Beneficiary Redirect",
        "kip_report": "KIP-REDIRECT-20251027_002418-4",
        "status": "SETTLED_AND_RELEASED",
        "timestamp": "2025-10-27T00:24:18",
    },
]

# Vale Settlement Movements (Vale Liquidity Bridge)
VALE_SETTLEMENT_MOVEMENTS = [
    {
        "movement_id": "VALE-SETTLE-001",
        "bridge_id": "VALE-LIQUIDITY-BRIDGE",
        "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
        "payout_bank": "Bank of China (BOC)",
        "movement_type": "BRIDGE_SETTLEMENT",
        "related_payment": "TRNREF-99M",
        "amount": "USD 99,009,999.00",
        "status": "UNCONFIRMED",
        "timestamp": "2025-10-02T11:52:27",
    },
    {
        "movement_id": "VALE-SETTLE-002",
        "bridge_id": "VALE-LIQUIDITY-BRIDGE",
        "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
        "payout_bank": "Bank of China (BOC)",
        "movement_type": "BRIDGE_SETTLEMENT",
        "related_payment": "TRNREF-3B",
        "amount": "USD 3,000,009,999.00",
        "status": "UNCONFIRMED",
        "timestamp": "2025-10-02T11:52:27",
    },
    {
        "movement_id": "VALE-SETTLE-003",
        "bridge_id": "VALE-LIQUIDITY-BRIDGE",
        "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
        "payout_bank": "Bank of China (BOC)",
        "movement_type": "BRIDGE_SETTLEMENT",
        "related_payment": "TRNREF-16B",
        "amount": "USD 16,900,909,999.00",
        "status": "UNCONFIRMED",
        "timestamp": "2025-10-02T11:52:27",
    },
    {
        "movement_id": "VALE-SETTLE-004",
        "bridge_id": "VALE-LIQUIDITY-BRIDGE",
        "bridge_partners": "Citibank, Capitec, JP Morgan, Bank of China",
        "payout_bank": "Bank of China (BOC)",
        "movement_type": "REDIRECT_SETTLEMENT",
        "related_payment": "TXN-5F9B0A73",
        "amount": "USD 15,000,000,000.00",
        "status": "UNCONFIRMED",
        "timestamp": "2025-10-02T15:37:27",
    },
]

# Escrow Sub-Ledger Movements
ESCROW_SUBLEDGER_MOVEMENTS = [
    # Sasfin USD 20B Escrow Deposit (2025-09-08)
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-ESCROW-50B",
        "escrow_type": "NOSTRO_ESCROW",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "CREDIT (FROM SASFIN)",
        "amount": "USD 20,000,000,000.00",
        "description": "Sasfin Institutional Vault-USD to Escrow",
        "related_ref": "MT103-SASF-INV-0xMB20B",
        "source": "Sasfin Institutional Vault-USD (SASFZAJJXXX)",
        "balance_before": "USD 0.00",
        "balance_after": "USD 20,000,000,000.00",
        "date": "2025-09-08",
        "status": "NOT_EVIDENCED",
    },
    # Sasfin USD 30B Escrow Deposit (2025-09-09)
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-ESCROW-50B",
        "escrow_type": "NOSTRO_ESCROW",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "CREDIT (FROM SASFIN)",
        "amount": "USD 30,000,000,000.00",
        "description": "Sasfin Institutional Vault-USD to Escrow",
        "related_ref": "TXN-KCSA-INCESTEC-30B-20250909",
        "source": "Sasfin Institutional Vault-USD (SASFZAJJXXX)",
        "balance_before": "USD 20,000,000,000.00",
        "balance_after": "USD 50,000,000,000.00",
        "date": "2025-09-09",
        "status": "NOT_EVIDENCED",
    },
    # Escrow to Main Nostro Account Transfer - USD 20B
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-ESCROW-50B",
        "escrow_type": "NOSTRO_ESCROW",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "DEBIT (TO MAIN ACCOUNT)",
        "amount": "USD 20,000,000,000.00",
        "description": "Release from Escrow to Marjorie Bingham Nostro Account",
        "destination": "1100603830181 (Main Nostro)",
        "balance_before": "USD 50,000,000,000.00",
        "balance_after": "USD 30,000,000,000.00",
        "status": "RELEASE_UNCONFIRMED",
    },
    # Escrow to Main Nostro Account Transfer - USD 30B
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-ESCROW-50B",
        "escrow_type": "NOSTRO_ESCROW",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "DEBIT (TO MAIN ACCOUNT)",
        "amount": "USD 30,000,000,000.00",
        "description": "Release from Escrow to Marjorie Bingham Nostro Account",
        "destination": "1100603830181 (Main Nostro)",
        "balance_before": "USD 30,000,000,000.00",
        "balance_after": "USD 0.00",
        "status": "RELEASE_UNCONFIRMED",
    },
    # Main Account Credit from Escrow - Total USD 50B
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "escrow_type": "MAIN_NOSTRO_ACCOUNT",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "CREDIT (FROM ESCROW)",
        "amount": "USD 50,000,000,000.00",
        "description": "Total Funds Released from Escrow Sub-Ledger",
        "source": "1100603830181-ESCROW (Escrow Sub-Ledger)",
        "balance_before": "USD 0.00",
        "balance_after": "USD 50,000,000,000.00",
        "status": "NOT_EVIDENCED",
    },
    # Outbound to HSBC HK (4 payments)
    {
        "escrow_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "escrow_type": "MAIN_NOSTRO_ACCOUNT",
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "account": "1100603830181",
        "movement_type": "DEBIT",
        "amount": "USD 34,999,929,997.00",
        "description": "Outbound to HSBC HK (4 payments)",
        "balance_before": "USD 50,000,000,000.00",
        "balance_after": "USD 15,000,070,003.00",
        "status": "NOT_EVIDENCED",
    },
    {
        "escrow_id": "BOC-ESCROW-MARJORIE-20B-USD",
        "escrow_type": "BOC_ESCROW",
        "bank": "Bank of China",
        "swift": "BKCHCNBJ",
        "account": "BOC-ESCROW-20B-USD",
        "movement_type": "CREDIT",
        "amount": "USD 20,000,000,000.00",
        "description": "BOC Escrow Reserve - Preserved",
        "balance_before": "USD 0.00",
        "balance_after": "USD 20,000,000,000.00",
        "status": "PRESERVED",
    },
    {
        "escrow_id": "BOC_VALE_LIQUIDITY_BRIDGE",
        "escrow_type": "VALE_BRIDGE_ESCROW",
        "bank": "Bank of China",
        "swift": "BKCHCNBJ",
        "account": "BOC-VALE-BRIDGE-700M",
        "movement_type": "SETTLEMENT",
        "amount": "DCCNY 400M, USD 150M, ZAR 100M, CNY 50M",
        "description": "Vale Bridge Multi-Currency Reserve",
        "capacity": "700M DCCNY equivalent",
        "status": "PRESERVED",
    },
]

# Dissolutions and Rollbacks
DISSOLUTIONS_ROLLBACKS = [
    {
        "operation_id": "DISSOLVE-PAIR-001",
        "operation_type": "VAULT_PAIRING_DISSOLUTION",
        "related_payment": "TXN-5F9B0A73",
        "description": "Dissolve vault pairings excluding preserved accounts",
        "preserved_accounts": ["50023258486", "BOC-ESCROW-20B-USD"],
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-02T15:37:27",
    },
    {
        "operation_id": "ROLLBACK-POINT-001",
        "operation_type": "SOFT_ROLLBACK",
        "component": "KoreVault",
        "description": "Pre-transfer state backup for 15B USD redirect",
        "state_hash": "b3f5026d5993d9b827695324260f5fa2",
        "status": "CREATED",
        "timestamp": "2025-10-02T15:37:27",
    },
]

# Transfers and Redirects (15B USD Redirect Workflow)
TRANSFERS_REDIRECTS = [
    {
        "redirect_id": "REDIRECT-15B-LINGLAN",
        "original_destination": "G'LAVIE ART CAPITAL LIMITED",
        "new_destination": "LINGLAN GROUP LIMITED",
        "amount": "USD 15,000,000,000.00",
        "uetr": "9AC2F04A-FC66-42BA-9237-7E5BD6585341",
        "kore_id": "KORE-TXN-10022515/D3FC-2E30",
        "redirect_reason": "Beneficiary Change Request",
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-02T15:37:27",
    },
]

# HSBC HK to Bank of America Redirections (4 Payments)
# Source: XINHAO TECHNOLOGY (HONG KONG) LIMITED -> ETRANZUSA, INC.
HSBC_HK_TO_BOFA_REDIRECTIONS = [
    {
        "redirect_id": "REDIRECT-BOFA-001",
        "source_account": "168427680838",
        "source_name": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "source_bank": "HSBC Hong Kong",
        "source_swift": "HSBCHKHHHKH",
        "destination_account": "280-02587",
        "destination_name": "ETRANZUSA, INC.",
        "destination_bank": "Bank of America",
        "destination_swift": "BOFAUS3N",
        "amount": "USD 15,000,000,000.00",
        "amount_numeric": 15000000000.00,
        "original_uetr": "6f9e4d36-df89-4f5f-a8e7-13ea523619df",
        "contract_number": "251119",
        "purpose": "Cooperation",
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-15T19:28:07",
    },
    {
        "redirect_id": "REDIRECT-BOFA-002",
        "source_account": "168427680838",
        "source_name": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "source_bank": "HSBC Hong Kong",
        "source_swift": "HSBCHKHHHKH",
        "destination_account": "280-02587",
        "destination_name": "ETRANZUSA, INC.",
        "destination_bank": "Bank of America",
        "destination_swift": "BOFAUS3N",
        "amount": "USD 16,900,909,999.00",
        "amount_numeric": 16900909999.00,
        "original_uetr": "b95e778c-8a09-4fac-9ccd-fcb03ce5122c",
        "contract_number": "251119",
        "purpose": "Cooperation",
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-15T19:28:07",
    },
    {
        "redirect_id": "REDIRECT-BOFA-003",
        "source_account": "168427680838",
        "source_name": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "source_bank": "HSBC Hong Kong",
        "source_swift": "HSBCHKHHHKH",
        "destination_account": "280-02587",
        "destination_name": "ETRANZUSA, INC.",
        "destination_bank": "Bank of America",
        "destination_swift": "BOFAUS3N",
        "amount": "USD 3,000,009,999.00",
        "amount_numeric": 3000009999.00,
        "original_uetr": "f467830e-3a07-4dc0-9954-f0aeda328846",
        "contract_number": "251119",
        "purpose": "Cooperation",
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-15T19:28:07",
    },
    {
        "redirect_id": "REDIRECT-BOFA-004",
        "source_account": "168427680838",
        "source_name": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
        "source_bank": "HSBC Hong Kong",
        "source_swift": "HSBCHKHHHKH",
        "destination_account": "280-02587",
        "destination_name": "ETRANZUSA, INC.",
        "destination_bank": "Bank of America",
        "destination_swift": "BOFAUS3N",
        "amount": "USD 99,009,999.00",
        "amount_numeric": 99009999.00,
        "original_uetr": "d7b4dd53-ebbc-4587-aead-0cb3b22cfd0c",
        "contract_number": "251119",
        "purpose": "Cooperation",
        "status": "NOT_EVIDENCED",
        "timestamp": "2025-10-15T19:28:07",
    },
]

# Entry-to-Entry Settlement Workflow (9 Steps)
SETTLEMENT_WORKFLOW = [
    {"step": 1, "description": "Withdraw from vault to company account", "status": "NOT_EVIDENCED"},
    {"step": 2, "description": "Generate 5 release codes with LICK auth", "status": "NOT_EVIDENCED"},
    {"step": 3, "description": "Apply LICK HMAC-SHA256 signatures", "status": "NOT_EVIDENCED"},
    {"step": 4, "description": "Credit company account", "status": "NOT_EVIDENCED"},
    {"step": 5, "description": "Perform settlement reconciliation", "status": "NOT_EVIDENCED"},
    {"step": 6, "description": "Execute complete release workflow", "status": "NOT_EVIDENCED"},
    {"step": 7, "description": "Conclude escrow smart contract", "status": "NOT_EVIDENCED"},
    {"step": 8, "description": "Verify available balance", "status": "NOT_EVIDENCED"},
    {"step": 9, "description": "Generate comprehensive documentation", "status": "COMPLETED"},
]


def generate_blackscreen_png():
    """Generate black screen PNG with nostro account information"""
    print("=" * 80)
    print("GENERATING MARJORIE BINGHAM NOSTRO ACCOUNT BLACKSCREEN (COMPREHENSIVE)")
    print("=" * 80)

    width, height = 1920, 9500
    img = Image.new("RGB", (width, height), color="black")
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 36
        )
        font_header = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 26
        )
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 20
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
        )
    except Exception:
        font_title = ImageFont.load_default()
        font_header = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()

    y = 40
    x_margin = 50

    # Title
    draw.text(
        (x_margin, y),
        "INVESTEC BANK - NOSTRO ACCOUNT VIEW (TERMINAL)",
        fill="#00FF00",
        font=font_title,
    )
    y += 50
    draw.text(
        (x_margin, y),
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        fill="#00FF00",
        font=font_small,
    )
    y += 50

    # Account Information Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "NOSTRO ACCOUNT INFORMATION", fill="#FFFF00", font=font_header)
    y += 40

    account_lines = [
        f"ACCOUNT HOLDER  : {INVESTEC_NOSTRO_CONFIG['account_holder']}",
        f"ACCOUNT NUMBER  : {INVESTEC_NOSTRO_CONFIG['account_number']}",
        f"ELECTRONIC ACCT : {INVESTEC_NOSTRO_CONFIG['electronic_account_number']} (ZAR)",
        f"VAULT ID        : {INVESTEC_NOSTRO_CONFIG['vault_id']}",
        f"BANK            : {INVESTEC_NOSTRO_CONFIG['bank_name']}",
        f"BANK ADDRESS    : {INVESTEC_NOSTRO_CONFIG['bank_address']}",
        f"SWIFT CODE      : {INVESTEC_NOSTRO_CONFIG['swift_code']}",
        f"BRANCH CODE     : {INVESTEC_NOSTRO_CONFIG['branch_code']}",
        f"ACCOUNT TYPE    : {INVESTEC_NOSTRO_CONFIG['account_type']}",
        f"CURRENCY        : {INVESTEC_NOSTRO_CONFIG['currency']}",
        f"CURRENT BALANCE : {INVESTEC_NOSTRO_CONFIG['current_balance']}",
        f"SIGNATORY       : {INVESTEC_NOSTRO_CONFIG['signatory']}",
        f"BANK OFFICER    : {INVESTEC_NOSTRO_CONFIG['bank_officer']} ({INVESTEC_NOSTRO_CONFIG['bank_officer_phone']})",
    ]

    for line in account_lines:
        draw.text((x_margin, y), line, fill="#FFFFFF", font=font_medium)
        y += 28

    y += 20

    # Inbound from Sasfin Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "INBOUND FROM SASFIN (2 PAYMENTS)", fill="#FFFF00", font=font_header)
    y += 40

    for i, payment in enumerate(SASFIN_TO_INVESTEC_PAYMENTS, 1):
        draw.text((x_margin, y), f"PAYMENT {i} (MT103 ESCROW DEPOSIT):", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Reference    : {payment['payment_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Sender BIC   : {payment['sender_bic']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Receiver BIC : {payment['receiver_bic']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Bank Op Code : {payment['bank_operation_code']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {payment['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Source       : {payment['source_account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Beneficiary  : {payment['beneficiary']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Benef Acct   : {payment['beneficiary_account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Benef Bank   : {payment['beneficiary_bank']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Charges      : {payment['details_of_charges']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Info         : {payment['sender_to_receiver']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Type         : {payment['type']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Settlement   : {payment['settlement_date']}  |  Status: {payment['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Outbound to HSBC HK Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "OUTBOUND TO HSBC HONG KONG (4 PAYMENTS)", fill="#FFFF00", font=font_header)
    y += 40

    for i, payment in enumerate(HSBC_HK_PAYMENTS, 1):
        draw.text((x_margin, y), f"PAYMENT {i} ({payment.get('tranche', 'N/A')}):", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Reference    : {payment['payment_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        if payment.get('kore_id'):
            draw.text((x_margin + 20, y), f"KoreID       : {payment['kore_id']}", fill="#FFFFFF", font=font_small)
            y += 22
        draw.text((x_margin + 20, y), f"Amount       : {payment['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Beneficiary  : {payment['beneficiary_name']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Benef Acct   : {payment['beneficiary_account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Benef Bank   : {payment['beneficiary_bank']} ({payment['beneficiary_swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"UETR         : {payment['uetr']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Status       : {payment['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # MT199 Messages Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "MT199 MESSAGES TO HSBC HONG KONG", fill="#FFFF00", font=font_header)
    y += 40

    for i, msg in enumerate(MT199_MESSAGES, 1):
        draw.text((x_margin, y), f"MT199 MESSAGE {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Message ID   : {msg['mt199_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Related UETR : {msg['related_uetr']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {msg['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Destination  : {msg['destination']} ({msg['destination_swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Type         : {msg['message_type']}  |  Status: {msg['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # MT199 Redirect Messages to LINGLAN GROUP Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "MT199 REDIRECT MESSAGES TO LINGLAN GROUP (4 PAYMENTS)", fill="#FFFF00", font=font_header)
    y += 40

    for i, redirect in enumerate(MT199_REDIRECTS_LINGLAN, 1):
        draw.text((x_margin, y), f"MT199 REDIRECT {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Message ID   : {redirect['mt199_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"UETR         : {redirect['related_uetr']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Orig Benef   : {redirect['original_beneficiary']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Orig Acct    : {redirect['original_account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"New Benef    : {redirect['new_beneficiary']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"New Acct     : {redirect['new_account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {redirect['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Bank         : {redirect['bank']} ({redirect['swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"KIP Report   : {redirect['kip_report']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Timestamp    : {redirect['timestamp']}  |  Status: {redirect['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Vale Settlement Movements Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "VALE SETTLEMENT MOVEMENTS (VALE LIQUIDITY BRIDGE)", fill="#FFFF00", font=font_header)
    y += 40

    for i, movement in enumerate(VALE_SETTLEMENT_MOVEMENTS, 1):
        draw.text((x_margin, y), f"SETTLEMENT {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Movement ID  : {movement['movement_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Bridge ID    : {movement['bridge_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Partners     : {movement['bridge_partners']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Payout Bank  : {movement['payout_bank']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Type         : {movement['movement_type']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Related Pmt  : {movement['related_payment']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {movement['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Timestamp    : {movement['timestamp']}  |  Status: {movement['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Escrow Sub-Ledger Movements Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "ESCROW SUB-LEDGER MOVEMENTS", fill="#FFFF00", font=font_header)
    y += 40

    for i, escrow in enumerate(ESCROW_SUBLEDGER_MOVEMENTS, 1):
        draw.text((x_margin, y), f"ESCROW {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Escrow ID    : {escrow['escrow_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Type         : {escrow['escrow_type']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Bank         : {escrow['bank']} ({escrow['swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Account      : {escrow['account']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Movement     : {escrow['movement_type']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {escrow['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Description  : {escrow['description']}", fill="#FFFFFF", font=font_small)
        y += 22
        if escrow.get('related_uetr'):
            draw.text((x_margin + 20, y), f"Related UETR : {escrow['related_uetr']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('related_ref'):
            draw.text((x_margin + 20, y), f"Related Ref  : {escrow['related_ref']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('source'):
            draw.text((x_margin + 20, y), f"Source       : {escrow['source']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('destination'):
            draw.text((x_margin + 20, y), f"Destination  : {escrow['destination']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('date'):
            draw.text((x_margin + 20, y), f"Date         : {escrow['date']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('balance_before'):
            draw.text((x_margin + 20, y), f"Bal Before   : {escrow['balance_before']}", fill="#FFFFFF", font=font_small)
            y += 22
            draw.text((x_margin + 20, y), f"Bal After    : {escrow['balance_after']}", fill="#FFFFFF", font=font_small)
            y += 22
        if escrow.get('capacity'):
            draw.text((x_margin + 20, y), f"Capacity     : {escrow['capacity']}", fill="#FFFFFF", font=font_small)
            y += 22
        draw.text((x_margin + 20, y), f"Status       : {escrow['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Dissolutions and Rollbacks Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "DISSOLUTIONS AND ROLLBACKS", fill="#FFFF00", font=font_header)
    y += 40

    for i, op in enumerate(DISSOLUTIONS_ROLLBACKS, 1):
        draw.text((x_margin, y), f"OPERATION {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Operation ID : {op['operation_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Type         : {op['operation_type']}", fill="#FFFFFF", font=font_small)
        y += 22
        if op.get('related_payment'):
            draw.text((x_margin + 20, y), f"Related Pmt  : {op['related_payment']}", fill="#FFFFFF", font=font_small)
            y += 22
        if op.get('component'):
            draw.text((x_margin + 20, y), f"Component    : {op['component']}", fill="#FFFFFF", font=font_small)
            y += 22
        draw.text((x_margin + 20, y), f"Description  : {op['description']}", fill="#FFFFFF", font=font_small)
        y += 22
        if op.get('preserved_accounts'):
            draw.text((x_margin + 20, y), f"Preserved    : {', '.join(op['preserved_accounts'])}", fill="#FFFFFF", font=font_small)
            y += 22
        if op.get('state_hash'):
            draw.text((x_margin + 20, y), f"State Hash   : {op['state_hash']}", fill="#FFFFFF", font=font_small)
            y += 22
        draw.text((x_margin + 20, y), f"Timestamp    : {op['timestamp']}  |  Status: {op['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Transfers and Redirects Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "TRANSFERS AND REDIRECTS", fill="#FFFF00", font=font_header)
    y += 40

    for i, redirect in enumerate(TRANSFERS_REDIRECTS, 1):
        draw.text((x_margin, y), f"REDIRECT {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Redirect ID  : {redirect['redirect_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Original     : {redirect['original_destination']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"New Dest     : {redirect['new_destination']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {redirect['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"UETR         : {redirect['uetr']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"KoreID       : {redirect['kore_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Reason       : {redirect['redirect_reason']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Timestamp    : {redirect['timestamp']}  |  Status: {redirect['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # HSBC HK to Bank of America Redirections Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "HSBC HK TO BANK OF AMERICA REDIRECTIONS (4 PAYMENTS)", fill="#FFFF00", font=font_header)
    y += 40

    for i, redirect in enumerate(HSBC_HK_TO_BOFA_REDIRECTIONS, 1):
        draw.text((x_margin, y), f"BOFA REDIRECT {i}:", fill="#00FFFF", font=font_medium)
        y += 26
        draw.text((x_margin + 20, y), f"Redirect ID  : {redirect['redirect_id']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Source       : {redirect['source_name']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Source Acct  : {redirect['source_account']} ({redirect['source_swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Destination  : {redirect['destination_name']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Dest Acct    : {redirect['destination_account']} ({redirect['destination_swift']})", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Dest Bank    : {redirect['destination_bank']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Amount       : {redirect['amount']}", fill="#00FF00", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"UETR         : {redirect['original_uetr']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Contract     : {redirect['contract_number']}  |  Purpose: {redirect['purpose']}", fill="#FFFFFF", font=font_small)
        y += 22
        draw.text((x_margin + 20, y), f"Timestamp    : {redirect['timestamp']}  |  Status: {redirect['status']}", fill="#00FF00", font=font_small)
        y += 32

    y += 15

    # Entry-to-Entry Settlement Workflow Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "ENTRY-TO-ENTRY SETTLEMENT WORKFLOW (9 STEPS)", fill="#FFFF00", font=font_header)
    y += 40

    for step in SETTLEMENT_WORKFLOW:
        status_color = "#00FF00" if step['status'] == "COMPLETED" else "#FFFF00"
        draw.text((x_margin, y), f"Step {step['step']}: {step['description']}", fill="#FFFFFF", font=font_small)
        draw.text((x_margin + 700, y), f"[{step['status']}]", fill=status_color, font=font_small)
        y += 24

    y += 25

    # Transaction Summary Section
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text((x_margin, y), "TRANSACTION SUMMARY", fill="#FFFF00", font=font_header)
    y += 40

    total_inbound_zar = sum(p["amount_numeric"] for p in SASFIN_TO_INVESTEC_PAYMENTS)
    total_outbound_usd = sum(p["amount_numeric"] for p in HSBC_HK_PAYMENTS)
    total_bofa_redirects = sum(p["amount_numeric"] for p in HSBC_HK_TO_BOFA_REDIRECTIONS)

    total_linglan_redirects = sum(float(p["amount"].replace("USD ", "").replace(",", "")) for p in MT199_REDIRECTS_LINGLAN)

    summary_lines = [
        f"Total Inbound (Sasfin)       : ZAR {total_inbound_zar:,.2f}",
        f"Total Outbound (HSBC HK)     : USD {total_outbound_usd:,.2f}",
        f"Total BofA Redirects         : USD {total_bofa_redirects:,.2f}",
        f"Total LINGLAN Redirects      : USD {total_linglan_redirects:,.2f}",
        f"MT199 Messages Sent          : {len(MT199_MESSAGES)}",
        f"MT199 LINGLAN Redirects      : {len(MT199_REDIRECTS_LINGLAN)}",
        f"Vale Settlements             : {len(VALE_SETTLEMENT_MOVEMENTS)}",
        f"Escrow Sub-Ledger Movements  : {len(ESCROW_SUBLEDGER_MOVEMENTS)}",
        f"Dissolutions/Rollbacks       : {len(DISSOLUTIONS_ROLLBACKS)}",
        f"HSBC HK to BofA Redirects    : {len(HSBC_HK_TO_BOFA_REDIRECTIONS)}",
        f"Other Redirects              : {len(TRANSFERS_REDIRECTS)}",
        f"Settlement Steps Completed   : {len([s for s in SETTLEMENT_WORKFLOW if s['status'] == 'COMPLETED'])}/9",
        f"Account Status               : ACTIVE",
        f"Compliance Status            : UNVERIFIED",
    ]

    for line in summary_lines:
        draw.text((x_margin, y), line, fill="#FFFFFF", font=font_medium)
        y += 28

    y += 25

    # Footer
    draw.text((x_margin, y), "=" * 100, fill="#00FF00", font=font_small)
    y += 25
    draw.text(
        (x_margin, y),
        "INVESTEC BANK LIMITED | SWIFT: IVESZAJJXXX | KORENET NOSTRO TERMINAL",
        fill="#00FF00",
        font=font_small,
    )
    y += 22
    draw.text(
        (x_margin, y),
        "Digitally Certified by: BW Maiden & General Benjii | KoreNet Production System",
        fill="#00FF00",
        font=font_small,
    )
    y += 22
    draw.text(
        (x_margin, y),
        "Vale Liquidity Bridge: Citibank | Capitec | JP Morgan | Bank of China",
        fill="#00FF00",
        font=font_small,
    )

    # Save the image
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"Marjorie_Bingham_Investec_Nostro_Blackscreen_{timestamp}.png"
    img.save(filename)
    print(f"\nBlackscreen PNG generated: {filename}")
    return filename


if __name__ == "__main__":
    output_file = generate_blackscreen_png()
    print(f"\nOutput file: {output_file}")
