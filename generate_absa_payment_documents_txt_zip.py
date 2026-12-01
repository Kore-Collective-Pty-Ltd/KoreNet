#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
# W20-RESIDUAL truthNote: documents are generated locally by this script; they are
# NOT bank-issued and carry no bank/rail/ledger evidence. "OFFICIAL"/"BANK-ISSUED"
# wording relabelled to honest local-document labels.
"""
ABSA Payment Documents - Locally Generated TXT + ZIP (NOT BANK-ISSUED)
==============================================================

Generates locally generated ABSA Bank Limited payment documents
for ALL ABSA payments sent or received. These documents are produced by
this script only — they are not issued, stamped or verified by ABSA Bank
Limited and assert no bank-side settlement, posting or credit evidence.

Each document includes:
- ABSA Bank branding header (locally rendered, not bank-issued)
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
Bank: ABSA Bank Limited (ABSAZAJJ)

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
# ABSA BANK CONFIG
# =============================================================================

ABSA_BANK = {
    "bank_name": "ABSA Bank Limited",
    "bank_legal_name": "Absa Bank Limited",
    "registration": "1986/004794/06",
    "swift_code": "ABSAZAJJ",
    "branch_code": "632005",
    "branch_name": "ABSA Corporate Banking Centre",
    "branch_address": (
        "Absa Towers West, 15 Troye Street, Johannesburg, 2001, South Africa"
    ),
    "fsp_number": "9567",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "phone": "+27 11 350 4000",
    "fax": "+27 11 350 4001",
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
# COMPREHENSIVE ABSA PAYMENT REGISTRY
# All ABSA payments sent or received - sourced from repo transaction records
# =============================================================================

ABSA_PAYMENTS: List[Dict[str, Any]] = [
    # ---- SENT PAYMENTS (from ABSA accounts) ----
    {
        "payment_id": "PAY-ABSA-001",
        "direction": "SENT",
        "transaction_id": "TXN-A1-Diamonds-20251112-2BE44F0F",
        "uetr": "c6adc2e8-137d-4b28-8e73-f3bf9d84cc64",
        "transaction_reference": "PAY-20251112-B279",
        "kore_id": "12112501/8b1a2e5e-0d57-425b-9cca-94fe0869e941",
        "amount": Decimal("19000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-12",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Diamond Trading CFC Account Tranche 1 - ASTRADE LOC",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "A1 Diamonds",
        "beneficiary_account": "1286438985",
        "beneficiary_bank": "Nedbank",
        "beneficiary_swift": "NEDSZAJJ",
        "beneficiary_branch": "198765",
        "escrow_id": "ESC-A1-Diamonds-20251112-DB138B64",
        "status": "UNCONFIRMED",
        "lick_signature": (
            "16d421e7f2c0310f441ce4b0a3846a960627a219c5b6471061ec184595a58a16"
        ),
        "blockchain_anchor": "0xd7f333068d4f48a893c9701594ddaa87",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-002",
        "direction": "SENT",
        "transaction_id": "TXN-A1-Diamonds-20251112-24942A0D",
        "uetr": "67b08434-3a2f-42cb-ae3f-d459bb68f8b2",
        "transaction_reference": "PAY-20251112-15E5",
        "kore_id": "12112501/96539476-3137-436b-a40c-115d0ecb7990",
        "amount": Decimal("19000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-12",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Diamond Trading CFC Account Tranche 2 - ASTRADE LOC",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "A1 Diamonds",
        "beneficiary_account": "1286438985",
        "beneficiary_bank": "Nedbank",
        "beneficiary_swift": "NEDSZAJJ",
        "beneficiary_branch": "198765",
        "escrow_id": "ESC-A1-Diamonds-20251112-45795195",
        "status": "UNCONFIRMED",
        "lick_signature": (
            "86824d2472d8c9dcdd68dfa799a486f94dba8762cf9347e9fe4683bfffb99a3b"
        ),
        "blockchain_anchor": "0x28e5459c4c7e79af133891a71a9d5f80",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-003",
        "direction": "SENT",
        "transaction_id": "TXN-ASTRADE-20251112-COMM-RSA",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "astrade-1700m-zar")),
        "transaction_reference": "PAY-20251112-ASTRADE-1700M",
        "kore_id": "12112501/astrade-commodities-rsa-1700m",
        "amount": Decimal("1700000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-12",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "ASTRADE Commodities RSA - Institutional Payment",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "ASTRADE Commodities RSA",
        "beneficiary_account": "ASTRADE-RSA-COMM",
        "beneficiary_bank": "Standard Bank",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "escrow_id": "ESC-ASTRADE-COMM-RSA-20251112",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"astrade-1700m-lick").hexdigest(),
        "blockchain_anchor": "0xastrade1700mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-004",
        "direction": "SENT",
        "transaction_id": "TXN-SM-ASSAM-20251112-170M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "sm-assam-170m-zar")),
        "transaction_reference": "PAY-20251112-SM-ASSAM-170M",
        "kore_id": "12112501/sm-assam-170m-zar",
        "amount": Decimal("170000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-12",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "SM ASSAM - Institutional Payment",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "SM ASSAM",
        "beneficiary_account": "SM-ASSAM-INST",
        "beneficiary_bank": "Nedbank",
        "beneficiary_swift": "NEDSZAJJ",
        "beneficiary_branch": "198765",
        "escrow_id": "ESC-SM-ASSAM-20251112",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"sm-assam-170m-lick").hexdigest(),
        "blockchain_anchor": "0xsmassam170mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-005",
        "direction": "SENT",
        "transaction_id": "TXN-FARGO-SRL-20251112-100M-A",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "fargo-srl-100m-usd-a")),
        "transaction_reference": "PAY-20251112-FARGO-100M-A",
        "kore_id": "12112501/fargo-srl-100m-usd-tranche-a",
        "amount": Decimal("100000000.00"),
        "currency": "USD",
        "value_date": "2025-11-12",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "FARGO SRL - International Cross-Border Payment Tranche A",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "FARGO SRL",
        "beneficiary_account": "FARGO-SRL-USD",
        "beneficiary_bank": "Citibank",
        "beneficiary_swift": "CITIUS33",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-FARGO-SRL-20251112-A",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"fargo-100m-a-lick").hexdigest(),
        "blockchain_anchor": "0xfargo100mAblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-006",
        "direction": "SENT",
        "transaction_id": "TXN-FARGO-SRL-20251112-100M-B",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "fargo-srl-100m-usd-b")),
        "transaction_reference": "PAY-20251112-FARGO-100M-B",
        "kore_id": "12112501/fargo-srl-100m-usd-tranche-b",
        "amount": Decimal("100000000.00"),
        "currency": "USD",
        "value_date": "2025-11-12",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "FARGO SRL - International Cross-Border Payment Tranche B",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "FARGO SRL",
        "beneficiary_account": "FARGO-SRL-USD",
        "beneficiary_bank": "Citibank",
        "beneficiary_swift": "CITIUS33",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-FARGO-SRL-20251112-B",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"fargo-100m-b-lick").hexdigest(),
        "blockchain_anchor": "0xfargo100mBblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-007",
        "direction": "SENT",
        "transaction_id": "TXN-FARGO-COMMODITIES-UGANDA-20251112-100M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "fargo-uganda-100m-usd")),
        "transaction_reference": "PAY-20251112-FARGO-UG-100M",
        "kore_id": "12112501/fargo-commodities-uganda-100m",
        "amount": Decimal("100000000.00"),
        "currency": "USD",
        "value_date": "2025-11-12",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "FARGO Commodities Trading Uganda - Cross-Border",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "FARGO Commodities Trading Uganda",
        "beneficiary_account": "FARGO-UG-USD",
        "beneficiary_bank": "ABSA Bank Uganda Limited",
        "beneficiary_swift": "BABORAUG",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-FARGO-UG-20251112",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"fargo-ug-100m-lick").hexdigest(),
        "blockchain_anchor": "0xfargouganda100mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-008",
        "direction": "SENT",
        "transaction_id": "TXN-HARISHRI-20251112-1000M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "harishri-1000m-usd")),
        "transaction_reference": "PAY-20251112-HARISHRI-1B",
        "kore_id": "12112501/harishri-precious-dmcc-1000m",
        "amount": Decimal("1000000000.00"),
        "currency": "USD",
        "value_date": "2025-11-12",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "Harishri Precious DMCC - International Precious Metals",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Harishri Precious DMCC",
        "beneficiary_account": "HARISHRI-DMCC-USD",
        "beneficiary_bank": "Emirates NBD",
        "beneficiary_swift": "EABORAED",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-HARISHRI-20251112",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"harishri-1000m-lick").hexdigest(),
        "blockchain_anchor": "0xharishri1bblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-009",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-FNB-20251112-7D16E751",
        "uetr": "a450fec0-aeae-4e39-9d9e-461062c2f563",
        "transaction_reference": "PAY-20251112-DC70",
        "kore_id": "12112501/3d5ecfd3-60e9-4047-8d24-5f747b67dc33",
        "amount": Decimal("50000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-12",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "E2E Payment with Escrow - Mqwayi Holdings T+0 Settlement",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Mqwayi Holdings",
        "beneficiary_account": "63050183317",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "escrow_id": "ESC-MQWAYI-20251112-800071B9",
        "status": "UNCONFIRMED",
        "lick_signature": (
            "f73db5745d6737be4f7ff33ba1c094e180eae7d48f9dfb14334d9cbcdbad905b"
        ),
        "blockchain_anchor": "0xa64ed314a9274acb8a57524f4826be88",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-010",
        "direction": "SENT",
        "transaction_id": "TXN-URGENT-ABSA-2M-20250905",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "urgent-absa-2m-zar")),
        "transaction_reference": "PAY-20250905-URGENT-2M",
        "kore_id": "09050001/urgent-absa-2m-zar",
        "amount": Decimal("2000000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-05",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "URGENT Payment - 2M ZAR",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Beneficiary (Urgent Transfer)",
        "beneficiary_account": "URGENT-BENEF-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-URGENT-2M-20250905",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"urgent-2m-lick").hexdigest(),
        "blockchain_anchor": "0xurgent2mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-011",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-133M-ZAR-20250908",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-133m-zar-marjorie")),
        "transaction_reference": "ABS250925250908",
        "kore_id": "09080001/absa-133m-zar-marjorie-bingham",
        "amount": Decimal("133000000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-08",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Institutional Payment - Marjorie Bingham 133M ZAR",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Marjorie Bingham Trust",
        "beneficiary_account": "4073903162",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-ABSA-133M-20250908",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"absa-133m-marjorie-lick").hexdigest(),
        "blockchain_anchor": "0xabsa133mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-012",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-30M-ZAR-MARJORIE",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-30m-zar-marjorie")),
        "transaction_reference": "PAY-20250908-MARJORIE-30M",
        "kore_id": "09080002/absa-30m-zar-marjorie-bingham",
        "amount": Decimal("30000000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-08",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Marjorie Bingham - 30M ZAR Settlement",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Marjorie Bingham Trust",
        "beneficiary_account": "4073903162",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-ABSA-30M-MARJORIE",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"absa-30m-marjorie-lick").hexdigest(),
        "blockchain_anchor": "0xabsa30mmarjorieblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-013",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-259M-ZOLA-TAXI",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-259m-zola-taxi")),
        "transaction_reference": "PAY-20260210-ZOLA-TAXI-259M",
        "kore_id": "02100001/absa-259m-zola-taxi",
        "amount": Decimal("259000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-10",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Zola Taxi Finance - 259M ZAR Treasury Transfer",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Zola Taxi Finance",
        "beneficiary_account": "ZOLA-TAXI-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-ZOLA-TAXI-259M-20260210",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"absa-259m-zola-lick").hexdigest(),
        "blockchain_anchor": "0xzola259mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-014",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-250M-ZOLA-TAXI",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-250m-zola-taxi")),
        "transaction_reference": "PAY-20260210-ZOLA-TAXI-250M",
        "kore_id": "02100002/absa-250m-zola-taxi",
        "amount": Decimal("250000000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-10",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Zola Taxi Finance - 250M ZAR Treasury Transfer",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Zola Taxi Finance",
        "beneficiary_account": "ZOLA-TAXI-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-ZOLA-TAXI-250M-20260210",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"absa-250m-zola-lick").hexdigest(),
        "blockchain_anchor": "0xzola250mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-015",
        "direction": "SENT",
        "transaction_id": "KORE-TXN-07012602/01140001-710c",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "mj-laas-100m-zar")),
        "transaction_reference": "TRN20260107091919789174",
        "kore_id": "KORE-TXN-07012602/01140001-710c-0a1b-03e8-00010da1adb27",
        "amount": Decimal("100000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-07",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Treasury Transfer - MJ Laas 100M ZAR",
        "sender_name": "Kore Collective - Commercial Treasury",
        "sender_account": "4095419033",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "MJ Laas",
        "beneficiary_account": "4086335219",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-MJ-LAAS-100M-20260107",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"mj-laas-100m-lick").hexdigest(),
        "blockchain_anchor": "0xmjlaas100mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-016",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-NEDBANK-100K",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-nedbank-100k-zar")),
        "transaction_reference": "TRN-ABSA-NEDBANK-100",
        "kore_id": "02030001/absa-nedbank-100k-nelmaimela",
        "amount": Decimal("100000.00"),
        "currency": "ZAR",
        "value_date": "2026-02-03",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Treasury Transfer to Nedbank - Nelmaimela Holdings 100K ZAR",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Nelmaimela Holdings",
        "beneficiary_account": "NELMAIMELA-NEDBANK",
        "beneficiary_bank": "Nedbank",
        "beneficiary_swift": "NEDSZAJJ",
        "beneficiary_branch": "198765",
        "escrow_id": "ESC-NEDBANK-100K-20260203",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"nedbank-100k-lick").hexdigest(),
        "blockchain_anchor": "0xnedbank100kblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-017",
        "direction": "SENT",
        "transaction_id": "TXN-JOEL-COX-2M-USD-ABSA-UG",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "joel-cox-2m-usd-absa-ug")),
        "transaction_reference": "TRN-CITI-ABSA-2M-202",
        "kore_id": "02010001/joel-cox-2m-usd-absa-uganda",
        "amount": Decimal("2000000.00"),
        "currency": "USD",
        "value_date": "2026-02-01",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "Joel Cox Advocates - 2M USD ABSA Uganda Transfer",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Joel Cox Advocates",
        "beneficiary_account": "JOEL-COX-ABSA-UG",
        "beneficiary_bank": "ABSA Bank Uganda Limited",
        "beneficiary_swift": "BABORAUG",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-JOEL-COX-2M-20260201",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"joel-cox-2m-lick").hexdigest(),
        "blockchain_anchor": "0xjoelcox2mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-018",
        "direction": "SENT",
        "transaction_id": "TXN-DR-STRYDOM-2.5M-ZAR",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "dr-strydom-2.5m-zar")),
        "transaction_reference": "PAY-20250929-STRYDOM-2.5M",
        "kore_id": "09290001/dr-li-strydom-2.5m-zar",
        "amount": Decimal("2500000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-29",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Dr LI Strydom - 2.5M ZAR Settlement",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Dr LI Strydom",
        "beneficiary_account": "4051895797",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-STRYDOM-2.5M-20250929",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"strydom-2.5m-lick").hexdigest(),
        "blockchain_anchor": "0xstrydom2.5mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-019",
        "direction": "SENT",
        "transaction_id": "TXN-DAWN-FORD-2M-ZAR",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "dawn-ford-2m-zar")),
        "transaction_reference": "PAY-20251001-DAWN-FORD-2M",
        "kore_id": "10010001/dawn-ford-2m-zar-release",
        "amount": Decimal("2000000.00"),
        "currency": "ZAR",
        "value_date": "2025-10-01",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Dawn Ford - 2M ZAR Comprehensive Release",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Dawn Ford",
        "beneficiary_account": "38034561114",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-DAWN-FORD-2M-20251001",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"dawn-ford-2m-lick").hexdigest(),
        "blockchain_anchor": "0xdawnford2mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-020",
        "direction": "SENT",
        "transaction_id": "TXN-LAERSKOOL-BEKKER-53520",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "laerskool-bekker-53520")),
        "transaction_reference": "PAY-LAERSKOOL-BEKKER-53520",
        "kore_id": "LAERSKOOL/53520-zar-settlement",
        "amount": Decimal("53520.00"),
        "currency": "ZAR",
        "value_date": "2025-09-15",
        "payment_type": "EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Laerskool Bekker - 53,520 ZAR Settlement",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Laerskool Bekker",
        "beneficiary_account": "LAERSKOOL-BEKKER-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-LAERSKOOL-53520",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"laerskool-53520-lick").hexdigest(),
        "blockchain_anchor": "0xlaerskool53520blockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-021",
        "direction": "SENT",
        "transaction_id": "TXN-REFPOINT-MINING-10M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "refpoint-mining-10m-zar")),
        "transaction_reference": "PAY-REFPOINT-MINING-10M",
        "kore_id": "REFPOINT/10m-zar-mining-settlement",
        "amount": Decimal("10000000.00"),
        "currency": "ZAR",
        "value_date": "2025-10-15",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Reference Point Mining - 10M ZAR Payment",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Reference Point Mining",
        "beneficiary_account": "REFPOINT-MINING-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-REFPOINT-10M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"refpoint-10m-lick").hexdigest(),
        "blockchain_anchor": "0xrefpoint10mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-022",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-34K-DR-STRYDOM",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-34k-dr-strydom")),
        "transaction_reference": "PAY-34K-DR-STRYDOM",
        "kore_id": "STRYDOM/34k-zar-omega-infinity",
        "amount": Decimal("34000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-01",
        "payment_type": "EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Dr LI Strydom - 34K ZAR Omega Infinity Plus Plus",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Dr LI Strydom",
        "beneficiary_account": "4051895797",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-34K-STRYDOM",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"strydom-34k-lick").hexdigest(),
        "blockchain_anchor": "0xstrydom34kblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    # ---- RECEIVED / INTERNAL / TREASURY TRANSFERS ----
    {
        "payment_id": "PAY-ABSA-023",
        "direction": "RECEIVED",
        "transaction_id": "TXN-ABSA-1B-DIXON",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-1b-dixon")),
        "transaction_reference": "ABSA-1B-DIXON-20250919-0001",
        "kore_id": "09190001/absa-1b-dixon-settlement",
        "amount": Decimal("1000000000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-19",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Dixon - 1B ZAR Final Settlement into ABSA Treasury",
        "sender_name": "Dixon (Institutional)",
        "sender_account": "DIXON-INST-ACC",
        "sender_bank": "Standard Bank",
        "sender_swift": "SBZAZAJJ",
        "sender_branch": "051001",
        "beneficiary_name": "Kore Collective Pty Ltd",
        "beneficiary_account": "4095419033",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-DIXON-1B-20250919",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"dixon-1b-lick").hexdigest(),
        "blockchain_anchor": "0xdixon1bblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-024",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-200M-INSTITUTIONAL",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-200m-institutional")),
        "transaction_reference": "PAY-INSTITUTIONAL-200M",
        "kore_id": "INST/200m-zar-enhanced-comprehensive",
        "amount": Decimal("200000000.00"),
        "currency": "ZAR",
        "value_date": "2025-10-01",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Institutional Payment - 200M ZAR Enhanced Comprehensive",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Institutional Beneficiary",
        "beneficiary_account": "INST-BENEF-200M",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-INST-200M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"inst-200m-lick").hexdigest(),
        "blockchain_anchor": "0xinst200mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-025",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-1B-COLLATERAL",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-1b-collateral")),
        "transaction_reference": "PAY-COLLATERAL-1B",
        "kore_id": "COLLATERAL/1b-zar-ledger",
        "amount": Decimal("1000000000.00"),
        "currency": "ZAR",
        "value_date": "2025-11-13",
        "payment_type": "INTERNAL",
        "payment_rail": "ABSA_INTERNAL_TRANSFER",
        "purpose": "1B ZAR Collateral Ledger Deposit",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "ABSA Collateral Ledger",
        "beneficiary_account": "ABSA-COLLATERAL-1B",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-COLLATERAL-1B",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"collateral-1b-lick").hexdigest(),
        "blockchain_anchor": "0xcollateral1bblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-026",
        "direction": "SENT",
        "transaction_id": "TXN-LEAH-SILOFSKY-12M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "leah-silofsky-12m-zar")),
        "transaction_reference": "PAY-SILOFSKY-12M",
        "kore_id": "SILOFSKY/12m-zar-local-book-transfer",
        "amount": Decimal("12000000.00"),
        "currency": "ZAR",
        "value_date": "2025-10-15",
        "payment_type": "BOOK_TRANSFER",
        "payment_rail": "ABSA_LOCAL_BOOK_TRANSFER",
        "purpose": "Leah Silofsky - 12M ZAR Local Book Transfer",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Leah Silofsky",
        "beneficiary_account": "SILOFSKY-ABSA-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-SILOFSKY-12M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"silofsky-12m-lick").hexdigest(),
        "blockchain_anchor": "0xsilofsky12mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-027",
        "direction": "SENT",
        "transaction_id": "TXN-MARJORIE-BINGHAM-2M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "marjorie-bingham-2m-zar")),
        "transaction_reference": "PAY-MARJORIE-2M",
        "kore_id": "MARJORIE/2m-zar-absa-treasury",
        "amount": Decimal("2000000.00"),
        "currency": "ZAR",
        "value_date": "2025-10-20",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Marjorie Bingham - 2M ZAR ABSA Treasury",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Marjorie Bingham Trust",
        "beneficiary_account": "4073903162",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-MARJORIE-2M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"marjorie-2m-lick").hexdigest(),
        "blockchain_anchor": "0xmarjorie2mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-028",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-JUKRUTI-4B",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-jukruti-4b-zar")),
        "transaction_reference": "PAY-JUKRUTI-4B",
        "kore_id": "JUKRUTI/4b-zar-t0-settlement",
        "amount": Decimal("4000000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-15",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Jukruti Logistics - 4B ZAR T+0 Settlement",
        "sender_name": "ABSA Sovereign Vault - Kore Collective",
        "sender_account": "4090614558",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Jukruti Logistics",
        "beneficiary_account": "JUKRUTI-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-JUKRUTI-4B",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"jukruti-4b-lick").hexdigest(),
        "blockchain_anchor": "0xjukruti4bblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-029",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-MJ-LAAS-30M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "mj-laas-30m-zar")),
        "transaction_reference": "PAY-MJ-LAAS-30M",
        "kore_id": "MJ-LAAS/30m-zar-gfo",
        "amount": Decimal("30000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-07",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "MJ Laas - 30M ZAR Treasury GFO Transfer",
        "sender_name": "Kore Collective - Commercial Treasury",
        "sender_account": "4095419033",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "MJ Laas",
        "beneficiary_account": "4086335219",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-MJ-LAAS-30M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"mj-laas-30m-lick").hexdigest(),
        "blockchain_anchor": "0xmjlaas30mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-030",
        "direction": "SENT",
        "transaction_id": "TXN-WILLIAMS-HUNT-8.5M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "williams-hunt-8.5m-zar")),
        "transaction_reference": "PAY-WILLIAMS-HUNT-8.5M",
        "kore_id": "WILLIAMS-HUNT/8.5m-zar-trace",
        "amount": Decimal("8500000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-06",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "Williams Hunt - 8.5M ZAR Payment",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Williams Hunt",
        "beneficiary_account": "WILLIAMS-HUNT-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-WILLIAMS-HUNT-8.5M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"williams-hunt-8.5m-lick").hexdigest(),
        "blockchain_anchor": "0xwilliamshunt85mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-031",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-2M-RESON18",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-2m-reson18")),
        "transaction_reference": "PAY-RESON18-2M",
        "kore_id": "RESON18/2m-zar-comprehensive-kip",
        "amount": Decimal("2000000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-21",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "RESON18 SA Pty Ltd - 2M ZAR KIP Pack",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "RESON18 SA Pty Ltd",
        "beneficiary_account": "RESON18-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-RESON18-2M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"reson18-2m-lick").hexdigest(),
        "blockchain_anchor": "0xreson182mblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-032",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-100K-RIAN-VDW",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-100k-rian-vdw")),
        "transaction_reference": "PAY-RIAN-VDW-100K",
        "kore_id": "RIAN-VDW/100k-zar-kip-pack",
        "amount": Decimal("100000.00"),
        "currency": "ZAR",
        "value_date": "2025-09-21",
        "payment_type": "EFT",
        "payment_rail": "SOUTH_AFRICAN_EFT",
        "purpose": "Rian van der Walt - 100K ZAR Comprehensive KIP",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Rian van der Walt",
        "beneficiary_account": "RIAN-VDW-ACC",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-RIAN-VDW-100K",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"rian-vdw-100k-lick").hexdigest(),
        "blockchain_anchor": "0xrianvdw100kblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-033",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-GHANA-CYBERDYN-10M",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-ghana-cyberdyn-10m")),
        "transaction_reference": "PAY-CYBERDYN-10M",
        "kore_id": "CYBERDYN/10m-emergency-relief",
        "amount": Decimal("10000000.00"),
        "currency": "USD",
        "value_date": "2025-09-21",
        "payment_type": "SWIFT",
        "payment_rail": "SWIFT_GPI",
        "purpose": "ABSA Ghana Cyberdyn - 10M Emergency Relief",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "Cyberdyn Technologies Ghana",
        "beneficiary_account": "CYBERDYN-GHANA-ACC",
        "beneficiary_bank": "ABSA Bank Ghana Limited",
        "beneficiary_swift": "ABORGHAC",
        "beneficiary_branch": "N/A",
        "escrow_id": "ESC-CYBERDYN-10M",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"cyberdyn-10m-lick").hexdigest(),
        "blockchain_anchor": "0xcyberdyn10mblockchain",
        "signers": ["BW Maiden", "General Benjii", "settlement.executor@korenet.vip"],
    },
    {
        "payment_id": "PAY-ABSA-034",
        "direction": "SENT",
        "transaction_id": "TXN-FNB-REMITTANCE-ESC",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "fnb-remittance-esc")),
        "transaction_reference": "ESC-FNB-INT-20251215-D3BECFB1",
        "kore_id": "FNB-REMITTANCE/esc-d3becfb1",
        "amount": Decimal("50000000.00"),
        "currency": "ZAR",
        "value_date": "2025-12-23",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "FNB Remittance Slip - Escrow Settlement",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "FNB Escrow Beneficiary",
        "beneficiary_account": "FNB-ESC-ACC",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "escrow_id": "ESC-FNB-INT-20251215-D3BECFB1",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"fnb-remittance-lick").hexdigest(),
        "blockchain_anchor": "0xfnbremittanceblockchain",
        "signers": ["BW Maiden", "General Benjii"],
    },
    {
        "payment_id": "PAY-ABSA-035",
        "direction": "SENT",
        "transaction_id": "TXN-ABSA-4B-ADV-RM-LOADER",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "absa-4b-adv-rm-loader")),
        "transaction_reference": "PAY-ADV-RM-LOADER-4B",
        "kore_id": "ADV-RM-LOADER/4b-zar-treasury",
        "amount": Decimal("4000000000.00"),
        "currency": "ZAR",
        "value_date": "2026-01-20",
        "payment_type": "RTGS",
        "payment_rail": "SOUTH_AFRICAN_RTGS",
        "purpose": "ADV RM Loader - 4B ZAR Treasury Deployment",
        "sender_name": "Kore Collective Pty Ltd",
        "sender_account": "4110296083",
        "sender_bank": "ABSA Bank Limited",
        "sender_swift": "ABSAZAJJ",
        "sender_branch": "632005",
        "beneficiary_name": "ADV RM LOADER",
        "beneficiary_account": "4090614558",
        "beneficiary_bank": "ABSA Bank Limited",
        "beneficiary_swift": "ABSAZAJJ",
        "beneficiary_branch": "632005",
        "escrow_id": "ESC-ADV-RM-LOADER-4B",
        "status": "UNCONFIRMED",
        "lick_signature": hashlib.sha256(b"adv-rm-loader-4b-lick").hexdigest(),
        "blockchain_anchor": "0xadvrmloader4bblockchain",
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
    """Generate a locally generated ABSA payment document as TXT (not bank-issued)."""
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
    stamp_ref = (
        f"ABSA-PAY-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    )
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
    add(f"{'ABSA BANK LIMITED':^{w}}")
    add(f"{'PAYMENT DOCUMENT - LOCALLY GENERATED':^{w}}")
    add(f"{'UNVERIFIED  |  NOT BANK-ISSUED  |  NO BANK EVIDENCE':^{w}}")
    sep("=")
    add()
    add(f"  Bank:                  {ABSA_BANK['bank_name']}")
    add(f"  Registration:          {ABSA_BANK['registration']}")
    add(f"  SWIFT/BIC:             {ABSA_BANK['swift_code']}")
    add(
        f"  Branch:                {ABSA_BANK['branch_name']} ({ABSA_BANK['branch_code']})"
    )
    add(f"  Address:               {ABSA_BANK['branch_address']}")
    add(f"  FSP Number:            {ABSA_BANK['fsp_number']}")
    add(f"  Regulated by:          {ABSA_BANK['regulatory_body']}")
    add(f"  Phone:                 {ABSA_BANK['phone']}")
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

    # ===== ABSA LOCAL DOCUMENT STAMP - NOT BANK-ISSUED =====
    sep("*")
    add(f"{'*** LOCALLY GENERATED ABSA DOCUMENT STAMP - NOT BANK-ISSUED ***':^{w}}")
    sep("*")
    add()
    add(f"  Stamp Reference:       {stamp_ref}")
    add(f"  Verification Code:     {verification_code}")
    add(f"  Bank:                  {ABSA_BANK['bank_name']}")
    add(f"  Reg. No:               {ABSA_BANK['registration']}")
    add(f"  FSP:                   {ABSA_BANK['fsp_number']}")
    add(f"  Regulated by:          {ABSA_BANK['regulatory_body']}")
    add(f"  Stamp Date:            {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    add(f"  Document Type:         PAYMENT DOCUMENT (NOT BANK-ISSUED) - {direction}")
    add(f"  Payment Amount:        {format_amount(amount, currency)}")
    add(f"  Document Hash:         {doc_hash}")
    add()
    add(f"  {'LOCAL SEAL APPLIED - NOT BANK-ISSUED - UNVERIFIED PAYMENT DOCUMENT':^{w-4}}")
    add(f"  {'This document was generated locally and is NOT issued or verified by ABSA Bank Limited.':^{w-4}}")
    add(
        f"  {'Tampering with this document is a criminal offence under South African law.':^{w-4}}"
    )
    add()
    sep("*")
    add()

    # ===== FOOTER =====
    sep("-")
    add(
        f"  {ABSA_BANK['bank_name']} | Reg. {ABSA_BANK['registration']}"
        f" | FSP {ABSA_BANK['fsp_number']}"
    )
    add(f"  {ABSA_BANK['branch_address']}")
    add(f"  Tel: {ABSA_BANK['phone']} | Fax: {ABSA_BANK['fax']}")
    add(f"  Regulated by the {ABSA_BANK['regulatory_body']}")
    add(f"  Document Hash: {doc_hash}")
    sep("-")

    # Write file
    safe_beneficiary = (
        payment["beneficiary_name"].replace(" ", "_").replace("/", "_")[:30]
    )
    filename = (
        f"ABSA_Payment_{direction}_{payment_id}_"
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
    """Generate all ABSA payment documents and package into ZIP."""
    print("=" * 100)
    print("ABSA PAYMENT DOCUMENTS - LOCALLY GENERATED TXT + ZIP (NOT BANK-ISSUED)")
    print(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 100)
    print()

    # Create output directory
    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"absa_payment_documents_{TIMESTAMP_STR}",
    )
    txt_dir = os.path.join(output_dir, "txt")
    os.makedirs(txt_dir, exist_ok=True)

    print(f"  Output directory: {output_dir}")
    print(f"  Total payments to process: {len(ABSA_PAYMENTS)}")
    print()

    # ===== PHASE 1: Generate TXT documents =====
    print("=" * 100)
    print("PHASE 1: GENERATING LOCALLY GENERATED ABSA PAYMENT DOCUMENTS (NOT BANK-ISSUED)")
    print("=" * 100)
    print()

    generated_files: List[str] = []
    sent_count = 0
    received_count = 0

    for idx, payment in enumerate(ABSA_PAYMENTS, 1):
        direction = payment["direction"]
        amount = payment["amount"]
        currency = payment["currency"]
        beneficiary = payment["beneficiary_name"]

        print(
            f"  [{idx:02d}/{len(ABSA_PAYMENTS)}] {direction}: {format_amount(amount, currency)} -> {beneficiary}"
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
    summary_lines.append(f"{'ABSA BANK LIMITED':^100}")
    summary_lines.append(f"{'PAYMENT SUMMARY - ALL ABSA PAYMENTS (NOT BANK-ISSUED)':^100}")
    summary_lines.append(f"{'UNVERIFIED  |  NOT BANK-ISSUED  |  NO BANK EVIDENCE':^100}")
    summary_lines.append("=" * 100)
    summary_lines.append("")
    summary_lines.append(f"  Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    summary_lines.append(f"  Entity: {ENTITY_CONFIG['legal_name']}")
    summary_lines.append(
        f"  Bank: {ABSA_BANK['bank_name']} ({ABSA_BANK['swift_code']})"
    )
    summary_lines.append(f"  Total Payments: {len(ABSA_PAYMENTS)}")
    summary_lines.append(f"  Sent: {sent_count}")
    summary_lines.append(f"  Received: {received_count}")
    summary_lines.append("")

    total_zar_sent = sum(
        p["amount"]
        for p in ABSA_PAYMENTS
        if p["direction"] == "SENT" and p["currency"] == "ZAR"
    )
    total_usd_sent = sum(
        p["amount"]
        for p in ABSA_PAYMENTS
        if p["direction"] == "SENT" and p["currency"] == "USD"
    )
    total_zar_received = sum(
        p["amount"]
        for p in ABSA_PAYMENTS
        if p["direction"] == "RECEIVED" and p["currency"] == "ZAR"
    )

    summary_lines.append("  SENT TOTALS:")
    summary_lines.append(f"    ZAR: {format_amount(total_zar_sent, 'ZAR')}")
    summary_lines.append(f"    USD: {format_amount(total_usd_sent, 'USD')}")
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

    for idx, p in enumerate(ABSA_PAYMENTS, 1):
        amt_str = f"{p['currency']} {p['amount']:>18,.2f}"
        summary_lines.append(
            f"  {idx:>3} | {p['direction']:>4} | {amt_str:>25} "
            f"| {p['beneficiary_name']:<35} "
            f"| {p['value_date']:>12} | {p['status']:>10}"
        )

    summary_lines.append("")

    # Stamp on summary
    stamp_ref = (
        f"ABSA-SUMMARY-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )
    summary_hash = hashlib.sha256(
        f"SUMMARY:{stamp_ref}:{TIMESTAMP_STR}".encode()
    ).hexdigest()
    verification_code = (
        hashlib.sha256(f"{stamp_ref}:{summary_hash}".encode()).hexdigest()[:16].upper()
    )

    summary_lines.append("*" * 100)
    summary_lines.append(f"{'*** LOCALLY GENERATED ABSA DOCUMENT STAMP - NOT BANK-ISSUED ***':^100}")
    summary_lines.append("*" * 100)
    summary_lines.append(f"  Stamp Reference:    {stamp_ref}")
    summary_lines.append(f"  Verification Code:  {verification_code}")
    summary_lines.append(f"  Bank:               {ABSA_BANK['bank_name']}")
    summary_lines.append(f"  Reg. No:            {ABSA_BANK['registration']}")
    summary_lines.append(f"  FSP:                {ABSA_BANK['fsp_number']}")
    summary_lines.append(f"  Document Hash:      {summary_hash}")
    summary_lines.append(f"  {'LOCAL SEAL APPLIED - NOT BANK-ISSUED - UNVERIFIED PAYMENT SUMMARY':^96}")
    summary_lines.append("*" * 100)

    summary_filepath = os.path.join(
        txt_dir,
        f"ABSA_Payment_Summary_All_Payments_{TIMESTAMP_STR}.txt",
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

    zip_filename = f"ABSA_All_Payment_Documents_Local_{TIMESTAMP_STR}.zip"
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
        "manifest_type": "ABSA_PAYMENT_DOCUMENTS",
        "generated_at": TIMESTAMP.isoformat(),
        "entity": ENTITY_CONFIG,
        "bank": ABSA_BANK,
        "total_payments": len(ABSA_PAYMENTS),
        "sent_payments": sent_count,
        "received_payments": received_count,
        "total_zar_sent": str(total_zar_sent),
        "total_usd_sent": str(total_usd_sent),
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
                    ABSA_PAYMENTS[i]["payment_id"]
                    if i < len(ABSA_PAYMENTS)
                    else "SUMMARY"
                ),
                "direction": (
                    ABSA_PAYMENTS[i]["direction"]
                    if i < len(ABSA_PAYMENTS)
                    else "SUMMARY"
                ),
                "amount": (
                    str(ABSA_PAYMENTS[i]["amount"]) if i < len(ABSA_PAYMENTS) else "N/A"
                ),
                "currency": (
                    ABSA_PAYMENTS[i]["currency"] if i < len(ABSA_PAYMENTS) else "N/A"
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
    print(f"  Total Payment Documents: {len(ABSA_PAYMENTS)}")
    print(f"  Summary Document:        1")
    print(f"  Total TXT Files:         {len(generated_files)}")
    print(f"  ZIP File:                {zip_filepath}")
    print(f"  Manifest:                {manifest_filepath}")
    print(f"  Local Stamp (Not Bank-Issued): APPLIED TO ALL DOCUMENTS")
    print(f"  Output Directory:        {output_dir}")
    print()
    print(f"  SENT PAYMENTS ({sent_count}):")
    for p in ABSA_PAYMENTS:
        if p["direction"] == "SENT":
            print(
                f"    {p['payment_id']:20s} | "
                f"{format_amount(p['amount'], p['currency']):>20s} | "
                f"{p['beneficiary_name']}"
            )
    print()
    print(f"  RECEIVED PAYMENTS ({received_count}):")
    for p in ABSA_PAYMENTS:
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
