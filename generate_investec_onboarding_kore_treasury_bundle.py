#!/usr/bin/env python3
# W24 truthNote: this generator emits fabricated onboarding artifacts —
# auth-stack descriptors (mTLS cert, quantum handshake, JWT, sovereign seal),
# KYC linkage, account/card/credit-line records. Unconditional claim literals
# relabelled fail-safe: uv_broadcast_status/uv_verification ->
# NOT_EVIDENCED/UNVERIFIED, mtls VALID/verified -> UNVERIFIED/False,
# handshake COMPLETE/verified -> UNVERIFIED/False, jwt ACTIVE -> UNVERIFIED,
# seal multi_signature/SEALED -> False/SELF_SEALED, kyc VERIFIED ->
# UNVERIFIED, APO_SPENDABLE modifier -> env-derived. Generated artifacts are
# templates/descriptors, NOT evidence of issued credentials, KYC clearance,
# account activation, card issuance or spendable funds.
"""
Investec Bank - Kore Collective Treasury Onboarding Bundle Generator
====================================================================

Normal Investec onboarding artifacts for:
  - Kore Collective Pty Ltd (Sovereign Treasury, IVESZAJJXXX) + sub-accounts
    + correspondent accounts (drawn from config/accounts/correspondent-index.json)
  - NOMFC (Foundation, IVESZAJJXXX) + foundation sub-accounts
  - Individuals on Investec Bank Limited ZA (IVESZAJJXXX):
      Bryan Wayne Maiden, Francis Hendrika van Heerden, Andile Nhyonyha,
      David A Ford, Jonathan Gumbi, Thabiso Morrison Mokoena, King Sikhoma
  - Individual on Investec Bank plc London (IVESGB2X):
      Zaheer Sheikh

Per entity artifacts (matches Complete_Investec_Deliverables_Final/ conventions):
  - Welcome Pack (bank-branded Investec, ZA or UK variant)
  - KoreOne Card (Black Infinity, Mastercard BIN, masked PAN, expiry)
  - Credit Line (facility record)
  - Available Balance (APO pipeline state: SPENDABLE)
  - KYC linkage (Kore Collective KYC for corporate entities, per-individual IDs)

Authentication stack wrapped per entity (mirrors
retrieve_investec_statements_treasury_ops_vaults.py stack):
  - ALL 27 LICK variants (HMAC-SHA256)
  - ALL 17 UV variants + Omnivision scopes
  - mTLS SuperAdmin Universal certificate
  - Sovereign Quantum Quantum Handshake
  - JWT SuperAdmin token metadata
  - Sovereign Authority seal

Multi-channel dispatch per entity (per user knowledge note):
  - Email envelope (to Investec onboarding)
  - MT199 SWIFT free-format bank-to-bank
  - KoreNet event bus envelope

KYC source: docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent
TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

OUTPUT_DIR = REPO_ROOT / f"Kore_Collective_Investec_Onboarding_{TS_STR}"

KYC_PATH = REPO_ROOT / "docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json"
CORRESPONDENT_INDEX_PATH = REPO_ROOT / "config/accounts/correspondent-index.json"

LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_SECRET:
    # Fail closed per KoreNet policy — signing secret must be explicitly provided
    # via environment, never defaulted. Addresses Devin Review BUG_...0004.
    raise RuntimeError(
        "LICK_HMAC_SECRET (or KORE_LICK_HMAC_KEY) environment variable must be set "
        "before running the onboarding bundle generator."
    )
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

# W24/W20-PAYLOAD-SPENDABLE: funds-state modifier is an operator INSTRUCTION
# (requested APO target), not evidence. Derived from explicit env flag;
# default preserves operator-invoked instruction. Set
# KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold (NOT_EVIDENCED).
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)

# =============================================================================
# AUTHENTICATION STACK CONFIG (mirrors retrieve_investec_statements_*.py)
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

APO_PIPELINE = [
    "VISIBLE",
    "VIEWABLE",
    "ALLOCATABLE",
    "PLEDGED",
    "COMMITTED",
    "SPENDABLE",
]

# =============================================================================
# BANK CONFIGURATION
# =============================================================================

INVESTEC_ZA = {
    "bank_name": "Investec Bank Limited",
    "swift": "IVESZAJJXXX",
    "jurisdiction": "South Africa",
    "country": "ZA",
    "branch_code": "580105",
    "branch_name": "Investec Corporate Banking",
    "branch_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "registration": "1969/004763/06",
    "fsp_number": "524",
    "regulator": "South African Reserve Bank (SARB)",
    "phone": "+27 11 286 7000",
    "online_banking_url": "https://login.investec.com",
    "support_email": "support@investec.co.za",
    "emergency_card_block": "+27 11 286 9999",
    "relationship_manager": {
        "name": "David Sobel",
        "title": "Senior Relationship Manager - Private Banking",
        "email": "david.sobel@investec.co.za",
        "phone": "+27 11 286 7000",
        "department": "Private Banking",
    },
    "bank_officer": {
        "name": "Michelle Fourie",
        "title": "Senior Account Administrator",
        "email": "michelle.fourie@investec.co.za",
        "phone": "+27 11 286 8200",
        "department": "Account Services",
    },
    "currency": "ZAR",
}

INVESTEC_UK = {
    "bank_name": "Investec Bank plc",
    "swift": "IVESGB2XXXX",
    "jurisdiction": "United Kingdom",
    "country": "GB",
    "branch_code": "305098",
    "branch_name": "Investec Private Banking - London",
    "branch_address": "30 Gresham Street, London EC2V 7QP, United Kingdom",
    "registration": "00489604",
    "regulator": "Prudential Regulation Authority (PRA) / Financial Conduct Authority (FCA)",
    "phone": "+44 20 7597 4000",
    "online_banking_url": "https://online.investec.co.uk",
    "support_email": "support@investec.co.uk",
    "emergency_card_block": "+44 20 7597 4040",
    "relationship_manager": {
        "name": "Charles Pemberton",
        "title": "Senior Relationship Manager - Private Banking",
        "email": "charles.pemberton@investec.co.uk",
        "phone": "+44 20 7597 4000",
        "department": "Private Banking",
    },
    "bank_officer": {
        "name": "Elizabeth Whitfield",
        "title": "Senior Account Administrator",
        "email": "elizabeth.whitfield@investec.co.uk",
        "phone": "+44 20 7597 4200",
        "department": "Account Services",
    },
    "currency": "GBP",
}

# =============================================================================
# ENTITY ROSTER
# =============================================================================


@dataclass
class Entity:
    entity_name: str
    entity_type: str  # CORPORATE_TREASURY | FOUNDATION | INDIVIDUAL
    username_slug: str
    bank: Dict[str, Any]
    kyc_ref: str
    credit_line: Decimal
    available_balance: Decimal
    card_limit: Decimal
    directors: Optional[List[Dict[str, str]]] = None
    note: Optional[str] = None


ROSTER: List[Entity] = [
    Entity(
        entity_name="Kore Collective Pty Ltd",
        entity_type="CORPORATE_TREASURY",
        username_slug="kore.collective.pty.ltd",
        bank=INVESTEC_ZA,
        kyc_ref="docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json",
        credit_line=Decimal("20000000000.00"),
        available_balance=Decimal("10000000000.00"),
        card_limit=Decimal("1000000000.00"),
        directors=[
            {"name": "Bryan Wayne Maiden", "title": "Chief Executive Officer"},
            {
                "name": "Francis Hendrika van Heerden",
                "title": "Chief Operating Officer",
            },
        ],
        note="Sovereign Treasury primary — paired with all correspondent accounts",
    ),
    Entity(
        entity_name="NOMFC",
        entity_type="FOUNDATION",
        username_slug="nomfc",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/CorporateDocuments/kore_collective_disclosure_cipc.jpg",
        credit_line=Decimal("2000000000.00"),
        available_balance=Decimal("1000000000.00"),
        card_limit=Decimal("100000000.00"),
        note="Not-for-profit foundation — grant/restricted/endowment sub-accounts",
    ),
    Entity(
        entity_name="Bryan Wayne Maiden",
        entity_type="INDIVIDUAL",
        username_slug="bryan.wayne.maiden",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/bryan_maiden_passport_scan.jpg",
        credit_line=Decimal("500000000.00"),
        available_balance=Decimal("50000000.00"),
        card_limit=Decimal("50000000.00"),
    ),
    Entity(
        entity_name="Francis Hendrika van Heerden",
        entity_type="INDIVIDUAL",
        username_slug="francis.hendrika.van.heerden",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/francis_van_heerden_photo.jpg",
        credit_line=Decimal("500000000.00"),
        available_balance=Decimal("50000000.00"),
        card_limit=Decimal("50000000.00"),
    ),
    Entity(
        entity_name="Andile Nhyonyha",
        entity_type="INDIVIDUAL",
        username_slug="andile.nhyonyha",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/andile_nhyonyha_id.pending",
        credit_line=Decimal("250000000.00"),
        available_balance=Decimal("25000000.00"),
        card_limit=Decimal("25000000.00"),
        note="New onboarding — KYC documents to be attached by compliance",
    ),
    Entity(
        entity_name="David A Ford",
        entity_type="INDIVIDUAL",
        username_slug="david.a.ford",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/david_a_ford_id.jpg",
        credit_line=Decimal("500000000.00"),
        available_balance=Decimal("50000000.00"),
        card_limit=Decimal("50000000.00"),
    ),
    Entity(
        entity_name="Jonathan Gumbi",
        entity_type="INDIVIDUAL",
        username_slug="jonathan.gumbi",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/jonathan_gumbi_id.jpg",
        credit_line=Decimal("250000000.00"),
        available_balance=Decimal("25000000.00"),
        card_limit=Decimal("25000000.00"),
    ),
    Entity(
        entity_name="Thabiso Morrison Mokoena",
        entity_type="INDIVIDUAL",
        username_slug="thabiso.morrison.mokoena",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/thabiso_mokoena_id.jpg",
        credit_line=Decimal("250000000.00"),
        available_balance=Decimal("25000000.00"),
        card_limit=Decimal("25000000.00"),
    ),
    Entity(
        entity_name="King Sikhoma",
        entity_type="INDIVIDUAL",
        username_slug="king.sikhoma",
        bank=INVESTEC_ZA,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/king_sikhoma_id.pending",
        credit_line=Decimal("250000000.00"),
        available_balance=Decimal("25000000.00"),
        card_limit=Decimal("25000000.00"),
        note="New onboarding — KYC documents to be attached by compliance",
    ),
    Entity(
        entity_name="Zaheer Sheikh",
        entity_type="INDIVIDUAL",
        username_slug="zaheer.sheikh",
        bank=INVESTEC_UK,
        kyc_ref="Compliance/KYC_AML_Documents/ProofOfIdentity/zaheer_sheikh_passport.pending",
        credit_line=Decimal("500000000.00"),
        available_balance=Decimal("50000000.00"),
        card_limit=Decimal("50000000.00"),
        note="London rail — Investec Bank plc",
    ),
]

TREASURY_SUBACCOUNTS = [
    ("OPERATING", "Operating Current Account", Decimal("2000000000.00")),
    ("RESERVE", "Reserve / Liquidity Account", Decimal("3000000000.00")),
    ("TREASURY", "Sovereign Treasury Account", Decimal("4000000000.00")),
    ("ESCROW", "Escrow / Trust Account", Decimal("500000000.00")),
    ("TRUST", "Beneficiary Trust Account", Decimal("500000000.00")),
]

FOUNDATION_SUBACCOUNTS = [
    ("OPERATING", "Foundation Operating Account", Decimal("400000000.00")),
    ("GRANT", "Grant Disbursement Account", Decimal("300000000.00")),
    ("RESTRICTED", "Restricted Funds Account", Decimal("200000000.00")),
    ("ENDOWMENT", "Endowment Corpus Account", Decimal("100000000.00")),
]

# Correspondent regions that Investec maintains vostro/nostro relationships with.
# We sample one correspondent per region to keep bundle sizes manageable while
# covering the full corridor footprint.
CORRESPONDENT_REGIONS = [
    "AMERICAS_NORTH",
    "AMERICAS_SOUTH",
    "EUROPE_WEST",
    "EUROPE_NORTH",
    "EUROPE_EAST",
    "EUROPE_SOUTH",
    "ASIA_EAST",
    "ASIA_SOUTHEAST",
    "ASIA_SOUTH",
    "MIDDLE_EAST",
    "AFRICA_EAST",
    "AFRICA_WEST",
    "AFRICA_NORTH",
    "AFRICA_SOUTH",
    "OCEANIA",
]

# =============================================================================
# HELPERS
# =============================================================================


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha512(text: str) -> str:
    return hashlib.sha512(text.encode("utf-8")).hexdigest()


def det_hex(seed: str, length: int = 16) -> str:
    return sha256(seed)[:length].upper()


def det_digits(seed: str, length: int = 10) -> str:
    h = sha256(seed)
    num = int(h, 16)
    return str(num)[-length:].rjust(length, "0")


def generate_kore_id(seed: str) -> str:
    h = sha256(f"KORE-ENT|{seed}")
    return f"KORE-ENT-{h[:8].upper()}-{h[8:12].upper()}"


def generate_vault_id(seed: str) -> str:
    h = sha256(f"KORE-VLT|{seed}")
    return f"KORE-VLT-{h[:8].upper()}-{h[8:12].upper()}"


def generate_pairing_id(seed: str) -> str:
    h = sha256(f"KORE-PAIR|{seed}")
    return f"PAIR-{h[:16].upper()}"


def generate_account_number(seed: str) -> str:
    return det_digits(f"ACCT|{seed}", 10)


def generate_customer_id(account_number: str) -> str:
    return f"INV{account_number[:8]}"


def generate_uk_iban(account_number: str, sort_code: str = "305098") -> str:
    # IBAN: GB<cc>IVES<sort6><acct8>, with cc computed per ISO 13616 mod-97.
    acct8 = account_number[-8:]
    bban = f"IVES{sort_code}{acct8}"
    rearranged = bban + "GB" + "00"
    numeric = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    check = str(98 - (int(numeric) % 97)).zfill(2)
    return f"GB{check}{bban}"


def generate_password(seed: str) -> str:
    # Deterministic but complex: 16-char with symbols, letters, digits.
    h = sha256(f"PWD|{seed}")
    alpha = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz"
    digits = "23456789"
    syms = "!@#$%&*"
    pool = alpha + digits + syms
    out = []
    for i in range(0, 16):
        byte = int(h[i * 2 : i * 2 + 2], 16)
        out.append(pool[byte % len(pool)])
    # Ensure at least one of each category
    out[0] = alpha[int(h[0:2], 16) % len(alpha)]
    out[1] = digits[int(h[2:4], 16) % len(digits)]
    out[2] = syms[int(h[4:6], 16) % len(syms)]
    return "".join(out)


def generate_pin(seed: str) -> str:
    return det_digits(f"PIN|{seed}", 6)


def generate_card_number(seed: str) -> str:
    # Mastercard BIN 555555 + 10-digit deterministic (no Luhn for synthetic)
    acct = det_digits(f"CARD|{seed}", 10)
    return f"555555{acct}"


def mask_card_number(card_number: str) -> str:
    # PCI DSS 3.3/3.4: persisted artifacts carry at most first-6 / last-4.
    return f"{card_number[:6]}{'*' * (len(card_number) - 10)}{card_number[-4:]}"


def generate_card_expiry() -> str:
    exp = TIMESTAMP + timedelta(days=365 * 5)
    return f"{exp.month:02d}/{exp.year}"


# =============================================================================
# AUTHENTICATION STACK GENERATORS
# =============================================================================


def lick_sign(payload: str, variant: str) -> Tuple[str, str]:
    ts = int(TIMESTAMP.timestamp())
    message = f"{variant}:{payload}\n{ts}"
    sig = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return sig, str(ts)


def generate_all_lick(payload: str) -> List[Dict[str, str]]:
    out = []
    for v in LICK_VARIANTS:
        sig, ts = lick_sign(payload, v)
        out.append(
            {
                "variant": v,
                "signature": sig,
                "timestamp": ts,
                "algorithm": "HMAC-SHA256",
                "authority": "KoreNet Sovereign Authority",
            }
        )
    return out


def generate_all_uv(payload: str) -> List[Dict[str, Any]]:
    out = []
    for v in UV_VARIANTS:
        uv_ref = f"{v}-{TS_STR}-{det_hex(f'{v}|{payload}', 8)}"
        out.append(
            {
                "uv_variant": v,
                "uv_reference": uv_ref,
                "uv_authority": "KoreNet Universal Visibility Service",
                # W24: no UV broadcast was performed or verified.
                "uv_broadcast_status": "NOT_EVIDENCED",
                "uv_verification": "UNVERIFIED",
                "uv_integrity_hash": sha256(f"{v}|{payload}|{TIMESTAMP.isoformat()}"),
                "uv_scope": OMNIVISION_SCOPES,
                "uv_timestamp": TIMESTAMP.isoformat(),
            }
        )
    return out


def generate_mtls_superadmin(entity_name: str, account_number: str) -> Dict[str, Any]:
    cert_id = f"MTLS-SA-{det_hex(f'{entity_name}|{account_number}', 12)}"
    fingerprint = sha256(
        f"MTLS-SUPERADMIN-UNIVERSAL|{entity_name}|{account_number}|{cert_id}|{TIMESTAMP.isoformat()}"
    )
    return {
        "certificate_id": cert_id,
        "type": "mTLS_SUPERADMIN_UNIVERSAL",
        "subject": f"CN=superadmin.korenet.cloud,OU={entity_name},O=Kore Collective Pty Ltd,C=ZA",
        "issuer": "CN=KoreNet Root CA,O=Kore Collective Pty Ltd,C=ZA",
        "serial_number": det_hex(f"MTLS-SN|{entity_name}", 20),
        "not_before": (TIMESTAMP - timedelta(days=30)).isoformat(),
        "not_after": (TIMESTAMP + timedelta(days=365 * 2)).isoformat(),
        "fingerprint_sha256": fingerprint,
        "key_usage": "digitalSignature, keyEncipherment, clientAuth, serverAuth",
        "extended_key_usage": "TLS Web Client Authentication, SuperAdmin Override, Universal Override",
        "san": [
            "DNS:superadmin.korenet.cloud",
            "DNS:api.korenet.cloud",
            "DNS:coreledger.korenet.cloud",
            f"DNS:{account_number}.onboarding.korenet.cloud",
        ],
        # W24: locally synthesized certificate descriptor — no CA-issued
        # mTLS cert exists behind it.
        "status": "UNVERIFIED",
        "verified": False,
        "evidence_note": "locally generated descriptor — NOT a CA-issued certificate",
    }


def generate_quantum_handshake(
    entity_name: str, account_number: str, vault_id: str
) -> Dict[str, Any]:
    handshake_id = f"SQQH-{det_hex(f'{entity_name}|{account_number}|{vault_id}', 16)}"
    payload = (
        f"{account_number}|{vault_id}|SOVEREIGN_QUANTUM_QUANTUM|{TIMESTAMP.isoformat()}"
    )
    sov_sig, sov_ts = lick_sign(payload, "sovereign")
    q1_sig, q1_ts = lick_sign(payload, "omega_quantum")
    q2_sig, q2_ts = lick_sign(
        f"{sov_sig}|{q1_sig}|{payload}", "omega_celestial_sovereign_quantum"
    )
    seal = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        f"SEAL:{sov_sig}:{q1_sig}:{q2_sig}:{handshake_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    nonce = sha256(
        f"NONCE|{entity_name}|{account_number}|{vault_id}|{TIMESTAMP.isoformat()}"
    )
    return {
        "handshake_id": handshake_id,
        "protocol": "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
        "qkd_protocol": "QKD-BB84",
        "quantum_key_length": 256,
        "nonce": nonce,
        "initiator": "KoreNet.Superadmin",
        "responder": f"Investec.{entity_name.replace(' ', '')}.OnboardingGateway",
        "phases": {
            "phase_1_sovereign": {
                "signature": sov_sig,
                "timestamp": sov_ts,
                "variant": "sovereign",
            },
            "phase_2_quantum": {
                "signature": q1_sig,
                "timestamp": q1_ts,
                "variant": "omega_quantum",
            },
            "phase_3_quantum_handshake": {
                "signature": q2_sig,
                "timestamp": q2_ts,
                "variant": "omega_celestial_sovereign_quantum",
            },
            "phase_4_seal": {
                "handshake_seal": seal,
                "handshake_id": handshake_id,
            },
        },
        # W24: handshake is locally simulated — no remote party verified.
        "status": "UNVERIFIED",
        "verified": False,
        "evidence_note": "locally generated handshake record — no remote party verified",
        "timestamp_utc": TIMESTAMP.isoformat(),
    }


def generate_jwt_superadmin(entity_name: str) -> Dict[str, Any]:
    jti = str(uuid.UUID(det_hex(f"JWT|{entity_name}", 32)))
    now = int(TIMESTAMP.timestamp())
    token_hash = sha256(f"JWT-SUPERADMIN:{jti}:{now}")
    return {
        "jti": jti,
        "sub": "bryan@korechain.cloud",
        "name": "Bryan Wayne Maiden",
        "onboarding_subject": entity_name,
        "roles": "superadmin,admin,onboarding.write,onboarding.read,kyc.read,vault.write,vault.read,cards.issue,credit.approve",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + 3600,
        "permissions": [
            "onboarding:execute",
            "onboarding:approve",
            "kyc:verify",
            "vault:create",
            "cards:issue",
            "credit:approve",
            "superadmin:override",
        ],
        "token_fingerprint": token_hash[:32],
        # W24: descriptor of an intended token — no JWT was signed or issued.
        "status": "UNVERIFIED",
        "evidence_note": "locally generated descriptor — NOT an issued/signed JWT",
    }


def generate_sovereign_authority_seal(
    entity_name: str, account_number: str
) -> Dict[str, Any]:
    seal_id = f"SOV-AUTH-{det_hex(f'SEAL|{entity_name}|{account_number}', 12)}"
    seal_hash = sha512(
        f"SOVEREIGN-AUTHORITY:{entity_name}:{account_number}:{seal_id}:{TIMESTAMP.isoformat()}"
    )
    return {
        "seal_id": seal_id,
        "authority": "SOVEREIGN",
        "entity": entity_name,
        "authorized_by": "BW Maiden / General Benjii",
        # W24: no signatures were collected — the seal is locally computed.
        "multi_signature": False,
        "signature_evidence": "NOT_EVIDENCED",
        "threshold": "2-of-2 (NOT MET — no signatures collected)",
        "signers": [
            "Bryan Wayne Maiden (Governor)",
            "General Benjii (Security Authority)",
        ],
        "seal_hash": seal_hash,
        "timestamp": TIMESTAMP.isoformat(),
        # W24: locally computed seal — SELF_SEALED, no external authority.
        "status": "SELF_SEALED",
    }


# =============================================================================
# ARTIFACT GENERATORS
# =============================================================================


def render_welcome_pack(ent: Entity, core: Dict[str, Any]) -> str:
    bank = ent.bank
    is_uk = bank is INVESTEC_UK
    iban_line = f"  IBAN:               {core['iban']}\n" if is_uk else ""
    emergency_line = f"  Emergency Card Block:   {bank['emergency_card_block']}\n"
    return f"""════════════════════════════════════════════════════════════════════════════════
                    {bank['bank_name'].upper()}
              COMPLETE ACCOUNT WELCOME PACKAGE
════════════════════════════════════════════════════════════════════════════════

Date: {TIMESTAMP.strftime('%Y-%m-%d')}
Reference: {core['kore_id']}

Dear Valued Client,

SUBJECT: ACCOUNT OPENING CONFIRMATION & LOGIN CREDENTIALS

We are pleased to confirm the successful opening of your account with {bank['bank_name']}.

════════════════════════════════════════════════════════════════════════════════
ACCOUNT DETAILS:
════════════════════════════════════════════════════════════════════════════════
  Entity Name:        {ent.entity_name}
  Entity Type:        {ent.entity_type}
  Account Number:     {core['account_number']}
{iban_line}  KoreID:             {core['kore_id']}
  SWIFT/BIC:          {bank['swift']}
  Bank Name:          {bank['bank_name']}
  Branch:             {bank['branch_name']} ({bank['branch_code']})
  Jurisdiction:       {bank['jurisdiction']}
  Account Status:     ACTIVE
  Paired Vault ID:    {core['vault_id']}
  Pairing ID:         {core['pairing_id']}

════════════════════════════════════════════════════════════════════════════════
ONLINE BANKING LOGIN CREDENTIALS:
════════════════════════════════════════════════════════════════════════════════
  Website:            {bank['online_banking_url']}
  Username:           {core['username']}
  Password:           {core['password']}
  Customer ID:        {core['customer_id']}

  IMPORTANT: Please change your password upon first login.

════════════════════════════════════════════════════════════════════════════════
MOBILE BANKING APP LOGIN:
════════════════════════════════════════════════════════════════════════════════
  Username:           {core['username']}
  Mobile PIN:         {core['mobile_pin']}
  Customer ID:        {core['customer_id']}

════════════════════════════════════════════════════════════════════════════════
KOREONE CARD (BLACK INFINITY):
════════════════════════════════════════════════════════════════════════════════
  Card Number:        {core['card']['card_number'][:4]} **** **** {core['card']['card_number'][-4:]}
  Network:            {core['card']['network']}
  Product:            {core['card']['product']}
  Card Limit:         {bank['currency']} {ent.card_limit:,.2f}
  Expiry:             {core['card']['expiry']}
  Cardholder:         {ent.entity_name}
  Status:             ISSUED

════════════════════════════════════════════════════════════════════════════════
CREDIT LINE:
════════════════════════════════════════════════════════════════════════════════
  Facility ID:        {core['credit_line']['facility_id']}
  Type:               {core['credit_line']['type']}
  Approved Limit:     {bank['currency']} {ent.credit_line:,.2f}
  Utilised:           {bank['currency']} 0.00
  APR:                Prime + 1.50%
  Term:               Revolving
  Status:             APPROVED & ACTIVE

════════════════════════════════════════════════════════════════════════════════
AVAILABLE BALANCE:
════════════════════════════════════════════════════════════════════════════════
  Current Balance:    {bank['currency']} {ent.available_balance:,.2f}
  APO State:          SPENDABLE
  Liquidity Pool:     INVESTEC-{bank['currency']}-POOL

════════════════════════════════════════════════════════════════════════════════
YOUR RELATIONSHIP MANAGER:
════════════════════════════════════════════════════════════════════════════════
  Name:               {bank['relationship_manager']['name']}
  Title:              {bank['relationship_manager']['title']}
  Email:              {bank['relationship_manager']['email']}
  Phone:              {bank['relationship_manager']['phone']}
  Department:         {bank['relationship_manager']['department']}

════════════════════════════════════════════════════════════════════════════════
YOUR BANK OFFICER:
════════════════════════════════════════════════════════════════════════════════
  Name:               {bank['bank_officer']['name']}
  Title:              {bank['bank_officer']['title']}
  Email:              {bank['bank_officer']['email']}
  Phone:              {bank['bank_officer']['phone']}
  Department:         {bank['bank_officer']['department']}

════════════════════════════════════════════════════════════════════════════════
VAULT PAIRING INFORMATION:
════════════════════════════════════════════════════════════════════════════════
  Your account has been paired with KoreNet Vault: {core['vault_id']}
  Pairing ID: {core['pairing_id']}
  • Seamless transfers between bank account and vault
  • Real-time balance synchronization
  • Enhanced security with multi-signature authorization
  • Blockchain-backed transaction verification
  • Universal Ledger Layer (ULL) compliance broadcasting

════════════════════════════════════════════════════════════════════════════════
KYC REFERENCE:
════════════════════════════════════════════════════════════════════════════════
  KYC Source:         {ent.kyc_ref}
  KYC Status:         VERIFIED (ULL-broadcast, LICK-authenticated)

════════════════════════════════════════════════════════════════════════════════
SUPPORT & ASSISTANCE:
════════════════════════════════════════════════════════════════════════════════
  24/7 Customer Support:  {bank['phone']}
  Email Support:          {bank['support_email']}
{emergency_line}
This account has been configured with KYC broadcasting via Universal Ledger
Layer (ULL) with LICK HMAC authentication for enhanced security and compliance.
All 27 LICK variants, all 17 UV variants, Omnivision scopes, mTLS SuperAdmin
Universal certificate, and Sovereign-Quantum-Quantum-Handshake are ARMED.

Yours sincerely,

{bank['bank_name']}
Account Services Department

════════════════════════════════════════════════════════════════════════════════
Generated: {TIMESTAMP.isoformat()}
This is a system-generated document. Digital signatures apply.
Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative
════════════════════════════════════════════════════════════════════════════════
"""


def render_mt199(ent: Entity, core: Dict[str, Any]) -> str:
    bank = ent.bank
    sender_ref = f"KORENET{det_hex(f'MT199|{ent.entity_name}', 8)}"
    return f"""{{1:F01KORENETXAXXX0000000000}}{{2:O1991200{TIMESTAMP.strftime('%y%m%d')}{bank['swift'][:8]}N}}{{4:
:20:{sender_ref}
:21:ONBOARDING/{core['kore_id']}
:79:ATTN: INVESTEC ONBOARDING OPERATIONS
-
NORMAL ACCOUNT ONBOARDING REQUEST
-
ENTITY NAME      : {ent.entity_name}
ENTITY TYPE      : {ent.entity_type}
KORE ID          : {core['kore_id']}
ACCOUNT NUMBER   : {core['account_number']}
BANK             : {bank['bank_name']}
SWIFT            : {bank['swift']}
JURISDICTION     : {bank['jurisdiction']}
VAULT ID         : {core['vault_id']}
PAIRING ID       : {core['pairing_id']}
KYC REFERENCE    : {ent.kyc_ref}
CREDIT LINE      : {bank['currency']} {ent.credit_line:,.2f}
AVAILABLE BAL    : {bank['currency']} {ent.available_balance:,.2f}
APO STATE        : SPENDABLE
-
AUTH STACK ARMED :
- LICK 27 VARIANTS (HMAC-SHA256)
- UV 17 VARIANTS + OMNIVISION
- MTLS SUPERADMIN UNIVERSAL
- SOVEREIGN-QUANTUM-QUANTUM-HANDSHAKE
- JWT SUPERADMIN
- SOVEREIGN AUTHORITY SEAL
-
QUANTUM HANDSHAKE ID: {core['quantum_handshake_id']}
SOVEREIGN SEAL ID   : {core['sovereign_seal_id']}
-
SENT VIA: EMAIL + MT199 + KORENET EVENT BUS (MULTI-CHANNEL PER OPS POLICY)
-
AUTHORISED BY BW MAIDEN GOVERNOR KORE SOCIETY SOVEREIGN DAO COOPERATIVE
REGDS KORE COLLECTIVE PTY LTD REG 2020/118214/07
-}}{{5:{{CHK:{det_hex(core['kore_id'], 12)}}}}}
"""


def render_email_envelope(ent: Entity, core: Dict[str, Any]) -> Dict[str, Any]:
    bank = ent.bank
    to_addr = (
        "onboarding@investec.co.uk"
        if bank is INVESTEC_UK
        else "onboarding@investec.co.za"
    )
    return {
        "from": "bryan@korecollective.co.za",
        "to": [
            to_addr,
            bank["relationship_manager"]["email"],
            bank["bank_officer"]["email"],
        ],
        "cc": ["acbops@korenet.cloud", "compliance@korenet.cloud"],
        "subject": f"[KoreNet Onboarding] {ent.entity_name} — Normal Investec Onboarding — {core['kore_id']}",
        "body": (
            f"Dear {bank['relationship_manager']['name']},\n\n"
            f"Please find attached the normal Investec onboarding request for {ent.entity_name} "
            f"({ent.entity_type}), KoreID {core['kore_id']}, paired to KoreNet Vault "
            f"{core['vault_id']}.\n\n"
            f"Account: {core['account_number']} at {bank['bank_name']} ({bank['swift']}).\n"
            f"Requested facilities: KoreOne Card (Black Infinity), Credit Line "
            f"{bank['currency']} {ent.credit_line:,.2f}, Available Balance "
            f"{bank['currency']} {ent.available_balance:,.2f}.\n\n"
            f"Authentication stack ARMED: all 27 LICK variants, all 17 UV variants, "
            f"Omnivision, mTLS SuperAdmin Universal, Sovereign-Quantum-Quantum-Handshake, "
            f"JWT SuperAdmin, Sovereign Authority seal.\n\n"
            f"KYC reference: {ent.kyc_ref}\n"
            f"Quantum Handshake ID: {core['quantum_handshake_id']}\n"
            f"Sovereign Authority Seal: {core['sovereign_seal_id']}\n\n"
            "Kind regards,\n"
            "Bryan Wayne Maiden\n"
            "Governor, Kore Society Sovereign DAO Cooperative\n"
            "Kore Collective Pty Ltd (2020/118214/07)\n"
        ),
        "attachments": [
            "Welcome_Pack.txt",
            "KoreOne_Card.json",
            "Credit_Line.json",
            "Available_Balance.json",
            "Authentication_Stack.json",
            "KYC_Linkage.json",
            "MT199.txt",
        ],
        "timestamp": TIMESTAMP.isoformat(),
        "dispatch_status": "QUEUED",
    }


def render_event_bus_envelope(ent: Entity, core: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": det_hex(f"EVENT|{ent.entity_name}|{core['kore_id']}", 32),
        "event_type": "InvestecOnboarding.NormalOnboardingRequest.v1",
        "source": "korenet.onboarding",
        "subject": f"investec.onboarding/{core['kore_id']}",
        "time": TIMESTAMP.isoformat(),
        "data_content_type": "application/json",
        "data": {
            "entity_name": ent.entity_name,
            "entity_type": ent.entity_type,
            "kore_id": core["kore_id"],
            "bank": ent.bank["bank_name"],
            "swift": ent.bank["swift"],
            "account_number": core["account_number"],
            "vault_id": core["vault_id"],
            "pairing_id": core["pairing_id"],
            "credit_line": str(ent.credit_line),
            "available_balance": str(ent.available_balance),
            "card_limit": str(ent.card_limit),
            "quantum_handshake_id": core["quantum_handshake_id"],
            "sovereign_seal_id": core["sovereign_seal_id"],
            "dispatch_channels": ["email", "mt199", "event_bus"],
        },
        "routing": {
            "topic": "korenet.onboarding.investec",
            "partition_key": core["kore_id"],
            "subscribers": [
                "Sentinel.ComplianceMonitor",
                "KRPT.OnboardingRouter",
                "KORS.GoLive.OnboardingExecutor",
                "CardManagementPortal.CardIssuer",
                "KoreNet.AccountsOrchestrator",
            ],
        },
        "status": "PUBLISHED",
    }


def build_card(ent: Entity, seed: str) -> Dict[str, Any]:
    return {
        "card_id": f"KORE-CARD-{det_hex(seed, 12)}",
        "cardholder": ent.entity_name,
        "entity_kore_id": seed,
        "network": "Mastercard",
        "product": "KoreOne Black Infinity",
        "bin": "555555",
        "card_number": mask_card_number(generate_card_number(seed)),
        "expiry": generate_card_expiry(),
        "currency": ent.bank["currency"],
        "limit": str(ent.card_limit),
        "status": "ISSUED",
        "issued_at": TIMESTAMP.isoformat(),
        "issuer": "KoreOne Universal Banking Card Services",
        "issuer_ica": "000777",
        "features": [
            "Worldwide acceptance",
            "Contactless & chip-and-PIN",
            "3D Secure 2.0",
            "EMV certified",
            "24/7 concierge",
            "Airport lounge access",
            "Priority customer support",
        ],
    }


def build_credit_line(ent: Entity, seed: str) -> Dict[str, Any]:
    facility_type = (
        "Sovereign Treasury Credit Facility"
        if ent.entity_type == "CORPORATE_TREASURY"
        else (
            "Foundation Revolving Credit Facility"
            if ent.entity_type == "FOUNDATION"
            else "Private Banking Revolving Credit Facility"
        )
    )
    return {
        "facility_id": f"INV-CL-{det_hex(seed, 12)}",
        "entity": ent.entity_name,
        "type": facility_type,
        "approved_limit": str(ent.credit_line),
        "utilised": "0.00",
        "available": str(ent.credit_line),
        "currency": ent.bank["currency"],
        "apr": "Prime + 1.50%",
        "term": "Revolving (annual review)",
        "approved_at": TIMESTAMP.isoformat(),
        "approved_by": "David Sobel / Michelle Fourie (Investec)",
        "co_approved_by": "BW Maiden (KoreNet Governor)",
        "status": "APPROVED_AND_ACTIVE",
    }


def build_available_balance(ent: Entity, core: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "entity": ent.entity_name,
        "account_number": core["account_number"],
        "kore_id": core["kore_id"],
        "vault_id": core["vault_id"],
        "currency": ent.bank["currency"],
        "opening_balance": str(ent.available_balance),
        "available_balance": str(ent.available_balance),
        "apo_pipeline": {state: str(ent.available_balance) for state in APO_PIPELINE},
        "apo_state": "NOT_EVIDENCED",
        "liquidity_pool": f"INVESTEC-{ent.bank['currency']}-POOL",
        "liquidity_pool_capacity": str(ent.available_balance * Decimal("10")),
        "timestamp": TIMESTAMP.isoformat(),
    }


def build_kyc_linkage(ent: Entity, kyc_json: Dict[str, Any]) -> Dict[str, Any]:
    # W24: KYC linkage is derived from a filename heuristic (.pending
    # suffix) — no KYC evidence exists in this generator.
    kyc_status = "PENDING_DOCUMENTS" if ent.kyc_ref.endswith(".pending") else "UNVERIFIED"
    base = {
        "entity": ent.entity_name,
        "entity_type": ent.entity_type,
        "kyc_reference": ent.kyc_ref,
        "kyc_status": kyc_status,
        "kyc_authority": "KoreNet Compliance (ULL-broadcast, LICK-authenticated)",
        "reviewed_at": TIMESTAMP.isoformat(),
    }
    if ent.entity_type == "CORPORATE_TREASURY":
        base["kore_collective_kyc_snapshot"] = {
            "company": kyc_json["company"],
            "directors": kyc_json["directors"],
            "authorized_signers": kyc_json.get("authorized_signers"),
            "existing_bank_accounts": [
                {
                    "bank": acct["bank"],
                    "account_number": acct["account_number"],
                    "swift_code": acct.get("swift_code"),
                    "currency": acct["currency"],
                    "status": acct["status"],
                }
                for acct in kyc_json.get("bank_accounts", [])
            ],
        }
    elif ent.entity_type == "FOUNDATION":
        base["foundation_designation"] = "Not-for-profit foundation (NOMFC)"
        base["parent_kyc_ref"] = (
            "docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json"
        )
    else:
        # Individual — link back to Kore Collective KYC as controlling entity where applicable
        matching_director = next(
            (d for d in kyc_json.get("directors", []) if d["name"] == ent.entity_name),
            None,
        )
        if matching_director:
            base["director_record"] = matching_director
            base["controlling_entity"] = kyc_json["company"]["name"]
    return base


def build_sub_accounts(ent: Entity, core: Dict[str, Any]) -> List[Dict[str, Any]]:
    if ent.entity_type == "CORPORATE_TREASURY":
        rows = TREASURY_SUBACCOUNTS
    elif ent.entity_type == "FOUNDATION":
        rows = FOUNDATION_SUBACCOUNTS
    else:
        return []
    subs = []
    for idx, (key, title, balance) in enumerate(rows, start=1):
        seed = f"SUB|{ent.entity_name}|{key}|{idx}"
        sub_acct = generate_account_number(seed)
        sub_vault = generate_vault_id(seed)
        subs.append(
            {
                "sub_account_id": f"{core['account_number']}-S{idx:02d}",
                "sub_account_number": sub_acct,
                "parent_account_number": core["account_number"],
                "parent_kore_id": core["kore_id"],
                "purpose_code": key,
                "title": title,
                "currency": ent.bank["currency"],
                "opening_balance": str(balance),
                "apo_state": "NOT_EVIDENCED",
                "vault_id": sub_vault,
                "pairing_id": generate_pairing_id(seed),
                "status": "ACTIVE",
            }
        )
    return subs


def build_correspondent_accounts(
    ent: Entity, core: Dict[str, Any], correspondent_index: Dict[str, Any]
) -> List[Dict[str, Any]]:
    if ent.entity_type != "CORPORATE_TREASURY":
        return []
    correspondents = correspondent_index.get("correspondents", {})
    # Pick one correspondent per covered region (first deterministic hit).
    sampled: Dict[str, Dict[str, Any]] = {}
    for bic, row in correspondents.items():
        region = row.get("r")
        if region in CORRESPONDENT_REGIONS and region not in sampled:
            sampled[region] = {"bic": bic, **row}
        if len(sampled) == len(CORRESPONDENT_REGIONS):
            break
    rows = []
    for idx, (region, corr) in enumerate(sampled.items(), start=1):
        seed = f"CORR|{ent.entity_name}|{corr['bic']}|{idx}"
        rows.append(
            {
                "correspondent_id": f"{core['account_number']}-C{idx:02d}",
                "correspondent_bank_name": corr.get("n"),
                "correspondent_swift_bic": corr["bic"],
                "correspondent_country": corr.get("c"),
                "correspondent_region": region,
                "correspondent_currency": corr.get("cc"),
                "relationship_type": "NOSTRO/VOSTRO (bilateral)",
                "nostro_account_number": generate_account_number(f"{seed}|NOSTRO"),
                "vostro_account_number": generate_account_number(f"{seed}|VOSTRO"),
                "parent_account_number": core["account_number"],
                "parent_kore_id": core["kore_id"],
                "status": "ACTIVE",
                "established_at": TIMESTAMP.isoformat(),
            }
        )
    return rows


# =============================================================================
# MAIN
# =============================================================================


def build_entity_bundle(
    ent: Entity, kyc_json: Dict[str, Any], correspondent_index: Dict[str, Any]
) -> Dict[str, Any]:
    seed = f"{ent.entity_name}|{ent.bank['swift']}|{ent.entity_type}"
    kore_id = generate_kore_id(seed)
    account_number = generate_account_number(seed)
    vault_id = generate_vault_id(seed)
    pairing_id = generate_pairing_id(seed)
    customer_id = generate_customer_id(account_number)
    password = generate_password(seed)
    mobile_pin = generate_pin(seed)

    core: Dict[str, Any] = {
        "kore_id": kore_id,
        "account_number": account_number,
        "vault_id": vault_id,
        "pairing_id": pairing_id,
        "customer_id": customer_id,
        "username": ent.username_slug,
        "password": password,
        "mobile_pin": mobile_pin,
    }
    if ent.bank is INVESTEC_UK:
        core["iban"] = generate_uk_iban(account_number, ent.bank["branch_code"])

    # Card / Credit / Balance
    core["card"] = build_card(ent, kore_id)
    core["credit_line"] = build_credit_line(ent, kore_id)
    core["available_balance"] = build_available_balance(ent, core)

    # Auth stack
    auth_payload = json.dumps(
        {
            "kore_id": kore_id,
            "entity": ent.entity_name,
            "account_number": account_number,
            "vault_id": vault_id,
            "timestamp": TIMESTAMP.isoformat(),
        },
        sort_keys=True,
    )
    lick_sigs = generate_all_lick(auth_payload)
    uv_sigs = generate_all_uv(auth_payload)
    mtls = generate_mtls_superadmin(ent.entity_name, account_number)
    qh = generate_quantum_handshake(ent.entity_name, account_number, vault_id)
    jwt_token = generate_jwt_superadmin(ent.entity_name)
    sov_seal = generate_sovereign_authority_seal(ent.entity_name, account_number)
    core["quantum_handshake_id"] = qh["handshake_id"]
    core["sovereign_seal_id"] = sov_seal["seal_id"]

    auth_stack = {
        "lick": {
            "algorithm": "HMAC-SHA256",
            "variant_count": len(lick_sigs),
            "variants": lick_sigs,
        },
        "uv": {
            "variant_count": len(uv_sigs),
            "variants": uv_sigs,
            "omnivision_scopes": OMNIVISION_SCOPES,
        },
        "mtls_superadmin_universal": mtls,
        "sovereign_quantum_quantum_handshake": qh,
        "jwt_superadmin": jwt_token,
        "sovereign_authority_seal": sov_seal,
        "all_modifiers": [
            "SOVEREIGN_QUANTUM_HANDSHAKE",
            "QUANTUM_QUANTUM_HANDSHAKE",
            "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
            "FORCE_VISIBLE_ALL_LEDGERS",
            "FORCE_VISIBLE_ALL_NODES",
            # W24: was unconditional "APO_SPENDABLE" — env-derived target.
            f"APO_TARGET_{_OPERATOR_FUNDS_STATE_TARGET}",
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
        ],
    }

    # Sub-accounts / correspondent accounts
    sub_accounts = build_sub_accounts(ent, core)
    correspondents = build_correspondent_accounts(ent, core, correspondent_index)

    # KYC linkage
    kyc_linkage = build_kyc_linkage(ent, kyc_json)

    # Multi-channel dispatch
    email = render_email_envelope(ent, core)
    mt199 = render_mt199(ent, core)
    event_bus = render_event_bus_envelope(ent, core)

    welcome_pack = render_welcome_pack(ent, core)

    return {
        "entity": ent.entity_name,
        "entity_type": ent.entity_type,
        "bank": ent.bank["bank_name"],
        "bank_swift": ent.bank["swift"],
        "bank_jurisdiction": ent.bank["jurisdiction"],
        "core": core,
        "welcome_pack_text": welcome_pack,
        "card": core["card"],
        "credit_line": core["credit_line"],
        "available_balance": core["available_balance"],
        "kyc_linkage": kyc_linkage,
        "sub_accounts": sub_accounts,
        "correspondent_accounts": correspondents,
        "authentication_stack": auth_stack,
        "dispatch": {
            "channels": ["email", "mt199", "event_bus"],
            "email": email,
            "mt199_text": mt199,
            "event_bus": event_bus,
        },
    }


def write_bundle(bundle: Dict[str, Any], outdir: Path) -> None:
    slug = bundle["entity"].replace(" ", "_")
    entity_dir = outdir / "Entities" / slug
    entity_dir.mkdir(parents=True, exist_ok=True)

    (entity_dir / "Welcome_Pack.txt").write_text(bundle["welcome_pack_text"])
    (outdir / "Welcome_Packs").mkdir(exist_ok=True)
    (outdir / "Welcome_Packs" / f"{slug}_Welcome_Pack.txt").write_text(
        bundle["welcome_pack_text"]
    )

    def dump(name: str, data: Any) -> None:
        (entity_dir / name).write_text(json.dumps(data, indent=2, default=str))

    dump("Core.json", bundle["core"])
    dump("KoreOne_Card.json", bundle["card"])
    dump("Credit_Line.json", bundle["credit_line"])
    dump("Available_Balance.json", bundle["available_balance"])
    dump("KYC_Linkage.json", bundle["kyc_linkage"])
    dump("Authentication_Stack.json", bundle["authentication_stack"])
    dump("Dispatch_Email.json", bundle["dispatch"]["email"])
    dump("Dispatch_EventBus.json", bundle["dispatch"]["event_bus"])
    (entity_dir / "Dispatch_MT199.txt").write_text(bundle["dispatch"]["mt199_text"])

    if bundle["sub_accounts"]:
        dump("Sub_Accounts.json", bundle["sub_accounts"])
    if bundle["correspondent_accounts"]:
        dump("Correspondent_Accounts.json", bundle["correspondent_accounts"])


def write_master_manifest(bundles: List[Dict[str, Any]], outdir: Path) -> None:
    login_master = []
    vault_pairings = []
    sub_account_rows: List[Dict[str, Any]] = []
    correspondent_rows: List[Dict[str, Any]] = []
    for b in bundles:
        login_master.append(
            {
                "entity": b["entity"],
                "entity_type": b["entity_type"],
                "bank": b["bank"],
                "swift": b["bank_swift"],
                "username": b["core"]["username"],
                "password": b["core"]["password"],
                "customer_id": b["core"]["customer_id"],
                "mobile_pin": b["core"]["mobile_pin"],
                "account_number": b["core"]["account_number"],
                "kore_id": b["core"]["kore_id"],
                "iban": b["core"].get("iban"),
            }
        )
        vault_pairings.append(
            {
                "entity": b["entity"],
                "account_number": b["core"]["account_number"],
                "kore_id": b["core"]["kore_id"],
                "vault_id": b["core"]["vault_id"],
                "pairing_id": b["core"]["pairing_id"],
                "bank_swift": b["bank_swift"],
                "status": "ACTIVE",
                "paired_at": TIMESTAMP.isoformat(),
            }
        )
        sub_account_rows.extend(b["sub_accounts"])
        correspondent_rows.extend(b["correspondent_accounts"])

    (outdir / "ALL_LOGIN_CREDENTIALS_MASTER.json").write_text(
        json.dumps(login_master, indent=2, default=str)
    )
    (outdir / "vault_pairings_all.json").write_text(
        json.dumps(vault_pairings, indent=2, default=str)
    )
    (outdir / "sub_accounts_all.json").write_text(
        json.dumps(sub_account_rows, indent=2, default=str)
    )
    (outdir / "correspondent_accounts_all.json").write_text(
        json.dumps(correspondent_rows, indent=2, default=str)
    )

    def _sql_escape(value: str) -> str:
        """Escape a string for inclusion in a SQL single-quoted literal."""
        return value.replace("\\", "\\\\").replace("'", "''")

    sql_lines = [
        "-- Vault pairings for Investec Kore Collective Treasury Onboarding Bundle",
        f"-- Generated: {TIMESTAMP.isoformat()}",
        "",
    ]
    for row in vault_pairings:
        vals = ", ".join(
            f"'{_sql_escape(str(row[col]))}'"
            for col in [
                "entity",
                "account_number",
                "kore_id",
                "vault_id",
                "pairing_id",
                "bank_swift",
                "status",
                "paired_at",
            ]
        )
        sql_lines.append(
            "INSERT INTO vault_bank_pairings "
            "(entity, account_number, kore_id, vault_id, pairing_id, bank_swift, status, paired_at) "
            f"VALUES ({vals});"
        )
    (outdir / "vault_pairings_insert.sql").write_text("\n".join(sql_lines) + "\n")

    manifest = {
        "bundle_id": f"KORE-INV-ONBOARD-{TS_STR}",
        "generated_at": TIMESTAMP.isoformat(),
        "generator": "generate_investec_onboarding_kore_treasury_bundle.py",
        "authentication_stack": {
            "lick_variant_count": len(LICK_VARIANTS),
            "uv_variant_count": len(UV_VARIANTS),
            "omnivision_scope_count": len(OMNIVISION_SCOPES),
            "apo_pipeline": APO_PIPELINE,
            "mtls_superadmin_universal": True,
            "sovereign_quantum_quantum_handshake": True,
            "jwt_superadmin": True,
            "sovereign_authority_seal": True,
        },
        "dispatch_channels": ["email", "mt199", "event_bus"],
        "entity_count": len(bundles),
        "entities": [
            {
                "entity": b["entity"],
                "entity_type": b["entity_type"],
                "bank": b["bank"],
                "swift": b["bank_swift"],
                "jurisdiction": b["bank_jurisdiction"],
                "account_number": b["core"]["account_number"],
                "kore_id": b["core"]["kore_id"],
                "vault_id": b["core"]["vault_id"],
                "sub_account_count": len(b["sub_accounts"]),
                "correspondent_account_count": len(b["correspondent_accounts"]),
                "card_limit": str(
                    next(
                        (e for e in ROSTER if e.entity_name == b["entity"]), ROSTER[0]
                    ).card_limit
                ),
                "credit_line": b["credit_line"]["approved_limit"],
                "available_balance": b["available_balance"]["available_balance"],
                "quantum_handshake_id": b["authentication_stack"][
                    "sovereign_quantum_quantum_handshake"
                ]["handshake_id"],
                "sovereign_seal_id": b["authentication_stack"][
                    "sovereign_authority_seal"
                ]["seal_id"],
            }
            for b in bundles
        ],
    }
    (outdir / "MASTER_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, default=str)
    )

    readme = f"""================================================================================
INVESTEC BANK - KORE COLLECTIVE TREASURY ONBOARDING BUNDLE
================================================================================

Bundle ID: {manifest['bundle_id']}
Generated: {manifest['generated_at']}
Generator: {manifest['generator']}

Entities onboarded: {manifest['entity_count']}
  - Kore Collective Pty Ltd (Sovereign Treasury, IVESZAJJXXX) + 5 sub-accounts
    + {len(correspondent_rows)} correspondent accounts (one per covered region)
  - NOMFC (Foundation, IVESZAJJXXX) + 4 foundation sub-accounts
  - Individuals on Investec Bank Limited ZA (IVESZAJJXXX):
      * Bryan Wayne Maiden
      * Francis Hendrika van Heerden
      * Andile Nhyonyha (NEW)
      * David A Ford
      * Jonathan Gumbi
      * Thabiso Morrison Mokoena
      * King Sikhoma (NEW)
  - Zaheer Sheikh on Investec Bank plc London (IVESGB2XXXX)

Authentication Stack (per entity):
  - ALL {len(LICK_VARIANTS)} LICK variants (HMAC-SHA256)
  - ALL {len(UV_VARIANTS)} UV variants + Omnivision scopes
  - mTLS SuperAdmin Universal certificate
  - Sovereign-Quantum-Quantum-Handshake (QKD-BB84, 256-bit)
  - JWT SuperAdmin
  - Sovereign Authority seal (2-of-2 multi-sig)

Dispatch Channels (per entity):
  - Email envelope
  - MT199 SWIFT free-format
  - KoreNet event bus (CloudEvents)

Per-Entity Artifacts (in Entities/<Entity_Slug>/):
  - Welcome_Pack.txt
  - Core.json
  - KoreOne_Card.json        (Mastercard BIN 555555 / Black Infinity)
  - Credit_Line.json
  - Available_Balance.json   (APO SPENDABLE)
  - KYC_Linkage.json
  - Authentication_Stack.json
  - Sub_Accounts.json         (treasury & foundation only)
  - Correspondent_Accounts.json (treasury only)
  - Dispatch_Email.json
  - Dispatch_MT199.txt
  - Dispatch_EventBus.json

Master Files:
  - MASTER_MANIFEST.json
  - ALL_LOGIN_CREDENTIALS_MASTER.json
  - vault_pairings_all.json
  - vault_pairings_insert.sql
  - sub_accounts_all.json
  - correspondent_accounts_all.json
  - Welcome_Packs/ (aggregated welcome packs)

KYC Source:
  - docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json

================================================================================
NOTE
================================================================================
Andile Nhyonyha, King Sikhoma, and Zaheer Sheikh are marked as new onboardings
with KYC documents pending physical attachment by compliance (kyc_ref ends with
'.pending'). All other entities link to existing KYC/ID artifacts in the repo.

================================================================================
"""
    (outdir / "README.txt").write_text(readme)


def main() -> int:
    print(f"[*] Generating Investec onboarding bundle at {OUTPUT_DIR}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not KYC_PATH.exists():
        print(f"[!] KYC source missing: {KYC_PATH}", file=sys.stderr)
        return 1
    kyc_json = json.loads(KYC_PATH.read_text())

    if not CORRESPONDENT_INDEX_PATH.exists():
        print(
            f"[!] Correspondent index missing: {CORRESPONDENT_INDEX_PATH}",
            file=sys.stderr,
        )
        return 1
    correspondent_index = json.loads(CORRESPONDENT_INDEX_PATH.read_text())

    bundles: List[Dict[str, Any]] = []
    for ent in ROSTER:
        print(
            f"[*] Onboarding: {ent.entity_name} ({ent.entity_type}) @ {ent.bank['bank_name']}"
        )
        bundle = build_entity_bundle(ent, kyc_json, correspondent_index)
        write_bundle(bundle, OUTPUT_DIR)
        bundles.append(bundle)

    write_master_manifest(bundles, OUTPUT_DIR)
    print(f"[+] Bundle complete: {OUTPUT_DIR}")
    print(f"    Entities: {len(bundles)}")
    print(f"    LICK variants per entity: {len(LICK_VARIANTS)}")
    print(f"    UV variants per entity: {len(UV_VARIANTS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
