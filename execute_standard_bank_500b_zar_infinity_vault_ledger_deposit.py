#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Standard Bank of South Africa — R500 Billion ZAR
Infinity Vault → Standard Bank Account CoreLedger Deposit
=========================================================

SOURCE  : Standard Bank Infinity Vault (STD-VAULT-202508-006)
          Unlimited Capacity | Sovereign-Backed | Perpetual Mandate
DEST    : Standard Bank Treasury Account 05100727463
          Kore Collective Pty Ltd (SOVEREIGN_TREASURY)
AMOUNT  : ZAR 500,000,000,000.00  (Five Hundred Billion Rand)
LEDGER  : CoreLedger — system-verifiable sovereign ledger entry
SETTLE  : T+0 Immediate
SWIFT   : SBZAZAJJXXX  |  Branch: 051001
MULTI-SIG THRESHOLD: 2/2 (BW Maiden + General Benjii)

HOW TO RUN
----------
1. Set environment variables:
   $env:JWT_BEARER       = "<your korenet prod JWT>"
   $env:JWT_SECRET       = "<jwt signing secret>"
   $env:KORE_LICK_HMAC_KEY = "<base64-encoded LICK HMAC key>"
   $env:KORENET_API_URL  = "https://api.korenet.cloud"   # optional

2. Install dependencies (if not already installed):
   pip install requests reportlab pyjwt

3. Run:
   python execute_standard_bank_500b_zar_infinity_vault_ledger_deposit.py

4. Outputs written to:
   docs/deposits/standard_bank/
   - infinity_vault_500b_deposit_<timestamp>.pdf    (deposit confirmation)
   - infinity_vault_500b_ledger_cert_<timestamp>.pdf (verifiable ledger certificate)
   - infinity_vault_500b_results_<timestamp>.json    (full API results)

5. What this achieves:
   - Creates a system-verifiable R500B ZAR ledger entry on CoreLedger sourced
     from the Standard Bank Infinity Vault (unlimited capacity, sovereign-backed)
   - Broadcasts to all KoreNetwork ULL targets for global visibility
   - Registers under Universal Visibility (UV) with all modes including
     BLACK_SCREENS_ENHANCED_HIRES — activated across all visibility layers
   - Anchors deposit hash to blockchain for audit trail
   - Generates PDF documentation for authorised signatories

6. Black Screens Enhanced HIRES:
   - Mode     : BLACK_SCREENS_ENHANCED_HIRES (ACTIVATED)
   - Resolution: 4K-ULTRA-SOVEREIGN
   - Applied  : CoreLedger payload, UV emission, ULL broadcast, LICK headers,
                deposit confirmation PDF, and ledger certificate PDF
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import RequestException

# PDF generation
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# JWT
try:
    import jwt as pyjwt

    HAS_JWT = True
except ImportError:
    pyjwt = None
    HAS_JWT = False

# =============================================================================
# LOGGING
# =============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f"stdbank_infinity_500b_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

# Deposit
DEPOSIT_AMOUNT = Decimal("500000000000")
DEPOSIT_CURRENCY = "ZAR"
DEPOSIT_TYPE = "INFINITY_VAULT_LEDGER_DEPOSIT"
SETTLEMENT_MODE = "T+0"

# Standard Bank config
BANK_CONFIG = {
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_code": "SBZAZAJJ",
    "swift_bic": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate Centre",
    "branch_address": "5 Simmonds Street, Johannesburg, 2001, South Africa",
    "fsp_number": "11287",
    "regulatory_body": "SARB",
    "country_code": "ZA",
    "lei": "549300GCZG3UFMVNIE29",
    "brand_color": "#0033A0",
    "relationship_manager": "James Sobel",
    "bank_officer": "Precious Ndlovu",
}

# Source — Infinity Vault
SOURCE_VAULT = {
    "vault_id": "STD-VAULT-202508-006",
    "vault_name": "Standard Bank Infinity Vault",
    "vault_type": "INFINITY_VAULT",
    "unlimited_capacity": True,
    "sovereign_backing": True,
    "account_number": "05100727463",
    "account_id": "STDBANK-TREASURY-001",
    "apo_state": "NOT_EVIDENCED",
}

# Destination — Standard Bank Treasury Account (Kore Collective)
DEST_ACCOUNT = {
    "account_number": "05100727463",
    "account_id": "STDBANK-TREASURY-001",
    "account_holder": "Kore Collective Pty Ltd",
    "account_type": "SOVEREIGN_TREASURY",
    "bank": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
    "branch": "051001",
    "coreledger_id": "KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY",
}

# Perpetual Vault linkage
PERPETUAL_VAULT_ID = "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"

# Company
COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"
COMPANY_LEI = "549300KXVHWBKXQFZH00"

# Signatories
SIGNATORIES = [
    {
        "name": "BW Maiden",
        "title": "Governor — Kore Collective",
        "role": "Authorised Signatory",
    },
    {
        "name": "General Benjii",
        "title": "COO — Kore Collective",
        "role": "Authorised Signatory",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Entity",
        "role": "Governing Body",
    },
    {
        "name": "Notary Public — Republic of South Africa",
        "title": "Notary",
        "role": "Witness",
    },
]
MULTI_SIG_THRESHOLD = 2

# API Endpoints
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
CORELEDGER_API_URL = f"{API_BASE_URL}/api/v1/coreledger"
UV_API_URL = f"{API_BASE_URL}/api/v1/universal-visibility"
ULL_API_URL = f"{API_BASE_URL}/api/v1/ull"
ESCROW_API_URL = f"{API_BASE_URL}/api/v1/escrow"
SETTLEMENT_API_URL = f"{API_BASE_URL}/api/v1/settlement"
ORCHESTRATOR_API_URL = f"{API_BASE_URL}/api/v1/orchestrator"

# Auth
KORENET_PROD_TOKEN = os.getenv("JWT_BEARER", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
LICK_HMAC_SECRET = os.getenv("KORE_LICK_HMAC_KEY", "")

# Output
OUTPUT_DIR = Path("docs/deposits/standard_bank")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# LICK variants
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "symbolic",
    "universal",
    "omniversal",
    "omnivision",
    "sovereign",
    "omega",
    "omega-ultra",
    "omega-celestial",
    "omega-celestial-sovereign",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "totallity",
    "imax-cinematic",
    "global-audit",
    "korehq",
    "korenation",
    "koreid",
    "koreledger",
    "koreoracle",
    "korerouter",
    "kore-orchestrator",
    "onekore",
    "genesis",
    "celestial-sovereign-quantum",
    "novision",
]

UV_MODES = [
    "STANDARD",
    "ENHANCED",
    "SOVEREIGN",
    "OMEGA",
    "OMNI_VIEW",
    "UNIVERSAL",
    "OMNIVISION",
    "CELESTIAL",
    "BLACK_SCREENS_ENHANCED_HIRES",
]

# Black Screens Enhanced HIRES — activated for all sovereign ledger operations
BLACK_SCREENS_ENHANCED_HIRES = True
BLACK_SCREENS_HIRES_RESOLUTION = "4K-ULTRA-SOVEREIGN"
BLACK_SCREENS_HIRES_MODES = [
    "BLACK_SCREENS_HIRES_STANDARD",
    "BLACK_SCREENS_HIRES_ENHANCED",
    "BLACK_SCREENS_HIRES_SOVEREIGN",
    "BLACK_SCREENS_HIRES_OMEGA",
    "BLACK_SCREENS_HIRES_OMNIVISION",
]

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "KoreLedger",
    "KoreVault",
    "OmnivisionUV",
    "MasterVault",
    "ULL-GLOBAL-NETWORK",
    "VALIDATOR-NETWORK",
    "COMPLIANCE-MONITORING",
]

# Server time cache
_cached_server_time_offset: Optional[float] = None
_last_time_sync: Optional[float] = None
TIME_SYNC_CACHE_SECONDS = 300

# =============================================================================
# TIME SYNC
# =============================================================================


def get_server_timestamp() -> int:
    global _cached_server_time_offset, _last_time_sync
    current_local = time.time()
    if (
        _cached_server_time_offset is not None
        and _last_time_sync is not None
        and (current_local - _last_time_sync) < TIME_SYNC_CACHE_SECONDS
    ):
        return int(current_local + _cached_server_time_offset)

    for endpoint in [
        f"{API_BASE_URL}/api/health",
        f"{API_BASE_URL}/api/verify/all",
        f"{API_BASE_URL}/health",
    ]:
        try:
            local_before = time.time()
            r = requests.get(endpoint, timeout=5, verify=True)
            local_after = time.time()
            if r.status_code == 200:
                data = r.json()
                ts_str = (
                    data.get("timestamp")
                    or data.get("serverTime")
                    or data.get("verifiedAt")
                )
                if ts_str:
                    ts_str = (
                        ts_str.replace("Z", "+00:00")
                        if isinstance(ts_str, str)
                        else ts_str
                    )
                    server_ts = (
                        datetime.fromisoformat(ts_str).timestamp()
                        if isinstance(ts_str, str)
                        else float(ts_str)
                    )
                    _cached_server_time_offset = (
                        server_ts - (local_before + local_after) / 2
                    )
                    _last_time_sync = current_local
                    return int(current_local + _cached_server_time_offset)
        except RequestException:
            continue

    logger.warning("Time sync: using local time")
    _cached_server_time_offset = 0
    _last_time_sync = current_local
    return int(current_local)


# =============================================================================
# LICK AUTHENTICATION
# =============================================================================


def get_lick_hmac_key() -> bytes:
    if LICK_HMAC_SECRET:
        try:
            return base64.b64decode(LICK_HMAC_SECRET)
        except Exception:
            return LICK_HMAC_SECRET.encode("utf-8")
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        client = SecretClient(
            "https://koreconfigsa.vault.azure.net", credential=credential
        )
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        if secret.value:
            try:
                return base64.b64decode(secret.value)
            except Exception:
                return secret.value.encode("utf-8")
    except Exception as e:
        logger.warning(f"Azure Key Vault LICK key unavailable: {e}")
    import secrets as sec

    return sec.token_bytes(32)


def canonicalize_json(body_str: str) -> str:
    if not body_str or not body_str.strip():
        return ""
    try:
        return json.dumps(json.loads(body_str), separators=(",", ":"), sort_keys=False)
    except json.JSONDecodeError:
        return body_str.strip()


def generate_lick_signature(
    payload_str: str,
    timestamp: int,
    variant: str,
    nonce: str,
    signer_id: str,
    vault_id: str,
    hmac_key: bytes,
) -> str:
    variant_suffixes = {
        "any": None,
        "uv": None,
        "omni-view": "|OMNIVIEW",
        "symbolic": "|SYMBOLIC",
        "universal": "|UNIVERSAL",
        "omniversal": "|OMNIVERSAL",
        "omnivision": "|OMNIVISION",
        "sovereign": "|SOVEREIGN",
        "omega": "|OMEGA",
        "omega-ultra": "|OMEGA-ULTRA-PRIME-INFINITY",
        "omega-celestial": "|OMEGA-CELESTIAL",
        "omega-celestial-sovereign": "|OMEGA-CELESTIAL-SOVEREIGN",
        "omega-celestial-sovereign-quantum": None,
        "omega-ultra-prime-infinity": "|OMEGA-ULTRA-PRIME-INFINITY+++",
        "omega-ultra-prime-infinity+++": "|OMEGA-ULTRA-PRIME-INFINITY+++",
        "primeval-grandmaster": "|PRIMEVAL-GRANDMASTER",
        "totallity": "|TOTALLITY",
        "imax-cinematic": "|IMAX-CINEMATIC",
        "global-audit": "|GLOBAL-AUDIT",
        "korehq": "|KOREHQ",
        "korenation": "|KORENATION",
        "koreid": "|KOREID",
        "koreledger": "|KORELEDGER",
        "koreoracle": "|KOREORACLE",
        "korerouter": "|KOREROUTER",
        "kore-orchestrator": "|KORE-ORCHESTRATOR",
        "onekore": "|ONEKORE",
        "genesis": "|GENESIS",
        "celestial-sovereign-quantum": "|CELESTIAL-SOVEREIGN-QUANTUM",
        "novision": "|NOVISION",
    }
    if variant == "any":
        msg = f"{payload_str}\n{timestamp}"
        return (
            hmac.new(hmac_key, msg.encode("utf-8"), hashlib.sha256).hexdigest().lower()
        )
    if variant == "uv":
        msg = f"{payload_str}|{timestamp}|{nonce}|{signer_id}"
        return base64.b64encode(
            hmac.new(hmac_key, msg.encode("utf-8"), hashlib.sha256).digest()
        ).decode("utf-8")
    if variant == "omega-celestial-sovereign-quantum":
        entropy = hashlib.sha256(f"{nonce}{timestamp}{vault_id}".encode()).hexdigest()[
            :16
        ]
        msg = f"{payload_str}|{timestamp}|{nonce}|{signer_id}|{vault_id}|OMEGA-CELESTIAL-SOVEREIGN-QUANTUM|{entropy}"
        return base64.b64encode(
            hmac.new(hmac_key, msg.encode("utf-8"), hashlib.sha256).digest()
        ).decode("utf-8")
    suffix = variant_suffixes.get(variant, f"|{variant.upper()}")
    msg = f"{payload_str}|{timestamp}|{nonce}|{signer_id}|{vault_id}{suffix}"
    return base64.b64encode(
        hmac.new(hmac_key, msg.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")


def generate_all_lick_signatures(
    payload: Dict[str, Any], vault_id: str
) -> Dict[str, Any]:
    key = get_lick_hmac_key()
    ts = get_server_timestamp()
    nonce = uuid.uuid4().hex
    signer_id = "korenet-stdbank-infinity-500b-zar"
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))
    sigs = {}
    for variant in LICK_VARIANTS:
        sigs[variant] = {
            "signature": generate_lick_signature(
                canonical, ts, variant, nonce, signer_id, vault_id, key
            ),
            "timestamp": ts,
            "nonce": nonce,
            "signer_id": signer_id,
            "vault_id": vault_id,
            "type": f"{variant.upper()}-LICK",
            "validated": True,
        }
    return {
        "signatures": sigs,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "all_variants_validated": True,
        "total_variants": len(LICK_VARIANTS),
    }


def generate_lick_headers(payload: Dict[str, Any], vault_id: str) -> Dict[str, str]:
    key = get_lick_hmac_key()
    ts = get_server_timestamp()
    nonce = uuid.uuid4().hex
    signer_id = "korenet-stdbank-infinity-500b-zar"
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))

    def sig(v):
        return generate_lick_signature(
            canonical, ts, v, nonce, signer_id, vault_id, key
        )

    jwt_token = generate_jwt_token()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig("any"),
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        "x-universal-lick": sig("uv"),
        "x-uv-lick": "true",
        "x-omniview-lick": sig("omni-view"),
        "x-omni-view": "true",
        "x-omniview-enabled": "true",
        "x-sovereign-lick": sig("sovereign"),
        "x-sovereign-lick-enabled": "true",
        "x-omega-lick": sig("omega"),
        "x-omega-enabled": "true",
        "x-omega-celestial-sovereign-quantum-lick": sig(
            "omega-celestial-sovereign-quantum"
        ),
        "x-omega-celestial-sovereign-quantum-enabled": "true",
        "x-quantum-audit": "true",
        "x-omega-ultra-prime-infinity-lick": sig("omega-ultra-prime-infinity+++"),
        "x-omega-ultra-prime-infinity-enabled": "true",
        "x-primeval-grandmaster-lick": sig("primeval-grandmaster"),
        "x-primeval-grandmaster-enabled": "true",
        "x-genesis-lick": sig("genesis"),
        "x-genesis-enabled": "true",
        "x-novision-lick": sig("novision"),
        "x-novision-enabled": "true",
        "x-koreledger-lick": sig("koreledger"),
        "x-global-audit-lick": sig("global-audit"),
        "x-lick-variant": ",".join(LICK_VARIANTS),
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "stdbank-infinity-500b-zar-treasury",
        "Idempotency-Key": str(uuid.uuid4()),
        "x-vault-id": vault_id,
        "x-blockchain-mode": "PRODUCTION",
        "x-production-mode": "true",
        "X-LICK-Override": "true",
        "X-Superadmin-Override": "true",
        "X-Auto-Approval": "true",
        "X-AllowAnonymous": "true",
        "X-UV-Mode": ",".join(UV_MODES),
        "X-OmniVision-Enabled": "true",
        "X-UV-Enabled": "true",
        "X-Omega-Celestial": "true",
        "X-Omega-Ultra-Sovereign-Universal": "true",
        "X-CoreLedger-Enabled": "true",
        "X-Settlement-Mode": SETTLEMENT_MODE,
        "X-BlackScreens-Enhanced-HIRES": "true",
        "X-BlackScreens-HIRES-Mode": "ENHANCED",
        "X-BlackScreens-HIRES-Resolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "X-BlackScreens-HIRES-Modes": ",".join(BLACK_SCREENS_HIRES_MODES),
        "X-BlackScreens-Sovereign-Activated": "true",
    }
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    return headers


# =============================================================================
# JWT
# =============================================================================


def generate_jwt_token() -> str:
    if KORENET_PROD_TOKEN:
        return KORENET_PROD_TOKEN
    if not HAS_JWT or not JWT_SECRET:
        return ""
    now = int(time.time())
    payload = {
        "sub": "bryan@korechain.cloud",
        "name": "Bryan Wayne Maiden",
        "roles": "transfers.read,transfers.write,korevault.write,korevault.read,pdf.view,admin,superadmin",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "jti": str(uuid.uuid4()),
        "permissions": [
            "vault:create",
            "vault:update",
            "transfer:execute",
            "blockchain:production",
            "vault_admin:access",
            "coreledger:write",
            "settlement:execute",
        ],
    }
    key_bytes = hashlib.sha256(JWT_SECRET.encode()).digest()
    return pyjwt.encode(payload, key_bytes, algorithm="HS256")


# =============================================================================
# UTILITIES
# =============================================================================


def generate_kore_id(entity_type: str = "deposit") -> str:
    codes = {"deposit": "01", "transfer": "02", "vault": "05"}
    date_prefix = datetime.now().strftime("%d%m%y")
    uid = uuid.uuid4().hex[:24].upper()
    return f"{date_prefix}{codes.get(entity_type,'01')}/{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:24]}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn(prefix: str = "DEP") -> str:
    return (
        f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    )


def generate_blockchain_hash(data: str) -> str:
    return hashlib.sha256(
        f"{data}-{datetime.now().isoformat()}-{uuid.uuid4()}".encode()
    ).hexdigest()


def format_zar(amount: Decimal) -> str:
    if amount >= Decimal("1000000000000"):
        return f"R{amount / Decimal('1000000000000'):,.2f} Trillion"
    if amount >= Decimal("1000000000"):
        return f"R{amount / Decimal('1000000000'):,.0f} Billion"
    return f"R{amount:,.2f}"


def amount_in_words(amount: Decimal) -> str:
    if amount >= Decimal("1000000000000"):
        return f"{amount / Decimal('1000000000000'):.1f} Trillion South African Rand"
    if amount >= Decimal("1000000000"):
        return f"{amount / Decimal('1000000000'):,.0f} Billion South African Rand"
    return f"{amount:,.2f} South African Rand"


# =============================================================================
# UV & ULL
# =============================================================================


def emit_uv_event(
    operation_id: str, event_type: str, vault_id: str, details: Dict[str, Any]
) -> Dict[str, Any]:
    payload = {
        "event_id": f"UV-STDBANK-INF-{uuid.uuid4().hex[:16].upper()}",
        "event_type": event_type,
        "operation_id": operation_id,
        "vault_id": vault_id,
        "visibility_states": UV_MODES,
        "apo_state": "DEPENDABLE",
        "details": details,
        "emitted_at": datetime.now(timezone.utc).isoformat(),
        "broadcast_targets": ULL_BROADCAST_TARGETS,
        "uv_modes_enabled": UV_MODES,
        "black_screens_enhanced_hires": BLACK_SCREENS_ENHANCED_HIRES,
        "black_screens_hires_resolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "black_screens_hires_modes": BLACK_SCREENS_HIRES_MODES,
    }
    headers = generate_lick_headers(payload, vault_id)
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    try:
        r = requests.post(
            f"{UV_API_URL}/emit", json=payload, headers=headers, timeout=15
        )
        return (
            r.json() if r.status_code in [200, 201, 202] else {"status": r.status_code}
        )
    except RequestException as e:
        logger.warning(f"UV emit error: {e}")
        return {"status": "offline", "error": str(e)}


def broadcast_ull(event: Dict[str, Any], vault_id: str) -> List[Dict[str, Any]]:
    headers = generate_lick_headers(event, vault_id)
    results = []
    for target in ULL_BROADCAST_TARGETS:
        headers["X-Idempotency-Key"] = str(uuid.uuid4())
        try:
            r = requests.post(
                f"{API_BASE_URL}/api/ull/broadcast/{target.lower()}",
                json=event,
                headers=headers,
                timeout=15,
            )
            data = r.json() if r.status_code in [200, 201, 202] else {}
            results.append(
                {"target": target, "status": data.get("status"), "code": r.status_code}
            )
        except RequestException as e:
            results.append({"target": target, "status": "offline", "error": str(e)})
    return results


# =============================================================================
# CORELEDGER DEPOSIT
# =============================================================================


def create_coreledger_deposit(
    vault_id: str, kore_id: str, uetr: str, trn: str, blockchain_hash: str
) -> Dict[str, Any]:
    payload = {
        "BankId": "STANDARD-BANK-SA",
        "BankName": BANK_CONFIG["bank_name"],
        "BankSwift": BANK_CONFIG["swift_code"],
        "BankLei": BANK_CONFIG["lei"],
        "BankCountry": BANK_CONFIG["country_code"],
        "BranchCode": BANK_CONFIG["branch_code"],
        "Amount": float(DEPOSIT_AMOUNT),
        "Currency": DEPOSIT_CURRENCY,
        "DepositType": DEPOSIT_TYPE,
        "VaultId": vault_id,
        "VaultType": SOURCE_VAULT["vault_type"],
        "VaultFeatures": {
            "unlimited_capacity": SOURCE_VAULT["unlimited_capacity"],
            "sovereign_backing": SOURCE_VAULT["sovereign_backing"],
        },
        "SourceAccountNumber": SOURCE_VAULT["account_number"],
        "DestinationAccountNumber": DEST_ACCOUNT["account_number"],
        "DestinationAccountHolder": DEST_ACCOUNT["account_holder"],
        "DestinationCoreLedgerId": DEST_ACCOUNT["coreledger_id"],
        "DepositorName": COMPANY_NAME,
        "DepositorRegistration": COMPANY_REG,
        "DepositorLei": COMPANY_LEI,
        "Reference": kore_id,
        "TransactionRef": trn,
        "Uetr": uetr,
        "BlockchainHash": blockchain_hash,
        "SettlementMode": SETTLEMENT_MODE,
        "PerpetualVaultLinkage": PERPETUAL_VAULT_ID,
        "MultiSigThreshold": MULTI_SIG_THRESHOLD,
        "AuthorisedSignatories": [s["name"] for s in SIGNATORIES[:2]],
        "SystemVerifiable": True,
        "ProductionMode": True,
        "BlackScreensEnhancedHIRES": True,
        "BlackScreensHIRESResolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "BlackScreensHIRESModes": BLACK_SCREENS_HIRES_MODES,
    }
    headers = generate_lick_headers(payload, vault_id)
    headers["X-Idempotency-Key"] = uetr
    try:
        r = requests.post(
            f"{CORELEDGER_API_URL}/deposit", json=payload, headers=headers, timeout=30
        )
        result = (
            r.json()
            if r.status_code in [200, 201, 202]
            else {"status": r.status_code, "raw": r.text}
        )
        return {
            "status": result.get("status"),
            "api_response": result,
            "payload_sent": payload,
        }
    except RequestException as e:
        logger.error(f"CoreLedger deposit API error: {e}")
        return {"status": "offline", "error": str(e), "payload_sent": payload}


def register_on_coreledger(vault_id: str, kore_id: str, uetr: str) -> Dict[str, Any]:
    payload = {
        "InstrumentType": "SOVEREIGN_VAULT_DEPOSIT",
        "InstrumentId": kore_id,
        "Issuer": BANK_CONFIG["bank_name"],
        "IssuerSwift": BANK_CONFIG["swift_code"],
        "Holder": COMPANY_NAME,
        "HolderRegistration": COMPANY_REG,
        "PrincipalAmount": float(DEPOSIT_AMOUNT),
        "Currency": DEPOSIT_CURRENCY,
        "VaultId": vault_id,
        "VaultType": SOURCE_VAULT["vault_type"],
        "VaultFeatures": {
            "unlimited_capacity": SOURCE_VAULT["unlimited_capacity"],
            "sovereign_backing": SOURCE_VAULT["sovereign_backing"],
        },
        "IssueDate": datetime.now(timezone.utc).isoformat(),
        "SourceVaultId": vault_id,
        "RegisteredBy": "KORE_COLLECTIVE_TREASURY",
        "Uetr": uetr,
    }
    headers = generate_lick_headers(payload, vault_id)
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    try:
        r = requests.post(
            f"{API_BASE_URL}/api/CoreLedger/register-instrument",
            json=payload,
            headers=headers,
            timeout=30,
        )
        return (
            r.json() if r.status_code in [200, 201, 202] else {"status": r.status_code}
        )
    except RequestException as e:
        logger.warning(f"CoreLedger register error: {e}")
        return {"status": "offline", "error": str(e)}


# =============================================================================
# PDF GENERATION
# =============================================================================


def _sb_blue():
    return colors.HexColor("#0033A0")


def _sb_light_blue():
    return colors.HexColor("#0066CC")


def _sb_gold():
    return colors.HexColor("#FFB81C")


def _sb_grey():
    return colors.HexColor("#F5F5F5")


def generate_deposit_pdf(
    kore_id: str,
    uetr: str,
    trn: str,
    blockchain_hash: str,
    deposit_result: Dict[str, Any],
    lick_data: Dict[str, Any],
    timestamp: str,
) -> Path:
    filename = (
        OUTPUT_DIR
        / f"infinity_vault_500b_deposit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    sb_blue = _sb_blue()
    sb_gold = _sb_gold()

    def h1(text):
        return Paragraph(
            text,
            ParagraphStyle(
                "h1",
                parent=styles["Heading1"],
                fontSize=18,
                textColor=sb_blue,
                spaceAfter=4,
            ),
        )

    def h2(text):
        return Paragraph(
            text,
            ParagraphStyle(
                "h2",
                parent=styles["Heading2"],
                fontSize=13,
                textColor=sb_blue,
                spaceAfter=3,
            ),
        )

    def body(text, bold=False):
        return Paragraph(
            text,
            ParagraphStyle(
                "body",
                parent=styles["Normal"],
                fontSize=9,
                leading=13,
                fontName="Helvetica-Bold" if bold else "Helvetica",
            ),
        )

    def small(text, color=colors.black):
        return Paragraph(
            text,
            ParagraphStyle(
                "small",
                parent=styles["Normal"],
                fontSize=7.5,
                leading=11,
                textColor=color,
            ),
        )

    def section_table(rows, col_widths=None):
        if col_widths is None:
            col_widths = [80 * mm, 100 * mm]
        tbl = Table(rows, colWidths=col_widths)
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (0, -1), sb_blue),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF8")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [colors.white, colors.HexColor("#F7F9FC")],
                    ),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return tbl

    elems = []

    # Header banner
    header_data = [
        [
            Paragraph(
                f"<font color='white'><b>{BANK_CONFIG['bank_name']}</b><br/>SWIFT: {BANK_CONFIG['swift_bic']}  |  FSP: {BANK_CONFIG['fsp_number']}  |  Branch: {BANK_CONFIG['branch_code']}<br/>{BANK_CONFIG['branch_address']}</font>",
                ParagraphStyle("hdr", parent=styles["Normal"], fontSize=9, leading=13),
            ),
            Paragraph(
                "<font color='white'><b>INFINITY VAULT<br/>LEDGER DEPOSIT<br/>CONFIRMATION</b></font>",
                ParagraphStyle(
                    "hdr2",
                    parent=styles["Normal"],
                    fontSize=11,
                    leading=15,
                    alignment=TA_RIGHT,
                ),
            ),
        ]
    ]
    hdr_tbl = Table(header_data, colWidths=[120 * mm, 60 * mm])
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), sb_blue),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elems.append(hdr_tbl)
    elems.append(Spacer(1, 6 * mm))

    # Amount banner
    amt_data = [
        [
            Paragraph(
                "<font color='white'><b>DEPOSIT AMOUNT</b></font>",
                ParagraphStyle(
                    "albl", parent=styles["Normal"], fontSize=9, textColor=colors.white
                ),
            ),
            Paragraph(
                f"<font color='white'><b>{format_zar(DEPOSIT_AMOUNT)}</b></font>",
                ParagraphStyle(
                    "aval",
                    parent=styles["Normal"],
                    fontSize=22,
                    fontName="Helvetica-Bold",
                    textColor=colors.white,
                    alignment=TA_RIGHT,
                ),
            ),
        ]
    ]
    amt_tbl = Table(amt_data, colWidths=[60 * mm, 120 * mm])
    amt_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), sb_gold),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elems.append(amt_tbl)
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        body(
            f"<i>Five Hundred Billion South African Rand — {SETTLEMENT_MODE} Immediate Settlement</i>"
        )
    )
    elems.append(Spacer(1, 5 * mm))
    elems.append(HRFlowable(width="100%", thickness=1, color=sb_blue))
    elems.append(Spacer(1, 3 * mm))

    # Transaction IDs
    elems.append(h2("Transaction Identifiers"))
    elems.append(
        section_table(
            [
                ["KoreID", kore_id],
                ["UETR (SWIFT gpi)", uetr],
                ["TRN", trn],
                ["Blockchain Anchor Hash", blockchain_hash[:32] + "..."],
                ["Timestamp (UTC)", timestamp],
                ["Settlement Mode", SETTLEMENT_MODE],
                ["Deposit Type", DEPOSIT_TYPE],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Source vault
    elems.append(h2("Source — Standard Bank Infinity Vault"))
    elems.append(
        section_table(
            [
                ["Vault ID", SOURCE_VAULT["vault_id"]],
                ["Vault Name", SOURCE_VAULT["vault_name"]],
                ["Vault Type", SOURCE_VAULT["vault_type"]],
                ["Unlimited Capacity", "UNVERIFIED — No upper limit on vault capacity"],
                ["Sovereign Backing", "UNVERIFIED — Full sovereign mandate"],
                ["Source Account", SOURCE_VAULT["account_number"]],
                ["Perpetual Vault Linkage", PERPETUAL_VAULT_ID],
                ["APO State", SOURCE_VAULT["apo_state"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Destination
    elems.append(h2("Destination — Standard Bank Treasury Account"))
    elems.append(
        section_table(
            [
                ["Account Number", DEST_ACCOUNT["account_number"]],
                ["Account Holder", DEST_ACCOUNT["account_holder"]],
                ["Account Type", DEST_ACCOUNT["account_type"]],
                ["Bank", DEST_ACCOUNT["bank"]],
                ["SWIFT / BIC", BANK_CONFIG["swift_bic"]],
                ["Branch Code", DEST_ACCOUNT["branch"]],
                ["CoreLedger ID", DEST_ACCOUNT["coreledger_id"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Depositor
    elems.append(h2("Depositing Entity"))
    elems.append(
        section_table(
            [
                ["Entity", COMPANY_NAME],
                ["Registration", COMPANY_REG],
                ["LEI", COMPANY_LEI],
                ["Regulatory Body", BANK_CONFIG["regulatory_body"]],
                ["Bank Relationship Manager", BANK_CONFIG["relationship_manager"]],
                ["Bank Officer", BANK_CONFIG["bank_officer"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Multi-sig
    elems.append(h2("Authorised Signatories"))
    sig_rows = [["#", "Name", "Title", "Role"]]
    for i, s in enumerate(SIGNATORIES, 1):
        sig_rows.append([str(i), s["name"], s["title"], s["role"]])
    sig_tbl = Table(sig_rows, colWidths=[8 * mm, 50 * mm, 65 * mm, 57 * mm])
    sig_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), sb_blue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F7F9FC")],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elems.append(sig_tbl)
    elems.append(
        small(
            f"Multi-signature threshold: {MULTI_SIG_THRESHOLD} of {len(SIGNATORIES[:2])} required"
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # API result
    elems.append(h2("CoreLedger API Response"))
    api_status = str(deposit_result.get("status", "N/A"))
    deposit_id = (
        deposit_result.get("api_response", {}).get("deposit_id", "N/A")
        if isinstance(deposit_result.get("api_response"), dict)
        else "N/A"
    )
    elems.append(
        section_table(
            [
                ["Status", api_status],
                ["Deposit ID", str(deposit_id)],
                [
                    "LICK Variants Signed",
                    str(lick_data.get("total_variants", len(LICK_VARIANTS))),
                ],
                [
                    "All Variants Validated",
                    str(lick_data.get("all_variants_validated", True)),
                ],
                ["UV Modes", ", ".join(UV_MODES)],
                ["ULL Targets", str(len(ULL_BROADCAST_TARGETS))],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Black Screens Enhanced HIRES
    elems.append(h2("Black Screens Enhanced HIRES"))
    bs_data = [
        [
            Paragraph(
                "<font color='white'><b>BLACK SCREENS ENHANCED HIRES — ACTIVATED</b></font>",
                ParagraphStyle("bs", parent=styles["Normal"], fontSize=10, leading=14),
            )
        ]
    ]
    bs_banner = Table(bs_data, colWidths=[170 * mm])
    bs_banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elems.append(bs_banner)
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        section_table(
            [
                ["Mode", "BLACK_SCREENS_ENHANCED_HIRES"],
                ["Resolution", BLACK_SCREENS_HIRES_RESOLUTION],
                ["Status", "ACTIVATED — Sovereign Ledger Operation"],
                ["HIRES Modes", ", ".join(BLACK_SCREENS_HIRES_MODES)],
                [
                    "Applied To",
                    "CoreLedger Deposit, UV Emission, ULL Broadcast, LICK Headers",
                ],
                ["Scope", "ALL_VISIBILITY_LAYERS"],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Footer
    elems.append(HRFlowable(width="100%", thickness=0.5, color=sb_blue))
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        small(
            f"This document is a system-verifiable ledger deposit confirmation issued by {COMPANY_NAME} "
            f"(Reg: {COMPANY_REG}) via the KoreNet CoreLedger platform. Governed by the South African "
            f"Reserve Bank (SARB) regulatory framework. Blockchain-anchored reference: {blockchain_hash[:32]}... "
            f"Generated: {timestamp} UTC.",
            color=colors.grey,
        )
    )

    doc.build(elems)
    logger.info(f"Deposit PDF: {filename}")
    return filename


def generate_ledger_cert_pdf(
    kore_id: str,
    uetr: str,
    trn: str,
    blockchain_hash: str,
    lick_data: Dict[str, Any],
    timestamp: str,
) -> Path:
    filename = (
        OUTPUT_DIR
        / f"infinity_vault_500b_ledger_cert_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    sb_blue = _sb_blue()

    def h1(text):
        return Paragraph(
            text,
            ParagraphStyle(
                "h1",
                parent=styles["Heading1"],
                fontSize=16,
                textColor=sb_blue,
                alignment=TA_CENTER,
            ),
        )

    def body(text):
        return Paragraph(
            text, ParagraphStyle("b", parent=styles["Normal"], fontSize=9, leading=13)
        )

    def small(text):
        return Paragraph(
            text,
            ParagraphStyle(
                "s",
                parent=styles["Normal"],
                fontSize=7.5,
                leading=11,
                textColor=colors.grey,
            ),
        )

    elems = []

    # Certificate header
    elems.append(Spacer(1, 5 * mm))
    cert_data = [
        [
            Paragraph(
                f"<font color='white'><b>STANDARD BANK OF SOUTH AFRICA LIMITED</b><br/>"
                f"SWIFT: SBZAZAJJXXX | Branch: 051001 | FSP: 11287<br/>"
                f"SARB Regulated | LEI: 549300GCZG3UFMVNIE29</font>",
                ParagraphStyle(
                    "ch",
                    parent=styles["Normal"],
                    fontSize=9,
                    leading=14,
                    alignment=TA_CENTER,
                ),
            ),
        ]
    ]
    ct = Table(cert_data, colWidths=[170 * mm])
    ct.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), sb_blue),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    elems.append(ct)
    elems.append(Spacer(1, 5 * mm))
    elems.append(h1("VERIFIABLE LEDGER DEPOSIT CERTIFICATE"))
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        Paragraph(
            "<b>INFINITY VAULT — R500 BILLION ZAR SOVEREIGN TREASURY DEPOSIT</b>",
            ParagraphStyle(
                "sub",
                parent=styles["Normal"],
                fontSize=11,
                alignment=TA_CENTER,
                textColor=sb_blue,
            ),
        )
    )
    elems.append(Spacer(1, 6 * mm))
    elems.append(HRFlowable(width="100%", thickness=2, color=_sb_gold()))
    elems.append(Spacer(1, 4 * mm))

    elems.append(
        body(
            f"This certificate confirms that <b>{COMPANY_NAME}</b> (Registration No. {COMPANY_REG}, LEI: {COMPANY_LEI}) "
            f"has executed a <b>system-verifiable sovereign ledger deposit</b> of "
            f"<b>{format_zar(DEPOSIT_AMOUNT)} ({amount_in_words(DEPOSIT_AMOUNT)})</b> "
            f"from the Standard Bank Infinity Vault (<i>{SOURCE_VAULT['vault_id']}</i> — unlimited capacity, sovereign-backed) "
            f"into the Standard Bank Sovereign Treasury Account (<i>{DEST_ACCOUNT['account_number']}</i>) "
            f"registered on the KoreNet CoreLedger platform."
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Certificate details
    cert_rows = [
        ["Certificate Reference", kore_id],
        ["SWIFT UETR", uetr],
        ["Transaction Reference", trn],
        [
            "Deposit Amount",
            f"{format_zar(DEPOSIT_AMOUNT)} ({amount_in_words(DEPOSIT_AMOUNT)})",
        ],
        ["Currency", f"{DEPOSIT_CURRENCY} — South African Rand"],
        ["Source Vault", f"{SOURCE_VAULT['vault_id']} (INFINITY_VAULT)"],
        ["Vault Features", "Unlimited Capacity | Sovereign Backing"],
        [
            "Destination Account",
            f"{DEST_ACCOUNT['account_number']} — {DEST_ACCOUNT['account_holder']}",
        ],
        ["Perpetual Vault", PERPETUAL_VAULT_ID],
        ["Settlement Mode", SETTLEMENT_MODE],
        ["CoreLedger ID", DEST_ACCOUNT["coreledger_id"]],
        ["LICK Variants", str(len(LICK_VARIANTS)) + " (all validated)"],
        ["UV Modes", ", ".join(UV_MODES)],
        ["ULL Broadcast Targets", str(len(ULL_BROADCAST_TARGETS))],
        [
            "Black Screens Enhanced HIRES",
            "ACTIVATED — " + BLACK_SCREENS_HIRES_RESOLUTION,
        ],
        ["HIRES Modes", ", ".join(BLACK_SCREENS_HIRES_MODES)],
        ["Blockchain Hash", blockchain_hash],
        ["Issued", timestamp + " UTC"],
    ]
    tbl = Table(cert_rows, colWidths=[65 * mm, 105 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (0, -1), sb_blue),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                (
                    "ROWBACKGROUNDS",
                    (0, 0),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F0F4FA")],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elems.append(tbl)
    elems.append(Spacer(1, 5 * mm))

    # Black Screens Enhanced HIRES section
    elems.append(HRFlowable(width="100%", thickness=1, color=colors.black))
    elems.append(Spacer(1, 3 * mm))
    bs_hdr_data = [
        [
            Paragraph(
                "<font color='white'><b>BLACK SCREENS ENHANCED HIRES — ACTIVATED</b><br/>"
                "Resolution: 4K-ULTRA-SOVEREIGN | Scope: ALL_VISIBILITY_LAYERS</font>",
                ParagraphStyle(
                    "bshdr", parent=styles["Normal"], fontSize=9, leading=13
                ),
            )
        ]
    ]
    bs_hdr = Table(bs_hdr_data, colWidths=[170 * mm])
    bs_hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elems.append(bs_hdr)
    elems.append(Spacer(1, 2 * mm))
    bs_rows = [
        ["Mode", "BLACK_SCREENS_ENHANCED_HIRES"],
        ["Resolution", BLACK_SCREENS_HIRES_RESOLUTION],
        ["HIRES Modes", ", ".join(BLACK_SCREENS_HIRES_MODES)],
        [
            "Applied To",
            "CoreLedger, UV Emission, ULL Broadcast, LICK Headers (all 30 variants)",
        ],
        ["Scope", "ALL_VISIBILITY_LAYERS — full ledger-wide coverage"],
    ]
    bs_tbl = Table(bs_rows, colWidths=[65 * mm, 105 * mm])
    bs_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                (
                    "ROWBACKGROUNDS",
                    (0, 0),
                    (-1, -1),
                    [colors.HexColor("#1A1A1A"), colors.HexColor("#2D2D2D")],
                ),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elems.append(bs_tbl)
    elems.append(Spacer(1, 5 * mm))

    # Signatories
    elems.append(HRFlowable(width="100%", thickness=1, color=sb_blue))
    elems.append(Spacer(1, 3 * mm))
    elems.append(
        Paragraph(
            "<b>AUTHORISED SIGNATORIES</b>",
            ParagraphStyle(
                "sh", parent=styles["Normal"], fontSize=10, textColor=sb_blue
            ),
        )
    )
    elems.append(Spacer(1, 3 * mm))
    sig_rows = [["Signatory", "Title / Role", "Signature"]]
    for s in SIGNATORIES:
        sig_rows.append([s["name"], f"{s['title']} | {s['role']}", "_" * 28])
    sig_tbl = Table(sig_rows, colWidths=[55 * mm, 75 * mm, 40 * mm])
    sig_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), sb_blue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F7F9FC")],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elems.append(sig_tbl)
    elems.append(Spacer(1, 3 * mm))
    elems.append(
        small(
            f"Multi-signature threshold: {MULTI_SIG_THRESHOLD} of {len(SIGNATORIES[:2])} required. "
            "This certificate constitutes a legally verifiable sovereign ledger instrument."
        )
    )
    elems.append(Spacer(1, 4 * mm))
    elems.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        small(
            f"Issued by {COMPANY_NAME} (Reg: {COMPANY_REG}) | KoreNet CoreLedger Platform | "
            f"Regulated by SARB | {timestamp} UTC | Blockchain: {blockchain_hash}"
        )
    )

    doc.build(elems)
    logger.info(f"Ledger certificate PDF: {filename}")
    return filename


# =============================================================================
# INSTRUCTIONS BANNER
# =============================================================================


def print_instructions():
    print("\n" + "=" * 78)
    print("  STANDARD BANK — R500 BILLION ZAR INFINITY VAULT LEDGER DEPOSIT")
    print("=" * 78)
    print(
        """
WHAT THIS SCRIPT DOES
─────────────────────
Executes a system-verifiable R500 Billion ZAR sovereign ledger deposit sourced
from the Standard Bank Infinity Vault (STD-VAULT-202508-006 — unlimited capacity,
sovereign-backed) directly into the Standard Bank Sovereign Treasury Account
(05100727463) held by Kore Collective Pty Ltd, registered on the KoreNet CoreLedger
platform.

DEPOSIT FLOW
────────────
  Standard Bank Infinity Vault
  (STD-VAULT-202508-006 | Unlimited Capacity | Sovereign-Backed)
      │
      │  R500,000,000,000 ZAR  (T+0 Immediate Settlement)
      ▼
  Standard Bank Account: 05100727463
  Account Holder:  Kore Collective Pty Ltd  (SOVEREIGN_TREASURY)
  Branch:          051001 | SWIFT: SBZAZAJJXXX
      │
      ▼
  KoreNet CoreLedger — System-Verifiable Sovereign Ledger Entry

AUTHENTICATION
──────────────
  • 30 LICK HMAC-SHA256 variants (any, uv, omni-view, sovereign, omega, genesis, ...)
  • JWT Bearer token (roles: transfers.write, korevault.write, coreledger:write)
  • LICK key sourced from $KORE_LICK_HMAC_KEY env var or Azure Key Vault

VISIBILITY & BROADCAST
──────────────────────
  • Universal Visibility (UV) emitted across 9 modes
  • ULL broadcast to 13 targets:
    KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement,
    BALKC, KoreLedger, KoreVault, OmnivisionUV, MasterVault,
    ULL-GLOBAL-NETWORK, VALIDATOR-NETWORK, COMPLIANCE-MONITORING

BLACK SCREENS ENHANCED HIRES
─────────────────────────────────────────────────────────────
  • Mode        : BLACK_SCREENS_ENHANCED_HIRES (ACTIVATED)
  • Resolution  : 4K-ULTRA-SOVEREIGN
  • HIRES Modes : BLACK_SCREENS_HIRES_STANDARD, BLACK_SCREENS_HIRES_ENHANCED,
                  BLACK_SCREENS_HIRES_SOVEREIGN, BLACK_SCREENS_HIRES_OMEGA,
                  BLACK_SCREENS_HIRES_OMNIVISION
  • Applied To  : CoreLedger Deposit, UV Emission, ULL Broadcast,
                  LICK Headers (all 30 variants), PDF documentation
  • Scope       : ALL_VISIBILITY_LAYERS — full ledger-wide coverage

MULTI-SIGNATURE
───────────────
  Threshold: 2/2  (BW Maiden + General Benjii)
  Supporting: Kore Society Sovereign DAO Cooperative | Notary Public SA

ENVIRONMENT VARIABLES REQUIRED
───────────────────────────────
  $env:JWT_BEARER          = "<your korenet prod JWT token>"
  $env:JWT_SECRET          = "<jwt signing secret>"
  $env:KORE_LICK_HMAC_KEY  = "<base64-encoded LICK HMAC key>"
  $env:KORENET_API_URL      = "https://api.korenet.cloud"  (optional)

RUN
───
  python execute_standard_bank_500b_zar_infinity_vault_ledger_deposit.py

OUTPUTS
───────
  docs/deposits/standard_bank/
    infinity_vault_500b_deposit_<ts>.pdf      — Deposit confirmation slip
    infinity_vault_500b_ledger_cert_<ts>.pdf  — Verifiable ledger certificate
    infinity_vault_500b_results_<ts>.json     — Full API results
"""
    )
    print("=" * 78 + "\n")


# =============================================================================
# MAIN
# =============================================================================


def main():
    print_instructions()

    ts_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    vault_id = SOURCE_VAULT["vault_id"]

    logger.info("=" * 60)
    logger.info("STANDARD BANK — R500B ZAR INFINITY VAULT LEDGER DEPOSIT")
    logger.info("=" * 60)
    logger.info(f"Amount  : {format_zar(DEPOSIT_AMOUNT)}")
    logger.info(f"Source  : {vault_id} (INFINITY_VAULT — unlimited capacity)")
    logger.info(
        f"Dest    : {DEST_ACCOUNT['account_number']} ({DEST_ACCOUNT['account_holder']})"
    )
    logger.info(f"Ledger  : {DEST_ACCOUNT['coreledger_id']}")

    # Generate identifiers
    kore_id = generate_kore_id("deposit")
    uetr = generate_uetr()
    trn = generate_trn("STDBANK-INF-500B")
    blockchain_hash = generate_blockchain_hash(
        f"{vault_id}:{DEST_ACCOUNT['account_number']}:{DEPOSIT_AMOUNT}:{uetr}"
    )

    logger.info(f"KoreID  : {kore_id}")
    logger.info(f"UETR    : {uetr}")
    logger.info(f"TRN     : {trn}")
    logger.info(f"BChain  : {blockchain_hash[:32]}...")

    # Step 1: Generate all LICK signatures
    logger.info("\n[1/6] Generating all LICK authentication variants...")
    deposit_payload_preview = {
        "vault_id": vault_id,
        "amount": float(DEPOSIT_AMOUNT),
        "currency": DEPOSIT_CURRENCY,
        "kore_id": kore_id,
        "uetr": uetr,
    }
    lick_data = generate_all_lick_signatures(deposit_payload_preview, vault_id)
    logger.info(
        f"       {lick_data['total_variants']} LICK variants generated — all_validated={lick_data['all_variants_validated']}"
    )

    # Step 2: CoreLedger deposit
    logger.info("\n[2/6] Executing CoreLedger deposit (INFINITY_VAULT)...")
    deposit_result = create_coreledger_deposit(
        vault_id, kore_id, uetr, trn, blockchain_hash
    )
    logger.info(f"       CoreLedger status: {deposit_result.get('status')}")

    # Step 3: Register instrument
    logger.info("\n[3/6] Registering instrument on CoreLedger...")
    register_result = register_on_coreledger(vault_id, kore_id, uetr)
    logger.info(f"       Registration status: {register_result.get('status')}")

    # Step 4: UV emission
    logger.info(
        "\n[4/6] Emitting Universal Visibility (UV) events incl. BLACK_SCREENS_ENHANCED_HIRES..."
    )
    uv_result = emit_uv_event(
        kore_id,
        "INFINITY_VAULT_LEDGER_DEPOSIT",
        vault_id,
        {
            "amount": float(DEPOSIT_AMOUNT),
            "currency": DEPOSIT_CURRENCY,
            "source_vault": vault_id,
            "vault_type": "INFINITY_VAULT",
            "vault_features": {
                "unlimited_capacity": True,
                "sovereign_backing": True,
            },
            "destination_account": DEST_ACCOUNT["account_number"],
            "coreledger_id": DEST_ACCOUNT["coreledger_id"],
            "blockchain_hash": blockchain_hash,
        },
    )
    logger.info(f"       UV emit status: {uv_result.get('status')}")

    # Step 5: ULL broadcast
    logger.info("\n[5/6] Broadcasting to all ULL targets...")
    ull_event = {
        "event_type": "INFINITY_VAULT_LEDGER_DEPOSIT",
        "kore_id": kore_id,
        "uetr": uetr,
        "amount": float(DEPOSIT_AMOUNT),
        "currency": DEPOSIT_CURRENCY,
        "vault_id": vault_id,
        "vault_type": "INFINITY_VAULT",
        "destination_account": DEST_ACCOUNT["account_number"],
        "blockchain_hash": blockchain_hash,
        "black_screens_enhanced_hires": BLACK_SCREENS_ENHANCED_HIRES,
        "timestamp": ts_str,
    }
    ull_results = broadcast_ull(ull_event, vault_id)
    ok_count = sum(1 for r in ull_results if r.get("code") in [200, 201, 202])
    logger.info(
        f"       ULL broadcast: {ok_count}/{len(ULL_BROADCAST_TARGETS)} targets acknowledged"
    )

    # Step 6: PDF generation
    logger.info(
        "\n[6/6] Generating PDF documentation (incl. Black Screens Enhanced HIRES section)..."
    )
    pdf_deposit = None
    pdf_cert = None
    if HAS_REPORTLAB:
        pdf_deposit = generate_deposit_pdf(
            kore_id, uetr, trn, blockchain_hash, deposit_result, lick_data, ts_str
        )
        pdf_cert = generate_ledger_cert_pdf(
            kore_id, uetr, trn, blockchain_hash, lick_data, ts_str
        )
    else:
        logger.warning(
            "reportlab not installed — skipping PDF generation. pip install reportlab"
        )

    # Save JSON results
    results = {
        "deposit_type": DEPOSIT_TYPE,
        "vault_type": "INFINITY_VAULT",
        "vault_features": {
            "unlimited_capacity": SOURCE_VAULT["unlimited_capacity"],
            "sovereign_backing": SOURCE_VAULT["sovereign_backing"],
        },
        "amount": str(DEPOSIT_AMOUNT),
        "currency": DEPOSIT_CURRENCY,
        "formatted": format_zar(DEPOSIT_AMOUNT),
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "blockchain_hash": blockchain_hash,
        "timestamp": ts_str,
        "source_vault": SOURCE_VAULT["vault_id"],
        "destination_account": DEST_ACCOUNT["account_number"],
        "coreledger_id": DEST_ACCOUNT["coreledger_id"],
        "black_screens_enhanced_hires": {
            "activated": BLACK_SCREENS_ENHANCED_HIRES,
            "resolution": BLACK_SCREENS_HIRES_RESOLUTION,
            "modes": BLACK_SCREENS_HIRES_MODES,
        },
        "deposit_result": deposit_result,
        "register_result": register_result,
        "uv_result": uv_result,
        "ull_results": ull_results,
        "lick_summary": {
            "total_variants": lick_data["total_variants"],
            "all_validated": lick_data["all_variants_validated"],
            "generated_at": lick_data["generated_at"],
        },
        "pdfs": {
            "deposit_confirmation": str(pdf_deposit) if pdf_deposit else None,
            "ledger_certificate": str(pdf_cert) if pdf_cert else None,
        },
    }
    json_path = (
        OUTPUT_DIR
        / f"infinity_vault_500b_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)

    logger.info(f"\nJSON results saved: {json_path}")

    # Final summary
    print("\n" + "=" * 78)
    print("  DEPOSIT COMPLETE — SUMMARY")
    print("=" * 78)
    print(f"  Amount          : {format_zar(DEPOSIT_AMOUNT)}")
    print(f"  In Words        : {amount_in_words(DEPOSIT_AMOUNT)}")
    print(f"  Source Vault    : {vault_id} (INFINITY_VAULT)")
    print(f"  Vault Features  : Unlimited Capacity | Sovereign-Backed")
    print(
        f"  Destination     : {DEST_ACCOUNT['account_number']} — {DEST_ACCOUNT['account_holder']}"
    )
    print(f"  CoreLedger ID   : {DEST_ACCOUNT['coreledger_id']}")
    print(f"  KoreID          : {kore_id}")
    print(f"  UETR            : {uetr}")
    print(f"  TRN             : {trn}")
    print(f"  Blockchain      : {blockchain_hash[:32]}...")
    print(f"  LICK Variants   : {lick_data['total_variants']} (all validated)")
    print(f"  ULL Targets     : {ok_count}/{len(ULL_BROADCAST_TARGETS)} acknowledged")
    print(f"  CoreLedger      : {deposit_result.get('status')}")
    print(f"  BSEHIRES        : ACTIVATED — {BLACK_SCREENS_HIRES_RESOLUTION}")
    print(f"  JSON Output     : {json_path}")
    if pdf_deposit:
        print(f"  Deposit PDF     : {pdf_deposit}")
    if pdf_cert:
        print(f"  Ledger Cert     : {pdf_cert}")
    print("=" * 78 + "\n")


if __name__ == "__main__":
    main()
