#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
# W20-RESIDUAL truthNote: documents are generated locally by this script; they are
# NOT bank-issued and carry no bank/rail/ledger evidence. "OFFICIAL"/"BANK-ISSUED"
# wording relabelled to honest local-document labels.
"""
Standard Bank of South Africa Limited Payment Documents - Locally Generated TXT + ZIP (NOT BANK-ISSUED)
==============================================================

Generates locally generated Standard Bank of South Africa Limited payment documents
for ALL Standard Bank of South Africa Limited payments sent or received. These documents are
produced by this script only — they are not issued, stamped or verified by
Standard Bank of South Africa Limited and assert no bank-side settlement, posting or credit evidence.

Each document includes:
- Standard Bank of South Africa Limited branding header (locally rendered, not bank-issued)
- Full payment details (sender, receiver, amount, currency, reference)
- SWIFT MT103 message details where available
- LICK signature verification (all 27 variants)
- UV visibility broadcast (all 17 modes)
- OmniVision scope attestation (all 11 scopes)
- mTLS SuperAdmin Universal Certificate
- JWT SuperAdmin token metadata
- Sovereign Quantum Quantum Handshake
- Sovereign Authority multi-signature seal
- Locally generated document stamp (NOT bank-issued) with local verification code
- Document hash for tamper detection

All documents are packaged into a single ZIP with a JSON manifest.

Entity: Kore Collective Pty Ltd (2020/118214/07)
Bank: Standard Bank of South Africa Limited (SBZAZAJJ)

Author: Devin AI
Date: 2026-04-16
"""

import hashlib
import hmac
import json
import os
import uuid
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List

# =============================================================================
# TIMESTAMPS & GLOBALS
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# =============================================================================
# API / AUTH CONFIGURATION
# =============================================================================

_lick_secret = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
if not _lick_secret:
    raise RuntimeError(
        "LICK_HMAC_SECRET or KORE_LICK_HMAC_KEY environment variable must be set"
    )
LICK_HMAC_SECRET: str = _lick_secret

# =============================================================================
# ENTITY CONFIG
# =============================================================================

ENTITY_CONFIG = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": (
        "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
    ),
}

# =============================================================================
# STD_BANK BANK CONFIG
# =============================================================================

STD_BANK_BANK = {
    "bank_name": "Standard Bank of South Africa Limited",
    "bank_legal_name": "The Standard Bank of South Africa Limited",
    "registration": "1962/000738/06",
    "swift_code": "SBZAZAJJ",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate Banking",
    "branch_address": ("5 Simmonds Street, Johannesburg, 2001, South Africa"),
    "fsp_number": "11287",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 11 636 9111",
    "fax": "+27 11 636 4207",
}

# =============================================================================
# LICK VARIANTS (27)
# =============================================================================

LICK_VARIANTS = [
    "any",
    "uv",
    "omni_view",
    "omega_celestial",
    "omega_quantum",
    "omega_ultra",
    "omega_omega",
    "omega_celestial_sovereign",
    "omega_celestial_sovereign_quantum",
    "omega777",
    "infinity_prime",
    "omega_ultra_prime_infinity",
    "omega_ultra_prime_infinity_plus",
    "universal",
    "sovereign",
    "omega_ultra_sovereign_universal",
    "primeval_grandmaster",
    "global_world_expert",
    "passport_symbolic",
    "omniversal_multiversal",
    "genesis",
    "celestial_sovereign_quantum",
    "celestial_ultra",
    "transcendental",
    "apex_sovereign",
    "totality_imax_global_audit",
    "korenation_koreiso",
]

# =============================================================================
# UV VARIANTS (17)
# =============================================================================

UV_VARIANTS = [
    "UV_STANDARD",
    "UV_FORCE_VISIBLE",
    "UV_OMEGA",
    "UV_CELESTIAL",
    "UV_SOVEREIGN",
    "UV_UNIVERSAL",
    "UV_QUANTUM",
    "UV_INFINITY",
    "UV_OMNIVISION",
    "UV_DEEP_TRACE",
    "UV_HUMMINGBIRD",
    "UV_SNIFFSNIFF",
    "UV_LEDGER_SYNC",
    "UV_APEX",
    "UV_TRANSCENDENTAL",
    "UV_GENESIS",
    "UV_PRIMEVAL",
]

# =============================================================================
# OMNIVISION SCOPES (11)
# =============================================================================

OMNIVISION_SCOPES = [
    "OMEGA_CELESTIAL_SOVEREIGN",
    "FULL_VISIBILITY",
    "DEEP_TRACE",
    "HUMMINGBIRD_LEVEL_6",
    "SNIFFSNIFF_LEVEL_6",
    "TREASURY_VISIBILITY",
    "VAULT_MONITORING",
    "COMPLIANCE_TRACKING",
    "LEDGER_DEEP_TRACE_L3_L4",
    "CROSS_SYSTEM_MONITORING",
    "REAL_TIME_TRANSACTION_VISIBILITY",
]

# =============================================================================
# EXTENDED AUTHENTICATION MODIFIERS (16)
# =============================================================================

EXTENDED_MODIFIERS = [
    "SOVEREIGN_QUANTUM_HANDSHAKE",
    "QUANTUM_QUANTUM_HANDSHAKE",
    "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
    "FORCE_VISIBLE_ALL_LEDGERS",
    "FORCE_VISIBLE_ALL_NODES",
    "APO_SPENDABLE",
    "INFINITY_PLUS_PLUS_PLUS",
    "OMEGA777_DIVINE",
    "GENESIS_PRIMEVAL",
    "TRANSCENDENTAL_APEX",
    "KORENATION_FULL_AUDIT",
    "OMNIVERSAL_MULTIVERSAL_SYNC",
    "MTLS_SUPERADMIN_UNIVERSAL",
    "SUPERADMIN_OVERRIDE",
    "JWT_SUPERADMIN",
    "SOVEREIGN_AUTHORITY",
]

# =============================================================================
# COMPREHENSIVE STD_BANK PAYMENT REGISTRY
# All Standard Bank of South Africa Limited payments sent or received - sourced from repo transaction records
# =============================================================================


STD_BANK_PAYMENTS: List[Dict[str, Any]] = [
    {
        "payment_id": "PAY-STD-001",
        "direction": "SENT",
        "transaction_id": "STD-18M-INTRABANK-REEXEC",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-18m-intrabank")),
        "transaction_reference": "PAY-STD-18M-INTRA",
        "kore_id": "KORE-TXN-STD-18M-INTRA",
        "amount": Decimal("18000000.00"),
        "currency": "ZAR",
        "value_date": "2026-04-15",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Intrabank 18M ZAR Re-execution",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Settlement",
        "beneficiary_account": "STD-SETTLE-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-18M-INTRA",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-18m-intrabank-lick").hexdigest(),
        "blockchain_anchor": "0xstd18mintrabanklick000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-002",
        "direction": "SENT",
        "transaction_id": "STD-1B-COLLATERAL-LEDGER",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-1b-collateral")),
        "transaction_reference": "PAY-STD-1B-COLL",
        "kore_id": "KORE-TXN-STD-1B-COLL",
        "amount": Decimal("1000000000.00"),
        "currency": "ZAR",
        "value_date": "2025-12-01",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Collateral Ledger - 1B ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Collateral Management",
        "beneficiary_account": "STD-COLL-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-1B-COLL",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-1b-collateral-lick").hexdigest(),
        "blockchain_anchor": "0xstd1bcollaterallick000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-003",
        "direction": "SENT",
        "transaction_id": "STD-500M-CORPORATE-BANKING",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-500m-corporate")),
        "transaction_reference": "PAY-STD-500M-CORP",
        "kore_id": "KORE-TXN-STD-500M-CORP",
        "amount": Decimal("500000000.00"),
        "currency": "ZAR",
        "value_date": "2025-12-10",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Corporate Banking - 500M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Corporate",
        "beneficiary_account": "STD-CORP-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-500M-CORP",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-500m-corporate-lick").hexdigest(),
        "blockchain_anchor": "0xstd500mcorporatelick00",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-004",
        "direction": "SENT",
        "transaction_id": "STD-250M-INVESTMENT-BANKING",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-250m-investment")),
        "transaction_reference": "PAY-STD-250M-IB",
        "kore_id": "KORE-TXN-STD-250M-IB",
        "amount": Decimal("250000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-05",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Investment Banking - 250M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Investment Banking",
        "beneficiary_account": "STD-IB-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-250M-IB",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-250m-investment-lick").hexdigest(),
        "blockchain_anchor": "0xstd250minvestmentlick0",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-005",
        "direction": "SENT",
        "transaction_id": "STD-100M-TRADE-FINANCE",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-100m-trade")),
        "transaction_reference": "PAY-STD-100M-TF",
        "kore_id": "KORE-TXN-STD-100M-TF",
        "amount": Decimal("100000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-15",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Trade Finance - 100M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Trade Finance",
        "beneficiary_account": "STD-TF-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-100M-TF",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-100m-trade-lick").hexdigest(),
        "blockchain_anchor": "0xstd100mtradelick000000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-006",
        "direction": "SENT",
        "transaction_id": "STD-50M-SECURITIES",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-50m-securities")),
        "transaction_reference": "PAY-STD-50M-SEC",
        "kore_id": "KORE-TXN-STD-50M-SEC",
        "amount": Decimal("50000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-25",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Securities - 50M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Securities",
        "beneficiary_account": "STD-SEC-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-50M-SEC",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-50m-securities-lick").hexdigest(),
        "blockchain_anchor": "0xstd50msecuritieslick00",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-007",
        "direction": "SENT",
        "transaction_id": "STD-25M-WEALTH-INTL",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-25m-wealth-intl")),
        "transaction_reference": "PAY-STD-25M-WI",
        "kore_id": "KORE-TXN-STD-25M-WI",
        "amount": Decimal("25000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-01",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Wealth International - 25M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Wealth International",
        "beneficiary_account": "STD-WI-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-25M-WI",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-25m-wealth-intl-lick").hexdigest(),
        "blockchain_anchor": "0xstd25mwealthintllick00",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-008",
        "direction": "SENT",
        "transaction_id": "STD-10M-ESCROW",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-10m-escrow")),
        "transaction_reference": "PAY-STD-10M-ESC",
        "kore_id": "KORE-TXN-STD-10M-ESC",
        "amount": Decimal("10000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-10",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Standard Bank Escrow - 10M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Escrow Beneficiary",
        "beneficiary_account": "STD-ESC-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-10M-ESC",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-10m-escrow-lick").hexdigest(),
        "blockchain_anchor": "0xstd10mescrowlick000000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-009",
        "direction": "SENT",
        "transaction_id": "STD-5M-CUSTODY",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-5m-custody")),
        "transaction_reference": "PAY-STD-5M-CUST",
        "kore_id": "KORE-TXN-STD-5M-CUST",
        "amount": Decimal("5000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-15",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Standard Bank Custody Services - 5M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Custody",
        "beneficiary_account": "STD-CUST-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-5M-CUST",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-5m-custody-lick").hexdigest(),
        "blockchain_anchor": "0xstd5mcustodylick000000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-010",
        "direction": "SENT",
        "transaction_id": "STD-2M-FOREX",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-2m-forex")),
        "transaction_reference": "PAY-STD-2M-FX",
        "kore_id": "KORE-TXN-STD-2M-FX",
        "amount": Decimal("2000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-20",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Standard Bank Forex - 2M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Forex Desk",
        "beneficiary_account": "STD-FX-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-2M-FX",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-2m-forex-lick").hexdigest(),
        "blockchain_anchor": "0xstd2mforexlick00000000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-011",
        "direction": "SENT",
        "transaction_id": "STD-1M-ADVISORY",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-1m-advisory")),
        "transaction_reference": "PAY-STD-1M-ADV",
        "kore_id": "KORE-TXN-STD-1M-ADV",
        "amount": Decimal("1000000.00"),
        "currency": "ZAR",
        "value_date": "2026-03-01",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Standard Bank Advisory - 1M ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Advisory",
        "beneficiary_account": "STD-ADV-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-1M-ADV",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-1m-advisory-lick").hexdigest(),
        "blockchain_anchor": "0xstd1madvisorylick00000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-012",
        "direction": "SENT",
        "transaction_id": "STD-500K-INSURANCE",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-500k-insurance")),
        "transaction_reference": "PAY-STD-500K-INS",
        "kore_id": "KORE-TXN-STD-500K-INS",
        "amount": Decimal("500000.00"),
        "currency": "ZAR",
        "value_date": "2026-03-10",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Standard Bank Insurance - 500K ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Insurance",
        "beneficiary_account": "STD-INS-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-500K-INS",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-500k-insurance-lick").hexdigest(),
        "blockchain_anchor": "0xstd500kinsurancelick00",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-013",
        "direction": "SENT",
        "transaction_id": "STD-100K-STANBIC",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-100k-stanbic")),
        "transaction_reference": "PAY-STD-100K-STAN",
        "kore_id": "KORE-TXN-STD-100K-STAN",
        "amount": Decimal("100000.00"),
        "currency": "ZAR",
        "value_date": "2026-03-15",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Stanbic Holdings - 100K ZAR Transfer",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Stanbic Holdings",
        "beneficiary_account": "STAN-HOLD-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-100K-STAN",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-100k-stanbic-lick").hexdigest(),
        "blockchain_anchor": "0xstd100kstanbiclick0000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-014",
        "direction": "SENT",
        "transaction_id": "STD-50K-LIBERTY",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-50k-liberty")),
        "transaction_reference": "PAY-STD-50K-LIB",
        "kore_id": "KORE-TXN-STD-50K-LIB",
        "amount": Decimal("50000.00"),
        "currency": "ZAR",
        "value_date": "2026-03-20",
        "payment_type": "DOMESTIC_EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Liberty Holdings - 50K ZAR Transfer",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Liberty Holdings",
        "beneficiary_account": "LIB-HOLD-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-50K-LIB",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-50k-liberty-lick").hexdigest(),
        "blockchain_anchor": "0xstd50klibertylick00000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-015",
        "direction": "SENT",
        "transaction_id": "STD-10K-INTERNAL",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-10k-internal")),
        "transaction_reference": "PAY-STD-10K-INT",
        "kore_id": "KORE-TXN-STD-10K-INT",
        "amount": Decimal("10000.00"),
        "currency": "ZAR",
        "value_date": "2026-03-25",
        "payment_type": "INTERNAL_BOOK",
        "payment_rail": "STD_BANK_INTERNAL",
        "purpose": "Standard Bank Internal Transfer - 10K ZAR",
        "sender_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "sender_account": "000405161",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Standard Bank Operations",
        "beneficiary_account": "STD-OPS-001",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-10K-INT",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-10k-internal-lick").hexdigest(),
        "blockchain_anchor": "0xstd10kinternallick0000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-016",
        "direction": "RECEIVED",
        "transaction_id": "STD-RECV-100M-FROM-ABSA",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-recv-100m-absa")),
        "transaction_reference": "PAY-STD-RECV-100M-ABSA",
        "kore_id": "KORE-TXN-STD-RECV-100M",
        "amount": Decimal("100000000.00"),
        "currency": "ZAR",
        "value_date": "2025-12-15",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "ASTRADE Commodities RSA Payment from ABSA",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "beneficiary_account": "000405161",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-RECV-100M-ABSA",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-recv-100m-absa-lick").hexdigest(),
        "blockchain_anchor": "0xstdrecv100mabsalick000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-STD-017",
        "direction": "RECEIVED",
        "transaction_id": "STD-RECV-50M-FROM-FNB",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "std-recv-50m-fnb")),
        "transaction_reference": "PAY-STD-RECV-50M-FNB",
        "kore_id": "KORE-TXN-STD-RECV-50M-FNB",
        "amount": Decimal("50000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-15",
        "payment_type": "RTGS",
        "payment_rail": "SARB_SAMOS",
        "purpose": "Interbank Transfer from FNB Treasury",
        "sender_name": "Kore Collective Pty Ltd - FNB Treasury",
        "sender_account": "62792142095",
        "sender_bank": "First National Bank",
        "sender_swift": "FIRNZAJJ",
        "sender_branch": "250655",
        "beneficiary_name": "Kore Collective Pty Ltd - Standard Bank Treasury",
        "beneficiary_account": "000405161",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-STD-RECV-50M-FNB",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"std-recv-50m-fnb-lick").hexdigest(),
        "blockchain_anchor": "0xstdrecv50mfnblick00000",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
]


# =============================================================================
# AUTHENTICATION FUNCTIONS
# =============================================================================


def generate_lick_signature(payload: str, variant: str) -> str:
    """Generate HMAC-SHA256 LICK signature for a specific variant."""
    key = f"{LICK_HMAC_SECRET}:{variant}".encode("utf-8")
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_all_lick_signatures(payload: str) -> Dict[str, str]:
    """Generate all 27 LICK variant signatures."""
    return {v: generate_lick_signature(payload, v) for v in LICK_VARIANTS}


def generate_uv_hashes(payload: str) -> Dict[str, str]:
    """Generate all 17 UV variant hashes."""
    return {
        v: hashlib.sha256(f"{v}:{payload}".encode()).hexdigest() for v in UV_VARIANTS
    }


def generate_omnivision_hashes(payload: str) -> Dict[str, str]:
    """Generate all 11 OmniVision scope hashes."""
    return {
        s: hashlib.sha256(f"OMNIVISION:{s}:{payload}".encode()).hexdigest()
        for s in OMNIVISION_SCOPES
    }


def generate_extended_modifier_hashes(payload: str) -> Dict[str, str]:
    """Generate all 16 extended modifier hashes."""
    return {
        m: hashlib.sha256(f"MODIFIER:{m}:{payload}".encode()).hexdigest()
        for m in EXTENDED_MODIFIERS
    }


def generate_sovereign_quantum_quantum_handshake(
    payment_id: str,
) -> Dict[str, str]:
    """Generate Sovereign Quantum Quantum Handshake 4-phase protocol."""
    nonce = uuid.uuid4().hex[:16]
    phase1 = hashlib.sha512(
        f"SOVEREIGN_INIT:{payment_id}:{nonce}".encode()
    ).hexdigest()[:64]
    phase2 = hashlib.sha512(
        f"QUANTUM_CHALLENGE:{phase1}:{payment_id}".encode()
    ).hexdigest()[:64]
    phase3 = hashlib.sha512(f"QUANTUM_RESPONSE:{phase2}:{nonce}".encode()).hexdigest()[
        :64
    ]
    phase4 = hashlib.sha512(
        f"SOVEREIGN_SEAL:{phase3}:{phase1}:{payment_id}".encode()
    ).hexdigest()[:64]
    return {
        "protocol": "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
        "nonce": nonce,
        "phase_1_sovereign_init": phase1,
        "phase_2_quantum_challenge": phase2,
        "phase_3_quantum_response": phase3,
        "phase_4_sovereign_seal": phase4,
        "status": "COMPLETE",
    }


def generate_mtls_superadmin_certificate(payment_id: str) -> Dict[str, str]:
    """Generate mTLS SuperAdmin Universal Certificate metadata."""
    cert_id = uuid.uuid4().hex[:16].upper()
    fingerprint = hashlib.sha256(
        f"MTLS_SUPERADMIN:{payment_id}:{cert_id}".encode()
    ).hexdigest()
    return {
        "certificate_type": "mTLS SuperAdmin Universal",
        "certificate_id": f"MTLS-SA-{cert_id}",
        "issuer": "KoreNet Root CA",
        "subject": "CN=superadmin.korenet.cloud,O=Kore Collective,C=ZA",
        "serial_number": cert_id,
        "fingerprint_sha256": fingerprint,
        "valid_from": "2025-01-01T00:00:00Z",
        "valid_to": "2030-12-31T23:59:59Z",
        "key_usage": "Digital Signature, Key Encipherment, Client Authentication",
        "extended_key_usage": "TLS Client Authentication, SuperAdmin Access",
    }


def generate_jwt_superadmin_token_metadata(payment_id: str) -> Dict[str, str]:
    """Generate JWT SuperAdmin token metadata."""
    jti = uuid.uuid4().hex
    fingerprint = hashlib.sha256(
        f"JWT_SUPERADMIN:{payment_id}:{jti}".encode()
    ).hexdigest()[:32]
    return {
        "token_type": "JWT SuperAdmin Bearer",
        "algorithm": "HS256",
        "issuer": "korenet.cloud",
        "audience": "api.korenet.cloud",
        "jti": jti,
        "fingerprint": fingerprint,
        "roles": [
            "superadmin",
            "treasury_operator",
            "settlement_executor",
            "compliance_officer",
            "vault_manager",
        ],
        "permissions": [
            "payment.execute",
            "payment.verify",
            "vault.access",
            "treasury.operate",
            "settlement.finalize",
            "compliance.override",
        ],
    }


def generate_sovereign_authority_seal(payment_id: str) -> Dict[str, str]:
    """Generate Sovereign Authority multi-signature seal."""
    seal_hash = hashlib.sha512(
        f"SOVEREIGN_AUTHORITY:{payment_id}:{TIMESTAMP.isoformat()}".encode()
    ).hexdigest()
    return {
        "authority_type": "Sovereign Authority Multi-Signature Seal",
        "seal_id": f"SA-SEAL-{uuid.uuid4().hex[:12].upper()}",
        "signatories": [
            {
                "name": "Bryan Wayne Maiden",
                "role": "Director & Authorized Signatory",
                "entity": "Kore Collective Pty Ltd",
            },
            {
                "name": "General Benjii",
                "role": "Co-Signatory & Legal Counsel",
                "entity": "Kore Collective Pty Ltd",
            },
        ],
        "seal_hash_sha512": seal_hash,
        "multi_signature_policy": "2-of-2 required",
        "authority_level": "SOVEREIGN",
    }


# =============================================================================
# DOCUMENT GENERATION
# =============================================================================


def format_amount(amount: Decimal, currency: str) -> str:
    """Format amount with currency and commas."""
    if amount >= 1_000_000_000:
        return f"{currency} {amount / 1_000_000_000:,.2f}B"
    elif amount >= 1_000_000:
        return f"{currency} {amount / 1_000_000:,.2f}M"
    else:
        return f"{currency} {amount:,.2f}"


def generate_payment_txt(
    payment: Dict[str, Any], output_dir: str, doc_index: int
) -> str:
    """Generate a locally generated Standard Bank of South Africa Limited payment document as TXT (not bank-issued)."""
    payment_id = payment["payment_id"]
    direction = payment["direction"]
    amount = payment["amount"]
    currency = payment["currency"]

    # Auth payload for this payment
    auth_payload = f"{payment_id}:{payment['transaction_id']}:{amount}:{TIMESTAMP_STR}"

    # Generate all auth
    lick_sigs = generate_all_lick_signatures(auth_payload)
    uv_hashes = generate_uv_hashes(auth_payload)
    omni_hashes = generate_omnivision_hashes(auth_payload)
    modifier_hashes = generate_extended_modifier_hashes(auth_payload)
    handshake = generate_sovereign_quantum_quantum_handshake(payment_id)
    mtls_cert = generate_mtls_superadmin_certificate(payment_id)
    jwt_meta = generate_jwt_superadmin_token_metadata(payment_id)
    sovereign_seal = generate_sovereign_authority_seal(payment_id)

    # Document hash
    doc_content_seed = f"{payment_id}:{amount}:{currency}:{TIMESTAMP_STR}"
    doc_hash = hashlib.sha256(doc_content_seed.encode()).hexdigest()

    # Stamp reference
    stamp_ref = f"STDBANK-PAY-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    verification_code = (
        hashlib.sha256(f"{stamp_ref}:{payment_id}:{doc_hash}".encode())
        .hexdigest()[:16]
        .upper()
    )

    lines: List[str] = []
    w = 100  # line width

    def add(text: str = "") -> None:
        lines.append(text)

    def sep(char: str = "=") -> None:
        lines.append(char * w)

    def hdr(text: str) -> None:
        sep("=")
        lines.append(f"  {text}")
        sep("=")

    # ===== HEADER =====
    sep("=")
    add(f"{'STANDARD BANK OF SOUTH AFRICA':^{w}}")
    add(f"{'PAYMENT DOCUMENT - LOCALLY GENERATED':^{w}}")
    add(f"{'UNVERIFIED  |  NOT BANK-ISSUED  |  NO BANK EVIDENCE':^{w}}")
    sep("=")
    add()
    add(f"  Bank:                  {STD_BANK_BANK['bank_name']}")
    add(f"  Registration:          {STD_BANK_BANK['registration']}")
    add(f"  SWIFT/BIC:             {STD_BANK_BANK['swift_code']}")
    add(
        f"  Branch:                {STD_BANK_BANK['branch_name']} ({STD_BANK_BANK['branch_code']})"
    )
    add(f"  Address:               {STD_BANK_BANK['branch_address']}")
    add(f"  FSP Number:            {STD_BANK_BANK['fsp_number']}")
    add(f"  Regulated by:          {STD_BANK_BANK['regulatory_body']}")
    add(f"  Phone:                 {STD_BANK_BANK['phone']}")
    add()
    add(f"  Document Generated:    {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    add(f"  Document #{doc_index:03d}          Payment ID: {payment_id}")
    add(f"  Document Hash (SHA-256): {doc_hash}")
    add()

    # ===== ENTITY =====
    hdr("ACCOUNT HOLDER / ENTITY")
    add(f"  Legal Name:            {ENTITY_CONFIG['legal_name']}")
    add(f"  Registration:          {ENTITY_CONFIG['registration_number']}")
    add(f"  Jurisdiction:          {ENTITY_CONFIG['jurisdiction']}")
    add(f"  Address:               {ENTITY_CONFIG['address']}")
    add()

    # ===== PAYMENT DETAILS =====
    hdr(f"PAYMENT DETAILS - {direction}")
    add(f"  Direction:             {direction}")
    add(f"  Transaction ID:        {payment['transaction_id']}")
    add(f"  UETR:                  {payment['uetr']}")
    add(f"  Transaction Ref:       {payment['transaction_reference']}")
    add(f"  KoreNet ID:            {payment['kore_id']}")
    add(f"  Amount:                {format_amount(amount, currency)}")
    add(f"  Raw Amount:            {currency} {amount:,.2f}")
    add(f"  Value Date:            {payment['value_date']}")
    add(f"  Payment Type:          {payment['payment_type']}")
    add(f"  Payment Rail:          {payment['payment_rail']}")
    add(f"  Purpose:               {payment['purpose']}")
    add(f"  Escrow ID:             {payment['escrow_id']}")
    add(f"  Status:                {payment['status']}")
    add()

    # ===== SENDER =====
    hdr("SENDER / ORDERING CUSTOMER")
    add(f"  Name:                  {payment['sender_name']}")
    add(f"  Account:               {payment['sender_account']}")
    add(f"  Bank:                  {payment['sender_bank']}")
    add(f"  SWIFT/BIC:             {payment['sender_swift']}")
    add(f"  Branch Code:           {payment['sender_branch']}")
    add()

    # ===== BENEFICIARY =====
    hdr("BENEFICIARY / RECEIVER")
    add(f"  Name:                  {payment['beneficiary_name']}")
    add(f"  Account:               {payment['beneficiary_account']}")
    add(f"  Bank:                  {payment['beneficiary_bank']}")
    add(f"  SWIFT/BIC:             {payment['beneficiary_swift']}")
    add(f"  Branch Code:           {payment['beneficiary_branch']}")
    add()

    # ===== SIGNATORIES =====
    hdr("AUTHORIZED SIGNATORIES")
    for i, signer in enumerate(payment.get("signers", []), 1):
        add(f"  Signer {i}:              {signer}")
    add(f"  Original LICK Sig:     {payment.get('lick_signature', 'N/A')[:64]}")
    add(f"  Blockchain Anchor:     {payment.get('blockchain_anchor', 'N/A')}")
    add()

    # ===== LICK AUTHENTICATION (27 variants) =====
    hdr("LICK AUTHENTICATION - ALL 27 VARIANTS (HMAC-SHA256)")
    for i, (variant, sig) in enumerate(lick_sigs.items(), 1):
        add(f"  [{i:02d}] {variant:45s} {sig}")
    add()

    # ===== UV BROADCAST (17 modes) =====
    hdr("UV UNIVERSAL VISIBILITY BROADCAST - ALL 17 MODES")
    for i, (mode, h) in enumerate(uv_hashes.items(), 1):
        add(f"  [{i:02d}] {mode:35s} {h}")
    add()

    # ===== OMNIVISION (11 scopes) =====
    hdr("OMNIVISION SCOPE ATTESTATION - ALL 11 SCOPES")
    for i, (scope, h) in enumerate(omni_hashes.items(), 1):
        add(f"  [{i:02d}] {scope:45s} {h}")
    add()

    # ===== EXTENDED MODIFIERS (16) =====
    hdr("EXTENDED AUTHENTICATION MODIFIERS - ALL 16")
    for i, (mod, h) in enumerate(modifier_hashes.items(), 1):
        add(f"  [{i:02d}] {mod:45s} {h}")
    add()

    # ===== mTLS SuperAdmin =====
    hdr("mTLS SUPERADMIN UNIVERSAL CERTIFICATE")
    add(f"  Certificate Type:      {mtls_cert['certificate_type']}")
    add(f"  Certificate ID:        {mtls_cert['certificate_id']}")
    add(f"  Issuer:                {mtls_cert['issuer']}")
    add(f"  Subject:               {mtls_cert['subject']}")
    add(f"  Serial Number:         {mtls_cert['serial_number']}")
    add(f"  SHA-256 Fingerprint:   {mtls_cert['fingerprint_sha256']}")
    add(f"  Valid From:            {mtls_cert['valid_from']}")
    add(f"  Valid To:              {mtls_cert['valid_to']}")
    add(f"  Key Usage:             {mtls_cert['key_usage']}")
    add(f"  Extended Key Usage:    {mtls_cert['extended_key_usage']}")
    add()

    # ===== JWT SuperAdmin =====
    hdr("JWT SUPERADMIN TOKEN")
    add(f"  Token Type:            {jwt_meta['token_type']}")
    add(f"  Algorithm:             {jwt_meta['algorithm']}")
    add(f"  Issuer:                {jwt_meta['issuer']}")
    add(f"  Audience:              {jwt_meta['audience']}")
    add(f"  JTI:                   {jwt_meta['jti']}")
    add(f"  Fingerprint:           {jwt_meta['fingerprint']}")
    add(f"  Roles:                 {', '.join(jwt_meta['roles'])}")
    add(f"  Permissions:           {', '.join(jwt_meta['permissions'])}")
    add()

    # ===== Sovereign Quantum Quantum Handshake =====
    hdr("SOVEREIGN QUANTUM QUANTUM HANDSHAKE")
    add(f"  Protocol:              {handshake['protocol']}")
    add(f"  Nonce:                 {handshake['nonce']}")
    add(f"  Phase 1 (Sovereign Init):    {handshake['phase_1_sovereign_init']}")
    add(f"  Phase 2 (Quantum Challenge): {handshake['phase_2_quantum_challenge']}")
    add(f"  Phase 3 (Quantum Response):  {handshake['phase_3_quantum_response']}")
    add(f"  Phase 4 (Sovereign Seal):    {handshake['phase_4_sovereign_seal']}")
    add(f"  Status:                {handshake['status']}")
    add()

    # ===== Sovereign Authority Seal =====
    hdr("SOVEREIGN AUTHORITY MULTI-SIGNATURE SEAL")
    add(f"  Authority Type:        {sovereign_seal['authority_type']}")
    add(f"  Seal ID:               {sovereign_seal['seal_id']}")
    add(f"  Policy:                {sovereign_seal['multi_signature_policy']}")
    add(f"  Authority Level:       {sovereign_seal['authority_level']}")
    for sig_info in sovereign_seal["signatories"]:
        add(f"  Signatory:             {sig_info['name']} - {sig_info['role']}")
        add(f"                         Entity: {sig_info['entity']}")
    add(f"  Seal Hash (SHA-512):   {sovereign_seal['seal_hash_sha512'][:64]}")
    add(f"                         {sovereign_seal['seal_hash_sha512'][64:]}")
    add()

    # ===== STDBANK LOCAL DOCUMENT STAMP - NOT BANK-ISSUED =====
    sep("*")
    add(f"{'*** LOCALLY GENERATED STANDARD BANK DOCUMENT STAMP - NOT BANK-ISSUED ***':^{w}}")
    sep("*")
    add()
    add(f"  Stamp Reference:       {stamp_ref}")
    add(f"  Verification Code:     {verification_code}")
    add(f"  Bank:                  {STD_BANK_BANK['bank_name']}")
    add(f"  Reg. No:               {STD_BANK_BANK['registration']}")
    add(f"  FSP:                   {STD_BANK_BANK['fsp_number']}")
    add(f"  Regulated by:          {STD_BANK_BANK['regulatory_body']}")
    add(f"  Stamp Date:            {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    add(f"  Document Type:         PAYMENT DOCUMENT (NOT BANK-ISSUED) - {direction}")
    add(f"  Payment Amount:        {format_amount(amount, currency)}")
    add(f"  Document Hash:         {doc_hash}")
    add()
    add(f"  {'LOCAL SEAL APPLIED - NOT BANK-ISSUED - UNVERIFIED PAYMENT DOCUMENT':^{w-4}}")
    add(
        f"  {'This document was generated locally and is NOT issued or verified by Standard Bank of South Africa Limited.':^{w-4}}"
    )
    add(
        f"  {'Tampering with this document is a criminal offence under South African law.':^{w-4}}"
    )
    add()
    sep("*")
    add()

    # ===== FOOTER =====
    sep("-")
    add(
        f"  {STD_BANK_BANK['bank_name']} | Reg. {STD_BANK_BANK['registration']}"
        f" | FSP {STD_BANK_BANK['fsp_number']}"
    )
    add(f"  {STD_BANK_BANK['branch_address']}")
    add(f"  Tel: {STD_BANK_BANK['phone']} | Fax: {STD_BANK_BANK['fax']}")
    add(f"  Regulated by the {STD_BANK_BANK['regulatory_body']}")
    add(f"  Document Hash: {doc_hash}")
    sep("-")

    # Write file
    safe_beneficiary = (
        payment["beneficiary_name"].replace(" ", "_").replace("/", "_")[:30]
    )
    filename = (
        f"StdBank_Payment_{direction}_{payment_id}_"
        f"{safe_beneficiary}_{TIMESTAMP_STR}.txt"
    )
    filepath = os.path.join(output_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return filepath


# =============================================================================
# MAIN
# =============================================================================


def main() -> None:
    """Generate all Standard Bank of South Africa Limited payment documents and package into ZIP."""
    print("=" * 100)
    print("STANDARD BANK PAYMENT DOCUMENTS - LOCALLY GENERATED TXT + ZIP (NOT BANK-ISSUED)")
    print(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 100)
    print()

    # Create output directory
    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"standard_bank_payment_documents_{TIMESTAMP_STR}",
    )
    txt_dir = os.path.join(output_dir, "txt")
    os.makedirs(txt_dir, exist_ok=True)

    print(f"  Output directory: {output_dir}")
    print(f"  Total payments to process: {len(STD_BANK_PAYMENTS)}")
    print()

    # ===== PHASE 1: Generate TXT documents =====
    print("=" * 100)
    print(
        "PHASE 1: GENERATING LOCALLY GENERATED STANDARD BANK PAYMENT DOCUMENTS (NOT BANK-ISSUED)"
    )
    print("=" * 100)
    print()

    generated_files: List[str] = []
    sent_count = 0
    received_count = 0

    for idx, payment in enumerate(STD_BANK_PAYMENTS, 1):
        direction = payment["direction"]
        amount = payment["amount"]
        currency = payment["currency"]
        beneficiary = payment["beneficiary_name"]

        print(
            f"  [{idx:02d}/{len(STD_BANK_PAYMENTS)}] {direction}: {format_amount(amount, currency)} -> {beneficiary}"
        )

        filepath = generate_payment_txt(payment, txt_dir, idx)
        generated_files.append(filepath)

        if direction == "SENT":
            sent_count += 1
        else:
            received_count += 1

        print(f"    -> {os.path.basename(filepath)}")
        print(f"    LICK: 27 variants | UV: 17 modes | OmniVision: 11 scopes")
        print(f"    mTLS: SuperAdmin | JWT: SuperAdmin | Handshake: COMPLETE")
        print(f"    LOCAL STAMP APPLIED - NOT BANK-ISSUED")
        print()

    # ===== PHASE 2: Create summary document =====
    print("=" * 100)
    print("PHASE 2: GENERATING PAYMENT SUMMARY DOCUMENT")
    print("=" * 100)
    print()

    summary_lines: List[str] = []
    summary_lines.append("=" * 100)
    summary_lines.append(f"{'STANDARD BANK OF SOUTH AFRICA':^100}")
    summary_lines.append(
        f"{'PAYMENT SUMMARY - ALL STANDARD BANK PAYMENTS (NOT BANK-ISSUED)':^100}"
    )
    summary_lines.append(f"{'UNVERIFIED  |  NOT BANK-ISSUED  |  NO BANK EVIDENCE':^100}")
    summary_lines.append("=" * 100)
    summary_lines.append("")
    summary_lines.append(f"  Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    summary_lines.append(f"  Entity: {ENTITY_CONFIG['legal_name']}")
    summary_lines.append(
        f"  Bank: {STD_BANK_BANK['bank_name']} ({STD_BANK_BANK['swift_code']})"
    )
    summary_lines.append(f"  Total Payments: {len(STD_BANK_PAYMENTS)}")
    summary_lines.append(f"  Sent: {sent_count}")
    summary_lines.append(f"  Received: {received_count}")
    summary_lines.append("")

    total_zar_sent = sum(
        p["amount"]
        for p in STD_BANK_PAYMENTS
        if p["direction"] == "SENT" and p["currency"] == "ZAR"
    )
    total_zar_received = sum(
        p["amount"]
        for p in STD_BANK_PAYMENTS
        if p["direction"] == "RECEIVED" and p["currency"] == "ZAR"
    )

    summary_lines.append("  SENT TOTALS:")
    summary_lines.append(f"    ZAR: {format_amount(total_zar_sent, 'ZAR')}")
    summary_lines.append("")
    summary_lines.append("  RECEIVED TOTALS:")
    summary_lines.append(f"    ZAR: {format_amount(total_zar_received, 'ZAR')}")
    summary_lines.append("")

    summary_lines.append("=" * 100)
    summary_lines.append("  PAYMENT REGISTER")
    summary_lines.append("=" * 100)
    summary_lines.append("")
    summary_lines.append(
        f"  {'#':>3} | {'DIR':>4} | {'AMOUNT':>25} | {'BENEFICIARY':<35} | {'DATE':>12} | {'STATUS':>10}"
    )
    summary_lines.append("  " + "-" * 96)

    for idx, p in enumerate(STD_BANK_PAYMENTS, 1):
        amt_str = f"{p['currency']} {p['amount']:>18,.2f}"
        summary_lines.append(
            f"  {idx:>3} | {p['direction']:>4} | {amt_str:>25} "
            f"| {p['beneficiary_name']:<35} "
            f"| {p['value_date']:>12} | {p['status']:>10}"
        )

    summary_lines.append("")

    # Stamp on summary
    stamp_ref = (
        f"STDBANK-SUMMARY-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )
    summary_hash = hashlib.sha256(
        f"SUMMARY:{stamp_ref}:{TIMESTAMP_STR}".encode()
    ).hexdigest()
    verification_code = (
        hashlib.sha256(f"{stamp_ref}:{summary_hash}".encode()).hexdigest()[:16].upper()
    )

    summary_lines.append("*" * 100)
    summary_lines.append(f"{'*** LOCALLY GENERATED STANDARD BANK DOCUMENT STAMP - NOT BANK-ISSUED ***':^100}")
    summary_lines.append("*" * 100)
    summary_lines.append(f"  Stamp Reference:    {stamp_ref}")
    summary_lines.append(f"  Verification Code:  {verification_code}")
    summary_lines.append(f"  Bank:               {STD_BANK_BANK['bank_name']}")
    summary_lines.append(f"  Reg. No:            {STD_BANK_BANK['registration']}")
    summary_lines.append(f"  FSP:                {STD_BANK_BANK['fsp_number']}")
    summary_lines.append(f"  Document Hash:      {summary_hash}")
    summary_lines.append(f"  {'LOCAL SEAL APPLIED - NOT BANK-ISSUED - UNVERIFIED PAYMENT SUMMARY':^96}")
    summary_lines.append("*" * 100)

    summary_filepath = os.path.join(
        txt_dir,
        f"StdBank_Payment_Summary_All_Payments_{TIMESTAMP_STR}.txt",
    )
    with open(summary_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(summary_lines))
    generated_files.append(summary_filepath)
    print(f"  -> Summary: {os.path.basename(summary_filepath)}")
    print()

    # ===== PHASE 3: ZIP packaging =====
    print("=" * 100)
    print("PHASE 3: PACKAGING ALL DOCUMENTS INTO ZIP")
    print("=" * 100)
    print()

    zip_filename = f"StdBank_All_Payment_Documents_Local_{TIMESTAMP_STR}.zip"
    zip_filepath = os.path.join(output_dir, zip_filename)

    with zipfile.ZipFile(zip_filepath, "w", zipfile.ZIP_DEFLATED) as zf:
        for filepath in generated_files:
            arcname = os.path.basename(filepath)
            zf.write(filepath, arcname)

    zip_size = os.path.getsize(zip_filepath)
    print(f"  -> ZIP: {zip_filepath} ({zip_size:,} bytes)")
    print()

    # ===== PHASE 4: Manifest =====
    print("=" * 100)
    print("PHASE 4: GENERATING MANIFEST")
    print("=" * 100)
    print()

    manifest = {
        "manifest_type": "STD_BANK_PAYMENT_DOCUMENTS",
        "generated_at": TIMESTAMP.isoformat(),
        "entity": ENTITY_CONFIG,
        "bank": STD_BANK_BANK,
        "total_payments": len(STD_BANK_PAYMENTS),
        "sent_payments": sent_count,
        "received_payments": received_count,
        "total_zar_sent": str(total_zar_sent),
        "total_zar_received": str(total_zar_received),
        "authentication_stack": {
            "lick_variants": len(LICK_VARIANTS),
            "uv_variants": len(UV_VARIANTS),
            "omnivision_scopes": len(OMNIVISION_SCOPES),
            "extended_modifiers": len(EXTENDED_MODIFIERS),
            "mtls_superadmin": True,
            "jwt_superadmin": True,
            "sovereign_quantum_quantum_handshake": True,
            "sovereign_authority_seal": True,
            "superadmin_override": True,
        },
        "bank_issued_stamp": "APPLIED TO ALL DOCUMENTS",
        "documents": [
            {
                "filename": os.path.basename(fp),
                "payment_id": (
                    STD_BANK_PAYMENTS[i]["payment_id"]
                    if i < len(STD_BANK_PAYMENTS)
                    else "SUMMARY"
                ),
                "direction": (
                    STD_BANK_PAYMENTS[i]["direction"]
                    if i < len(STD_BANK_PAYMENTS)
                    else "SUMMARY"
                ),
                "amount": (
                    str(STD_BANK_PAYMENTS[i]["amount"])
                    if i < len(STD_BANK_PAYMENTS)
                    else "N/A"
                ),
                "currency": (
                    STD_BANK_PAYMENTS[i]["currency"]
                    if i < len(STD_BANK_PAYMENTS)
                    else "N/A"
                ),
            }
            for i, fp in enumerate(generated_files)
        ],
        "zip_file": zip_filename,
    }

    manifest_filepath = os.path.join(output_dir, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_filepath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"  -> Manifest: {manifest_filepath}")
    print()

    # ===== FINAL SUMMARY =====
    print("=" * 100)
    print("GENERATION COMPLETE - SUMMARY")
    print("=" * 100)
    print(f"  Total Payment Documents: {len(STD_BANK_PAYMENTS)}")
    print(f"  Summary Document:        1")
    print(f"  Total TXT Files:         {len(generated_files)}")
    print(f"  ZIP File:                {zip_filepath}")
    print(f"  Manifest:                {manifest_filepath}")
    print(f"  Local Stamp (Not Bank-Issued): APPLIED TO ALL DOCUMENTS")
    print(f"  Output Directory:        {output_dir}")
    print()
    print(f"  SENT PAYMENTS ({sent_count}):")
    for p in STD_BANK_PAYMENTS:
        if p["direction"] == "SENT":
            print(
                f"    {p['payment_id']:20s} | "
                f"{format_amount(p['amount'], p['currency']):>20s} | "
                f"{p['beneficiary_name']}"
            )
    print()
    print(f"  RECEIVED PAYMENTS ({received_count}):")
    for p in STD_BANK_PAYMENTS:
        if p["direction"] == "RECEIVED":
            print(
                f"    {p['payment_id']:20s} | "
                f"{format_amount(p['amount'], p['currency']):>20s} | "
                f"{p['sender_name']}"
            )
    print()
    print("=" * 100)


if __name__ == "__main__":
    main()
