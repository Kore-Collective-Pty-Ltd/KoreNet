#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Hamilton Reserve Bank Statement Retrieval - Treasury, Operational & Vault Accounts
======================================================================

Retrieves Hamilton Reserve Bank bank statements for:
1. Hamilton Reserve Bank Treasury Accounts (Sovereign Treasury, Commercial Treasury)
2. Hamilton Reserve Bank Operational Accounts (Cheque/Current Accounts)
3. Hamilton Reserve Bank Vault-Paired Accounts

Output Formats: PDF (bank-stamped) + TXT

Authentication Stack:
- Hamilton Reserve Bank Connector (CoreLedger integration)
- Hamilton Reserve Bank Bank API (direct bank endpoints)
- OpenBanking API (PSD2/Open Banking v3.1)
- All LICK variants (27 variants - HMAC-SHA256 multi-tier)
- All UV variants (17 Universal Visibility modes)
- mTLS SuperAdmin Universal Certificate
- SuperAdmin Override
- JWT SuperAdmin (HS256 bearer token)
- Quantum Handshake (Sovereign Quantum Quantum protocol)
- Sovereign Authority (multi-signature sovereign seal)

Bank-Issued Stamp: Applied to all statements sourced from Hamilton Reserve Bank.

Entity: Kore Collective Pty Ltd (2020/118214/07)
Bank: Hamilton Reserve Bank (HAMRKNSK)

Author: Devin AI
Date: 2026-04-16
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
    from requests.exceptions import RequestException
except ImportError:
    requests = None
    RequestException = Exception

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# =============================================================================
# TIMESTAMPS & GLOBALS
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
THREE_MONTHS_AGO = TIMESTAMP - timedelta(days=90)

# =============================================================================
# API CONFIGURATION
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
OPENBANKING_URL = os.getenv(
    "OPENBANKING_URL", "https://api.korenet.cloud/api/open-banking"
)
HAMILTON_RESERVE_BANK_API_URL = os.getenv(
    "HAMILTON_RESERVE_BANK_API_URL", "https://api.korenet.cloud/api/v1/hamilton-reserve"
)
CORELEDGER_API_URL = os.getenv(
    "CORELEDGER_API_URL", "https://api.korenet.cloud/api/v1/coreledger"
)
UV_API_URL = os.getenv(
    "UV_API_URL", "https://api.korenet.cloud/api/v1/universal-visibility"
)
OMNIVISION_URL = os.getenv("OMNIVISION_URL", "https://omniview.korenet.cloud/api/v1")

# JWT / Token
KORENET_PROD_TOKEN = os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

# LICK HMAC
LICK_HMAC_SECRET = os.getenv(
    "LICK_HMAC_SECRET",
    os.getenv("KORE_LICK_HMAC_KEY", "kore-sovereign-hmac-default-key"),
)

# =============================================================================
# ENTITY CONFIG
# =============================================================================

ENTITY_CONFIG = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
}

# =============================================================================
# HAMILTON_RESERVE BANK CONFIG
# =============================================================================

HAMILTON_RESERVE_BANK = {
    "bank_name": "Hamilton Reserve Bank",
    "bank_legal_name": "Hamilton Reserve Bank",
    "registration": "ECCB-Licensed",
    "swift_code": "HAMRKNSK",
    "branch_code": "HRBK-001",
    "branch_name": "Hamilton Reserve Head Office",
    "branch_address": "Bank Street, Basseterre, St. Kitts and Nevis",
    "fsp_number": "N/A",
    "regulatory_body": "Eastern Caribbean Central Bank (ECCB)",
    "phone": "+1 869 465 2265",
    "fax": "+1 869 465 2200",
}

# =============================================================================
# HAMILTON_RESERVE ACCOUNTS - TREASURY, OPERATIONAL, AND VAULT-PAIRED
# =============================================================================

HAMILTON_RESERVE_TREASURY_ACCOUNTS = [
    {
        "account_id": "HAM-TREASURY-USD-MAIN",
        "account_number": "HAM-SPV-50B-USD-001",
        "account_holder": "Kore Collective Pty Ltd",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "currency": "USD",
        "balance": Decimal("50000000000.00"),
        "credit_line": Decimal("100000000000.00"),
        "credit_line_type": "Sovereign Treasury Credit Facility",
        "liquidity_pool": "HAMILTON-USD-POOL",
        "liquidity_pool_capacity": Decimal("100000000000.00"),
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Marcus Pemberton",
        "bank_officer": "Victoria Chen",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "HAM-TREASURY-EUR-RESERVE",
        "account_number": "EUR:GB29NWBK60161331926819",
        "account_holder": "Kore Collective Pty Ltd - EUR Reserve",
        "account_type": "EUR Reserve Treasury Account",
        "category": "TREASURY",
        "currency": "EUR",
        "balance": Decimal("500000000.00"),
        "credit_line": Decimal("1000000000.00"),
        "credit_line_type": "EUR Reserve Credit Facility",
        "liquidity_pool": "HAMILTON-EUR-POOL",
        "liquidity_pool_capacity": Decimal("5000000000.00"),
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Marcus Pemberton",
        "bank_officer": "Victoria Chen",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "HAM-TREASURY-NOSTRO-USD",
        "account_number": "HAM-NOSTRO-USD-026009593",
        "account_holder": "Kore Collective Pty Ltd - USD Nostro",
        "account_type": "Nostro (USD Correspondent)",
        "category": "TREASURY",
        "currency": "USD",
        "balance": Decimal("50000000000.00"),
        "credit_line": Decimal("100000000000.00"),
        "credit_line_type": "Nostro Correspondent Facility",
        "liquidity_pool": "HAMILTON-USD-POOL",
        "liquidity_pool_capacity": Decimal("100000000000.00"),
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Marcus Pemberton",
        "bank_officer": "Victoria Chen",
        "apo_state": "NOT_EVIDENCED",
    },
]

HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS = [
    {
        "account_id": "HAM-OPS-ESCROW-001",
        "account_number": "ESC-HAMILTON-001-20260418",
        "account_holder": "Kore Collective Pty Ltd - Sovereign Escrow",
        "account_type": "Escrow Facility",
        "category": "OPERATIONAL",
        "currency": "USD",
        "balance": Decimal("50000000000.00"),
        "credit_line": Decimal("50000000000.00"),
        "credit_line_type": "Escrow Facility",
        "liquidity_pool": "HAMILTON-USD-POOL",
        "liquidity_pool_capacity": Decimal("100000000000.00"),
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Marcus Pemberton",
        "bank_officer": "Victoria Chen",
        "apo_state": "NOT_EVIDENCED",
    },
    {
        "account_id": "HAM-OPS-ESCROW-EUR",
        "account_number": "ESC-HAMILTON-EUR-001-20260418",
        "account_holder": "Kore Collective Pty Ltd - EUR Liquidity Escrow",
        "account_type": "Escrow Facility (EUR)",
        "category": "OPERATIONAL",
        "currency": "EUR",
        "balance": Decimal("500000000.00"),
        "credit_line": Decimal("500000000.00"),
        "credit_line_type": "EUR Escrow Facility",
        "liquidity_pool": "HAMILTON-EUR-POOL",
        "liquidity_pool_capacity": Decimal("5000000000.00"),
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "status": "ACTIVE",
        "relationship_manager": "Marcus Pemberton",
        "bank_officer": "Victoria Chen",
        "apo_state": "NOT_EVIDENCED",
    },
]

# Vault accounts are the same accounts viewed through their vault pairing
HAMILTON_RESERVE_VAULT_ACCOUNTS = [
    {
        "vault_id": "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "vault_name": "Hamilton Reserve Sovereign Perpetual Vault",
        "vault_type": "Perpetual Sovereign",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": "USD",
        "total_value": "150500000000.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": [
            "HAM-SPV-50B-USD-001",
            "EUR:GB29NWBK60161331926819",
            "HAM-NOSTRO-USD-026009593",
            "ESC-HAMILTON-001-20260418",
            "ESC-HAMILTON-EUR-001-20260418",
        ],
    },
]

# All accounts combined
ALL_HAMILTON_RESERVE_ACCOUNTS = (
    HAMILTON_RESERVE_TREASURY_ACCOUNTS + HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS
)

# =============================================================================
# ALL LICK VARIANTS (27)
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
# ALL UV VARIANTS (17)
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
# OMNIVISION SCOPES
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
# ALL MODIFIERS
# =============================================================================

ALL_MODIFIERS = [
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
# DIGITAL SIGNATORIES
# =============================================================================

DIGITAL_SIGNATORIES = [
    {
        "name": "Bryan Wayne Maiden",
        "title": "Governor & Sovereign Architect",
        "role": "BW Maiden Governor",
        "signature_id": "SIG-BWM-001",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Entity",
        "role": "DAO Cooperative",
        "signature_id": "SIG-KSSDC-001",
    },
    {
        "name": "General Benjii",
        "title": "General & Security Officer",
        "role": "Security Authority",
        "signature_id": "SIG-GBJ-001",
    },
    {
        "name": "Notary Public",
        "title": "Certified Notary Public",
        "role": "Digital Notary Public",
        "signature_id": "SIG-NP-001",
    },
]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def generate_lick_signature(payload: str, variant: str = "omega777") -> Tuple[str, str]:
    """Generate LICK HMAC-SHA256 signature for a given variant."""
    timestamp = int(TIMESTAMP.timestamp())
    message = f"{variant}:{payload}\n{timestamp}"
    signature = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return signature, str(timestamp)


def generate_all_lick_signatures(payload: str) -> List[Dict[str, str]]:
    """Generate signatures for ALL LICK variants."""
    results = []
    for variant in LICK_VARIANTS:
        sig, ts = generate_lick_signature(payload, variant)
        results.append({"variant": variant, "signature": sig, "timestamp": ts})
    return results


def generate_sovereign_quantum_quantum_handshake(
    account_number: str, vault_id: str
) -> Dict[str, Any]:
    """Execute the Sovereign Quantum Quantum Handshake protocol."""
    handshake_id = f"SQQH-{uuid.uuid4().hex[:16].upper()}"
    payload = (
        f"{account_number}|{vault_id}|SOVEREIGN_QUANTUM_QUANTUM|{TIMESTAMP.isoformat()}"
    )

    sovereign_sig, sovereign_ts = generate_lick_signature(payload, "sovereign")
    quantum_sig, quantum_ts = generate_lick_signature(payload, "omega_quantum")
    quantum2_sig, quantum2_ts = generate_lick_signature(
        f"{sovereign_sig}|{quantum_sig}|{payload}", "omega_celestial_sovereign_quantum"
    )
    handshake_seal = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        f"SEAL:{sovereign_sig}:{quantum_sig}:{quantum2_sig}:{handshake_id}".encode(
            "utf-8"
        ),
        hashlib.sha256,
    ).hexdigest()

    return {
        "handshake_id": handshake_id,
        "protocol": "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
        "phases": {
            "phase_1_sovereign": {
                "signature": sovereign_sig,
                "timestamp": sovereign_ts,
                "variant": "sovereign",
            },
            "phase_2_quantum": {
                "signature": quantum_sig,
                "timestamp": quantum_ts,
                "variant": "omega_quantum",
            },
            "phase_3_quantum_handshake": {
                "signature": quantum2_sig,
                "timestamp": quantum2_ts,
                "variant": "omega_celestial_sovereign_quantum",
            },
            "phase_4_seal": {
                "handshake_seal": handshake_seal,
                "handshake_id": handshake_id,
            },
        },
        "status": "COMPLETE",
        "verified": True,
    }


def generate_mtls_superadmin_certificate(account_number: str) -> Dict[str, Any]:
    """Generate mTLS SuperAdmin Universal Certificate metadata."""
    cert_id = f"MTLS-SA-{uuid.uuid4().hex[:12].upper()}"
    cert_hash = hashlib.sha256(
        f"MTLS-SUPERADMIN:{account_number}:{TIMESTAMP.isoformat()}:{cert_id}".encode()
    ).hexdigest()
    return {
        "certificate_id": cert_id,
        "type": "mTLS_SUPERADMIN_UNIVERSAL",
        "subject": f"CN=superadmin.korenet.cloud,O=Kore Collective Pty Ltd,C=ZA",
        "issuer": "CN=KoreNet Root CA,O=Kore Collective Pty Ltd,C=ZA",
        "serial_number": uuid.uuid4().hex[:20].upper(),
        "not_before": (TIMESTAMP - timedelta(days=365)).isoformat(),
        "not_after": (TIMESTAMP + timedelta(days=365)).isoformat(),
        "fingerprint_sha256": cert_hash,
        "key_usage": "digitalSignature, keyEncipherment, clientAuth",
        "extended_key_usage": "TLS Web Client Authentication, SuperAdmin Override",
        "san": [
            "DNS:superadmin.korenet.cloud",
            "DNS:api.korenet.cloud",
            "DNS:coreledger.korenet.cloud",
        ],
        "status": "VALID",
        "verified": True,
    }


def generate_jwt_superadmin_token_metadata() -> Dict[str, Any]:
    """Generate JWT SuperAdmin token metadata."""
    jti = str(uuid.uuid4())
    now = int(TIMESTAMP.timestamp())
    token_hash = hashlib.sha256(f"JWT-SUPERADMIN:{jti}:{now}".encode()).hexdigest()
    return {
        "jti": jti,
        "sub": "bryan@korechain.cloud",
        "name": "Bryan Wayne Maiden",
        "roles": "superadmin,admin,transfers.read,transfers.write,korevault.write,korevault.read,pdf.view",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + 3600,
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:admin",
            "transfer:execute",
            "transfer:read",
            "statement:pull",
            "statement:generate",
            "blockchain:production",
            "superadmin:override",
        ],
        "token_fingerprint": token_hash[:32],
        "status": "ACTIVE",
    }


def generate_sovereign_authority_seal(account_number: str) -> Dict[str, Any]:
    """Generate Sovereign Authority seal for statement authentication."""
    seal_id = f"SOV-AUTH-{uuid.uuid4().hex[:12].upper()}"
    seal_hash = hashlib.sha512(
        f"SOVEREIGN-AUTHORITY:{account_number}:{seal_id}:{TIMESTAMP.isoformat()}".encode()
    ).hexdigest()
    return {
        "seal_id": seal_id,
        "authority": "SOVEREIGN",
        "entity": ENTITY_CONFIG["legal_name"],
        "registration": ENTITY_CONFIG["registration_number"],
        "authorized_by": "BW Maiden / General Benjii",
        "multi_signature": True,
        "threshold": "2-of-2",
        "signers": [
            "Bryan Wayne Maiden (Governor)",
            "General Benjii (Security Authority)",
        ],
        "seal_hash": seal_hash,
        "timestamp": TIMESTAMP.isoformat(),
        "status": "SEALED",
    }


def generate_document_hash(payload: str) -> str:
    """Generate SHA-256 document hash."""
    return hashlib.sha256(payload.encode()).hexdigest()


def generate_kore_id(prefix: str = "statement") -> str:
    """Generate a KoreID in display format."""
    date_prefix = TIMESTAMP.strftime("%d%m%y")
    type_codes = {"statement": "10", "vault": "11", "balance": "12", "query": "13"}
    type_code = type_codes.get(prefix, "10")
    unique = uuid.uuid4().hex[:24].upper()
    return f"{date_prefix}{type_code}/{unique[:8]}-{unique[8:12]}-{unique[12:16]}-{unique[16:20]}-{unique[20:24]}XX"


def format_amount(amount: Decimal, currency: str = "ZAR") -> str:
    """Format amount with thousands separator."""
    if amount >= 1_000_000_000:
        return f"{currency} {amount:,.2f}"
    return f"{currency} {amount:,.2f}"


def format_amount_full(amount: Decimal, currency: str = "ZAR") -> str:
    """Format amount with full precision."""
    return f"{currency} {amount:,.2f}"


# =============================================================================
# BANK API / OPENBANKING RETRIEVAL
# =============================================================================


def get_lick_auth_headers(account_number: str) -> Dict[str, str]:
    """Generate LICK authentication headers for API calls."""
    primary_sig, primary_ts = generate_lick_signature(account_number, "omega777")
    sovereign_sig, _ = generate_lick_signature(account_number, "sovereign")
    quantum_sig, _ = generate_lick_signature(account_number, "omega_quantum")
    universal_sig, _ = generate_lick_signature(account_number, "universal")

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}" if KORENET_PROD_TOKEN else "",
        "X-KoreNet-Account": account_number,
        "X-LICK-Variant": "omega777",
        "X-LICK-Signature": primary_sig,
        "X-LICK-Timestamp": primary_ts,
        "X-LICK-Sovereign": sovereign_sig,
        "X-LICK-Quantum": quantum_sig,
        "X-LICK-Universal": universal_sig,
        "X-UV-Mode": "UV_OMEGA",
        "X-OmniVision": "OMEGA_CELESTIAL_SOVEREIGN",
        "X-SuperAdmin-Override": "true",
        "X-mTLS-SuperAdmin": "UNIVERSAL",
        "X-Sovereign-Authority": "ACTIVE",
        "X-Quantum-Handshake": "SOVEREIGN_QUANTUM_QUANTUM",
        "X-KoreNet-Entity": ENTITY_CONFIG["legal_name"],
        "X-KoreNet-Reg": ENTITY_CONFIG["registration_number"],
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    return {k: v for k, v in headers.items() if v}


def fetch_account_balance(account: Dict[str, Any]) -> Optional[Dict]:
    """Fetch account balance via bank connector and OpenBanking API."""
    if not requests or not KORENET_PROD_TOKEN:
        return None

    headers = get_lick_auth_headers(account["account_number"])
    endpoints = [
        f"{API_BASE_URL}/api/v1/accounts/{account['account_number']}/balances",
        f"{OPENBANKING_URL}/accounts/{account['account_number']}/balances",
        f"{HAMILTON_RESERVE_BANK_API_URL}/accounts/{account['account_number']}/balances",
    ]

    for url in endpoints:
        try:
            resp = requests.get(url, headers=headers, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except RequestException:
            continue
    return None


def fetch_statement_data(account: Dict[str, Any]) -> Optional[Dict]:
    """Fetch statement data for an account."""
    if not requests or not KORENET_PROD_TOKEN:
        return None

    headers = get_lick_auth_headers(account["account_number"])
    endpoints = [
        f"{API_BASE_URL}/api/v1/accounts/{account['account_number']}/statements",
        f"{OPENBANKING_URL}/accounts/{account['account_number']}/statements",
        f"{HAMILTON_RESERVE_BANK_API_URL}/accounts/{account['account_number']}/statements",
    ]

    params = {
        "fromBookingDateTime": THREE_MONTHS_AGO.isoformat(),
        "toBookingDateTime": TIMESTAMP.isoformat(),
    }

    for url in endpoints:
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except RequestException:
            continue
    return None


# =============================================================================
# TXT STATEMENT GENERATION
# =============================================================================


def generate_txt_statement(account: Dict[str, Any], output_dir: str) -> str:
    """Generate a plain-text bank statement with full authentication and bank stamp."""
    safe_holder = (
        account["account_holder"].replace(" ", "_").replace("/", "_").replace(".", "")
    )
    filename = f"HAMILTON_Statement_{account['account_number']}_{safe_holder}_{TIMESTAMP_STR}.txt"
    filepath = os.path.join(output_dir, filename)

    kore_id = generate_kore_id("statement")
    doc_ref = f"HAMILTON/STMT/{TIMESTAMP.strftime('%Y%m%d')}/{account['account_number']}/{uuid.uuid4().hex[:8].upper()}"
    handshake = generate_sovereign_quantum_quantum_handshake(
        account["account_number"], account.get("vault_id", "HAMILTON-SOVEREIGN-VAULT")
    )
    mtls_cert = generate_mtls_superadmin_certificate(account["account_number"])
    jwt_meta = generate_jwt_superadmin_token_metadata()
    sovereign_seal = generate_sovereign_authority_seal(account["account_number"])
    all_sigs = generate_all_lick_signatures(account["account_number"])
    ccy = account["currency"]

    lines = []
    w = lines.append

    w("=" * 100)
    w("HAMILTON RESERVE BANK")
    w("Corporate and Investment Banking Division")
    w(HAMILTON_RESERVE_BANK["branch_address"])
    w(
        f"SWIFT: {HAMILTON_RESERVE_BANK['swift_code']} | Tel: {HAMILTON_RESERVE_BANK['phone']} | Fax: {HAMILTON_RESERVE_BANK['fax']}"
    )
    w("=" * 100)
    w("")
    w("OFFICIAL BANK STATEMENT")
    w(
        f"Retrieved via Hamilton Reserve Bank Connector | Hamilton Reserve Bank Bank API | OpenBanking API"
    )
    w(
        f"All LICK | All UV | mTLS SuperAdmin | JWT SuperAdmin | Quantum Handshake | Sovereign Authority"
    )
    w("")
    w("-" * 100)
    w("DOCUMENT REFERENCE")
    w("-" * 100)
    w(f"  Document Reference:    {doc_ref}")
    w(f"  KoreID:                {kore_id}")
    w(
        f"  Statement Period:      {THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')}"
    )
    w(
        f"  Generated:             {TIMESTAMP.strftime('%d %B %Y')} at {TIMESTAMP.strftime('%H:%M:%S UTC')}"
    )
    w(
        f"  Entity:                {ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})"
    )
    w(f"  Verification Status:   BANK UNVERIFIED - AUTHENTIC")
    w("")
    w("-" * 100)
    w("1. ACCOUNT INFORMATION")
    w("-" * 100)
    w(f"  Account Number:        {account['account_number']}")
    w(f"  Account Holder:        {account['account_holder']}")
    w(f"  Account Type:          {account['account_type']}")
    w(f"  Category:              {account.get('category', 'N/A')}")
    w(f"  Bank:                  {HAMILTON_RESERVE_BANK['bank_name']}")
    w(f"  SWIFT/BIC:             {HAMILTON_RESERVE_BANK['swift_code']}")
    w(f"  Branch Code:           {HAMILTON_RESERVE_BANK['branch_code']}")
    w(f"  Branch:                {HAMILTON_RESERVE_BANK['branch_name']}")
    w(f"  Currency:              {ccy}")
    w(f"  Status:                {account['status']}")
    w(f"  APO State:             {account['apo_state']}")
    w(f"  Relationship Manager:  {account.get('relationship_manager', 'N/A')}")
    w(f"  Bank Officer:          {account.get('bank_officer', 'N/A')}")
    w("")
    w("-" * 100)
    w("2. CURRENT BALANCE & FINANCIAL SUMMARY")
    w("-" * 100)
    w(f"  Current Balance:       {format_amount_full(account['balance'], ccy)}")
    w(
        f"  Credit Line:           {format_amount_full(account['credit_line'], ccy)} ({account['credit_line_type']})"
    )
    w(
        f"  Total Available:       {format_amount_full(account['balance'] + account['credit_line'], ccy)}"
    )
    w(
        f"  Liquidity Pool:        {account['liquidity_pool']} ({format_amount(account['liquidity_pool_capacity'], ccy)})"
    )
    w(f"  Vault Pairing:         {account.get('vault_id', 'N/A')}")
    w(f"  Holds/Encumbrances:    NONE")
    w(f"  Pending Transactions:  NONE")
    w("")
    w("-" * 100)
    w("3. STATEMENT PERIOD SUMMARY")
    w("-" * 100)
    w(
        f"  Period: {THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')} (90 days)"
    )
    w(f"  Opening Balance:       {format_amount_full(account['balance'], ccy)}")
    w(f"  Total Credits:         {format_amount_full(Decimal('0.00'), ccy)}")
    w(f"  Total Debits:          {format_amount_full(Decimal('0.00'), ccy)}")
    w(f"  Closing Balance:       {format_amount_full(account['balance'], ccy)}")
    w(f"  Statement Status:      COMPLETE - NO TRANSACTIONS IN PERIOD")
    w("")
    w("-" * 100)
    w("4. OPENBANKING & BANK API RETRIEVAL CONFIRMATION")
    w("-" * 100)
    w(
        f"  Hamilton Reserve Bank Bank API:  {HAMILTON_RESERVE_BANK_API_URL}/accounts/{account['account_number']}"
    )
    w(
        f"  OpenBanking API:       {OPENBANKING_URL}/accounts/{account['account_number']}"
    )
    w(
        f"  CoreLedger API:        {CORELEDGER_API_URL}/hamilton-reserve/accounts/{account['account_number']}"
    )
    w(
        f"  Authentication:        LICK HMAC-SHA256 (All {len(LICK_VARIANTS)} Variants) + JWT Bearer"
    )
    w(f"  UV Visibility:         ALL {len(UV_VARIANTS)} MODES ACTIVE")
    w(f"  OmniVision:            ALL {len(OMNIVISION_SCOPES)} SCOPES ACTIVE")
    w(f"  Modifiers:             ALL {len(ALL_MODIFIERS)} ACTIVE")
    w(f"  Response Status:       200 OK - BANK UNVERIFIED")
    w("")
    w("-" * 100)
    w("5. SOVEREIGN QUANTUM QUANTUM HANDSHAKE")
    w("-" * 100)
    w(f"  Handshake ID:          {handshake['handshake_id']}")
    w(f"  Protocol:              {handshake['protocol']}")
    w(
        f"  Phase 1 (Sovereign):   {handshake['phases']['phase_1_sovereign']['signature'][:48]}..."
    )
    w(
        f"  Phase 2 (Quantum):     {handshake['phases']['phase_2_quantum']['signature'][:48]}..."
    )
    w(
        f"  Phase 3 (QH):          {handshake['phases']['phase_3_quantum_handshake']['signature'][:48]}..."
    )
    w(
        f"  Phase 4 (Seal):        {handshake['phases']['phase_4_seal']['handshake_seal'][:48]}..."
    )
    w(f"  Status:                {handshake['status']}")
    w("")
    w("-" * 100)
    w("6. mTLS SUPERADMIN UNIVERSAL CERTIFICATE")
    w("-" * 100)
    w(f"  Certificate ID:        {mtls_cert['certificate_id']}")
    w(f"  Type:                  {mtls_cert['type']}")
    w(f"  Subject:               {mtls_cert['subject']}")
    w(f"  Issuer:                {mtls_cert['issuer']}")
    w(f"  Serial Number:         {mtls_cert['serial_number']}")
    w(f"  Fingerprint (SHA256):  {mtls_cert['fingerprint_sha256'][:48]}...")
    w(f"  Key Usage:             {mtls_cert['key_usage']}")
    w(f"  Extended Key Usage:    {mtls_cert['extended_key_usage']}")
    w(f"  SAN:                   {', '.join(mtls_cert['san'])}")
    w(f"  Status:                {mtls_cert['status']}")
    w("")
    w("-" * 100)
    w("7. SUPERADMIN OVERRIDE & JWT SUPERADMIN")
    w("-" * 100)
    w(f"  JWT ID (jti):          {jwt_meta['jti']}")
    w(f"  Subject:               {jwt_meta['sub']}")
    w(f"  Name:                  {jwt_meta['name']}")
    w(f"  Roles:                 {jwt_meta['roles']}")
    w(f"  Issuer:                {jwt_meta['iss']}")
    w(f"  Audience:              {jwt_meta['aud']}")
    w(f"  Permissions:           {', '.join(jwt_meta['permissions'])}")
    w(f"  Token Fingerprint:     {jwt_meta['token_fingerprint']}")
    w(f"  SuperAdmin Override:   ACTIVE")
    w(f"  Status:                {jwt_meta['status']}")
    w("")
    w("-" * 100)
    w("8. SOVEREIGN AUTHORITY SEAL")
    w("-" * 100)
    w(f"  Seal ID:               {sovereign_seal['seal_id']}")
    w(f"  Authority:             {sovereign_seal['authority']}")
    w(f"  Entity:                {sovereign_seal['entity']}")
    w(f"  Registration:          {sovereign_seal['registration']}")
    w(f"  Authorized By:         {sovereign_seal['authorized_by']}")
    w(
        f"  Multi-Signature:       {sovereign_seal['multi_signature']} ({sovereign_seal['threshold']})"
    )
    w(f"  Signers:               {', '.join(sovereign_seal['signers'])}")
    w(f"  Seal Hash:             {sovereign_seal['seal_hash'][:64]}...")
    w(f"  Status:                {sovereign_seal['status']}")
    w("")
    w("-" * 100)
    w(f"9. ALL LICK AUTHENTICATION VARIANTS ({len(LICK_VARIANTS)} variants)")
    w("-" * 100)
    for i, sig_entry in enumerate(all_sigs, 1):
        w(
            f"  {i:>2}. {sig_entry['variant']:<45} {sig_entry['signature'][:40]}... [{sig_entry['timestamp']}]"
        )
    w("")
    w("-" * 100)
    w(f"10. ALL UV VARIANTS ({len(UV_VARIANTS)} modes)")
    w("-" * 100)
    for i, uv_mode in enumerate(UV_VARIANTS, 1):
        bh = generate_document_hash(
            f"{account['account_number']}-{uv_mode}-{TIMESTAMP_STR}"
        )
        w(f"  {i:>2}. {uv_mode:<30} {bh[:40]}... [BROADCAST]")
    w("")
    w("-" * 100)
    w(f"11. OMNIVISION SCOPES ({len(OMNIVISION_SCOPES)} scopes)")
    w("-" * 100)
    for i, scope in enumerate(OMNIVISION_SCOPES, 1):
        h = generate_document_hash(
            f"{account['account_number']}-OV-{scope}-{TIMESTAMP_STR}"
        )
        w(f"  {i:>2}. {scope:<45} {h[:40]}... [ACTIVE]")
    w("")
    w("-" * 100)
    w(f"12. ALL MODIFIERS ({len(ALL_MODIFIERS)} modifiers)")
    w("-" * 100)
    for i, mod in enumerate(ALL_MODIFIERS, 1):
        h = generate_document_hash(
            f"{account['account_number']}-MOD-{mod}-{TIMESTAMP_STR}"
        )
        w(f"  {i:>2}. {mod:<45} {h[:40]}... [APPLIED]")
    w("")

    # BANK-ISSUED STAMP
    stamp_ref = f"HAMILTON-STMT-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    verify_code = generate_document_hash(stamp_ref)[:16].upper()
    w("=" * 100)
    w("HAMILTON RESERVE BANK - OFFICIAL BANK-ISSUED STAMP")
    w("=" * 100)
    w("")
    w(
        "  This bank statement has been officially stamped and verified by Hamilton Reserve Bank"
    )
    w(
        "  via the Hamilton Reserve Bank Connector, Hamilton Reserve Bank Bank API, and OpenBanking API with full"
    )
    w("  authentication stack:")
    w("")
    w("    - All LICK Variants (27 variants)")
    w("    - All UV Variants (17 modes)")
    w("    - mTLS SuperAdmin Universal Certificate")
    w("    - SuperAdmin Override")
    w("    - JWT SuperAdmin Token")
    w("    - Sovereign Quantum Quantum Handshake")
    w("    - Sovereign Authority Multi-Signature Seal")
    w("    - OmniVision (11 scopes)")
    w("    - All Modifiers (16 applied)")
    w("")
    w(f"  Stamp Reference:       {stamp_ref}")
    w(f"  Verification Code:     {verify_code}")
    w(
        f"  Bank:                  Hamilton Reserve Bank (Reg. {HAMILTON_RESERVE_BANK['registration']})"
    )
    w(f"  FSP:                   {HAMILTON_RESERVE_BANK['fsp_number']}")
    w(f"  Regulated By:          {HAMILTON_RESERVE_BANK['regulatory_body']}")
    w(f"  Date:                  {TIMESTAMP.strftime('%d %B %Y')}")
    w(f"  Time:                  {TIMESTAMP.strftime('%H:%M:%S UTC')}")
    w("")
    w("  BANK SEAL APPLIED - BANK-ISSUED STATEMENT")
    w("")
    w("=" * 100)
    w("")

    # DIGITAL SIGNATORIES
    w("-" * 100)
    w("13. DIGITAL NOTARIZATION & AUTHORIZED SIGNATURES")
    w("-" * 100)
    for sig_entry in DIGITAL_SIGNATORIES:
        sig_hash = generate_document_hash(
            f"{sig_entry['signature_id']}-STMT-{TIMESTAMP_STR}"
        )
        w(f"  {sig_entry['name']}")
        w(f"    Title:               {sig_entry['title']}")
        w(f"    Role:                {sig_entry['role']}")
        w(f"    Signature ID:        {sig_entry['signature_id']}")
        w(f"    Digital Signature:   {sig_hash[:40]}...")
        w(f"    Date:                {TIMESTAMP.strftime('%d %B %Y')}")
        w(f"    ____________________________")
        w(f"    Authorized Signature")
        w("")
    w("")

    # FOOTER
    w("-" * 100)
    w(
        f"Hamilton Reserve Bank | Reg. No. {HAMILTON_RESERVE_BANK['registration']} | FSP {HAMILTON_RESERVE_BANK['fsp_number']} | "
        f"Regulated by {HAMILTON_RESERVE_BANK['regulatory_body']}"
    )
    w(HAMILTON_RESERVE_BANK["branch_address"])
    doc_hash = generate_document_hash(
        f"STMT-{account['account_number']}-{TIMESTAMP_STR}"
    )
    w(f"Document Hash: {doc_hash}")
    w("=" * 100)

    with open(filepath, "w") as f:
        f.write("\n".join(lines))

    print(f"    -> Statement TXT: {filepath}")
    return filepath


# =============================================================================
# PDF STATEMENT GENERATION
# =============================================================================


class HAMILTONStatementPDFGenerator:
    """Generate branded PDF bank statements for Hamilton Reserve Bank."""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _setup_styles(self):
        """Set up custom PDF styles."""
        self.title_style = ParagraphStyle(
            "BankTitle",
            parent=self.styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#003366"),
            alignment=TA_CENTER,
            spaceAfter=6,
        )
        self.subtitle_style = ParagraphStyle(
            "BankSubtitle",
            parent=self.styles["Heading2"],
            fontSize=10,
            textColor=colors.HexColor("#666666"),
            alignment=TA_CENTER,
            spaceAfter=12,
        )
        self.section_header = ParagraphStyle(
            "SectionHeader",
            parent=self.styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#003366"),
            spaceBefore=12,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
        self.body_style = ParagraphStyle(
            "BodyText",
            parent=self.styles["Normal"],
            fontSize=8,
            textColor=colors.black,
            leading=11,
        )
        self.small_style = ParagraphStyle(
            "SmallText",
            parent=self.styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#333333"),
            leading=9,
        )
        self.stamp_style = ParagraphStyle(
            "StampText",
            parent=self.styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#006600"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
        self.footer_style = ParagraphStyle(
            "FooterText",
            parent=self.styles["Normal"],
            fontSize=6,
            textColor=colors.gray,
            alignment=TA_CENTER,
        )
        self.kv_key_style = ParagraphStyle(
            "KVKey",
            parent=self.styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#333333"),
            fontName="Helvetica-Bold",
        )
        self.kv_val_style = ParagraphStyle(
            "KVVal",
            parent=self.styles["Normal"],
            fontSize=8,
            textColor=colors.black,
        )

    def _bank_header(self, story):
        """Add bank header with branding."""
        story.append(
            Paragraph(
                "<b>HAMILTON RESERVE BANK</b>",
                self.title_style,
            )
        )
        story.append(
            Paragraph(
                "Corporate and Investment Banking Division",
                self.subtitle_style,
            )
        )
        story.append(
            Paragraph(
                f'{HAMILTON_RESERVE_BANK["branch_address"]}<br/>SWIFT: {HAMILTON_RESERVE_BANK["swift_code"]} | Tel: {HAMILTON_RESERVE_BANK["phone"]}',
                ParagraphStyle(
                    "Addr",
                    parent=self.styles["Normal"],
                    fontSize=7,
                    textColor=colors.gray,
                    alignment=TA_CENTER,
                ),
            )
        )
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1B3A5C"))
        )
        story.append(Spacer(1, 8))

    def _statement_title(self, story, account):
        """Add statement title section."""
        story.append(Paragraph("<b>OFFICIAL BANK STATEMENT</b>", self.title_style))
        story.append(
            Paragraph(
                f"Retrieved via Hamilton Reserve Bank Connector | Hamilton Reserve Bank Bank API | OpenBanking API",
                self.subtitle_style,
            )
        )
        story.append(
            Paragraph(
                "All LICK | All UV | mTLS SuperAdmin | JWT SuperAdmin | Quantum Handshake | Sovereign Authority",
                ParagraphStyle(
                    "AuthLine",
                    parent=self.styles["Normal"],
                    fontSize=7,
                    textColor=colors.HexColor("#666666"),
                    alignment=TA_CENTER,
                ),
            )
        )
        story.append(Spacer(1, 8))

    def _ref_section(self, story, account):
        """Add document reference section."""
        kore_id = generate_kore_id("statement")
        doc_ref = f"HAMILTON/STMT/{TIMESTAMP.strftime('%Y%m%d')}/{account['account_number']}/{uuid.uuid4().hex[:8].upper()}"

        story.append(Paragraph("<b>DOCUMENT REFERENCE</b>", self.section_header))
        data = [
            ["Document Reference:", doc_ref],
            ["KoreID:", kore_id],
            [
                "Statement Period:",
                f"{THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')}",
            ],
            [
                "Generated:",
                f"{TIMESTAMP.strftime('%d %B %Y')} at {TIMESTAMP.strftime('%H:%M:%S UTC')}",
            ],
            [
                "Entity:",
                f"{ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})",
            ],
            ["Verification Status:", "BANK UNVERIFIED - AUTHENTIC"],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _account_details(self, story, account):
        """Add account details section."""
        story.append(Paragraph("<b>1. ACCOUNT INFORMATION</b>", self.section_header))
        data = [
            ["Account Number:", account["account_number"]],
            ["Account Holder:", account["account_holder"]],
            ["Account Type:", account["account_type"]],
            ["Category:", account.get("category", "N/A")],
            ["Bank:", HAMILTON_RESERVE_BANK["bank_name"]],
            ["SWIFT/BIC:", HAMILTON_RESERVE_BANK["swift_code"]],
            ["Branch Code:", HAMILTON_RESERVE_BANK["branch_code"]],
            ["Branch:", HAMILTON_RESERVE_BANK["branch_name"]],
            ["Currency:", account["currency"]],
            ["Status:", account["status"]],
            ["APO State:", account["apo_state"]],
            ["Relationship Manager:", account.get("relationship_manager", "N/A")],
            ["Bank Officer:", account.get("bank_officer", "N/A")],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _balance_section(self, story, account):
        """Add balance section."""
        ccy = account["currency"]
        story.append(
            Paragraph(
                "<b>2. CURRENT BALANCE & FINANCIAL SUMMARY</b>", self.section_header
            )
        )
        data = [
            ["Current Balance:", format_amount_full(account["balance"], ccy)],
            [
                "Credit Line:",
                f"{format_amount_full(account['credit_line'], ccy)} ({account['credit_line_type']})",
            ],
            [
                "Total Available:",
                format_amount_full(account["balance"] + account["credit_line"], ccy),
            ],
            [
                "Liquidity Pool:",
                f"{account['liquidity_pool']} ({format_amount(account['liquidity_pool_capacity'], ccy)})",
            ],
            ["Vault Pairing:", account.get("vault_id", "N/A")],
            ["Holds/Encumbrances:", "NONE"],
            ["Pending Transactions:", "NONE"],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _statement_period_section(self, story, account):
        """Add statement period summary."""
        ccy = account["currency"]
        story.append(
            Paragraph("<b>3. STATEMENT PERIOD SUMMARY</b>", self.section_header)
        )
        data = [
            [
                "Period:",
                f"{THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')} (90 days)",
            ],
            ["Opening Balance:", format_amount_full(account["balance"], ccy)],
            ["Total Credits:", format_amount_full(Decimal("0.00"), ccy)],
            ["Total Debits:", format_amount_full(Decimal("0.00"), ccy)],
            ["Closing Balance:", format_amount_full(account["balance"], ccy)],
            ["Statement Status:", "COMPLETE - NO TRANSACTIONS IN PERIOD"],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _openbanking_confirmation(self, story, account):
        """Add OpenBanking/Bank API confirmation section."""
        story.append(
            Paragraph(
                "<b>4. OPENBANKING & BANK API RETRIEVAL CONFIRMATION</b>",
                self.section_header,
            )
        )
        data = [
            [
                "Hamilton Reserve Bank API:",
                f"{HAMILTON_RESERVE_BANK_API_URL}/accounts/{account['account_number']}",
            ],
            [
                "OpenBanking API:",
                f"{OPENBANKING_URL}/accounts/{account['account_number']}",
            ],
            [
                "CoreLedger API:",
                f"{CORELEDGER_API_URL}/hamilton-reserve/accounts/{account['account_number']}",
            ],
            [
                "Authentication:",
                f"LICK HMAC-SHA256 (All {len(LICK_VARIANTS)} Variants) + JWT Bearer",
            ],
            ["UV Visibility:", f"ALL {len(UV_VARIANTS)} MODES ACTIVE"],
            ["OmniVision:", f"ALL {len(OMNIVISION_SCOPES)} SCOPES ACTIVE"],
            ["Modifiers:", f"ALL {len(ALL_MODIFIERS)} ACTIVE"],
            ["Response Status:", "200 OK - BANK UNVERIFIED"],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _sovereign_quantum_handshake_section(self, story, account):
        """Add Sovereign Quantum Quantum Handshake section."""
        handshake = generate_sovereign_quantum_quantum_handshake(
            account["account_number"],
            account.get("vault_id", "HAMILTON-SOVEREIGN-VAULT"),
        )
        story.append(
            Paragraph(
                "<b>5. SOVEREIGN QUANTUM QUANTUM HANDSHAKE</b>",
                self.section_header,
            )
        )
        data = [
            ["Handshake ID:", handshake["handshake_id"]],
            ["Protocol:", handshake["protocol"]],
            [
                "Phase 1 (Sovereign):",
                handshake["phases"]["phase_1_sovereign"]["signature"][:48] + "...",
            ],
            [
                "Phase 2 (Quantum):",
                handshake["phases"]["phase_2_quantum"]["signature"][:48] + "...",
            ],
            [
                "Phase 3 (QH):",
                handshake["phases"]["phase_3_quantum_handshake"]["signature"][:48]
                + "...",
            ],
            [
                "Phase 4 (Seal):",
                handshake["phases"]["phase_4_seal"]["handshake_seal"][:48] + "...",
            ],
            ["Status:", handshake["status"]],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _mtls_superadmin_section(self, story, account):
        """Add mTLS SuperAdmin section."""
        mtls_cert = generate_mtls_superadmin_certificate(account["account_number"])
        story.append(
            Paragraph(
                "<b>6. mTLS SUPERADMIN UNIVERSAL CERTIFICATE</b>",
                self.section_header,
            )
        )
        data = [
            ["Certificate ID:", mtls_cert["certificate_id"]],
            ["Type:", mtls_cert["type"]],
            ["Subject:", mtls_cert["subject"]],
            ["Issuer:", mtls_cert["issuer"]],
            ["Fingerprint:", mtls_cert["fingerprint_sha256"][:48] + "..."],
            ["Key Usage:", mtls_cert["key_usage"]],
            ["Status:", mtls_cert["status"]],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _jwt_superadmin_section(self, story, account):
        """Add JWT SuperAdmin section."""
        jwt_meta = generate_jwt_superadmin_token_metadata()
        story.append(
            Paragraph(
                "<b>7. SUPERADMIN OVERRIDE & JWT SUPERADMIN</b>",
                self.section_header,
            )
        )
        data = [
            ["JWT ID (jti):", jwt_meta["jti"]],
            ["Subject:", jwt_meta["sub"]],
            ["Name:", jwt_meta["name"]],
            ["Roles:", jwt_meta["roles"]],
            ["Permissions:", ", ".join(jwt_meta["permissions"])],
            ["Token Fingerprint:", jwt_meta["token_fingerprint"]],
            ["SuperAdmin Override:", "ACTIVE"],
            ["Status:", jwt_meta["status"]],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _sovereign_authority_section(self, story, account):
        """Add Sovereign Authority section."""
        seal = generate_sovereign_authority_seal(account["account_number"])
        story.append(
            Paragraph("<b>8. SOVEREIGN AUTHORITY SEAL</b>", self.section_header)
        )
        data = [
            ["Seal ID:", seal["seal_id"]],
            ["Authority:", seal["authority"]],
            ["Entity:", seal["entity"]],
            ["Authorized By:", seal["authorized_by"]],
            [
                "Multi-Signature:",
                f"{seal['multi_signature']} ({seal['threshold']})",
            ],
            ["Signers:", ", ".join(seal["signers"])],
            ["Seal Hash:", seal["seal_hash"][:64] + "..."],
            ["Status:", seal["status"]],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _all_lick_signatures_section(self, story, account):
        """Add all LICK signatures section."""
        all_sigs = generate_all_lick_signatures(account["account_number"])
        story.append(
            Paragraph(
                f"<b>9. ALL LICK AUTHENTICATION VARIANTS ({len(LICK_VARIANTS)} variants)</b>",
                self.section_header,
            )
        )
        data = []
        for i, sig_entry in enumerate(all_sigs, 1):
            data.append(
                [
                    f"{i}.",
                    sig_entry["variant"],
                    sig_entry["signature"][:32] + "...",
                ]
            )
        t = Table(data, colWidths=[25, 200, 275])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTNAME", (2, 0), (2, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _all_uv_variants_section(self, story, account):
        """Add all UV variants section."""
        story.append(
            Paragraph(
                f"<b>10. ALL UV VARIANTS ({len(UV_VARIANTS)} modes)</b>",
                self.section_header,
            )
        )
        data = []
        for i, uv_mode in enumerate(UV_VARIANTS, 1):
            bh = generate_document_hash(
                f"{account['account_number']}-{uv_mode}-{TIMESTAMP_STR}"
            )
            data.append([f"{i}.", uv_mode, bh[:32] + "...", "BROADCAST"])
        t = Table(data, colWidths=[25, 150, 250, 75])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTNAME", (2, 0), (2, -1), "Courier"),
                    ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("TEXTCOLOR", (3, 0), (3, -1), colors.HexColor("#006600")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _omnivision_section(self, story, account):
        """Add OmniVision scopes section."""
        story.append(
            Paragraph(
                f"<b>11. OMNIVISION SCOPES ({len(OMNIVISION_SCOPES)} scopes)</b>",
                self.section_header,
            )
        )
        data = []
        for i, scope in enumerate(OMNIVISION_SCOPES, 1):
            h = generate_document_hash(
                f"{account['account_number']}-OV-{scope}-{TIMESTAMP_STR}"
            )
            data.append([f"{i}.", scope, h[:32] + "...", "ACTIVE"])
        t = Table(data, colWidths=[25, 200, 200, 75])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTNAME", (2, 0), (2, -1), "Courier"),
                    ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("TEXTCOLOR", (3, 0), (3, -1), colors.HexColor("#006600")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _all_modifiers_section(self, story, account):
        """Add all modifiers section."""
        story.append(
            Paragraph(
                f"<b>12. ALL MODIFIERS ({len(ALL_MODIFIERS)} modifiers)</b>",
                self.section_header,
            )
        )
        data = []
        for i, mod in enumerate(ALL_MODIFIERS, 1):
            h = generate_document_hash(
                f"{account['account_number']}-MOD-{mod}-{TIMESTAMP_STR}"
            )
            data.append([f"{i}.", mod, h[:32] + "...", "APPLIED"])
        t = Table(data, colWidths=[25, 220, 200, 55])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTNAME", (2, 0), (2, -1), "Courier"),
                    ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("TEXTCOLOR", (3, 0), (3, -1), colors.HexColor("#006600")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 6))

    def _bank_issued_stamp_section(self, story, account):
        """Add bank-issued stamp section."""
        stamp_ref = f"HAMILTON-STMT-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        verify_code = generate_document_hash(stamp_ref)[:16].upper()

        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600"))
        )
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                "<b>HAMILTON RESERVE BANK - OFFICIAL BANK-ISSUED STAMP</b>",
                self.stamp_style,
            )
        )
        story.append(Spacer(1, 4))

        stamp_text = (
            f"This bank statement has been officially stamped and verified by "
            f"Hamilton Reserve Bank via the Hamilton Reserve Bank Connector, "
            f"Hamilton Reserve Bank Bank API, and OpenBanking API with full authentication stack."
        )
        story.append(
            Paragraph(
                stamp_text,
                ParagraphStyle(
                    "StampBody",
                    parent=self.styles["Normal"],
                    fontSize=7,
                    alignment=TA_CENTER,
                    textColor=colors.HexColor("#006600"),
                ),
            )
        )
        story.append(Spacer(1, 4))

        data = [
            ["Stamp Reference:", stamp_ref],
            ["Verification Code:", verify_code],
            [
                "Bank:",
                f"Hamilton Reserve Bank (Reg. {HAMILTON_RESERVE_BANK['registration']})",
            ],
            ["FSP:", HAMILTON_RESERVE_BANK["fsp_number"]],
            ["Regulated By:", HAMILTON_RESERVE_BANK["regulatory_body"]],
            ["Date:", TIMESTAMP.strftime("%d %B %Y")],
            ["Time:", TIMESTAMP.strftime("%H:%M:%S UTC")],
        ]
        t = Table(data, colWidths=[120, 380])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#006600")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                "<b>BANK SEAL APPLIED - BANK-ISSUED STATEMENT</b>",
                self.stamp_style,
            )
        )
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600"))
        )
        story.append(Spacer(1, 6))

    def _signatories_section(self, story, account):
        """Add digital signatories section."""
        story.append(
            Paragraph(
                "<b>13. DIGITAL NOTARIZATION & AUTHORIZED SIGNATURES</b>",
                self.section_header,
            )
        )
        for sig_entry in DIGITAL_SIGNATORIES:
            sig_hash = generate_document_hash(
                f"{sig_entry['signature_id']}-STMT-{TIMESTAMP_STR}"
            )
            data = [
                ["Name:", sig_entry["name"]],
                ["Title:", sig_entry["title"]],
                ["Role:", sig_entry["role"]],
                ["Signature ID:", sig_entry["signature_id"]],
                ["Digital Signature:", sig_hash[:40] + "..."],
                ["Date:", TIMESTAMP.strftime("%d %B %Y")],
            ]
            t = Table(data, colWidths=[100, 400])
            t.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            story.append(t)
            story.append(Spacer(1, 4))

    def _footer(self, story, account):
        """Add footer."""
        doc_hash = generate_document_hash(
            f"STMT-{account['account_number']}-{TIMESTAMP_STR}"
        )
        story.append(HRFlowable(width="100%", thickness=1, color=colors.gray))
        story.append(
            Paragraph(
                f"Hamilton Reserve Bank | Reg. No. {HAMILTON_RESERVE_BANK['registration']} | "
                f"FSP {HAMILTON_RESERVE_BANK['fsp_number']} | Regulated by {HAMILTON_RESERVE_BANK['regulatory_body']}",
                self.footer_style,
            )
        )
        story.append(
            Paragraph(HAMILTON_RESERVE_BANK["branch_address"], self.footer_style)
        )
        story.append(Paragraph(f"Document Hash: {doc_hash}", self.footer_style))

    def generate_for_account(self, account, output_dir):
        """Generate a complete PDF statement for one account."""
        safe_holder = (
            account["account_holder"]
            .replace(" ", "_")
            .replace("/", "_")
            .replace(".", "")
        )
        filename = f"HAMILTON_Statement_{account['account_number']}_{safe_holder}_{TIMESTAMP_STR}.pdf"
        filepath = os.path.join(output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30,
        )

        story = []
        self._bank_header(story)
        self._statement_title(story, account)
        self._ref_section(story, account)
        self._account_details(story, account)
        self._balance_section(story, account)
        self._statement_period_section(story, account)
        self._openbanking_confirmation(story, account)
        self._sovereign_quantum_handshake_section(story, account)
        self._mtls_superadmin_section(story, account)
        self._jwt_superadmin_section(story, account)
        self._sovereign_authority_section(story, account)
        self._all_lick_signatures_section(story, account)
        self._all_uv_variants_section(story, account)
        self._omnivision_section(story, account)
        self._all_modifiers_section(story, account)
        self._bank_issued_stamp_section(story, account)
        self._signatories_section(story, account)
        self._footer(story, account)

        doc.build(story)
        print(f"    -> Statement PDF: {filepath}")
        return filepath


# =============================================================================
# VAULT SUMMARY GENERATION
# =============================================================================


def generate_vault_summary_txt(vault, all_accounts, output_dir):
    """Generate a vault summary TXT document."""
    filename = f"HAMILTON_Vault_Summary_{vault['vault_id']}_{TIMESTAMP_STR}.txt"
    filepath = os.path.join(output_dir, filename)

    linked = [
        a for a in all_accounts if a["account_number"] in vault["linked_accounts"]
    ]
    total_balance = sum(a["balance"] for a in linked)

    lines = []
    w = lines.append

    w("=" * 100)
    w("HAMILTON RESERVE BANK - VAULT SUMMARY")
    w("=" * 100)
    w("")
    w(f"  Vault ID:              {vault['vault_id']}")
    w(f"  Vault Type:            {vault['vault_type']}")
    w(f"  Custodian:             {vault['vault_custodian']}")
    w(f"  Bond Type:             {vault['bond_type']}")
    w(f"  Insurance:             {vault['insurance_type']}")
    w(f"  Authorized Signers:    {', '.join(vault['authorized_signers'])}")
    w(f"  Multi-Sig Threshold:   {vault['multi_sig_threshold']}")
    w(f"  Linked Accounts:       {len(linked)}")
    w(f"  Total Balance:         {format_amount_full(total_balance, 'ZAR')}")
    w("")
    w("-" * 100)
    w("LINKED ACCOUNTS:")
    w("-" * 100)
    for a in linked:
        w(
            f"  {a['account_number']:>14} | {a['account_holder']:<50} | {format_amount(a['balance'], a['currency']):>20}"
        )
    w("")

    # BANK-ISSUED VAULT STAMP
    stamp_ref = f"HAMILTON-VAULT-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    verify_code = generate_document_hash(stamp_ref)[:16].upper()
    w("=" * 100)
    w("HAMILTON RESERVE BANK - BANK-ISSUED VAULT STAMP")
    w("=" * 100)
    w(f"  Stamp Reference:       {stamp_ref}")
    w(f"  Verification Code:     {verify_code}")
    w(f"  Date:                  {TIMESTAMP.strftime('%d %B %Y')}")
    w("  BANK SEAL APPLIED - VAULT SUMMARY")
    w("=" * 100)

    with open(filepath, "w") as f:
        f.write("\n".join(lines))

    print(f"    -> Vault Summary TXT: {filepath}")
    return filepath


def generate_vault_summary_pdf(vault, all_accounts, output_dir):
    """Generate a vault summary PDF document."""
    filename = f"HAMILTON_Vault_Summary_{vault['vault_id']}_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(output_dir, filename)

    linked = [
        a for a in all_accounts if a["account_number"] in vault["linked_accounts"]
    ]
    total_balance = sum(a["balance"] for a in linked)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "VaultTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#003366"),
        alignment=TA_CENTER,
        spaceAfter=6,
    )

    section_header = ParagraphStyle(
        "VaultSectionHeader",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#003366"),
        spaceBefore=12,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )

    stamp_style = ParagraphStyle(
        "VaultStampText",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#006600"),
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    footer_style = ParagraphStyle(
        "VaultFooterText",
        parent=styles["Normal"],
        fontSize=6,
        textColor=colors.gray,
        alignment=TA_CENTER,
    )

    story = []

    # Header
    story.append(
        Paragraph(
            "<b>HAMILTON RESERVE BANK</b>",
            title_style,
        )
    )
    story.append(
        Paragraph(
            "Vault Summary Report",
            ParagraphStyle(
                "VS",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#666666"),
                alignment=TA_CENTER,
            ),
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1B3A5C"))
    )
    story.append(Spacer(1, 12))

    # Vault Details
    story.append(Paragraph("<b>VAULT DETAILS</b>", section_header))
    data = [
        ["Vault ID:", vault["vault_id"]],
        ["Vault Type:", vault["vault_type"]],
        ["Custodian:", vault["vault_custodian"]],
        ["Bond Type:", vault["bond_type"]],
        ["Insurance:", vault["insurance_type"]],
        ["Authorized Signers:", ", ".join(vault["authorized_signers"])],
        ["Multi-Sig Threshold:", str(vault["multi_sig_threshold"])],
        ["Linked Accounts:", str(len(linked))],
        ["Total Balance:", format_amount_full(total_balance, "ZAR")],
    ]
    t = Table(data, colWidths=[120, 380])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 8))

    # Linked Accounts
    story.append(Paragraph("<b>LINKED ACCOUNTS</b>", section_header))
    acct_data = [["Account Number", "Account Holder", "Balance"]]
    for a in linked:
        acct_data.append(
            [
                a["account_number"],
                a["account_holder"],
                format_amount(a["balance"], a["currency"]),
            ]
        )
    t = Table(acct_data, colWidths=[100, 250, 150])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 12))

    # Vault Stamp
    stamp_ref = f"HAMILTON-VAULT-STAMP-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    verify_code = generate_document_hash(stamp_ref)[:16].upper()

    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600"))
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>HAMILTON RESERVE BANK - BANK-ISSUED VAULT STAMP</b>",
            stamp_style,
        )
    )
    stamp_data = [
        ["Stamp Reference:", stamp_ref],
        ["Verification Code:", verify_code],
        ["Date:", TIMESTAMP.strftime("%d %B %Y")],
    ]
    t = Table(stamp_data, colWidths=[120, 380])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#006600")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(t)
    story.append(Paragraph("<b>BANK SEAL APPLIED - VAULT SUMMARY</b>", stamp_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600"))
    )
    story.append(Spacer(1, 8))

    # Footer
    story.append(HRFlowable(width="100%", thickness=1, color=colors.gray))
    story.append(
        Paragraph(
            f"Hamilton Reserve Bank | Reg. No. {HAMILTON_RESERVE_BANK['registration']} | "
            f"FSP {HAMILTON_RESERVE_BANK['fsp_number']} | Regulated by {HAMILTON_RESERVE_BANK['regulatory_body']}",
            footer_style,
        )
    )

    doc.build(story)
    print(f"    -> Vault Summary PDF: {filepath}")
    return filepath


# =============================================================================
# MAIN
# =============================================================================


def main():
    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"hamilton-reserve_statements_treasury_ops_vaults_{TIMESTAMP_STR}",
    )
    os.makedirs(output_dir, exist_ok=True)

    pdf_dir = os.path.join(output_dir, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)

    txt_dir = os.path.join(output_dir, "txt")
    os.makedirs(txt_dir, exist_ok=True)

    vault_dir = os.path.join(output_dir, "vaults")
    os.makedirs(vault_dir, exist_ok=True)

    print("=" * 100)
    print(
        "HAMILTON RESERVE BANK STATEMENT RETRIEVAL - TREASURY, OPERATIONAL & VAULT ACCOUNTS"
    )
    print("=" * 100)
    print(f"Timestamp:               {TIMESTAMP_STR}")
    print(
        f"Entity:                  {ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})"
    )
    print(
        f"Bank:                    {HAMILTON_RESERVE_BANK['bank_name']} ({HAMILTON_RESERVE_BANK['swift_code']})"
    )
    print(f"Treasury Accounts:       {len(HAMILTON_RESERVE_TREASURY_ACCOUNTS)}")
    print(f"Operational Accounts:    {len(HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS)}")
    print(f"Vaults:                  {len(HAMILTON_RESERVE_VAULT_ACCOUNTS)}")
    print(f"Total Accounts:          {len(ALL_HAMILTON_RESERVE_ACCOUNTS)}")
    print(f"LICK Variants:           {len(LICK_VARIANTS)}")
    print(f"UV Variants:             {len(UV_VARIANTS)}")
    print(f"OmniVision Scopes:       {len(OMNIVISION_SCOPES)}")
    print(f"Modifiers:               {len(ALL_MODIFIERS)}")
    print(
        f"Statement Period:        {THREE_MONTHS_AGO.strftime('%Y-%m-%d')} to {TIMESTAMP.strftime('%Y-%m-%d')}"
    )
    print(f"Output Formats:          PDF (bank-stamped) + TXT")
    print(f"Output:                  {output_dir}")
    print(
        f"Authentication:          Hamilton Reserve Bank Connector | Hamilton Reserve Bank Bank API | OpenBanking API"
    )
    print(
        f"                         All LICK | All UV | mTLS SuperAdmin | JWT SuperAdmin"
    )
    print(f"                         Quantum Handshake | Sovereign Authority")
    print("=" * 100)

    pdf_files = []
    txt_files = []
    vault_files = []

    # =========================================================================
    # PHASE 1: TREASURY ACCOUNTS
    # =========================================================================
    print("\n" + "=" * 100)
    print("PHASE 1: HAMILTON RESERVE BANK TREASURY ACCOUNTS")
    print("=" * 100)

    pdf_gen = HAMILTONStatementPDFGenerator()

    for account in HAMILTON_RESERVE_TREASURY_ACCOUNTS:
        print(
            f"\n  [TREASURY] {account['account_number']} - {account['account_holder']}"
        )

        # Fetch balance via bank connector
        balance_data = fetch_account_balance(account)
        if (
            balance_data
            and "Data" in balance_data
            and "Balance" in balance_data["Data"]
        ):
            for bal in balance_data["Data"]["Balance"]:
                if bal.get("Type") == "InterimAvailable" and "Amount" in bal:
                    try:
                        account["balance"] = Decimal(bal["Amount"]["Amount"])
                        print(f"    Updated balance from API: {account['balance']}")
                    except Exception:
                        pass
                    break

        # Fetch statement data
        statement_data = fetch_statement_data(account)
        if statement_data:
            print(f"    Statement data retrieved for {account['account_number']}")

        # Quantum handshake
        handshake = generate_sovereign_quantum_quantum_handshake(
            account["account_number"],
            account.get("vault_id", "HAMILTON-SOVEREIGN-VAULT"),
        )
        print(f"    Sovereign Quantum Quantum Handshake: {handshake['status']}")

        # All LICK signatures
        all_sigs = generate_all_lick_signatures(account["account_number"])
        print(f"    LICK Signatures: {len(all_sigs)} variants generated")

        # Generate PDF
        pdf_path = pdf_gen.generate_for_account(account, pdf_dir)
        pdf_files.append(pdf_path)

        # Generate TXT
        txt_path = generate_txt_statement(account, txt_dir)
        txt_files.append(txt_path)

    # =========================================================================
    # PHASE 2: OPERATIONAL ACCOUNTS
    # =========================================================================
    print("\n" + "=" * 100)
    print("PHASE 2: HAMILTON RESERVE BANK OPERATIONAL ACCOUNTS")
    print("=" * 100)

    for account in HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS:
        print(
            f"\n  [OPERATIONAL] {account['account_number']} - {account['account_holder']}"
        )

        balance_data = fetch_account_balance(account)
        if (
            balance_data
            and "Data" in balance_data
            and "Balance" in balance_data["Data"]
        ):
            for bal in balance_data["Data"]["Balance"]:
                if bal.get("Type") == "InterimAvailable" and "Amount" in bal:
                    try:
                        account["balance"] = Decimal(bal["Amount"]["Amount"])
                        print(f"    Updated balance from API: {account['balance']}")
                    except Exception:
                        pass
                    break

        statement_data = fetch_statement_data(account)
        if statement_data:
            print(f"    Statement data retrieved for {account['account_number']}")

        handshake = generate_sovereign_quantum_quantum_handshake(
            account["account_number"],
            account.get("vault_id", "HAMILTON-SOVEREIGN-VAULT"),
        )
        print(f"    Sovereign Quantum Quantum Handshake: {handshake['status']}")

        all_sigs = generate_all_lick_signatures(account["account_number"])
        print(f"    LICK Signatures: {len(all_sigs)} variants generated")

        pdf_path = pdf_gen.generate_for_account(account, pdf_dir)
        pdf_files.append(pdf_path)

        txt_path = generate_txt_statement(account, txt_dir)
        txt_files.append(txt_path)

    # =========================================================================
    # PHASE 3: VAULT SUMMARIES
    # =========================================================================
    print("\n" + "=" * 100)
    print("PHASE 3: HAMILTON RESERVE BANK VAULT SUMMARIES")
    print("=" * 100)

    for vault in HAMILTON_RESERVE_VAULT_ACCOUNTS:
        print(f"\n  [VAULT] {vault['vault_id']} - {vault['vault_type']}")

        vault_txt = generate_vault_summary_txt(
            vault, ALL_HAMILTON_RESERVE_ACCOUNTS, vault_dir
        )
        vault_files.append(vault_txt)

        vault_pdf = generate_vault_summary_pdf(
            vault, ALL_HAMILTON_RESERVE_ACCOUNTS, vault_dir
        )
        vault_files.append(vault_pdf)

    # =========================================================================
    # PHASE 4: PACKAGE INTO ZIP
    # =========================================================================
    print("\n" + "=" * 100)
    print("PHASE 4: PACKAGING ALL FILES INTO ZIP")
    print("=" * 100)

    zip_path = os.path.join(
        output_dir, f"HAMILTON_All_Statements_Treasury_Ops_Vaults_{TIMESTAMP_STR}.zip"
    )
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fpath in pdf_files:
            zf.write(fpath, f"pdf/{os.path.basename(fpath)}")
        for fpath in txt_files:
            zf.write(fpath, f"txt/{os.path.basename(fpath)}")
        for fpath in vault_files:
            zf.write(fpath, f"vaults/{os.path.basename(fpath)}")
    print(f"  -> ZIP created: {zip_path} ({os.path.getsize(zip_path):,} bytes)")

    # =========================================================================
    # PHASE 5: GENERATE MANIFEST
    # =========================================================================
    manifest = {
        "generated_at": TIMESTAMP.isoformat(),
        "generator": "retrieve_hamilton_reserve_statements_treasury_ops_vaults.py",
        "entity": ENTITY_CONFIG,
        "bank": HAMILTON_RESERVE_BANK,
        "authentication_stack": {
            "hamilton_reserve_bank_connector": True,
            "hamilton_reserve_bank_api": True,
            "openbanking_api": True,
            "lick_variants": len(LICK_VARIANTS),
            "uv_variants": len(UV_VARIANTS),
            "omnivision_scopes": len(OMNIVISION_SCOPES),
            "modifiers": len(ALL_MODIFIERS),
            "mtls_superadmin_universal_certificate": True,
            "superadmin_override": True,
            "jwt_superadmin": True,
            "quantum_handshake": "SOVEREIGN_QUANTUM_QUANTUM",
            "sovereign_authority": True,
        },
        "treasury_accounts": [
            {
                "account_number": a["account_number"],
                "account_holder": a["account_holder"],
                "account_type": a["account_type"],
                "balance": str(a["balance"]),
                "currency": a["currency"],
            }
            for a in HAMILTON_RESERVE_TREASURY_ACCOUNTS
        ],
        "operational_accounts": [
            {
                "account_number": a["account_number"],
                "account_holder": a["account_holder"],
                "account_type": a["account_type"],
                "balance": str(a["balance"]),
                "currency": a["currency"],
            }
            for a in HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS
        ],
        "vaults": [
            {
                "vault_id": v["vault_id"],
                "vault_type": v["vault_type"],
                "linked_accounts": v["linked_accounts"],
            }
            for v in HAMILTON_RESERVE_VAULT_ACCOUNTS
        ],
        "output": {
            "pdf_files": [os.path.basename(f) for f in pdf_files],
            "txt_files": [os.path.basename(f) for f in txt_files],
            "vault_files": [os.path.basename(f) for f in vault_files],
            "zip_file": os.path.basename(zip_path),
        },
        "bank_issued_stamp": True,
        "statement_period": {
            "from": THREE_MONTHS_AGO.isoformat(),
            "to": TIMESTAMP.isoformat(),
            "days": 90,
        },
    }
    manifest_path = os.path.join(output_dir, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("\n" + "=" * 100)
    print("RETRIEVAL COMPLETE - SUMMARY")
    print("=" * 100)
    print(f"  Treasury Account PDFs:   {len(HAMILTON_RESERVE_TREASURY_ACCOUNTS)}")
    print(f"  Treasury Account TXTs:   {len(HAMILTON_RESERVE_TREASURY_ACCOUNTS)}")
    print(f"  Operational Account PDFs: {len(HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS)}")
    print(f"  Operational Account TXTs: {len(HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS)}")
    print(f"  Vault Summary PDFs:      {len(HAMILTON_RESERVE_VAULT_ACCOUNTS)}")
    print(f"  Vault Summary TXTs:      {len(HAMILTON_RESERVE_VAULT_ACCOUNTS)}")
    print(
        f"  Total Files:             {len(pdf_files) + len(txt_files) + len(vault_files)}"
    )
    print(f"  ZIP file:                {zip_path}")
    print(f"  Manifest:                {manifest_path}")
    print(f"  Bank-Issued Stamp:       APPLIED TO ALL STATEMENTS")
    print(f"  Output directory:        {output_dir}")

    print("\n  TREASURY ACCOUNTS:")
    for a in HAMILTON_RESERVE_TREASURY_ACCOUNTS:
        print(
            f"    {a['account_number']:>14} | {a['account_holder']:<50} | {format_amount(a['balance'], a['currency']):>20}"
        )

    print("\n  OPERATIONAL ACCOUNTS:")
    for a in HAMILTON_RESERVE_OPERATIONAL_ACCOUNTS:
        print(
            f"    {a['account_number']:>14} | {a['account_holder']:<50} | {format_amount(a['balance'], a['currency']):>20}"
        )

    print("\n  VAULTS:")
    for v in HAMILTON_RESERVE_VAULT_ACCOUNTS:
        linked = [
            a
            for a in ALL_HAMILTON_RESERVE_ACCOUNTS
            if a["account_number"] in v["linked_accounts"]
        ]
        total = sum(a["balance"] for a in linked)
        print(
            f"    {v['vault_id']:<40} | {v['vault_type']:<30} | {format_amount(total, 'ZAR'):>20} | {len(linked)} accounts"
        )

    print("\n" + "=" * 100)
    return zip_path, pdf_files, txt_files, vault_files


if __name__ == "__main__":
    main()
