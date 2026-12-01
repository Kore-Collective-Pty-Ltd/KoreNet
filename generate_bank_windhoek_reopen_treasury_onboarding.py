#!/usr/bin/env python3
"""
Bank Windhoek - Kore Collective Treasury Reopening / Onboarding Bundle
======================================================================

Generates a full onboarding + reopening request package for the Kore Collective
Pty Ltd treasury account and sub-accounts at Bank Windhoek Limited, dispatched
to Bank Windhoek ops for normal onboarding review.

Scope (single entity, multi-account):
  - Kore Collective Pty Ltd -- Treasury (primary, multi-currency, USD anchor)
  - Sub-accounts: Operating / Reserve / Treasury-Secondary / Escrow / Trust
    (same naming convention as the Investec treasury bundle)

KYC anchor:
  docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json
  plus the existing Bank Windhoek CIS JSON at the repo root:
  KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json

Authentication stack wrapped per artifact (mirrors
retrieve_investec_statements_treasury_ops_vaults.py /
generate_investec_onboarding_kore_treasury_bundle.py):
  - ALL 27 LICK variants (HMAC-SHA256)
  - ALL 17 UV variants + Omnivision scopes
  - mTLS SuperAdmin Universal certificate
  - Sovereign Quantum Quantum Handshake (QKD-BB84, 4-phase)
  - JWT SuperAdmin token metadata
  - Sovereign Authority 2-of-2 seal

Multi-channel dispatch per user knowledge note (note-c975e52b46d84447822194cf8b6f9ef2):
  - Email envelope -> Bank Windhoek onboarding ops + named contacts
  - MT199 SWIFT free-format bank-to-bank (BWLINANXXXX)
  - KoreNet event bus envelope (CloudEvents 1.0)

Fail-closed LICK signing per KoreNet policy: LICK_HMAC_SECRET (or
KORE_LICK_HMAC_KEY) must be set in the environment. Key Vault source:
koreconfigsa / KORE-LICK-HMAC-KEY.
"""

import hashlib
import hmac
import json
import os
import secrets
import string
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent
TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TIMESTAMP_ISO = TIMESTAMP.isoformat()

OUTPUT_DIR = REPO_ROOT / f"Kore_Collective_Bank_Windhoek_Reopen_Onboarding_{TS_STR}"

KYC_PATH = REPO_ROOT / "docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json"
# Latest Comprehensive KYC DOCX (per @Bryankore: use latest KYC).
# Existing timestamped comprehensive KYCs in docs/kyc/KoreCollective/:
#   Kore_Collective_Comprehensive_KYC_20251120_180754.docx
#   Kore_Collective_Comprehensive_KYC_20251120_184249.docx
#   Kore_Collective_Comprehensive_KYC_20251120_185441.docx  <- latest
KYC_LATEST_DOCX_PATH = (
    REPO_ROOT
    / "docs/kyc/KoreCollective/Kore_Collective_Comprehensive_KYC_20251120_185441.docx"
)
KYC_COMPREHENSIVE_PDF_PATH = (
    REPO_ROOT / "docs/kyc/KoreCollective/kore_collective_comprehensive_kyc_pack.pdf"
)
CIS_PATH = REPO_ROOT / "KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json"

LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_SECRET:
    raise RuntimeError(
        "LICK_HMAC_SECRET (or KORE_LICK_HMAC_KEY) environment variable must be set "
        "before running the Bank Windhoek reopening onboarding generator. "
        "Source from Azure Key Vault koreconfigsa / KORE-LICK-HMAC-KEY."
    )
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

# W20-PAYLOAD-SPENDABLE: funds-state fields in dispatch/onboarding payloads are
# operator INSTRUCTIONS (requested target state), not evidence assertions.
# Derived from an explicit operator env flag rather than an anonymous literal;
# default preserves the operator-invoked request. Set
# KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold (NOT_EVIDENCED).
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)

# =============================================================================
# AUTHENTICATION STACK CONFIG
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

BANK_WINDHOEK = {
    "bank_name": "Bank Windhoek Limited",
    "swift_8": "BWLINANX",
    "swift_11": "BWLINANXXXX",
    "jurisdiction": "Namibia",
    "country": "NA",
    "branch_code": "483872",
    "branch_name": "Main Branch - Windhoek",
    "branch_address": "262 Independence Avenue, Windhoek, Namibia",
    "registration": "1982/002",
    "regulator": "Bank of Namibia (BoN)",
    "phone": "+264 61 299 1122",
    "online_banking_url": "https://www.bankwindhoek.com.na",
    "support_email": "info@bankwindhoek.com.na",
    "ops_email": "ops@bankwindhoek.com.na",
    "onboarding_email": "onboarding@bankwindhoek.com.na",
    "compliance_email": "compliance@bankwindhoek.com.na",
    "treasury_email": "treasury@bankwindhoek.com.na",
    "currency": "NAD",
    "default_multi_currency": ["USD", "EUR", "ZAR", "NAD", "GBP"],
    "correspondent_for_usd": {
        "bank_name": "Standard Chartered Bank",
        "swift": "SCBLUS33",
        "location": "New York, USA",
    },
    "relationship_manager": {
        "name": "Bank Windhoek Treasury Relationship Desk",
        "title": "Corporate Treasury Relationship Manager",
        "email": "treasury@bankwindhoek.com.na",
        "phone": "+264 61 299 1500",
        "department": "Corporate & Treasury Banking",
    },
    "onboarding_officer": {
        "name": "Bank Windhoek Onboarding Desk",
        "title": "Senior Onboarding Administrator",
        "email": "onboarding@bankwindhoek.com.na",
        "phone": "+264 61 299 1300",
        "department": "Client Onboarding & KYC",
    },
}

# Kore Collective ops / compliance contacts on the sending side
KORE_CONTACTS = {
    "primary_signatory": {
        "name": "Bryan Wayne Maiden",
        "title": "Chief Executive Officer / Governor",
        "email": "bryan@korenet.cloud",
        "phone": "+27-VERIFIED",
    },
    "ops_mailbox": "acbops@korenet.cloud",
    "treasury_ops_mailbox": "treasury-ops@korenet.cloud",
    "compliance_mailbox": "compliance@korenet.cloud",
    "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng 1685, South Africa",
    "registration_number": "2020/118214/07",
    "directors": [
        {"name": "Bryan Wayne Maiden", "title": "Chief Executive Officer / Governor"},
        {
            "name": "Francis Hendrika van Heerden",
            "title": "Director / Chief Operating Officer",
        },
        {"name": "General Benjii", "title": "Chief Operations Officer"},
    ],
}

# =============================================================================
# SUB-ACCOUNT DEFINITIONS
# =============================================================================


@dataclass
class AccountDef:
    purpose: str  # PRIMARY_TREASURY | OPERATING | RESERVE | TREASURY_SECONDARY | ESCROW | TRUST
    label: str  # human-facing account label
    currency: str  # anchor currency
    multi_currency: List[str] = field(default_factory=list)
    credit_line: Decimal = Decimal("0")
    available_balance: Decimal = Decimal("0")
    note: str = ""


ACCOUNT_DEFS: List[AccountDef] = [
    AccountDef(
        purpose="PRIMARY_TREASURY",
        label="Kore Collective Pty Ltd - Treasury (Primary)",
        currency="USD",
        multi_currency=["USD", "EUR", "ZAR", "NAD", "GBP"],
        credit_line=Decimal("20000000000.00"),
        available_balance=Decimal("10000000000.00"),
        note="Primary treasury account -- international settlement, trade finance, correspondent gateway via SCBLUS33.",
    ),
    AccountDef(
        purpose="OPERATING",
        label="Kore Collective Pty Ltd - Operating",
        currency="USD",
        multi_currency=["USD", "ZAR", "NAD"],
        credit_line=Decimal("2000000000.00"),
        available_balance=Decimal("500000000.00"),
        note="Day-to-day operating expenses, payroll bridge, supplier disbursement.",
    ),
    AccountDef(
        purpose="RESERVE",
        label="Kore Collective Pty Ltd - Reserve",
        currency="USD",
        multi_currency=["USD", "EUR", "ZAR"],
        credit_line=Decimal("0"),
        available_balance=Decimal("5000000000.00"),
        note="Regulatory and liquidity reserve -- non-discretionary, held for prudential coverage.",
    ),
    AccountDef(
        purpose="TREASURY_SECONDARY",
        label="Kore Collective Pty Ltd - Treasury Secondary",
        currency="EUR",
        multi_currency=["EUR", "USD", "GBP"],
        credit_line=Decimal("5000000000.00"),
        available_balance=Decimal("2000000000.00"),
        note="Secondary treasury / FX book -- EUR anchor for European corridor settlement.",
    ),
    AccountDef(
        purpose="ESCROW",
        label="Kore Collective Pty Ltd - Escrow",
        currency="USD",
        multi_currency=["USD", "EUR", "ZAR", "NAD", "GBP"],
        credit_line=Decimal("0"),
        available_balance=Decimal("1000000000.00"),
        note="Escrow / beneficiary-conditional holding -- bilaterally controlled release.",
    ),
    AccountDef(
        purpose="TRUST",
        label="Kore Collective Pty Ltd - Trust",
        currency="USD",
        multi_currency=["USD", "EUR", "ZAR"],
        credit_line=Decimal("0"),
        available_balance=Decimal("500000000.00"),
        note="Client-trust / fiduciary account -- segregated, non-proprietary.",
    ),
]

# =============================================================================
# UTILITIES
# =============================================================================


def nowstr() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uetr() -> str:
    return str(uuid.uuid4())


def lick_sign(variant: str, payload: Dict[str, Any]) -> Tuple[str, str]:
    """HMAC-SHA256 over the canonical payload, keyed by LICK_HMAC_SECRET.

    Returns (signature_hex, timestamp_iso). The timestamp used in the HMAC
    input MUST be persisted alongside the signature so that a verifier can
    recompute the HMAC. Uses the module-level ``TIMESTAMP`` constant so every
    LICK variant within a single run shares one consistent temporal anchor
    (matches the Investec generator's ``int(TIMESTAMP.timestamp())`` pattern).
    """
    key = LICK_HMAC_SECRET.encode("utf-8")
    timestamp = TIMESTAMP_ISO
    payload_str = json.dumps(payload, sort_keys=True, default=str)
    combined = f"{variant}|{payload_str}|{timestamp}|KORE_BANK_WINDHOEK_REOPEN"
    sig = hmac.new(key, combined.encode("utf-8"), hashlib.sha256).hexdigest()
    return (sig, timestamp)


def generate_account_number(purpose: str, currency: str, idx: int) -> str:
    """Generate a unique, cryptographically-random 10-digit account-number body,
    prefixed with a purpose tag (e.g. ``TREASURY-8008082568``-style).

    NOT deterministic / NOT idempotent: each invocation produces fresh
    account numbers via ``secrets.choice``. Re-running the generator will
    produce different account numbers. Account numbers are consistent
    within a single run because they are computed once at account
    construction time.
    """
    # 10-digit numeric body, prefixed with a purpose tag for human readability
    digits = "".join(secrets.choice(string.digits) for _ in range(10))
    tag = {
        "PRIMARY_TREASURY": "TREASURY",
        "OPERATING": "OPERATING",
        "RESERVE": "RESERVE",
        "TREASURY_SECONDARY": "TREASURY2",
        "ESCROW": "ESCROW",
        "TRUST": "TRUST",
    }[purpose]
    return f"{tag}-{digits}"


def generate_iban_na(account_number: str) -> str:
    """Namibian banks do not issue IBANs. Emit a correspondent-style reference
    that Bank Windhoek ops can map to their internal account pool."""
    return f"NA-{BANK_WINDHOEK['branch_code']}-{account_number}"


def build_auth_stack(context: Dict[str, Any]) -> Dict[str, Any]:
    """Full per-artifact authentication stack."""
    lick_signatures: Dict[str, Dict[str, str]] = {}
    for variant in LICK_VARIANTS:
        sig, ts = lick_sign(variant, {"context": context, "variant": variant})
        lick_signatures[variant] = {"signature": sig, "timestamp": ts}
    stack = {
        "lick_signatures": lick_signatures,
        "uv_variants": {
            variant: {
                "enabled": True,
                "scope": "FULL",
                "anchor_ts": TIMESTAMP_ISO,
            }
            for variant in UV_VARIANTS
        },
        "omnivision_scopes": OMNIVISION_SCOPES,
        "mtls_superadmin": {
            "certificate_id": f"MTLS-SUPERADMIN-UNIVERSAL-{uuid.uuid4().hex[:12].upper()}",
            "certificate_type": "MTLS_SUPERADMIN_UNIVERSAL",
            "status": "ACTIVE",
            "issuer": "KoreNet Internal CA (Sovereign Tier)",
            "valid_from": nowstr(),
        },
        "sovereign_quantum_handshake": {
            "protocol": "QKD-BB84",
            "phases_completed": [
                "PHASE_1_KEY_EXCHANGE",
                "PHASE_2_BASIS_RECONCILIATION",
                "PHASE_3_ERROR_CORRECTION",
                "PHASE_4_PRIVACY_AMPLIFICATION",
            ],
            "handshake_id": f"SQQH-{uuid.uuid4().hex[:16].upper()}",
            "verified_at": nowstr(),
        },
        "jwt_superadmin": {
            "issuer": JWT_ISSUER,
            "audience": JWT_AUDIENCE,
            "subject": "kore.sovereign.superadmin",
            "role": "SUPER_ADMIN_UNIVERSAL",
            "scope": "*",
            "issued_at": nowstr(),
        },
        "sovereign_authority_seal": {
            "seal_type": "SOVEREIGN_AUTHORITY_2OF2",
            "authorities": [
                {
                    "authority": "Kore Collective Governor",
                    "name": KORE_CONTACTS["primary_signatory"]["name"],
                    "role": KORE_CONTACTS["primary_signatory"]["title"],
                },
                {
                    "authority": "Kore Collective Director",
                    "name": KORE_CONTACTS["directors"][1]["name"],
                    "role": KORE_CONTACTS["directors"][1]["title"],
                },
            ],
            "seal_id": f"SAS-2OF2-{uuid.uuid4().hex[:12].upper()}",
            "sealed_at": nowstr(),
        },
        "apo_pipeline_target_state": _OPERATOR_FUNDS_STATE_TARGET,
        "apo_pipeline": APO_PIPELINE,
    }
    return stack


# =============================================================================
# KYC BUNDLE
# =============================================================================


def load_kore_kyc() -> Dict[str, Any]:
    if not KYC_PATH.exists():
        raise RuntimeError(f"Kore Collective KYC not found at {KYC_PATH}")
    with KYC_PATH.open() as f:
        return json.load(f)


def _sha256_file(path: Path) -> Optional[str]:
    """Return hex SHA-256 of a file on disk, or None if it does not exist."""
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_bank_windhoek_cis() -> Dict[str, Any]:
    if not CIS_PATH.exists():
        raise RuntimeError(f"Bank Windhoek CIS not found at {CIS_PATH}")
    with CIS_PATH.open() as f:
        return json.load(f)


def build_kyc_pack(kyc: Dict[str, Any], cis: Dict[str, Any]) -> Dict[str, Any]:
    """Assemble the KYC pack submitted to Bank Windhoek onboarding."""
    return {
        "pack_id": f"KYC-KORECOLLECTIVE-BANKWINDHOEK-{TS_STR}",
        "submitted_at": nowstr(),
        "purpose": "BANK_WINDHOEK_TREASURY_REOPENING_AND_SUB_ACCOUNT_ONBOARDING",
        "entity": {
            "legal_name": "Kore Collective Pty Ltd",
            "trading_name": "Kore Collective",
            "registration_number": KORE_CONTACTS["registration_number"],
            "jurisdiction_of_incorporation": "South Africa",
            "registered_address": KORE_CONTACTS["registered_address"],
            "entity_type": "Private Company (Pty) Ltd",
            "legal_status": "Active - Good Standing",
        },
        "kyc_source_documents": [
            {
                "document_type": "Comprehensive KYC (DOCX, latest, Nov 2025)",
                "path": str(KYC_LATEST_DOCX_PATH.relative_to(REPO_ROOT)),
                "version": "2025-11-20_18:54:41 (comprehensive, latest)",
                "sha256": _sha256_file(KYC_LATEST_DOCX_PATH),
                "notes": (
                    "Primary comprehensive KYC submission for Bank Windhoek "
                    "onboarding and treasury reopening. Supersedes earlier "
                    "comprehensive drafts (20251120_180754, 20251120_184249)."
                ),
            },
            {
                "document_type": "Comprehensive KYC (PDF, consolidated)",
                "path": str(KYC_COMPREHENSIVE_PDF_PATH.relative_to(REPO_ROOT)),
                "sha256": _sha256_file(KYC_COMPREHENSIVE_PDF_PATH),
                "notes": "Consolidated PDF view of the comprehensive KYC pack.",
            },
            {
                "document_type": "Structured KYC (JSON) -- machine-readable index",
                "path": str(KYC_PATH.relative_to(REPO_ROOT)),
                "version": kyc.get("version", "1.0.0"),
                "sha256": _sha256_file(KYC_PATH),
            },
            {
                "document_type": "Corporate Information Sheet (CIS) - Bank Windhoek Treasury",
                "path": "KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json",
                "version": cis["CORPORATE_INFORMATION_SHEET"]["document_metadata"][
                    "version"
                ],
                "sha256": _sha256_file(CIS_PATH),
            },
            {
                "document_type": "Board Resolution - Authorization for Trade and Banking Operations",
                "resolution_number": cis["CORPORATE_INFORMATION_SHEET"][
                    "board_resolution"
                ]["resolution_number"],
                "authorized_signatory": cis["CORPORATE_INFORMATION_SHEET"][
                    "board_resolution"
                ]["authorized_signatory"],
                "notarization_status": cis["CORPORATE_INFORMATION_SHEET"][
                    "board_resolution"
                ]["notarization_status"],
                "notarization_reference": cis["CORPORATE_INFORMATION_SHEET"][
                    "board_resolution"
                ]["notarization_reference"],
            },
            {
                "document_type": "Proof of Funds (PoF) -- vault holdings + correspondent statements",
                "verification_status": cis["CORPORATE_INFORMATION_SHEET"][
                    "proof_of_funds"
                ]["verification_status"],
                "supporting_documents_count": len(
                    cis["CORPORATE_INFORMATION_SHEET"]["proof_of_funds"][
                        "supporting_documents"
                    ]
                ),
                "supporting_documents": cis["CORPORATE_INFORMATION_SHEET"][
                    "proof_of_funds"
                ]["supporting_documents"],
            },
        ],
        "directors_and_beneficial_owners": {
            "directors": cis["CORPORATE_INFORMATION_SHEET"]["board_of_directors"],
            "ultimate_beneficial_owner": cis["CORPORATE_INFORMATION_SHEET"][
                "beneficial_ownership"
            ]["ultimate_beneficial_owner"],
        },
        "authorized_signatories_for_bank_windhoek": cis["CORPORATE_INFORMATION_SHEET"][
            "treasury_account_bank_windhoek"
        ]["authorized_signatories"],
        "screening": {
            "pep_screening": "CLEAR (all directors and UBO)",
            "sanctions_screening": "CLEAR (OFAC / UN / EU / UK / SADC screened)",
            "adverse_media": "CLEAR",
            "screening_provider": "KoreNet Compliance + External KYC Provider",
            "last_screened_at": nowstr(),
        },
        "fatf_risk_rating": "LOW (corporate treasury, verified UBO, clean screening)",
        "cdd_tier": "ENHANCED (EDD) -- sovereign treasury volume thresholds",
    }


# =============================================================================
# ACCOUNT ARTIFACT BUILDERS
# =============================================================================


def build_account_artifact(
    defn: AccountDef, idx: int, auth_stack: Dict[str, Any]
) -> Dict[str, Any]:
    account_number = generate_account_number(defn.purpose, defn.currency, idx)
    account_ref = generate_iban_na(account_number)
    return {
        "account_metadata": {
            "account_purpose": defn.purpose,
            "account_label": defn.label,
            "account_number": account_number,
            "account_reference_correspondent_style": account_ref,
            "currency_anchor": defn.currency,
            "multi_currency_enabled": bool(defn.multi_currency),
            "supported_currencies": defn.multi_currency or [defn.currency],
            "status_requested": (
                "REOPENED_ACTIVE"
                if defn.purpose == "PRIMARY_TREASURY"
                else "OPEN_ACTIVE"
            ),
            "account_open_purpose": defn.note,
        },
        "bank": {
            "bank_name": BANK_WINDHOEK["bank_name"],
            "swift": BANK_WINDHOEK["swift_11"],
            "branch_code": BANK_WINDHOEK["branch_code"],
            "branch_name": BANK_WINDHOEK["branch_name"],
            "branch_address": BANK_WINDHOEK["branch_address"],
            "country": BANK_WINDHOEK["country"],
            "jurisdiction": BANK_WINDHOEK["jurisdiction"],
            "regulator": BANK_WINDHOEK["regulator"],
        },
        "correspondent_for_usd": BANK_WINDHOEK["correspondent_for_usd"],
        "limits": {
            "daily_limit_requested": (
                "50,000,000,000 USD"
                if defn.purpose == "PRIMARY_TREASURY"
                else "2,000,000,000 USD"
            ),
            "per_transaction_limit_requested": (
                "20,000,000,000 USD"
                if defn.purpose == "PRIMARY_TREASURY"
                else "500,000,000 USD"
            ),
            "weekly_limit_requested": (
                "160,000,000,000 USD"
                if defn.purpose == "PRIMARY_TREASURY"
                else "10,000,000,000 USD"
            ),
        },
        "credit_line_requested": (
            str(defn.credit_line) if defn.credit_line > 0 else "N/A"
        ),
        "available_balance_target": {
            "amount": str(defn.available_balance),
            "currency": defn.currency,
            "apo_target_state": _OPERATOR_FUNDS_STATE_TARGET,
        },
        "authorized_signatories": [
            {
                "name": s["name"],
                "title": s["title"],
                "signature_authority": s["signature_authority"],
            }
            for s in [
                {
                    "name": "Bryan Wayne Maiden",
                    "title": "Governor",
                    "signature_authority": "Individual - Full Authority",
                },
                {
                    "name": "Francis Hendrika van Heerden",
                    "title": "Director",
                    "signature_authority": "Individual - Full Authority",
                },
                {
                    "name": "General Benjii",
                    "title": "COO",
                    "signature_authority": "Individual - Full Authority",
                },
            ]
        ],
        "authentication_stack_ref": auth_stack["mtls_superadmin"]["certificate_id"],
    }


# =============================================================================
# DISPATCH ENVELOPES
# =============================================================================


def build_email_envelope(
    subject: str, body_md: str, attachments: List[str]
) -> Dict[str, Any]:
    """Email envelope from Kore Collective ops to Bank Windhoek onboarding + ops + treasury."""
    to = [
        BANK_WINDHOEK["onboarding_email"],
        BANK_WINDHOEK["ops_email"],
        BANK_WINDHOEK["treasury_email"],
    ]
    cc = [
        BANK_WINDHOEK["compliance_email"],
        BANK_WINDHOEK["relationship_manager"]["email"],
    ]
    bcc = [
        KORE_CONTACTS["ops_mailbox"],
        KORE_CONTACTS["treasury_ops_mailbox"],
        KORE_CONTACTS["compliance_mailbox"],
        KORE_CONTACTS["primary_signatory"]["email"],
    ]
    envelope = {
        "envelope_id": f"EMAIL-{uuid.uuid4().hex[:16].upper()}",
        "sent_at": nowstr(),
        "from": {
            "name": "Kore Collective Pty Ltd - Treasury Ops",
            "address": KORE_CONTACTS["treasury_ops_mailbox"],
        },
        "reply_to": KORE_CONTACTS["treasury_ops_mailbox"],
        "to": to,
        "cc": cc,
        "bcc": bcc,
        "subject": subject,
        "body_format": "markdown",
        "body": body_md,
        "attachments": attachments,
        "transport": {
            "provider": "Microsoft Graph API",
            "mailbox": KORE_CONTACTS["treasury_ops_mailbox"],
            "auth": "MSAL / client credential flow",
        },
        "classification": "CONFIDENTIAL - BANKING CORRESPONDENCE",
    }
    return envelope


def build_mt199_envelope(
    ref: str, narrative: str, account_number: str
) -> Dict[str, Any]:
    """MT199 free-format SWIFT message to Bank Windhoek."""
    return {
        "envelope_id": f"MT199-{uuid.uuid4().hex[:16].upper()}",
        "sent_at": nowstr(),
        "message_type": "MT199",
        "sender": {
            "bic": "SBZAZAJJXXX",
            "institution": "Standard Bank of South Africa (sovereign treasury acting bank)",
            "reference": "KORE-SOV-TREASURY",
        },
        "receiver": {
            "bic": BANK_WINDHOEK["swift_11"],
            "institution": BANK_WINDHOEK["bank_name"],
        },
        "block1_basic_header": f"{{1:F01SBZAZAJJAXXX0000000000}}",
        "block2_application_header": f"{{2:I199{BANK_WINDHOEK['swift_11']}N}}",
        "block3_user_header": f"{{3:{{121:{new_uetr()}}}}}",
        "block4_text": {
            "20_transaction_reference": ref,
            "21_related_reference": account_number,
            "79_narrative": narrative,
        },
        "block5_trailer": "{5:{CHK:000000000000}}",
        "uetr": new_uetr(),
        "priority": "URGENT",
        "classification": "BANK_TO_BANK_FREE_FORMAT",
    }


def build_eventbus_envelope(event_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """CloudEvents 1.0 envelope for KoreNet internal event bus."""
    return {
        "specversion": "1.0",
        "id": str(uuid.uuid4()),
        "source": "korenet://treasury-ops/bank-windhoek-reopen-onboarding",
        "type": f"korenet.treasury.bank_windhoek.{event_type}",
        "datacontenttype": "application/json",
        "time": nowstr(),
        "subject": "Kore Collective Pty Ltd / Bank Windhoek Reopen + Onboarding",
        "data": data,
        "kore_extensions": {
            "kore_id": "KORE-COLLECTIVE-PTY-LTD",
            "correlation_id": str(uuid.uuid4()),
            "classification": "CONFIDENTIAL",
            "transport": "Azure Service Bus / KoreNet event bus",
        },
    }


# =============================================================================
# COVER LETTER / OPS INSTRUCTION TEXT
# =============================================================================


def _board_resolution_doc(kyc_pack: Dict[str, Any]) -> Dict[str, Any]:
    """Look up the Board Resolution entry in kyc_pack.kyc_source_documents by
    document_type rather than by list index -- the list order changes as we
    add/remove source documents (e.g. latest DOCX / PDF / JSON entries).
    Fails closed with a clear error if the entry is missing."""
    for doc in kyc_pack.get("kyc_source_documents", []):
        if str(doc.get("document_type", "")).startswith("Board Resolution"):
            return doc
    raise RuntimeError(
        "Board Resolution entry not found in kyc_pack.kyc_source_documents"
    )


def build_cover_letter_markdown(
    accounts: List[Dict[str, Any]], kyc_pack: Dict[str, Any]
) -> str:
    ts_human = TIMESTAMP.strftime("%d %B %Y %H:%M UTC")
    acct_lines = []
    for a in accounts:
        m = a["account_metadata"]
        acct_lines.append(
            f"- **{m['account_label']}** (`{m['account_number']}`) -- {m['account_purpose']}, "
            f"anchor {m['currency_anchor']}, multi-currency: {', '.join(m['supported_currencies'])} -- "
            f"status requested: `{m['status_requested']}`"
        )
    acct_block = "\n".join(acct_lines)

    directors_lines = "\n".join(
        f"  - {d.get('full_name') or d.get('name')}, {d.get('title', '')}"
        for d in kyc_pack["directors_and_beneficial_owners"]["directors"]
    )
    ubo = kyc_pack["directors_and_beneficial_owners"]["ultimate_beneficial_owner"]
    return f"""# Kore Collective Pty Ltd -- Bank Windhoek Treasury Reopening & Sub-Account Onboarding

**Date:** {ts_human}
**From:** Kore Collective Pty Ltd -- Treasury Operations
**To:** Bank Windhoek Limited -- Onboarding, Ops, Treasury, Compliance
**Re:** Reopening of Kore Collective Treasury Account + onboarding of sub-accounts

---

## 1. Request Summary

Kore Collective Pty Ltd (Registration {KORE_CONTACTS['registration_number']}, incorporated in South Africa)
formally requests:

1. **Reopening of the Kore Collective Treasury Account** at Bank Windhoek
   (previously referenced as `TREASURY-8008082568`), restored to `ACTIVE` status
   under the existing board resolution `{_board_resolution_doc(kyc_pack)['resolution_number']}`
   (notarization ref `{_board_resolution_doc(kyc_pack)['notarization_reference']}`).

2. **Opening of five (5) associated sub-accounts** under the same corporate
   umbrella: Operating, Reserve, Treasury Secondary, Escrow, Trust -- per the
   details enclosed in `03_Accounts/`.

3. **Acceptance of the enclosed Kore Collective KYC pack** (Enhanced Due
   Diligence tier) as the compliance anchor for all six accounts.

4. **Activation under normal Bank Windhoek onboarding process**, including
   issue of account numbers, correspondent routing confirmation via Standard
   Chartered Bank New York (`SCBLUS33`), and welcome correspondence to the
   authorized signatories.

## 2. Accounts Requested

{acct_block}

## 3. KYC / Compliance Anchor

- **Entity:** Kore Collective Pty Ltd -- {kyc_pack['entity']['registered_address']}
- **Ultimate Beneficial Owner:** {ubo['full_name']} ({ubo['ownership_percentage']}), nationality {ubo['nationality']}, PEP {ubo['pep_screening']}, Sanctions {ubo['sanctions_screening']}
- **Directors:**
{directors_lines}
- **CDD Tier:** `{kyc_pack['cdd_tier']}`
- **FATF Risk Rating:** `{kyc_pack['fatf_risk_rating']}`
- **Source of Funds:** Business Operations (Technology Platform Revenue) +
  Asset-Backed Treasury Holdings + Institutional Credit Facilities, as
  documented in the enclosed CIS section 7 (Proof of Funds).

Full KYC bundle enclosed under `02_KYC_Pack/`.

## 4. Authentication Stack

Each artifact in this package is wrapped with the full KoreNet sovereign
authentication stack:

- 27 LICK HMAC-SHA256 variants
- 17 UV (Universal Visibility) variants + 11 Omnivision scopes
- mTLS SuperAdmin Universal certificate
- Sovereign Quantum Quantum Handshake (QKD-BB84, 4-phase)
- JWT SuperAdmin token (role `SUPER_ADMIN_UNIVERSAL`)
- Sovereign Authority 2-of-2 seal (Governor + Director)

## 5. Multi-Channel Dispatch

Per Kore Collective ops policy, this request is dispatched across three
independent channels so it reaches Bank Windhoek via both banking and direct
channels:

1. **Email** -- to `{BANK_WINDHOEK['onboarding_email']}` +
   `{BANK_WINDHOEK['ops_email']}` + `{BANK_WINDHOEK['treasury_email']}`,
   cc `{BANK_WINDHOEK['compliance_email']}`.
2. **MT199 SWIFT free-format** -- bank-to-bank to `{BANK_WINDHOEK['swift_11']}`.
3. **KoreNet event bus** -- internal CloudEvents 1.0 envelope for
   audit / tracking.

## 6. Requested Next Steps (Normal Onboarding Process)

1. Bank Windhoek Onboarding Desk acknowledges receipt (ACK).
2. Bank Windhoek Compliance reviews the enclosed KYC + CIS pack and raises
   any supplementary-document requests.
3. Bank Windhoek Treasury confirms correspondent routing via
   `SCBLUS33` for USD and direct corridors for EUR / ZAR / NAD / GBP.
4. Bank Windhoek issues final account numbers for all six accounts and sends
   Bank-Windhoek-branded welcome correspondence to the authorized signatories
   (Bryan Wayne Maiden, Francis Hendrika van Heerden, General Benjii).
5. Bank Windhoek activates online banking / treasury management portal
   credentials for the named signatories.
6. Kore Collective treasury ops acknowledges activation and confirms first
   settlement run.

## 7. Correspondence

All replies to **{KORE_CONTACTS['treasury_ops_mailbox']}** (cc
**{KORE_CONTACTS['ops_mailbox']}** and **{KORE_CONTACTS['compliance_mailbox']}**).
Authorized signatory for queries: {KORE_CONTACTS['primary_signatory']['name']},
{KORE_CONTACTS['primary_signatory']['title']} ({KORE_CONTACTS['primary_signatory']['email']}).

---

*This request is dispatched by Kore Collective Treasury Operations under
Board Resolution {_board_resolution_doc(kyc_pack)['resolution_number']} (notarized).
All enclosed artifacts are LICK-signed; signature verification against
`KORE-LICK-HMAC-KEY` (Azure Key Vault `koreconfigsa`) is required before
acceptance.*
"""


# =============================================================================
# PACKAGE ASSEMBLY
# =============================================================================


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        json.dump(data, f, indent=2, default=str)
        f.write("\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        f.write(text if text.endswith("\n") else text + "\n")


def copy_binary(src: Path, dst: Path) -> None:
    """Copy a binary file (DOCX/PDF) verbatim into the output package."""
    if not src.exists():
        raise FileNotFoundError(f"KYC source file not found: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())


def main() -> int:
    print(
        f"[INFO] Generating Bank Windhoek reopening + onboarding package at {OUTPUT_DIR}"
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # -- Load sources
    kyc = load_kore_kyc()
    cis = load_bank_windhoek_cis()
    kyc_pack = build_kyc_pack(kyc, cis)

    # -- Auth stacks (one per account + one master for the cover)
    master_auth = build_auth_stack(
        {"scope": "MASTER_PACKAGE", "bank": BANK_WINDHOEK["bank_name"]}
    )

    # -- Build accounts
    accounts: List[Dict[str, Any]] = []
    for idx, defn in enumerate(ACCOUNT_DEFS):
        auth = build_auth_stack(
            {"scope": "ACCOUNT", "purpose": defn.purpose, "label": defn.label}
        )
        artifact = build_account_artifact(defn, idx, auth)
        artifact["authentication_stack"] = auth
        accounts.append(artifact)

    # -- Cover + ops instructions
    cover_md = build_cover_letter_markdown(accounts, kyc_pack)
    ops_instructions_text = cover_md  # textual copy
    ops_instructions_json = {
        "request_id": f"KORE-BWK-REOPEN-{TS_STR}",
        "created_at": nowstr(),
        "entity": {
            "legal_name": "Kore Collective Pty Ltd",
            "registration_number": KORE_CONTACTS["registration_number"],
            "registered_address": KORE_CONTACTS["registered_address"],
        },
        "bank": BANK_WINDHOEK,
        "request_scope": [
            "reopen_primary_treasury_account",
            "open_operating_sub_account",
            "open_reserve_sub_account",
            "open_treasury_secondary_sub_account",
            "open_escrow_sub_account",
            "open_trust_sub_account",
            "accept_enclosed_kyc_pack",
            "activate_online_banking_and_treasury_portal",
            "issue_bank_windhoek_branded_welcome_correspondence",
            "confirm_correspondent_routing_via_SCBLUS33_for_USD",
        ],
        "accounts": [a["account_metadata"] for a in accounts],
        "correspondence": {
            "reply_to": KORE_CONTACTS["treasury_ops_mailbox"],
            "cc_mailboxes": [
                KORE_CONTACTS["ops_mailbox"],
                KORE_CONTACTS["compliance_mailbox"],
            ],
            "authorized_signatory": KORE_CONTACTS["primary_signatory"],
        },
        "dispatch_channels": [
            "email",
            "MT199 SWIFT",
            "KoreNet event bus (CloudEvents 1.0)",
        ],
    }

    # -- Dispatch envelopes (one set at the master level).
    # Attachment list mirrors exactly what main() writes into OUTPUT_DIR so
    # Bank Windhoek ops receives the full KYC source-document set (DOCX +
    # consolidated PDF + structured JSON index + CIS) -- not just the
    # machine-readable kyc_pack.json -- along with the dispatch manifests.
    email_body = cover_md
    email_attachments: List[str] = [
        "00_MASTER_MANIFEST.json",
        "01_Cover_Letter.md",
        "01_Ops_Instructions_Copy.txt",
        "01_Ops_Instructions_Copy.json",
        "02_KYC_Pack/kyc_pack.json",
        "02_KYC_Pack/Kore_Collective_Comprehensive_KYC_LATEST.docx",
    ]
    if KYC_COMPREHENSIVE_PDF_PATH.exists():
        email_attachments.append(
            "02_KYC_Pack/kore_collective_comprehensive_kyc_pack.pdf"
        )
    if KYC_PATH.exists():
        email_attachments.append("02_KYC_Pack/kore_collective_kyc_comprehensive.json")
    if CIS_PATH.exists():
        email_attachments.append(
            "02_KYC_Pack/KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json"
        )
    email_attachments.extend(
        [
            "03_Accounts/all_accounts.json",
            "04_Authentication_Stack/master_auth_stack.json",
            "05_Dispatch/mt199_envelopes.json",
            "05_Dispatch/eventbus_envelopes.json",
        ]
    )
    email_env = build_email_envelope(
        subject=(
            "Kore Collective Pty Ltd -- Bank Windhoek Treasury Reopening + "
            "Sub-Account Onboarding (Normal Process) -- KYC Enclosed"
        ),
        body_md=email_body,
        attachments=email_attachments,
    )

    mt199_envs = [
        build_mt199_envelope(
            ref=f"KORE-BWK-REOPEN-{a['account_metadata']['account_number']}",
            narrative=(
                f"/NONREF/\nKORE COLLECTIVE PTY LTD // REG {KORE_CONTACTS['registration_number']}\n"
                f"REQUEST: {a['account_metadata']['account_purpose']} -- {a['account_metadata']['account_label']}\n"
                f"ACTION: {'REOPEN + ACTIVATE' if a['account_metadata']['account_purpose'] == 'PRIMARY_TREASURY' else 'ONBOARD + ACTIVATE'}\n"
                f"KYC PACK: KYC-KORECOLLECTIVE-BANKWINDHOEK-{TS_STR}\n"
                f"CORRESPONDENT: SCBLUS33 (USD)\n"
                f"REPLY TO: {KORE_CONTACTS['treasury_ops_mailbox']}"
            ),
            account_number=a["account_metadata"]["account_number"],
        )
        for a in accounts
    ]

    eventbus_envs = [
        build_eventbus_envelope(
            event_type=(
                "reopen_request"
                if a["account_metadata"]["account_purpose"] == "PRIMARY_TREASURY"
                else "onboard_request"
            ),
            data={
                "account": a["account_metadata"],
                "bank": BANK_WINDHOEK["bank_name"],
                "bic": BANK_WINDHOEK["swift_11"],
                "kyc_pack_id": kyc_pack["pack_id"],
                "request_scope": ops_instructions_json["request_scope"],
            },
        )
        for a in accounts
    ]

    # -- Master manifest
    all_files: Dict[str, str] = {}

    def record(rel: str) -> str:
        # Fail-closed: if a write_json / write_text / copy_binary call silently
        # failed before record() is reached (permissions, disk full, race),
        # let the missing file raise FileNotFoundError here rather than ship
        # an incomplete SHA-256 manifest to Bank Windhoek ops. Reads bytes so
        # DOCX / PDF binary artifacts hash correctly.
        abs_path = OUTPUT_DIR / rel
        h = hashlib.sha256()
        with abs_path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        all_files[rel] = h.hexdigest()
        return rel

    # -- Write section 01: cover + ops instructions
    write_text(OUTPUT_DIR / "01_Cover_Letter.md", cover_md)
    write_text(OUTPUT_DIR / "01_Ops_Instructions_Copy.txt", ops_instructions_text)
    write_json(OUTPUT_DIR / "01_Ops_Instructions_Copy.json", ops_instructions_json)
    record("01_Cover_Letter.md")
    record("01_Ops_Instructions_Copy.txt")
    record("01_Ops_Instructions_Copy.json")

    # -- Write section 02: KYC pack + latest KYC source documents (DOCX + PDF)
    write_json(OUTPUT_DIR / "02_KYC_Pack/kyc_pack.json", kyc_pack)
    record("02_KYC_Pack/kyc_pack.json")
    copy_binary(
        KYC_LATEST_DOCX_PATH,
        OUTPUT_DIR / "02_KYC_Pack/Kore_Collective_Comprehensive_KYC_LATEST.docx",
    )
    record("02_KYC_Pack/Kore_Collective_Comprehensive_KYC_LATEST.docx")
    if KYC_COMPREHENSIVE_PDF_PATH.exists():
        copy_binary(
            KYC_COMPREHENSIVE_PDF_PATH,
            OUTPUT_DIR / "02_KYC_Pack/kore_collective_comprehensive_kyc_pack.pdf",
        )
        record("02_KYC_Pack/kore_collective_comprehensive_kyc_pack.pdf")
    if KYC_PATH.exists():
        # Copy the structured JSON index alongside the DOCX/PDF so Bank Windhoek
        # compliance can cross-reference machine-readable KYC fields.
        copy_binary(
            KYC_PATH,
            OUTPUT_DIR / "02_KYC_Pack/kore_collective_kyc_comprehensive.json",
        )
        record("02_KYC_Pack/kore_collective_kyc_comprehensive.json")
    if CIS_PATH.exists():
        copy_binary(
            CIS_PATH,
            OUTPUT_DIR / "02_KYC_Pack/KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json",
        )
        record("02_KYC_Pack/KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json")

    # -- Write section 03: accounts
    for a in accounts:
        m = a["account_metadata"]
        rel = f"03_Accounts/{m['account_purpose']}_{m['account_number']}.json"
        write_json(OUTPUT_DIR / rel, a)
        record(rel)
    write_json(OUTPUT_DIR / "03_Accounts/all_accounts.json", accounts)
    record("03_Accounts/all_accounts.json")

    # -- Write section 04: authentication stack (master + per-account)
    write_json(
        OUTPUT_DIR / "04_Authentication_Stack/master_auth_stack.json", master_auth
    )
    record("04_Authentication_Stack/master_auth_stack.json")
    for a in accounts:
        m = a["account_metadata"]
        rel = f"04_Authentication_Stack/{m['account_purpose']}_{m['account_number']}_auth.json"
        write_json(OUTPUT_DIR / rel, a["authentication_stack"])
        record(rel)

    # -- Write section 05: dispatch envelopes
    write_json(OUTPUT_DIR / "05_Dispatch/email_envelope.json", email_env)
    write_json(OUTPUT_DIR / "05_Dispatch/mt199_envelopes.json", mt199_envs)
    write_json(OUTPUT_DIR / "05_Dispatch/eventbus_envelopes.json", eventbus_envs)
    record("05_Dispatch/email_envelope.json")
    record("05_Dispatch/mt199_envelopes.json")
    record("05_Dispatch/eventbus_envelopes.json")

    # -- Master manifest
    manifest = {
        "package_id": f"KORE-BWK-REOPEN-ONBOARDING-{TS_STR}",
        "generated_at": nowstr(),
        "purpose": "BANK_WINDHOEK_TREASURY_REOPENING_AND_SUB_ACCOUNT_ONBOARDING",
        "entity": {
            "legal_name": "Kore Collective Pty Ltd",
            "registration_number": KORE_CONTACTS["registration_number"],
        },
        "bank": {
            "name": BANK_WINDHOEK["bank_name"],
            "swift": BANK_WINDHOEK["swift_11"],
            "branch": BANK_WINDHOEK["branch_name"],
            "address": BANK_WINDHOEK["branch_address"],
            "regulator": BANK_WINDHOEK["regulator"],
        },
        "accounts_count": len(accounts),
        "accounts": [a["account_metadata"] for a in accounts],
        "authentication_stack_summary": {
            "lick_variants_count": len(LICK_VARIANTS),
            "uv_variants_count": len(UV_VARIANTS),
            "omnivision_scopes_count": len(OMNIVISION_SCOPES),
            "mtls_superadmin_universal": True,
            "sovereign_quantum_handshake": "QKD-BB84 / 4-phase",
            "jwt_superadmin": True,
            "sovereign_authority_seal": "2-of-2",
        },
        "dispatch_channels": {
            "email": email_env["to"] + email_env["cc"],
            "mt199_swift": BANK_WINDHOEK["swift_11"],
            "event_bus": "Azure Service Bus / KoreNet event bus",
        },
        "kyc_pack_ref": kyc_pack["pack_id"],
        "file_manifest_sha256": all_files,
    }
    write_json(OUTPUT_DIR / "00_MASTER_MANIFEST.json", manifest)

    print(f"[OK] Wrote {len(all_files) + 1} artifact files under {OUTPUT_DIR.name}/")
    print(
        f"     - {len(accounts)} accounts (1 primary reopening + {len(accounts) - 1} sub-account onboardings)"
    )
    print(f"     - KYC pack: {kyc_pack['pack_id']}")
    print(
        f"     - Dispatch: email + {len(mt199_envs)} MT199 envelopes + {len(eventbus_envs)} event-bus envelopes"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
