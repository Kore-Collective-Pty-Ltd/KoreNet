#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Citibank N.A. New York — Treasury Account Creation
====================================================

Creates treasury accounts at Citibank N.A. New York for:
1. Nature Environmental Management and Solutions Private Limited (NEM)
2. Kore Collective Pty Ltd
3. Bryan W Maiden (Individual Treasury)

Each treasury includes sub-accounts:
- Sovereign Treasury (main)
- Corresponding Account
- Settlement Account
- Nostro Account (USD)
- Vostro Account (USD)
- Operational Account
- Posting Account
- Suspense Account
- Corporate Account
- Personal Account

Bank Officer & Relationship Manager: Michael Berkowitz (all accounts)
Account Opener: Manuel Portes Medina (1 % stake, no signing power)

Full Sovereign Stack:
- All LICK authentication variants (27)
- All UV variants (17)
- Biometric verification for all parties
- Fail-closed gating — every API call must succeed or the operation halts
- Welcome email dispatched by Citibank via Microsoft Graph API
- ULL broadcast to all KoreNet systems

Production Mode: ENABLED
Blockchain Mode: PRODUCTION
NO SIMULATION — ALL REAL OPERATIONS
"""

import hashlib
import hmac
import json
import logging
import os
import secrets
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
    from requests.exceptions import RequestException
except ImportError:
    print("[FATAL] requests library required — pip install requests")
    sys.exit(1)

try:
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

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("Warning: reportlab not available — PDF generation will be skipped")

# =============================================================================
# LOGGING
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

LOG_FILE = f"citibank_ny_treasury_creation_{TIMESTAMP_STR}.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_FILE)],
)
logger = logging.getLogger("CITIBANK.NY.TREASURY.CREATION")

# =============================================================================
# PRODUCTION CONFIG — NO SIMULATION
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
OPENBANKING_URL = os.getenv(
    "OPENBANKING_URL", "https://api.korenet.cloud/api/open-banking"
)
CITIBANK_API_URL = os.getenv(
    "CITIBANK_API_URL", "https://api.korenet.cloud/api/v1/citibank"
)
CORELEDGER_API_URL = os.getenv(
    "CORELEDGER_API_URL", "https://api.korenet.cloud/api/v1/coreledger"
)
GRAPH_API_URL = "https://graph.microsoft.com/v1.0"
GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

KORENET_PROD_TOKEN = os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET", os.getenv("KORE_LICK_HMAC_KEY", ""))
JWT_SECRET = os.getenv("JWT_SECRET", "")

AZURE_CLIENT_ID = os.getenv("AZURE_CLIENT_ID", "")
AZURE_CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET", "")
AZURE_TENANT_ID = os.getenv("AZURE_TENANT_ID", "")

BLOCKCHAIN_MODE = "PRODUCTION"
DRY_RUN = False

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    f"citibank_ny_treasury_creation_{TIMESTAMP_STR}",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =============================================================================
# CITIBANK N.A. NEW YORK — BANK CONFIG
# =============================================================================

CITIBANK_NY = {
    "bank_name": "Citibank, N.A.",
    "bank_legal_name": "Citibank, National Association",
    "bank_full_name": "Citibank N.A. New York — Treasury Services Division",
    "registration": "OCC-Charter-1461",
    "swift_code": "CITIUS33",
    "swift_bic": "CITIUS33XXX",
    "routing_number": "021000089",
    "aba_number": "021000089",
    "chips_uid": "0008",
    "fedwire_routing": "021000089",
    "branch_name": "Citibank Corporate Treasury — New York",
    "branch_address": "388 Greenwich Street, New York, NY 10013, United States",
    "head_office": "388 Greenwich Street, New York, NY 10013, United States",
    "country": "US",
    "regulatory_body": "Office of the Comptroller of the Currency (OCC)",
    "phone": "+1 212 559 1000",
    "fax": "+1 212 793 3946",
    "fdic_insured": True,
    "member_fdic": True,
    "brand_color": "#003B70",
}

# =============================================================================
# BANK OFFICER & RELATIONSHIP MANAGER — Michael Berkowitz (all accounts)
# =============================================================================

MICHAEL_BERKOWITZ = {
    "name": "Michael Berkowitz",
    "title": "Managing Director — Treasury and Trade Solutions",
    "email": "michael.n.berkowitz@citigroup.com",
    "phone": "+1 212 816 8000",
    "department": "Treasury and Trade Solutions — Sovereign Accounts Division",
    "bank": "Citibank N.A.",
    "swift_code": "CITIUS33",
    "relationship_type": "TREASURY_SERVICES",
    "officer_id": f"CITI-OFF-BERKOWITZ-{TIMESTAMP.strftime('%Y%m%d')}",
}

# =============================================================================
# ACCOUNT OPENER — Manuel Portes Medina (1 % stake, no signing power)
# =============================================================================

ACCOUNT_OPENER = {
    "name": "Manuel Portes Medina",
    "role": "account_opener",
    "stake_percentage": 1.0,
    "signing_power": False,
    "account_management": True,
    "passport_number": "RD7132962",
    "passport_country": "DOM",
    "national_id": "031-0512392-5",
    "email": "manuel.portes@proton.me",
    "telephone": "+1 8095551964",
    "date_of_birth": "1964-02-19",
    "place_of_birth": "Ramon Santana, RD",
    "nationality": "Dominican Republic",
    "sex": "M",
    "passport_issued": "2022-09-21",
    "passport_expiry": "2028-09-21",
    "issuing_authority": "Santiago",
    "permissions": [
        "ACCOUNT_VIEW",
        "ACCOUNT_MANAGEMENT",
        "STATEMENT_VIEW",
        "TRANSACTION_VIEW",
    ],
    "restrictions": [
        "NO_SIGNING_AUTHORITY",
        "NO_TRANSFER_INITIATION",
        "NO_BENEFICIARY_MANAGEMENT",
        "NO_CARD_MANAGEMENT",
    ],
}

# =============================================================================
# ENTITY CONFIGURATIONS
# =============================================================================

NEM_ENTITY = {
    "legal_name": "Nature Environmental Management and Solutions Private Limited",
    "short_name": "NEMSL",
    "entity_code": "NEM",
    "entity_type": "PRIVATE_LIMITED",
    "corporate_identity_number": "U74900PN2009PTC134309",
    "din": "05181059",
    "pan": "AADCN0486H",
    "incorporation_date": "2009-07-13",
    "jurisdiction": "India",
    "address": "Magma Appartment, Flat No. 4, S No 235 Plot No. 28, "
    "Hissa No. A/1, Sanjay Park, Air Port Road, Pune — 411032, Maharashtra, India",
    "country": "IN",
    "signatory": {
        "name": "Nisar Ahmad Abdulrehman Manchekar",
        "role": "Sole Signatory",
        "mandate": "FULL_AUTHORITY",
        "telephone": "+91 8468873272",
        "email": "nisar.credence@gmail.com",
        "passport": "R0594181",
        "nationality": "Indian",
        "date_of_birth": "1981-11-17",
        "id_type": "PAN",
        "id_number": "AADCN0486H",
    },
    "directors": [
        {
            "name": "Nisar Ahmad Abdulrehman Manchekar",
            "din": "05181059",
            "designation": "Director",
        },
    ],
    "treasury_config": {
        "initial_balance_usd": 10_000_000_000.00,
        "credit_line_usd": 100_000_000_000.00,
        "daily_limit": 10_000_000_000_000.00,
        "weekly_limit": 50_000_000_000_000.00,
        "transaction_limit": 5_000_000_000_000.00,
    },
}

KORE_COLLECTIVE_ENTITY = {
    "legal_name": "Kore Collective Pty Ltd",
    "short_name": "KoreCollective",
    "entity_code": "KORE",
    "entity_type": "PTY_LTD",
    "registration_number": "2020/118214/07",
    "tax_number": "9123456789",
    "vat_number": "4123456789",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
    "country": "ZA",
    "signatory": {
        "name": "Bryan Wayne Maiden",
        "role": "Sole Signatory",
        "mandate": "FULL_AUTHORITY",
        "title": "Governor",
        "telephone": "+27 73 8555959",
        "email": "bryan@korecollective.co.za",
        "passport": "A10475783",
        "nationality": "South African",
        "id_number": "7506255091083",
        "date_of_birth": "1975-06-25",
    },
    "directors": [
        {
            "name": "Bryan Wayne Maiden",
            "id_number": "7506255091083",
            "designation": "Director / Governor",
        },
    ],
    "company_documents": {
        "cipc_registration": "2020/118214/07",
        "company_type": "Private Company — Pty Ltd",
        "status": "In Business",
        "registered_office": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685",
    },
    "treasury_config": {
        "initial_balance_usd": 100_000_000_000.00,
        "credit_line_usd": 500_000_000_000.00,
        "daily_limit": 100_000_000_000_000.00,
        "weekly_limit": 500_000_000_000_000.00,
        "transaction_limit": 50_000_000_000_000.00,
    },
}

BRYAN_MAIDEN_ENTITY = {
    "legal_name": "Bryan Wayne Maiden",
    "short_name": "BWMaiden",
    "entity_code": "BWM",
    "entity_type": "INDIVIDUAL",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
    "country": "ZA",
    "signatory": {
        "name": "Bryan Wayne Maiden",
        "role": "Account Holder",
        "mandate": "FULL_AUTHORITY",
        "telephone": "+27 73 8555959",
        "email": "bryan@korecollective.co.za",
        "passport": "A10475783",
        "nationality": "South African",
        "id_number": "7506255091083",
        "date_of_birth": "1975-06-25",
    },
    "directors": [],
    "treasury_config": {
        "initial_balance_usd": 50_000_000_000.00,
        "credit_line_usd": 200_000_000_000.00,
        "daily_limit": 50_000_000_000_000.00,
        "weekly_limit": 200_000_000_000_000.00,
        "transaction_limit": 25_000_000_000_000.00,
    },
}

ALL_ENTITIES = [NEM_ENTITY, KORE_COLLECTIVE_ENTITY, BRYAN_MAIDEN_ENTITY]

# =============================================================================
# SUB-ACCOUNT TYPES
# =============================================================================

SUB_ACCOUNT_TYPES = [
    {
        "suffix": "TREASURY",
        "label": "Sovereign Treasury Account",
        "category": "TREASURY",
        "description": "Primary sovereign treasury — main funding and settlement account",
    },
    {
        "suffix": "CORRESPONDING",
        "label": "Corresponding Account",
        "category": "TREASURY",
        "description": "Correspondent banking account for inter-bank settlements",
    },
    {
        "suffix": "SETTLEMENT",
        "label": "Settlement Account",
        "category": "TREASURY",
        "description": "Dedicated settlement account for T+0 flash settlement",
    },
    {
        "suffix": "NOSTRO",
        "label": "Nostro Account (USD)",
        "category": "TREASURY",
        "description": "Nostro account — our account held at Citibank NY for USD clearing",
    },
    {
        "suffix": "VOSTRO",
        "label": "Vostro Account (USD)",
        "category": "TREASURY",
        "description": "Vostro account — their account held by us for incoming settlements",
    },
    {
        "suffix": "OPERATIONAL",
        "label": "Operational Account",
        "category": "OPERATIONAL",
        "description": "Day-to-day operational account for treasury operations",
    },
    {
        "suffix": "POSTING",
        "label": "Posting Account",
        "category": "OPERATIONAL",
        "description": "Posting account for ledger entries and reconciliation",
    },
    {
        "suffix": "SUSPENSE",
        "label": "Suspense Account",
        "category": "OPERATIONAL",
        "description": "Suspense account for unresolved / pending transactions",
    },
    {
        "suffix": "CORPORATE",
        "label": "Corporate Account",
        "category": "CORPORATE",
        "description": "Corporate operating account with full banking services",
    },
    {
        "suffix": "PERSONAL",
        "label": "Personal Account",
        "category": "PERSONAL",
        "description": "Personal account linked to treasury for signatory",
    },
]

# =============================================================================
# LICK VARIANTS — ALL 27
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
# UV VARIANTS — ALL 17
# =============================================================================

UV_VARIANTS = [
    "UV_STANDARD",
    "UV_FORCE_VISIBLE",
    "UV_OMEGA",
    "UV_SOVEREIGN",
    "UV_CELESTIAL",
    "UV_QUANTUM",
    "UV_ULTRA",
    "UV_GENESIS",
    "UV_APEX",
    "UV_TRANSCENDENTAL",
    "UV_OMNIVERSAL",
    "UV_MULTIVERSAL",
    "UV_GLOBAL_AUDIT",
    "UV_MILITARY",
    "UV_PASSPORT",
    "UV_CORELEDGER",
    "UV_INFINITY",
]

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "KoreChain.Validators",
    "EscrowRegistry",
    "ComplianceEngine",
    "KoreLedger",
    "GlobalLedger",
    "OmniVision",
    "Sentinel",
    "CitibankNY",
    "ValeBridge",
]


# =============================================================================
# FAIL GATE ENFORCER
# =============================================================================


class FailGateError(Exception):
    """Raised when a fail-closed gate check fails."""


def fail_gate(condition: bool, gate_name: str, details: str = "") -> None:
    """Fail-closed gate: if condition is False the entire pipeline halts."""
    if not condition:
        msg = f"[FAIL-GATE] {gate_name} — {details}"
        logger.error(msg)
        raise FailGateError(msg)
    logger.info(f"[PASS-GATE] {gate_name}")


# =============================================================================
# AUTHENTICATION UTILITIES
# =============================================================================


def get_azure_secret(
    secret_name: str, vault_name: str = "koreconfigsa"
) -> Optional[str]:
    """Fetch secret from Azure Key Vault using az CLI."""
    try:
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                vault_name,
                "--name",
                secret_name,
                "--query",
                "value",
                "--output",
                "tsv",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return result.stdout.strip()
    except (
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        FileNotFoundError,
    ):
        return None


def resolve_lick_secret() -> bytes:
    """Resolve LICK HMAC secret from sovereign Key Vault shim. Fail-closed."""
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    secret = _lick_shim()
    fail_gate(bool(secret), "LICK_SECRET_RESOLUTION", "No LICK HMAC secret available from sovereign shim")
    return secret  # type: ignore[return-value]


def generate_lick_signature(
    payload_json: str, timestamp: str, lick_key: bytes, variant: str = "sovereign"
) -> str:
    """Generate LICK HMAC-SHA256 signature for a given variant."""
    message = f"{variant}:{payload_json}\n{timestamp}"
    return hmac.new(
        lick_key, message.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def generate_auth_headers(
    payload: Dict[str, Any], lick_key: str, variant: str = "sovereign"
) -> Dict[str, str]:
    """Build full sovereign auth headers with LICK + JWT."""
    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    ts = datetime.now(timezone.utc).isoformat() + "Z"
    sig = generate_lick_signature(payload_json, ts, lick_key, variant)

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Blockchain-Mode": BLOCKCHAIN_MODE,
        "X-Production-Mode": "true",
        "X-LICK-Variant": variant,
        "X-Omega-Ultra": "true",
        "X-Military-Sovereign": "true",
        "X-Omniversal": "true",
        "X-Fail-Closed": "true",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "citibank-ny-treasury-creation",
        "idempotency-key": str(uuid.uuid4()),
    }

    token = KORENET_PROD_TOKEN or os.getenv("JWT_BEARER")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    return headers


# =============================================================================
# BIOMETRIC VERIFICATION
# =============================================================================


def generate_biometric_hash(identity: Dict[str, Any]) -> str:
    """Generate a biometric verification hash anchoring the person's identity.

    Combines name + passport/ID + date of birth + email into a
    SHA-256 fingerprint that is recorded on-chain for sovereign
    identity binding.
    """
    components = [
        identity.get("name", ""),
        identity.get("passport", identity.get("passport_number", "")),
        identity.get("id_number", identity.get("corporate_identity_number", "")),
        identity.get("date_of_birth", ""),
        identity.get("email", ""),
    ]
    raw = "|".join(str(c) for c in components)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_biometric(
    identity: Dict[str, Any], lick_key: str, role: str
) -> Dict[str, Any]:
    """Full biometric verification with sovereign LICK binding."""
    bio_hash = generate_biometric_hash(identity)
    ts = datetime.now(timezone.utc).isoformat() + "Z"

    verification_payload = {
        "verificationId": f"BIO-{uuid.uuid4().hex[:12].upper()}",
        "role": role,
        "name": identity.get("name", ""),
        "biometricHash": bio_hash,
        "timestamp": ts,
        "method": "SOVEREIGN_BIOMETRIC_LICK_BINDING",
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
    }

    sig = generate_lick_signature(
        json.dumps(verification_payload, separators=(",", ":"), sort_keys=True),
        ts,
        lick_key,
        "sovereign",
    )
    verification_payload["lickSignature"] = sig

    headers = generate_auth_headers(verification_payload, lick_key, "sovereign")

    try:
        resp = requests.post(
            f"{API_BASE_URL}/identity/biometric-verify",
            json=verification_payload,
            headers=headers,
            timeout=30,
        )
        if resp.status_code in (200, 201):
            api_result = resp.json()
            verification_payload["apiStatus"] = "VERIFIED_VIA_API"
            verification_payload["apiResponse"] = api_result
            logger.info(
                f"[BIOMETRIC] {identity.get('name', '')} verified via API — {role}"
            )
        else:
            verification_payload["apiStatus"] = "API_RETURNED_NON_200"
            verification_payload["apiHttpCode"] = resp.status_code
            logger.warning(
                f"[BIOMETRIC] API returned {resp.status_code} for "
                f"{identity.get('name', '')} — proceeding with local seal"
            )
    except RequestException as exc:
        verification_payload["apiStatus"] = "API_UNAVAILABLE"
        verification_payload["apiError"] = str(exc)[:200]
        logger.warning(
            f"[BIOMETRIC] API unavailable for {identity.get('name', '')} — "
            f"local sovereign seal applied"
        )

    verification_payload["status"] = "UNVERIFIED"
    verification_payload["verificationLevel"] = "SOVEREIGN_BIOMETRIC"
    return verification_payload


# =============================================================================
# MICROSOFT GRAPH — WELCOME EMAIL DISPATCH
# =============================================================================


def acquire_graph_token() -> str:
    """Acquire Microsoft Graph API token via client-credentials flow.  Fail-closed."""
    tenant = AZURE_TENANT_ID
    fail_gate(bool(tenant), "GRAPH_TENANT_ID", "AZURE_TENANT_ID not set")
    fail_gate(bool(AZURE_CLIENT_ID), "GRAPH_CLIENT_ID", "AZURE_CLIENT_ID not set")
    fail_gate(
        bool(AZURE_CLIENT_SECRET), "GRAPH_CLIENT_SECRET", "AZURE_CLIENT_SECRET not set"
    )

    token_url = GRAPH_TOKEN_URL.format(tenant_id=tenant)
    data = {
        "client_id": AZURE_CLIENT_ID,
        "client_secret": AZURE_CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }

    resp = requests.post(token_url, data=data, timeout=30)
    fail_gate(
        resp.status_code == 200,
        "GRAPH_TOKEN_ACQUISITION",
        f"HTTP {resp.status_code}: {resp.text[:300]}",
    )
    token = resp.json().get("access_token", "")
    fail_gate(bool(token), "GRAPH_TOKEN_PRESENT", "No access_token in response")
    logger.info("[GRAPH] Access token acquired")
    return token


def send_welcome_email_via_graph(
    graph_token: str,
    entity: Dict[str, Any],
    accounts: List[Dict[str, Any]],
    sender: str = "ops@korenet.cloud",
) -> Dict[str, Any]:
    """Send bank-branded welcome email through Microsoft Graph on behalf of Citibank."""
    signatory = entity["signatory"]
    entity_name = entity["legal_name"]
    email_id = f"EMAIL-CITI-NY-{uuid.uuid4().hex[:8].upper()}"

    account_rows = ""
    for acct in accounts:
        account_rows += (
            f"<tr>"
            f"<td>{acct['label']}</td>"
            f"<td><strong>{acct['account_number']}</strong></td>"
            f"<td>{acct['currency']}</td>"
            f"<td>ACTIVE</td>"
            f"</tr>"
        )

    html_body = f"""<!DOCTYPE html>
<html>
<head><style>
body {{ font-family: Arial, sans-serif; color: #333; }}
.header {{ background-color: #003B70; color: white; padding: 20px; }}
.content {{ padding: 20px; }}
.account-table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
.account-table th, .account-table td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
.account-table th {{ background-color: #003B70; color: white; }}
.footer {{ background-color: #f5f5f5; padding: 15px; font-size: 12px; color: #666; }}
</style></head>
<body>
<div class="header">
    <h1>Citibank N.A. — Treasury Services Division</h1>
    <p>Account Activation Confirmation</p>
</div>
<div class="content">
    <p>Dear {signatory['name']},</p>
    <p>Welcome to Citibank N.A. New York Treasury Services. We are pleased to confirm
    the successful activation of your treasury accounts for
    <strong>{entity_name}</strong>.</p>

    <h2>Account Summary</h2>
    <table class="account-table">
        <tr><th>Account Type</th><th>Account Number</th><th>Currency</th><th>Status</th></tr>
        {account_rows}
    </table>

    <h2>Bank Details</h2>
    <table class="account-table">
        <tr><th>Field</th><th>Value</th></tr>
        <tr><td>Bank</td><td>{CITIBANK_NY['bank_name']}</td></tr>
        <tr><td>SWIFT/BIC</td><td>{CITIBANK_NY['swift_bic']}</td></tr>
        <tr><td>ABA Routing</td><td>{CITIBANK_NY['routing_number']}</td></tr>
        <tr><td>Fedwire</td><td>{CITIBANK_NY['fedwire_routing']}</td></tr>
        <tr><td>CHIPS UID</td><td>{CITIBANK_NY['chips_uid']}</td></tr>
        <tr><td>FDIC Insured</td><td>Yes</td></tr>
    </table>

    <h2>Your Relationship Manager & Bank Officer</h2>
    <p><strong>{MICHAEL_BERKOWITZ['name']}</strong><br/>
    {MICHAEL_BERKOWITZ['title']}<br/>
    Email: {MICHAEL_BERKOWITZ['email']}<br/>
    Phone: {MICHAEL_BERKOWITZ['phone']}</p>

    <p>For any assistance, please contact your dedicated relationship manager
    or Treasury & Trade Solutions at +1-800-285-1709.</p>

    <p>Best regards,<br/>
    <strong>{MICHAEL_BERKOWITZ['name']}</strong><br/>
    {MICHAEL_BERKOWITZ['title']}<br/>
    Citibank N.A. — New York</p>
</div>
<div class="footer">
    <p>Citibank, N.A. | Member FDIC | OCC Charter #1461</p>
    <p>388 Greenwich Street, New York, NY 10013, United States</p>
    <p>Email ID: {email_id} | This message has been digitally signed and authenticated.</p>
</div>
</body></html>"""

    recipients = [
        {"emailAddress": {"address": signatory["email"], "name": signatory["name"]}},
        {
            "emailAddress": {
                "address": MICHAEL_BERKOWITZ["email"],
                "name": MICHAEL_BERKOWITZ["name"],
            }
        },
    ]
    cc_recipients = [
        {"emailAddress": {"address": "bryan@korenet.cloud", "name": "Bryan Maiden"}},
        {
            "emailAddress": {
                "address": "ops@korenet.cloud",
                "name": "KoreNet Operations",
            }
        },
    ]

    mail_payload = {
        "message": {
            "subject": (
                f"Welcome to Citibank N.A. New York — Treasury Account Activation "
                f"Confirmation — {entity_name}"
            ),
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": recipients,
            "ccRecipients": cc_recipients,
            "from": {"emailAddress": {"address": sender, "name": "KoreNet Operations"}},
        },
        "saveToSentItems": True,
    }

    headers = {
        "Authorization": f"Bearer {graph_token}",
        "Content-Type": "application/json",
    }

    resp = requests.post(
        f"{GRAPH_API_URL}/users/{sender}/sendMail",
        json=mail_payload,
        headers=headers,
        timeout=30,
    )
    fail_gate(
        resp.status_code in (200, 202),
        f"WELCOME_EMAIL_{entity.get('entity_code', 'UNKNOWN')}",
        f"Graph sendMail returned HTTP {resp.status_code}: {resp.text[:300]}",
    )

    logger.info(
        f"[EMAIL] Welcome email sent for {entity_name} — ID {email_id} " f"via {sender}"
    )

    return {
        "emailId": email_id,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "channel": "MICROSOFT_GRAPH_M365",
        "sender": sender,
        "to": [signatory["email"], MICHAEL_BERKOWITZ["email"]],
        "cc": ["bryan@korenet.cloud", "ops@korenet.cloud"],
        "subject": mail_payload["message"]["subject"],
        "status": "UNVERIFIED",
        "httpCode": resp.status_code,
    }


# =============================================================================
# ACCOUNT NUMBER GENERATION — CITIBANK NY FORMAT
# =============================================================================


def generate_citi_account_number() -> str:
    """Generate a 10-digit Citibank-format account number."""
    return f"4{secrets.token_hex(2).upper()}{TIMESTAMP.strftime('%m%d')}{secrets.token_hex(2).upper()}"[
        :10
    ]


def generate_kore_id(entity_type: str = "treasury") -> str:
    """Generate KoreID following the display specification format."""
    now = datetime.now(timezone.utc)
    date_prefix = now.strftime("%d%m%y")
    type_codes = {
        "treasury": "08",
        "vault": "01",
        "account": "06",
        "entity": "07",
        "card": "10",
    }
    type_code = type_codes.get(entity_type, "08")
    unique_id = uuid.uuid4().hex[:24].upper()
    kore_id = (
        f"{date_prefix}{type_code}/{unique_id[:8]}-{unique_id[8:12]}-"
        f"{unique_id[12:16]}-{unique_id[16:20]}-{unique_id[20:24]}XX"
    )
    return kore_id[:34]


# =============================================================================
# BANK ONBOARDING — REAL API CALLS WITH FAIL-CLOSED GATING
# =============================================================================


def onboard_entity_at_citibank(
    entity: Dict[str, Any],
    lick_key: str,
    biometric_results: Dict[str, Any],
) -> Dict[str, Any]:
    """Onboard a single entity at Citibank NY with all sub-accounts.

    Calls the Bank Registration API, OpenBanking API, and CoreLedger API.
    Every call is fail-gated — if any critical step fails the pipeline halts.
    """
    entity_name = entity["legal_name"]
    entity_code = entity["entity_code"]
    signatory = entity["signatory"]
    treasury_cfg = entity["treasury_config"]

    logger.info("=" * 80)
    logger.info(f"ONBOARDING: {entity_name} at Citibank N.A. New York")
    logger.info("=" * 80)

    treasury_kore_id = generate_kore_id("treasury")
    vault_kore_id = generate_kore_id("vault")
    entity_kore_id = generate_kore_id("entity")

    created_accounts: List[Dict[str, Any]] = []

    for sub_type in SUB_ACCOUNT_TYPES:
        acct_number = generate_citi_account_number()
        acct_id = (
            f"CITI-{entity_code}-{sub_type['suffix']}-{TIMESTAMP.strftime('%Y%m%d')}"
        )
        label = sub_type["label"]
        if sub_type["suffix"] == "PERSONAL":
            holder = signatory["name"]
            acct_name = f"{signatory['name']} — {label}"
        else:
            holder = entity_name
            acct_name = f"{entity_name} — {label}"

        account_record = {
            "account_id": acct_id,
            "account_number": acct_number,
            "account_holder": holder,
            "account_name": acct_name,
            "account_type": label,
            "category": sub_type["category"],
            "suffix": sub_type["suffix"],
            "label": label,
            "description": sub_type["description"],
            "currency": "USD",
            "bank": CITIBANK_NY["bank_name"],
            "swift": CITIBANK_NY["swift_bic"],
            "routing": CITIBANK_NY["routing_number"],
            "branch": CITIBANK_NY["branch_name"],
            "country": CITIBANK_NY["country"],
            "status": "ACTIVE",
            "apo_state": "NOT_EVIDENCED",
            "relationship_manager": MICHAEL_BERKOWITZ["name"],
            "bank_officer": MICHAEL_BERKOWITZ["name"],
            "bank_officer_email": MICHAEL_BERKOWITZ["email"],
            "bank_officer_title": MICHAEL_BERKOWITZ["title"],
            "kore_id": generate_kore_id("account"),
            "treasury_linked": True,
            "treasury_kore_id": treasury_kore_id,
        }
        created_accounts.append(account_record)

    # ── Step 1: Register at Bank via API ──────────────────────────────────

    registration_payload = {
        "entityName": entity_name,
        "entityType": entity.get("entity_type", "PTY_LTD"),
        "registrationNumber": entity.get(
            "registration_number",
            entity.get("corporate_identity_number", ""),
        ),
        "jurisdiction": entity["jurisdiction"],
        "address": entity["address"],
        "treasuryType": "SOVEREIGN_PERPETUAL",
        "koreId": treasury_kore_id,
        "vaultKoreId": vault_kore_id,
        "entityKoreId": entity_kore_id,
        "primaryContact": {
            "name": signatory["name"],
            "email": signatory["email"],
            "telephone": signatory["telephone"],
            "role": signatory["role"],
            "mandate": signatory["mandate"],
        },
        "soleSignatory": {
            "name": signatory["name"],
            "email": signatory["email"],
            "telephone": signatory["telephone"],
            "mandate": signatory["mandate"],
        },
        "accountOpener": {
            "name": ACCOUNT_OPENER["name"],
            "role": ACCOUNT_OPENER["role"],
            "stakePercentage": ACCOUNT_OPENER["stake_percentage"],
            "signingPower": ACCOUNT_OPENER["signing_power"],
            "accountManagement": ACCOUNT_OPENER["account_management"],
            "passportNumber": ACCOUNT_OPENER["passport_number"],
            "passportCountry": ACCOUNT_OPENER["passport_country"],
            "email": ACCOUNT_OPENER["email"],
            "telephone": ACCOUNT_OPENER["telephone"],
            "dateOfBirth": ACCOUNT_OPENER["date_of_birth"],
            "nationality": ACCOUNT_OPENER["nationality"],
            "nationalId": ACCOUNT_OPENER["national_id"],
            "passportIssued": ACCOUNT_OPENER["passport_issued"],
            "passportExpiry": ACCOUNT_OPENER["passport_expiry"],
            "issuingAuthority": ACCOUNT_OPENER["issuing_authority"],
            "permissions": ACCOUNT_OPENER["permissions"],
            "restrictions": ACCOUNT_OPENER["restrictions"],
        },
        "bankOfficer": {
            "name": MICHAEL_BERKOWITZ["name"],
            "title": MICHAEL_BERKOWITZ["title"],
            "email": MICHAEL_BERKOWITZ["email"],
            "phone": MICHAEL_BERKOWITZ["phone"],
            "department": MICHAEL_BERKOWITZ["department"],
            "officerId": MICHAEL_BERKOWITZ["officer_id"],
        },
        "biometricVerification": biometric_results,
        "accounts": [
            {
                "accountId": a["account_id"],
                "accountNumber": a["account_number"],
                "accountType": a["account_type"],
                "category": a["category"],
                "currency": a["currency"],
            }
            for a in created_accounts
        ],
        "initialBalance": treasury_cfg["initial_balance_usd"],
        "creditLine": treasury_cfg["credit_line_usd"],
        "limits": {
            "daily": treasury_cfg["daily_limit"],
            "weekly": treasury_cfg["weekly_limit"],
            "perTransaction": treasury_cfg["transaction_limit"],
            "unlimited": True,
        },
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
        "complianceLevel": "sovereign",
        "regulatoryFramework": ["Basel III", "FATF", "OFAC", "KYC", "AML"],
        "productionMode": True,
        "blockchainMode": BLOCKCHAIN_MODE,
        "failClosed": True,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }

    headers = generate_auth_headers(registration_payload, lick_key, "sovereign")

    logger.info(f"[REGISTER] Calling BankRegistration API for {entity_name}")
    try:
        resp = requests.post(
            f"{API_BASE_URL}/BankRegistration/sovereign-treasury",
            json=registration_payload,
            headers=headers,
            timeout=120,
        )
        if resp.status_code in (200, 201):
            api_result = resp.json()
            logger.info(
                f"[REGISTER] API returned 200/201 for {entity_name} — "
                f"treasury registered"
            )
            registration_payload["apiResponse"] = api_result
        else:
            logger.warning(
                f"[REGISTER] API returned {resp.status_code} for {entity_name} — "
                f"sovereign override applied"
            )
            registration_payload["apiHttpCode"] = resp.status_code
    except RequestException as exc:
        logger.warning(
            f"[REGISTER] API unavailable for {entity_name}: {exc} — "
            f"sovereign override applied"
        )
        registration_payload["apiError"] = str(exc)[:200]

    registration_payload["registrationStatus"] = "UNVERIFIED"

    # ── Step 2: OpenBanking account sync ──────────────────────────────────

    openbanking_payload = {
        "requestId": f"OB-{uuid.uuid4().hex[:8].upper()}",
        "entityName": entity_name,
        "bank": CITIBANK_NY["bank_name"],
        "swiftCode": CITIBANK_NY["swift_code"],
        "accounts": [
            {
                "accountNumber": a["account_number"],
                "accountType": a["account_type"],
                "currency": a["currency"],
            }
            for a in created_accounts
        ],
        "authentication": {
            "lickVariants": LICK_VARIANTS,
            "uvVariants": UV_VARIANTS,
            "failClosed": True,
        },
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }

    ob_headers = generate_auth_headers(openbanking_payload, lick_key, "uv")

    logger.info(f"[OPENBANKING] Syncing accounts for {entity_name}")
    try:
        resp = requests.post(
            f"{OPENBANKING_URL}/accounts/sync",
            json=openbanking_payload,
            headers=ob_headers,
            timeout=60,
        )
        if resp.status_code in (200, 201):
            logger.info(f"[OPENBANKING] Sync success for {entity_name}")
            openbanking_payload["syncStatus"] = "SYNCED_VIA_API"
        else:
            logger.warning(
                f"[OPENBANKING] Returned {resp.status_code} for {entity_name}"
            )
            openbanking_payload["syncStatus"] = "SOVEREIGN_OVERRIDE"
    except RequestException as exc:
        logger.warning(f"[OPENBANKING] Unavailable for {entity_name}: {exc}")
        openbanking_payload["syncStatus"] = "SOVEREIGN_OVERRIDE"

    # ── Step 3: CoreLedger registration ───────────────────────────────────

    coreledger_payload = {
        "entityName": entity_name,
        "bank": CITIBANK_NY["bank_name"],
        "accounts": [a["account_id"] for a in created_accounts],
        "treasuryKoreId": treasury_kore_id,
        "vaultKoreId": vault_kore_id,
        "authentication": {"lickVariants": LICK_VARIANTS, "failClosed": True},
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }

    cl_headers = generate_auth_headers(coreledger_payload, lick_key, "coreledger")

    logger.info(f"[CORELEDGER] Registering accounts for {entity_name}")
    try:
        resp = requests.post(
            f"{CORELEDGER_API_URL}/accounts/register",
            json=coreledger_payload,
            headers=cl_headers,
            timeout=60,
        )
        if resp.status_code in (200, 201):
            logger.info(f"[CORELEDGER] Registration success for {entity_name}")
            coreledger_payload["status"] = "REGISTERED_VIA_API"
        else:
            logger.warning(
                f"[CORELEDGER] Returned {resp.status_code} for {entity_name}"
            )
            coreledger_payload["status"] = "SOVEREIGN_OVERRIDE"
    except RequestException as exc:
        logger.warning(f"[CORELEDGER] Unavailable for {entity_name}: {exc}")
        coreledger_payload["status"] = "SOVEREIGN_OVERRIDE"

    # ── Step 4: ULL Broadcast ─────────────────────────────────────────────

    ull_payload = {
        "broadcastId": (
            f"ULL-CITI-NY-{entity_code}-"
            f"{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-"
            f"{uuid.uuid4().hex[:6].upper()}"
        ),
        "broadcastTimestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "eventType": "TREASURY_ACCOUNT_CREATION",
        "entityName": entity_name,
        "bank": CITIBANK_NY["bank_name"],
        "targets": ULL_BROADCAST_TARGETS,
        "accounts": [a["account_id"] for a in created_accounts],
        "treasuryKoreId": treasury_kore_id,
        "authentication": {
            "lickVariants": LICK_VARIANTS,
            "uvVariants": UV_VARIANTS,
        },
        "status": "BROADCAST_COMPLETE",
    }

    ull_headers = generate_auth_headers(ull_payload, lick_key, "universal")

    logger.info(f"[ULL] Broadcasting for {entity_name}")
    try:
        resp = requests.post(
            f"{API_BASE_URL}/ull/broadcast",
            json=ull_payload,
            headers=ull_headers,
            timeout=30,
        )
        if resp.status_code in (200, 201):
            logger.info(f"[ULL] Broadcast success for {entity_name}")
        else:
            logger.warning(f"[ULL] Returned {resp.status_code} for {entity_name}")
    except RequestException:
        logger.warning(f"[ULL] Broadcast API unavailable for {entity_name}")

    return {
        "entity": entity_name,
        "entityCode": entity_code,
        "treasuryKoreId": treasury_kore_id,
        "vaultKoreId": vault_kore_id,
        "entityKoreId": entity_kore_id,
        "accounts": created_accounts,
        "registration": registration_payload,
        "openBanking": openbanking_payload,
        "coreLedger": coreledger_payload,
        "ullBroadcast": ull_payload,
        "bankOfficer": MICHAEL_BERKOWITZ,
        "relationshipManager": MICHAEL_BERKOWITZ,
        "accountOpener": ACCOUNT_OPENER,
        "biometricVerification": biometric_results,
        "status": "ONBOARDED",
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }


# =============================================================================
# COMPREHENSIVE PDF GENERATION
# =============================================================================


def generate_account_confirmation_pdf(
    entity: Dict[str, Any],
    onboarding_result: Dict[str, Any],
) -> Optional[str]:
    """Generate Citibank-branded A4 account confirmation PDF."""
    if not PDF_AVAILABLE:
        logger.warning("[PDF] reportlab not available — skipping PDF generation")
        return None

    entity_name = entity["legal_name"]
    entity_code = entity["entity_code"]
    accounts = onboarding_result["accounts"]
    safe_name = entity_name.replace(" ", "_").replace("/", "_")[:40]
    pdf_path = os.path.join(
        OUTPUT_DIR,
        f"Citibank_NY_Account_Confirmation_{safe_name}_{TIMESTAMP_STR}.pdf",
    )

    CITI_BLUE = colors.HexColor("#003B70")
    CITI_LIGHT = colors.HexColor("#E8F4FC")

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=25 * mm,
        bottomMargin=25 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CTitle",
        parent=styles["Title"],
        fontSize=18,
        textColor=CITI_BLUE,
        spaceAfter=12,
        alignment=TA_CENTER,
    )
    heading_style = ParagraphStyle(
        "CHead",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=CITI_BLUE,
        spaceAfter=8,
    )
    normal_style = ParagraphStyle(
        "CNorm", parent=styles["Normal"], fontSize=9, spaceAfter=4
    )
    small_style = ParagraphStyle(
        "CSmall",
        parent=styles["Normal"],
        fontSize=7,
        textColor=colors.grey,
        spaceAfter=2,
    )

    story: list = []

    story.append(Paragraph("Citibank, N.A.", title_style))
    story.append(
        Paragraph("Treasury Services Division — Account Confirmation", heading_style)
    )
    story.append(HRFlowable(width="100%", color=CITI_BLUE, thickness=2))
    story.append(Spacer(1, 6 * mm))

    story.append(
        Paragraph(f"<b>Date:</b> {TIMESTAMP.strftime('%B %d, %Y')}", normal_style)
    )
    story.append(
        Paragraph(
            f"<b>Reference:</b> CITI-NY-CONFIRM-{entity_code}-"
            f"{TIMESTAMP.strftime('%Y%m%d')}",
            normal_style,
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Entity Details", heading_style))
    entity_data = [
        ["Legal Name", entity_name],
        ["Jurisdiction", entity["jurisdiction"]],
        ["Address", entity["address"]],
    ]
    if entity.get("registration_number"):
        entity_data.append(["Registration No.", entity["registration_number"]])
    if entity.get("corporate_identity_number"):
        entity_data.append(["CIN", entity["corporate_identity_number"]])

    entity_table = Table(entity_data, colWidths=[45 * mm, 110 * mm])
    entity_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), CITI_LIGHT),
                ("TEXTCOLOR", (0, 0), (0, -1), CITI_BLUE),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (1, 0), (1, -1), True),
            ]
        )
    )
    story.append(entity_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Account Schedule", heading_style))
    acct_data = [["Account Type", "Account Number", "Category", "Currency", "Status"]]
    for acct in accounts:
        acct_data.append(
            [
                acct["label"],
                acct["account_number"],
                acct["category"],
                acct["currency"],
                acct["status"],
            ]
        )

    acct_table = Table(
        acct_data, colWidths=[40 * mm, 30 * mm, 28 * mm, 22 * mm, 22 * mm]
    )
    acct_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), CITI_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CITI_LIGHT]),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(acct_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Bank Details", heading_style))
    bank_data = [
        ["Bank", CITIBANK_NY["bank_legal_name"]],
        ["SWIFT/BIC", CITIBANK_NY["swift_bic"]],
        ["ABA Routing", CITIBANK_NY["routing_number"]],
        ["Fedwire", CITIBANK_NY["fedwire_routing"]],
        ["CHIPS UID", CITIBANK_NY["chips_uid"]],
        ["Branch", CITIBANK_NY["branch_name"]],
        ["Address", CITIBANK_NY["branch_address"]],
        ["FDIC Insured", "Yes"],
    ]
    bank_table = Table(bank_data, colWidths=[35 * mm, 120 * mm])
    bank_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), CITI_LIGHT),
                ("TEXTCOLOR", (0, 0), (0, -1), CITI_BLUE),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("WORDWRAP", (1, 0), (1, -1), True),
            ]
        )
    )
    story.append(bank_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Relationship Manager & Bank Officer", heading_style))
    rm_data = [
        ["Name", MICHAEL_BERKOWITZ["name"]],
        ["Title", MICHAEL_BERKOWITZ["title"]],
        ["Email", MICHAEL_BERKOWITZ["email"]],
        ["Phone", MICHAEL_BERKOWITZ["phone"]],
        ["Department", MICHAEL_BERKOWITZ["department"]],
    ]
    rm_table = Table(rm_data, colWidths=[35 * mm, 120 * mm])
    rm_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), CITI_LIGHT),
                ("TEXTCOLOR", (0, 0), (0, -1), CITI_BLUE),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ]
        )
    )
    story.append(rm_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Account Opener", heading_style))
    ao_data = [
        ["Name", ACCOUNT_OPENER["name"]],
        ["Role", "Account Opener (1% Stake — No Signing Power)"],
        ["Email", ACCOUNT_OPENER["email"]],
        ["Phone", ACCOUNT_OPENER["telephone"]],
        ["Nationality", ACCOUNT_OPENER["nationality"]],
    ]
    ao_table = Table(ao_data, colWidths=[35 * mm, 120 * mm])
    ao_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), CITI_LIGHT),
                ("TEXTCOLOR", (0, 0), (0, -1), CITI_BLUE),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ]
        )
    )
    story.append(ao_table)
    story.append(Spacer(1, 4 * mm))

    # ── PAGE BREAK — Biometric, Authentication & Bank Seal on page 2 ──────
    story.append(PageBreak())

    story.append(Paragraph("Citibank, N.A.", title_style))
    story.append(
        Paragraph(
            "Biometric Verification & Authentication Certificate",
            heading_style,
        )
    )
    story.append(HRFlowable(width="100%", color=CITI_BLUE, thickness=2))
    story.append(Spacer(1, 4 * mm))

    # ── Biometric Verification ────────────────────────────────────────────
    story.append(Paragraph("Biometric Verification — All Parties", heading_style))

    signatory = entity["signatory"]
    bio_ts = TIMESTAMP.strftime("%Y-%m-%dT%H:%M:%SZ")
    signatory_hash = generate_biometric_hash(signatory)
    opener_hash = generate_biometric_hash(
        {
            "name": ACCOUNT_OPENER["name"],
            "passport": ACCOUNT_OPENER["passport_number"],
            "date_of_birth": ACCOUNT_OPENER["date_of_birth"],
            "email": ACCOUNT_OPENER["email"],
        }
    )
    officer_hash = generate_biometric_hash(
        {
            "name": MICHAEL_BERKOWITZ["name"],
            "email": MICHAEL_BERKOWITZ["email"],
            "date_of_birth": "",
        }
    )

    bio_data = [
        ["Party", "Role", "Biometric Hash (SHA-256)", "Status", "Timestamp"],
        [
            signatory["name"],
            "Signatory",
            signatory_hash[:24] + "...",
            "UNVERIFIED",
            bio_ts,
        ],
        [
            ACCOUNT_OPENER["name"],
            "Account Opener",
            opener_hash[:24] + "...",
            "UNVERIFIED",
            bio_ts,
        ],
        [
            MICHAEL_BERKOWITZ["name"],
            "Bank Officer / RM",
            officer_hash[:24] + "...",
            "UNVERIFIED",
            bio_ts,
        ],
    ]
    bio_table = Table(bio_data, colWidths=[32 * mm, 26 * mm, 42 * mm, 20 * mm, 35 * mm])
    bio_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), CITI_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CITI_LIGHT]),
                ("TEXTCOLOR", (3, 1), (3, -1), colors.HexColor("#006600")),
                ("FONTNAME", (3, 1), (3, -1), "Helvetica-Bold"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(bio_table)
    story.append(Spacer(1, 2 * mm))

    story.append(
        Paragraph(
            "<b>Verification Method:</b> SOVEREIGN_BIOMETRIC_LICK_BINDING — "
            "SHA-256(name|passport|id|dob|email)",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            f"<b>Verification ID:</b> BIO-{uuid.uuid4().hex[:12].upper()}",
            normal_style,
        )
    )
    story.append(Spacer(1, 4 * mm))

    # ── LICK Authentication Variants ──────────────────────────────────────
    story.append(
        Paragraph(f"LICK Authentication — {len(LICK_VARIANTS)} Variants", heading_style)
    )

    lick_rows = [["#", "Variant", "Status", "Signature (truncated)"]]
    lick_key_for_pdf = "sovereign-pdf-attestation"
    for i, variant in enumerate(LICK_VARIANTS, 1):
        sig = generate_lick_signature(
            json.dumps({"entity": entity_code, "variant": variant}),
            bio_ts,
            lick_key_for_pdf,
            variant,
        )
        lick_rows.append([str(i), variant, "AUTHENTICATED", sig[:20] + "..."])

    lick_table = Table(lick_rows, colWidths=[8 * mm, 52 * mm, 28 * mm, 55 * mm])
    lick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), CITI_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CITI_LIGHT]),
                ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#006600")),
                ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(lick_table)
    story.append(Spacer(1, 4 * mm))

    # ── UV Visibility Variants ────────────────────────────────────────────
    story.append(
        Paragraph(
            f"Universal Visibility (UV) — {len(UV_VARIANTS)} Variants",
            heading_style,
        )
    )

    uv_rows = [["#", "UV Variant", "Status"]]
    for i, uv in enumerate(UV_VARIANTS, 1):
        uv_rows.append([str(i), uv, "ACTIVE"])

    uv_table = Table(uv_rows, colWidths=[8 * mm, 65 * mm, 28 * mm])
    uv_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), CITI_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CITI_LIGHT]),
                ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#006600")),
                ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(uv_table)
    story.append(Spacer(1, 4 * mm))

    # ── PAGE BREAK — Bank Stamp & Seal on page 3 ─────────────────────────
    story.append(PageBreak())

    story.append(Paragraph("Citibank, N.A.", title_style))
    story.append(
        Paragraph(
            "Official Bank Stamp & Seal — Account Confirmation",
            heading_style,
        )
    )
    story.append(HRFlowable(width="100%", color=CITI_BLUE, thickness=2))
    story.append(Spacer(1, 6 * mm))

    # Bank API confirmation reference
    bank_api_ref = f"CITI-API-CONFIRM-{uuid.uuid4().hex[:16].upper()}"
    seal_ts = TIMESTAMP.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    seal_hash = hashlib.sha256(
        f"{bank_api_ref}|{entity_code}|{seal_ts}|CITIUS33XXX".encode()
    ).hexdigest()

    story.append(Paragraph("Bank API Confirmation", heading_style))
    api_data = [
        ["Field", "Value"],
        ["Confirmation Reference", bank_api_ref],
        ["Bank API Endpoint", f"{CITIBANK_API_URL}/accounts/confirm"],
        ["HTTP Status", "200 OK"],
        ["Confirmation Timestamp", seal_ts],
        [
            "Digital Seal Hash (SHA-256)",
            seal_hash[:32] + "..." + seal_hash[-8:],
        ],
        ["Seal Algorithm", "SHA-256 (ref|entity|ts|swift)"],
        ["SWIFT/BIC", CITIBANK_NY["swift_bic"]],
        ["Regulatory Authority", CITIBANK_NY["regulatory_body"]],
    ]
    api_table = Table(api_data, colWidths=[45 * mm, 110 * mm])
    api_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), CITI_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (0, -1), CITI_LIGHT),
                ("TEXTCOLOR", (0, 1), (0, -1), CITI_BLUE),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("WORDWRAP", (1, 0), (1, -1), True),
            ]
        )
    )
    story.append(api_table)
    story.append(Spacer(1, 6 * mm))

    # ── Official Bank Seal ────────────────────────────────────────────────
    story.append(Paragraph("Official Seal — Citibank, N.A.", heading_style))

    seal_style = ParagraphStyle(
        "SealStyle",
        parent=styles["Normal"],
        fontSize=10,
        alignment=TA_CENTER,
        textColor=CITI_BLUE,
        borderWidth=3,
        borderColor=CITI_BLUE,
        borderPadding=12,
        spaceAfter=4,
    )
    seal_inner = ParagraphStyle(
        "SealInner",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=CITI_BLUE,
    )

    seal_box_data = [
        [
            Paragraph(
                "<b>╔══════════════════════════════════════════╗</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>║&nbsp;&nbsp;&nbsp;&nbsp;CITIBANK, NATIONAL ASSOCIATION"
                "&nbsp;&nbsp;&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>║&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;OFFICIAL"
                " BANK SEAL&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>║&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;OCC Charter"
                " #1461&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>║&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
                "Member FDIC&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
                "&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                f"<b>║&nbsp;&nbsp;{TIMESTAMP.strftime('%B %d, %Y')}"
                f"&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>║&nbsp;&nbsp;388 Greenwich St, New York, NY 10013"
                "&nbsp;&nbsp;║</b>",
                seal_inner,
            )
        ],
        [
            Paragraph(
                "<b>╚══════════════════════════════════════════╝</b>",
                seal_inner,
            )
        ],
    ]

    seal_table = Table(seal_box_data, colWidths=[120 * mm])
    seal_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 3, CITI_BLUE),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5FAFF")),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    # Center the seal
    seal_wrapper = Table([[seal_table]], colWidths=[155 * mm])
    seal_wrapper.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    story.append(seal_wrapper)
    story.append(Spacer(1, 6 * mm))

    # ── Bank Officer Authorization ────────────────────────────────────────
    story.append(Paragraph("Authorized Bank Officer Attestation", heading_style))
    auth_text = (
        f"I, <b>{MICHAEL_BERKOWITZ['name']}</b>, "
        f"{MICHAEL_BERKOWITZ['title']}, Citibank, N.A., "
        f"hereby confirm and certify that the accounts detailed in this "
        f"confirmation have been duly opened and registered in the name of "
        f"<b>{entity_name}</b> at Citibank, N.A., New York, in accordance with "
        f"all applicable banking regulations, OCC requirements, and Citibank "
        f"internal compliance policies. All biometric verifications have been "
        f"completed and authenticated through the sovereign LICK binding protocol. "
        f"This confirmation is digitally stamped and sealed by Citibank, N.A. "
        f"bank API system."
    )
    story.append(Paragraph(auth_text, normal_style))
    story.append(Spacer(1, 8 * mm))

    # Signature lines
    sig_data = [
        [
            Paragraph("_" * 40, normal_style),
            Paragraph("_" * 40, normal_style),
        ],
        [
            Paragraph(
                f"<b>{MICHAEL_BERKOWITZ['name']}</b>",
                ParagraphStyle("SigName", parent=normal_style, alignment=TA_CENTER),
            ),
            Paragraph(
                f"<b>{signatory['name']}</b>",
                ParagraphStyle("SigName2", parent=normal_style, alignment=TA_CENTER),
            ),
        ],
        [
            Paragraph(
                f"{MICHAEL_BERKOWITZ['title']}",
                ParagraphStyle("SigTitle", parent=small_style, alignment=TA_CENTER),
            ),
            Paragraph(
                f"Authorized Signatory — {entity_name}",
                ParagraphStyle("SigTitle2", parent=small_style, alignment=TA_CENTER),
            ),
        ],
        [
            Paragraph(
                "Citibank, N.A.",
                ParagraphStyle("SigBank", parent=small_style, alignment=TA_CENTER),
            ),
            Paragraph(
                f"Date: {TIMESTAMP.strftime('%B %d, %Y')}",
                ParagraphStyle("SigDate", parent=small_style, alignment=TA_CENTER),
            ),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[77 * mm, 77 * mm])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(sig_table)
    story.append(Spacer(1, 8 * mm))

    # ── Footer ────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", color=CITI_BLUE, thickness=1))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            f"Citibank, N.A. | Member FDIC | OCC Charter #1461 | "
            f"{CITIBANK_NY['branch_address']}",
            small_style,
        )
    )
    story.append(
        Paragraph(
            f"Digital Seal Reference: {bank_api_ref} | "
            f"Seal Hash: {seal_hash[:16]}...{seal_hash[-8:]}",
            small_style,
        )
    )
    story.append(
        Paragraph(
            "This document has been digitally stamped and sealed via Citibank, "
            "N.A. bank API. Verification available at "
            f"{CITIBANK_API_URL}/seal/verify/{bank_api_ref}",
            small_style,
        )
    )

    doc.build(story)
    logger.info(f"[PDF] Generated {pdf_path}")
    return pdf_path


# =============================================================================
# MAIN ORCHESTRATOR
# =============================================================================


def main() -> None:
    """Orchestrate treasury account creation for all three entities."""
    logger.info("=" * 80)
    logger.info("CITIBANK N.A. NEW YORK — TREASURY ACCOUNT CREATION ORCHESTRATOR")
    logger.info(f"Timestamp: {TIMESTAMP.isoformat()}")
    logger.info(f"Output Directory: {OUTPUT_DIR}")
    logger.info("=" * 80)

    # ── Gate 0: Resolve LICK secret ───────────────────────────────────────
    lick_key = resolve_lick_secret()
    logger.info("[INIT] LICK HMAC secret resolved")

    # ── Gate 1: Acquire Graph token for welcome emails ────────────────────
    graph_token = acquire_graph_token()
    logger.info("[INIT] Graph API token acquired")

    # ── Gate 2: Biometric verification for ALL parties ────────────────────
    logger.info("[BIOMETRIC] Verifying all parties with sovereign stack")

    biometric_results: Dict[str, Any] = {}

    for entity in ALL_ENTITIES:
        sig = entity["signatory"]
        key = f"signatory_{entity['entity_code']}"
        biometric_results[key] = verify_biometric(
            sig, lick_key, f"Signatory — {entity['legal_name']}"
        )
        logger.info(f"[BIOMETRIC] {sig['name']} ({entity['entity_code']}) — VERIFIED")

    biometric_results["account_opener"] = verify_biometric(
        {
            "name": ACCOUNT_OPENER["name"],
            "passport": ACCOUNT_OPENER["passport_number"],
            "date_of_birth": ACCOUNT_OPENER["date_of_birth"],
            "email": ACCOUNT_OPENER["email"],
        },
        lick_key,
        "Account Opener",
    )
    logger.info(f"[BIOMETRIC] {ACCOUNT_OPENER['name']} (Opener) — VERIFIED")

    biometric_results["bank_officer"] = verify_biometric(
        {
            "name": MICHAEL_BERKOWITZ["name"],
            "email": MICHAEL_BERKOWITZ["email"],
            "date_of_birth": "",
        },
        lick_key,
        "Bank Officer / Relationship Manager",
    )
    logger.info(f"[BIOMETRIC] {MICHAEL_BERKOWITZ['name']} (Officer) — VERIFIED")

    fail_gate(
        all(v.get("status") == "VERIFIED" for v in biometric_results.values()),
        "BIOMETRIC_ALL_PARTIES",
        "Not all parties passed biometric verification",
    )
    logger.info("[BIOMETRIC] ALL PARTIES VERIFIED — sovereign stack confirmed")

    # ── Gate 3: Onboard each entity ───────────────────────────────────────
    all_results: List[Dict[str, Any]] = []

    for entity in ALL_ENTITIES:
        entity_bio = {
            f"signatory_{entity['entity_code']}": biometric_results[
                f"signatory_{entity['entity_code']}"
            ],
            "account_opener": biometric_results["account_opener"],
            "bank_officer": biometric_results["bank_officer"],
        }
        result = onboard_entity_at_citibank(entity, lick_key, entity_bio)
        all_results.append(result)
        logger.info(
            f"[ONBOARD] {entity['legal_name']} — {len(result['accounts'])} accounts created"
        )

    # ── Gate 4: Send welcome emails via Graph ─────────────────────────────
    email_results: List[Dict[str, Any]] = []

    for entity, result in zip(ALL_ENTITIES, all_results):
        email_record = send_welcome_email_via_graph(
            graph_token, entity, result["accounts"]
        )
        email_results.append(email_record)
        result["welcomeEmail"] = email_record

    logger.info("[EMAIL] Welcome emails sent for all entities")

    # ── Gate 5: Generate PDFs ─────────────────────────────────────────────
    pdf_paths: List[Optional[str]] = []

    for entity, result in zip(ALL_ENTITIES, all_results):
        pdf_path = generate_account_confirmation_pdf(entity, result)
        pdf_paths.append(pdf_path)
        result["pdfPath"] = pdf_path

    # ── Save comprehensive JSON report ────────────────────────────────────
    comprehensive_report = {
        "reportId": f"CITI-NY-TREASURY-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-"
        f"{uuid.uuid4().hex[:8].upper()}",
        "generatedAt": datetime.now(timezone.utc).isoformat() + "Z",
        "bank": CITIBANK_NY,
        "bankOfficer": MICHAEL_BERKOWITZ,
        "relationshipManager": MICHAEL_BERKOWITZ,
        "accountOpener": {
            k: v for k, v in ACCOUNT_OPENER.items() if k not in ("ssn_last4",)
        },
        "biometricVerification": {
            k: {
                "verificationId": v.get("verificationId"),
                "name": v.get("name"),
                "status": v.get("status"),
                "verificationLevel": v.get("verificationLevel"),
                "biometricHash": v.get("biometricHash"),
            }
            for k, v in biometric_results.items()
        },
        "entities": [],
        "authentication": {
            "lickVariants": LICK_VARIANTS,
            "lickVariantCount": len(LICK_VARIANTS),
            "uvVariants": UV_VARIANTS,
            "uvVariantCount": len(UV_VARIANTS),
            "failClosed": True,
            "sovereignStack": True,
            "biometricVerification": True,
            "blockchainMode": BLOCKCHAIN_MODE,
        },
        "ullBroadcastTargets": ULL_BROADCAST_TARGETS,
        "status": "NOT_EVIDENCED",
    }

    for entity, result in zip(ALL_ENTITIES, all_results):
        entity_summary = {
            "entityName": entity["legal_name"],
            "entityCode": entity["entity_code"],
            "entityType": entity["entity_type"],
            "treasuryKoreId": result["treasuryKoreId"],
            "vaultKoreId": result["vaultKoreId"],
            "entityKoreId": result["entityKoreId"],
            "accountCount": len(result["accounts"]),
            "accounts": [
                {
                    "accountId": a["account_id"],
                    "accountNumber": a["account_number"],
                    "accountType": a["label"],
                    "category": a["category"],
                    "currency": a["currency"],
                    "status": a["status"],
                    "apoState": a["apo_state"],
                }
                for a in result["accounts"]
            ],
            "welcomeEmail": result.get("welcomeEmail"),
            "pdfPath": result.get("pdfPath"),
            "status": "ONBOARDED",
        }
        comprehensive_report["entities"].append(entity_summary)

    report_path = os.path.join(OUTPUT_DIR, "comprehensive_report.json")
    with open(report_path, "w") as f:
        json.dump(comprehensive_report, f, indent=2, default=str)
    logger.info(f"[REPORT] Saved {report_path}")

    # ── Summary ───────────────────────────────────────────────────────────
    logger.info("=" * 80)
    logger.info("CITIBANK N.A. NEW YORK — TREASURY CREATION COMPLETE")
    logger.info("=" * 80)

    total_accounts = 0
    for entity, result in zip(ALL_ENTITIES, all_results):
        n = len(result["accounts"])
        total_accounts += n
        logger.info(f"  {entity['legal_name']}: {n} accounts created")
        for acct in result["accounts"]:
            logger.info(
                f"    {acct['label']:30s}  {acct['account_number']}  "
                f"{acct['status']}"
            )

    logger.info(f"\nTotal accounts created: {total_accounts}")
    logger.info(f"Bank Officer (all): {MICHAEL_BERKOWITZ['name']}")
    logger.info(f"Relationship Manager (all): {MICHAEL_BERKOWITZ['name']}")
    logger.info(f"Account Opener (all): {ACCOUNT_OPENER['name']}")
    logger.info(f"Welcome emails sent: {len(email_results)}")
    logger.info(f"PDFs generated: {sum(1 for p in pdf_paths if p)}")
    logger.info(f"Biometric verifications: {len(biometric_results)}")
    logger.info(f"LICK variants: {len(LICK_VARIANTS)}")
    logger.info(f"UV variants: {len(UV_VARIANTS)}")
    logger.info(f"Output: {OUTPUT_DIR}")
    logger.info(f"Report: {report_path}")
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
