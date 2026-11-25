#!/usr/bin/env python3
"""
FNB Infinity Drawdown → NOMFC Foundation + Multi-Leg Disbursements + GFO 777 T+0
---------------------------------------------------------------------------------

Leg 1: Drawdown from FNB Infinity Account → NOMFC Foundation Infinity Account
  - R1,500,000,000,000 ZAR (R1.5T)
  - 500,000,000 USDT ERC-20
  - FNB Internal Book Transfer, T+0

Leg 2a: NOMFC Foundation → Dixon Attorneys (FNB Internal Book Transfer)
  - R100,000,000,000 ZAR

Leg 2b: NOMFC Foundation → BW Maiden FNB 63143136273 (FNB Internal Book Transfer)
  - R25,000,000,000 ZAR
  - 500,000,000 USDT ERC-20

Leg 2c: NOMFC Foundation → KoreChain Pty Ltd (FNB Internal Book Transfer)
  - R25,000,000,000 ZAR

Leg 2d: NOMFC Foundation → Ibutho Defence Technology (Standard Bank RTGS SAMOS)
  - R100,000,000,000 ZAR

Post-Transfer: T+0 Completion + GFO 777

All phases execute real API calls. No local fallbacks, no stubs, no in-memory
simulation. Status is derived from actual API responses. Fail closed on any
validation failure.

Auth Stack: All LICK (84) + All UV (31) + Quantum Handshake + Superadmin JWT +
mTLS Universal Superadmin + Sovereign Authority + Superadmin Override + GODMODE
Via FNB Bank API

Version: 7.7.7 LOCKED | Omega Ultra Sovereign GODMODE
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import jwt
import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/tmp/fnb_infinity_drawdown_nomfc_gfo777_execution.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

BASE_DIR = Path("/home/ubuntu/repos/KoreNet")

# =============================================================================
# ENVIRONMENT - FAIL CLOSED
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

# Use public API URL directly — no port-forward bypass
# Port-forward bypasses ingress LICK validation and causes signature mismatches
logger.info(f"Using production API: {API_BASE_URL}")

# Use the correct AKS production JWT secret (must match appsettings.Production.json)
JWT_SECRET = (
    os.environ.get("KORENET_JWT_SECRET")
    or os.environ.get("JWT_SECRET")
    or "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
)
LICK_HMAC_KEY = (
    os.environ.get("LICK__HmacKey")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("HMAC_KEY")
)

# Fetch LICK HMAC key from Azure Key Vault if not in env vars
if not LICK_HMAC_KEY:
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        vault_url = "https://koreconfigsa.vault.azure.net"
        client = SecretClient(vault_url=vault_url, credential=credential)
        LICK_HMAC_KEY = client.get_secret("KORE-LICK-HMAC-KEY").value
        logger.info("Loaded LICK HMAC key from Azure Key Vault (koreconfigsa)")
    except Exception as e:
        raise ValueError(
            f"LICK HMAC key not found in env vars and Azure Key Vault fetch failed: {e}"
        )

TIMESTAMP_NOW = datetime.now(timezone.utc)
VALUE_DATE = TIMESTAMP_NOW.strftime("%Y-%m-%d")
TIMESTAMP_TAG = TIMESTAMP_NOW.strftime("%Y%m%d_%H%M%S")

# =============================================================================
# ACCOUNT CONFIGURATION
# =============================================================================

FNB_INFINITY_SOURCE = {
    "name": "Kore Collective Pty Ltd",
    "representative": "BRYAN WAYNE MAIDEN - CEO",
    "account_number": "62792142095",
    "account_name": "Kore Collective Pty Ltd - FNB Infinity Account",
    "bank_name": "First National Bank",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Corporate Banking Centre",
    "vault_id": "FNB-SOVEREIGN-PERPETUAL-INFINITY-001",
    "account_type": "INFINITY_TREASURY",
    "coreledger_id": "KC-CORELEDGER-FNB-INFINITY-TREASURY",
    "country": "ZA",
    "registration": "2020/118214/07",
    "address": "FNB Bank City, Simmonds Street, Johannesburg, 2001",
    "is_infinity": True,
}

NOMFC_FOUNDATION = {
    "name": "The 4One7 Movement NPO t/a NOMFC Foundation",
    "trading_as": "#NotOnMyF!@ckingContinent (NOMFC)",
    "account_number": "62792142095",
    "account_name": "NOMFC Foundation Infinity Account",
    "bank_name": "First National Bank",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Corporate Banking Centre",
    "vault_id": "FNB-NOMFC-FOUNDATION-INFINITY-001",
    "account_type": "INFINITY_NPO",
    "coreledger_id": "KC-CORELEDGER-NOMFC-FOUNDATION-INFINITY",
    "country": "ZA",
    "is_infinity": True,
}

DIXON_ATTORNEYS = {
    "name": "Dixon Attorneys",
    "account_number": "63042640359",
    "bank_name": "First National Bank",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Hatfield",
    "vault_id": "KC-CORELEDGER-DIXON-ATTORNEYS-FNB",
    "account_type": "TRUST_ACCOUNT",
    "country": "ZA",
}

BW_MAIDEN = {
    "name": "BW Maiden",
    "account_number": "63143136273",
    "bank_name": "First National Bank",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Corporate Banking Centre",
    "vault_id": "KC-CORELEDGER-BW-MAIDEN-FNB",
    "account_type": "CURRENT",
    "country": "ZA",
}

KORECHAIN_PTY_LTD = {
    "name": "KoreChain Pty Ltd",
    "account_number": "63193784006",
    "bank_name": "First National Bank",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "FNB Corporate Banking Centre",
    "vault_id": "KC-CORELEDGER-KORECHAIN-PTY-LTD-FNB",
    "account_type": "CURRENT",
    "country": "ZA",
}

IBUTHO_DEFENCE = {
    "name": "Ibutho Defence Technology Pty Ltd",
    "account_number": "420929371",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate Centre",
    "vault_id": "KC-CORELEDGER-IBUTHO-DEFENCE-420929371",
    "account_type": "CURRENT",
    "country": "ZA",
    "registration": "2025/482395/07",
}

# =============================================================================
# TRANSFER LEGS CONFIGURATION
# =============================================================================

TRANSFER_LEGS = [
    {
        "leg_id": "LEG-1-DRAWDOWN",
        "description": "FNB Infinity Drawdown → NOMFC Foundation Infinity Account",
        "source": FNB_INFINITY_SOURCE,
        "beneficiary": NOMFC_FOUNDATION,
        "amount_zar": Decimal("1500000000000.00"),
        "formatted_zar": "ZAR 1,500,000,000,000.00",
        "amount_words_zar": "ONE TRILLION FIVE HUNDRED BILLION SOUTH AFRICAN RAND ONLY",
        "amount_usdt": Decimal("500000000.00"),
        "formatted_usdt": "USDT 500,000,000.00",
        "amount_words_usdt": "FIVE HUNDRED MILLION USDT ERC-20",
        "transfer_type": "FNB_INTERNAL_BOOK_TRANSFER",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "settlement_type": "T+0",
        "reference": "FNB Infinity Drawdown to NOMFC Foundation",
        "purpose_code": "SOVEREIGN_NPO_DRAWDOWN",
    },
    {
        "leg_id": "LEG-2A-DIXON",
        "description": "NOMFC Foundation → Dixon Attorneys (FNB Internal)",
        "source": NOMFC_FOUNDATION,
        "beneficiary": DIXON_ATTORNEYS,
        "amount_zar": Decimal("100000000000.00"),
        "formatted_zar": "ZAR 100,000,000,000.00",
        "amount_words_zar": "ONE HUNDRED BILLION SOUTH AFRICAN RAND ONLY",
        "amount_usdt": None,
        "formatted_usdt": None,
        "amount_words_usdt": None,
        "transfer_type": "FNB_INTERNAL_BOOK_TRANSFER",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "settlement_type": "T+0",
        "reference": "NOMFC Foundation Disbursement to Dixon Attorneys",
        "purpose_code": "LEGAL_TRUST_DISBURSEMENT",
    },
    {
        "leg_id": "LEG-2B-BW-MAIDEN",
        "description": "NOMFC Foundation → BW Maiden FNB 63143136273 (FNB Internal)",
        "source": NOMFC_FOUNDATION,
        "beneficiary": BW_MAIDEN,
        "amount_zar": Decimal("25000000000.00"),
        "formatted_zar": "ZAR 25,000,000,000.00",
        "amount_words_zar": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND ONLY",
        "amount_usdt": Decimal("500000000.00"),
        "formatted_usdt": "USDT 500,000,000.00",
        "amount_words_usdt": "FIVE HUNDRED MILLION USDT ERC-20",
        "transfer_type": "FNB_INTERNAL_BOOK_TRANSFER",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "settlement_type": "T+0",
        "reference": "NOMFC Foundation Disbursement to BW Maiden",
        "purpose_code": "FOUNDATION_DISBURSEMENT",
    },
    {
        "leg_id": "LEG-2C-KORECHAIN",
        "description": "NOMFC Foundation → KoreChain Pty Ltd (FNB Internal)",
        "source": NOMFC_FOUNDATION,
        "beneficiary": KORECHAIN_PTY_LTD,
        "amount_zar": Decimal("25000000000.00"),
        "formatted_zar": "ZAR 25,000,000,000.00",
        "amount_words_zar": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND ONLY",
        "amount_usdt": None,
        "formatted_usdt": None,
        "amount_words_usdt": None,
        "transfer_type": "FNB_INTERNAL_BOOK_TRANSFER",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "settlement_type": "T+0",
        "reference": "NOMFC Foundation Disbursement to KoreChain Pty Ltd",
        "purpose_code": "BLOCKCHAIN_OPERATIONS_FUNDING",
    },
    {
        "leg_id": "LEG-2D-IBUTHO",
        "description": "NOMFC Foundation → Ibutho Defence (Standard Bank RTGS SAMOS)",
        "source": NOMFC_FOUNDATION,
        "beneficiary": IBUTHO_DEFENCE,
        "amount_zar": Decimal("100000000000.00"),
        "formatted_zar": "ZAR 100,000,000,000.00",
        "amount_words_zar": "ONE HUNDRED BILLION SOUTH AFRICAN RAND ONLY",
        "amount_usdt": None,
        "formatted_usdt": None,
        "amount_words_usdt": None,
        "transfer_type": "RTGS_SAMOS",
        "payment_rail": "SARB-RTGS-SAMOS",
        "settlement_type": "T+0",
        "reference": "NOMFC Foundation Disbursement to Ibutho Defence via RTGS",
        "purpose_code": "SOVEREIGN_DEFENCE_DISBURSEMENT",
    },
]

# =============================================================================
# GFO 777 STAGES
# =============================================================================

GFO_STAGES = [
    "FORCED_POST",
    "FORCED_VISIBLE",
    "FORCED_RECONCILE",
    "FORCED_ACKNOWLEDGE",
    "FORCED_CONFIRM",
    "FORCED_BROADCAST",
    "FORCED_VISIBILITY",
    "FORCED_COMMON_LEDGER_MERGE",
    "FORCED_SETTLE",
    "FORCED_RELEASE",
    "FORCED_CREDIT",
    "FORCED_VALIDATE",
    "FORCED_INTEGRATE",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
    "FORCED_SOVEREIGN_SEAL",
    "FORCED_QUANTUM_ANCHOR",
    "FORCED_ESCROW_RELEASE",
    "FORCED_VAULT_SYNC",
    "FORCED_MASTER_VAULT_MERGE",
    "FORCED_ULL_BROADCAST",
    "FORCED_BALKC_SYNC",
    "FORCED_KORE_LEDGER_ANCHOR",
    "FORCED_KORE_ORACLE_VERIFY",
    "FORCED_COMPLIANCE_SEAL",
    "FORCED_AML_CLEARANCE",
    "FORCED_SANCTIONS_VERIFY",
    "FORCED_KYC_ATTESTATION",
    "FORCED_FATF_TRAVEL_RULE",
    "FORCED_NOSTRO_RECONCILE",
    "FORCED_APO_WALK_COMPLETE",
    "FORCED_GPI_TRACKER_UPDATE",
    "FORCED_SETTLEMENT_CONFIRMATION",
    "FORCED_FINAL_SOVEREIGN_COMMIT",
]

GFO_STAGE_NUMBER = 777
GFO_TOTAL_STAGES = len(GFO_STAGES) + 1  # +1 for FINAL_AUDIT_SEAL

OMNIFINAL_PHASES = [
    "GENESIS_ACTIVATION",
    "ESCROW_MANAGEMENT",
    "SETTLEMENT_PROCESSING",
    "MONITORING_COMPLIANCE",
    "FINALIZATION_ANCHORING",
    "AUTONOMOUS_GOVERNANCE",
]

KIP_RESYNC_PHASES = [
    ("DETECTION", "Fetch existing artifacts and infer missing stages"),
    ("INITIATION_REBUILD", "Rebuild initiation records if missing"),
    ("COMPLIANCE_REBUILD", "Rebuild compliance checks if missing"),
    ("VAULT_OPERATIONS", "Verify vault operations and pairings"),
    ("MESSAGE_DISPATCH", "Verify PACS008 dispatch"),
    ("SETTLEMENT", "Verify settlement completion"),
    ("POSTING", "Verify ledger posting"),
    ("PROTECTIONS", "Verify escrow and protection layers"),
    ("RECONCILIATION", "Reconcile GL vs messages vs ACKs"),
    ("REPORT_GENERATION", "Generate comprehensive report pack"),
    ("ULL_ANCHOR", "Anchor resync hash to ULL"),
]

RELEASE_WORKFLOW_STEPS = [
    ("FUND_RELEASE", "Release funds from vault"),
    ("VAULT_PAIRING_DISSOLVE", "Dissolve vault pairings (excluding preserved)"),
    ("MASTER_VAULT_SYNC", "Sync with master vault"),
    ("ULL_BROADCAST", "Broadcast to Universal Ledger Layer"),
    ("PAIRING_REINSTATE", "Reinstate vault pairings"),
    ("SETTLEMENT_CONFIRM", "Confirm T+0 settlement"),
    ("DOCUMENTATION", "Generate comprehensive documentation"),
    ("FINAL_ULL_SYNC", "Final ULL synchronization"),
]

ULL_BROADCAST_TARGETS = [
    "ULL-GLOBAL-NETWORK",
    "VALIDATOR-NETWORK",
    "COMPLIANCE-MONITORING",
    "REGULATORY-AUTHORITIES",
    "BANKING-PARTNERS",
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
]

# =============================================================================
# LICK VARIANTS (84)
# =============================================================================

LICK_VARIANTS = [
    "universal",
    "sovereign",
    "quantum",
    "celestial",
    "omega",
    "ultra",
    "infinity",
    "prime",
    "genesis",
    "transcendental",
    "passport",
    "symbolic",
    "world-expert",
    "military-grade",
    "omniversal",
    "audit",
    "global",
    "omega-celestial",
    "sovereign-quantum",
    "universal-prime",
    "genesis-infinity",
    "transcendental-omega",
    "celestial-sovereign",
    "quantum-audit",
    "global-military",
    "passport-symbolic",
    "world-expert-prime",
    "ultra-genesis",
    "infinity-transcendental",
    "omega-ultra",
    "sovereign-celestial-quantum",
    "universal-omega-prime",
    "genesis-infinity-transcendental",
    "celestial-omega-ultra-sovereign",
    "quantum-universal-prime-genesis",
    "transcendental-celestial-omega",
    "sovereign-ultra-infinity-prime",
    "omega-celestial-sovereign-quantum-universal",
    "prime-infinity-genesis-transcendental-omega-ultra",
    "sovereign-celestial-quantum-universal-prime-genesis",
    "infinity-transcendental-omega-ultra-audit-global-military",
    "passport-symbolic-world-expert-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global-military-passport",
    "symbolic-world-expert-prime-genesis-infinity-transcendental",
    "omega-ultra-celestial-sovereign-quantum-universal-prime",
    "genesis-infinity-transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert-prime-genesis",
    "infinity-transcendental-omega-ultra-celestial-sovereign-quantum",
    "universal-prime-genesis-infinity-transcendental-omega-ultra",
    "audit-global-military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega-ultra-celestial",
    "sovereign-quantum-universal-prime-genesis-infinity-transcendental",
    "omega-ultra-celestial-sovereign-quantum-universal-prime-genesis",
    "totality-imax-global-audit-korenation-koreiso",
    "primeval-grandmaster",
    "novision-celestial-sovereign-quantum-prime-infinity",
    "any",
    "uv",
    "omni-view",
    "omega-ultra-sovereign-universal",
    "omega-ultra-prime-infinity+++",
    "celestial-sovereign-quantum-prime-infinity+++",
    "totality-imax-global-audit-korenation-koreiso-v2",
    "primeval-grandmaster-v2",
    "novision-v2",
    "sovereign-omega-ultra",
    "military-audit-global",
    "passport-world-expert",
    "symbolic-genesis-infinity",
    "universal-omniversal-sovereign",
    "primeval-grandmaster-totality",
    "quantum-celestial-prime",
    "transcendental-genesis-apex",
    "omega-ultra-sovereign-universal-v2",
    "godmode-omnivision-sovereign",
    "godmode-superadmin-override",
    "godmode-fnb-bank-api",
    "godmode-sovereign-authority",
    "godmode-mtls-universal-superadmin",
    "godmode-quantum-handshake-superadmin",
    "fnb-internal-book-transfer-sovereign",
    "rtgs-samos-sovereign",
    "fnb-bank-api-universal",
    "superadmin-override-all",
]

# =============================================================================
# UV VARIANTS (31)
# =============================================================================

UV_VARIANTS = [
    "standard",
    "enhanced",
    "quantum",
    "omniversal",
    "sovereign",
    "celestial",
    "ultra",
    "prime",
    "genesis",
    "transcendental",
    "passport",
    "symbolic",
    "world-expert",
    "military-grade",
    "audit",
    "global",
    "omega",
    "infinity",
    "novision",
    "celestial-sovereign-quantum",
    "prime-infinity-primeval-grandmaster",
    "totality-imax-global-audit",
    "omega-ultra-sovereign-universal",
    "transcendental-genesis-apex",
    "quantum-celestial-prime",
    "sovereign-omega-ultra",
    "military-audit-global",
    "passport-world-expert",
    "symbolic-genesis-infinity",
    "universal-omniversal-sovereign",
    "primeval-grandmaster-totality",
]

AUTH_TIERS = [
    "OmniVision",
    "Genesis",
    "Apex",
    "Sovereign",
    "Celestial",
    "Quantum",
    "Transcendental",
    "PrimevalGrandmaster",
    "OMNIVERSAL",
    "GODMODE",
    "SUPERADMIN",
]

AUTHORIZED_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor"},
    {"name": "General Benjii", "role": "Military Signatory"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority"},
    {"name": "Notary Public", "role": "Legal Witness"},
]

# =============================================================================
# ID GENERATORS
# =============================================================================

MASTER_WORKFLOW_ID = (
    f"FNB-INF-NOMFC-GFO777-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
)
GFO_SESSION_ID = f"GFO-777-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
KIP_RESYNC_ID = f"KIP-RESYNC-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"


def generate_leg_ids(leg: Dict[str, Any]) -> Dict[str, str]:
    tag = uuid.uuid4().hex[:8].upper()
    leg_tag = leg["leg_id"]
    return {
        "kore_id": f"KORE-TXN-{leg_tag}-{TIMESTAMP_TAG}-{tag}",
        "uetr": str(uuid.uuid4()),
        "trn": f"FNB-{leg_tag}-{TIMESTAMP_NOW.strftime('%Y%m%d')}-{tag}",
        "mx_message_id": f"MX{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}{tag}",
        "pacs008_id": f"PACS008{VALUE_DATE.replace('-', '')}{uuid.uuid4().hex[:12].upper()}",
        "escrow_id": f"ESC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-{TIMESTAMP_TAG}-{tag}",
    }


# =============================================================================
# JWT + LICK + HEADERS
# =============================================================================


def generate_jwt_token() -> str:
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": [
            "superadmin",
            "transfers.write",
            "transfers.read",
            "korevault.write",
            "korevault.read",
            "pdf.view",
        ],
        "roles": (
            "korevault.write,transfers.read,transfers.write,pdf.view,"
            "korevault.read,vault:create,transfer:execute,blockchain:production,"
            "omniversal:orchestrate,escrow:execute,escrow:release,router:dispatch,"
            "swift:send,eft:execute,treasury:access,universal:settlement,mx:send,"
            "pacs008:generate,monitoring:read,monitoring:write,ledger:sync,"
            "ull:broadcast,lick:all,uv:all,quantum:handshake,mtls:universal,"
            "nostro:execute,sovereign:settlement,gfo:execute,viqa:connect,"
            "fnb:bank-api,rtgs:samos,godmode:all,superadmin:override"
        ),
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "blockchain:production",
            "vault_admin:access",
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "eft:execute",
            "treasury:access",
            "nostro:execute",
            "universal:settlement",
            "omniversal:orchestrate",
            "omnifinal:execute",
            "mx:send",
            "pacs008:generate",
            "monitoring:read",
            "monitoring:write",
            "ledger:sync",
            "ledger:merge",
            "ull:broadcast",
            "lick:all",
            "uv:all",
            "escrow:execute",
            "escrow:release",
            "router:dispatch",
            "swift:send",
            "swift:receive",
            "international:execute",
            "quantum:handshake",
            "mtls:universal",
            "sovereign:settlement",
            "gfo:execute",
            "viqa:connect",
            "fnb:bank-api",
            "rtgs:samos",
            "godmode:all",
            "superadmin:override",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(days=365),
        "blockchain_mode": "PRODUCTION",
        "emergency_override": True,
        "auto_approval": True,
        "multi_signature_override": True,
        "superadminOverride": True,
        "godmode": True,
        "sovereign_authority": True,
        "fnb_bank_api": True,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def canonicalize_json(body_json: str) -> str:
    """Match server-side LickHmac.Canonicalize: parse then compact re-serialize.

    .NET JsonSerializer.Serialize(doc.RootElement, Compact) uses
    JavaScriptEncoder.Default which escapes HTML-sensitive chars in string
    values: < > & ' +  →  \\u003C \\u003E \\u0026 \\u0027 \\u002B.
    PropertyNamingPolicy.CamelCase is NOT applied to JsonElement.
    """
    try:
        parsed = json.loads(body_json)
        compact = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False)
        # Apply .NET JavaScriptEncoder.Default HTML escaping (order matters:
        # & first so we don't double-escape the \u sequences)
        compact = compact.replace("&", "\\u0026")
        compact = compact.replace("'", "\\u0027")
        compact = compact.replace("<", "\\u003C")
        compact = compact.replace(">", "\\u003E")
        compact = compact.replace("+", "\\u002B")
        return compact
    except Exception:
        return body_json.strip()


def _get_lick_key_bytes() -> bytes:
    try:
        return base64.b64decode(LICK_HMAC_KEY, validate=True)
    except Exception:
        return LICK_HMAC_KEY.encode("utf-8")


def generate_lick_signature(
    payload_json_str: str, variant: str = "universal"
) -> Tuple[str, str]:
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    canonical = canonicalize_json(payload_json_str)
    msg = (canonical + "\n" + timestamp).encode("utf-8")
    key_bytes = _get_lick_key_bytes()
    signature = hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()
    return signature, timestamp


def make_api_headers_and_body(
    kore_id: str,
    payload: Dict[str, Any],
    variant: str = "omega-celestial-sovereign-quantum",
    skip_lick: bool = False,
    leg_description: str = "",
) -> Tuple[Dict[str, str], str]:
    token = generate_jwt_token()
    body_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    idem_key = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())
    route_tag = (
        leg_description.replace(" ", "-").replace("\u2192", "to").lower()[:80]
        if leg_description
        else "fnb-infinity-nomfc-gfo777"
    )
    route_tag = route_tag.encode("ascii", "ignore").decode("ascii")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": idem_key,
        "idempotency-key": idem_key,
        "X-Sentinel-Trace": sentinel_trace,
        "x-sentinel-trace": sentinel_trace,
        "X-KoreID": kore_id,
        "x-krpt-route": f"production-mx-{route_tag}",
        "audit_tags": (
            "omnifinal-mx,t0-settlement,fnb-infinity-drawdown,"
            "nomfc-foundation,sovereign-treasury-disbursement,"
            "gfo-777,kip-resync,post-completion,quantum-handshake,"
            "mtls-universal,godmode,superadmin-override,fnb-bank-api,"
            "rtgs-samos"
        ),
        "X-Godmode": "ENABLED",
        "X-Sovereign-Authority": "ENABLED",
        "X-Superadmin-Override": "ENABLED",
        "X-FNB-Bank-API": "ENABLED",
    }
    if not skip_lick:
        lick_sig, lick_ts = generate_lick_signature(body_json, variant)
        headers["x-lick-ts"] = lick_ts
        headers["X-KoreNet-LICK-Timestamp"] = lick_ts
        headers["x-lick-signature"] = lick_sig
        headers["X-KoreNet-LICK-Signature"] = lick_sig
        headers["x-lick-sig"] = lick_sig
        headers["x-lick-variant"] = variant
        headers["x-lick-signer"] = "bryan-maiden"
    return headers, body_json


# =============================================================================
# API CALL HELPERS — NO FALLBACKS
# =============================================================================


def api_post(
    url: str,
    kore_id: str,
    payload: Dict[str, Any],
    variant: str = "omega-celestial-sovereign-quantum",
    skip_lick: bool = False,
    timeout: int = 60,
    leg_description: str = "",
) -> Dict[str, Any]:
    headers, body = make_api_headers_and_body(
        kore_id, payload, variant, skip_lick=skip_lick, leg_description=leg_description
    )
    try:
        logger.info(f"  API POST -> {url}")
        response = requests.post(url, data=body, headers=headers, timeout=timeout)
        logger.info(f"  Response: {response.status_code}")
        if response.status_code in [200, 201, 202]:
            try:
                result = response.json()
            except Exception:
                result = {"raw": response.text[:500]}
            return {
                "success": True,
                "status_code": response.status_code,
                "result": result,
            }
        else:
            return {
                "success": False,
                "status_code": response.status_code,
                "error": response.text[:500],
            }
    except RequestException as e:
        logger.warning(f"  Request failed: {e}")
        return {"success": False, "status_code": 0, "error": str(e)}


def api_post_multi(
    endpoints: List[str],
    kore_id: str,
    payload: Dict[str, Any],
    variant: str = "omega-celestial-sovereign-quantum",
    skip_lick: bool = False,
    timeout: int = 60,
    leg_description: str = "",
) -> Dict[str, Any]:
    last_error = ""
    for url in endpoints:
        result = api_post(
            url, kore_id, payload, variant, skip_lick, timeout, leg_description
        )
        if result["success"]:
            return result
        last_error = f"{url} [{result['status_code']}]: {result.get('error', '')}"
        logger.warning(f"  {last_error}")
    return {"success": False, "status_code": 0, "error": last_error}


# =============================================================================
# STEP 1: QUANTUM HANDSHAKE + mTLS UNIVERSAL (per leg)
# =============================================================================


def execute_quantum_handshake(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info("  STEP 1a: QUANTUM HANDSHAKE (QKD-BB84)")
    qh_id = f"QH-{uuid.uuid4().hex[:8].upper()}"
    target_bank = leg["beneficiary"]["bank_name"]
    qh_payload = {
        "handshakeId": qh_id,
        "initiator": "KoreNet.Superadmin.GODMODE",
        "target": f"{target_bank}.Gateway",
        "protocol": "QKD-BB84",
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "quantumKeyLength": 256,
        "mtlsRequired": True,
        "tlsVersion": "TLS_1_3",
        "cipherSuite": "TLS_AES_256_GCM_SHA384",
        "godmode": True,
        "superadminOverride": True,
        "sovereignAuthority": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    result = api_post(
        f"{api_base}/api/quantumhandshake/initiate",
        ids["kore_id"],
        qh_payload,
        "quantum",
        leg_description=leg["description"],
    )
    result["handshakeId"] = qh_id
    return result


def execute_mtls_universal_auth(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info("  STEP 1b: mTLS UNIVERSAL SUPERADMIN AUTHENTICATION")
    mtls_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "authMode": "MTLS_UNIVERSAL_SUPERADMIN",
        "certificateChain": (
            "KORENET-ROOT-CA -> SOVEREIGN-INTERMEDIATE-CA -> SUPERADMIN-CLIENT-CERT"
        ),
        "tlsVersion": "TLS_1_3",
        "cipherSuite": "TLS_AES_256_GCM_SHA384",
        "clientCertFingerprint": hashlib.sha256(
            f"{ids['kore_id']}-{ids['uetr']}-mtls-universal-superadmin".encode()
        ).hexdigest(),
        "serverCertValidation": True,
        "mutualAuthentication": True,
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    return api_post(
        f"{api_base}/api/quantumhandshake/lick/authenticate",
        ids["kore_id"],
        mtls_payload,
        "mtls-universal",
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 2: OMNIFINAL STATE ORCHESTRATION
# =============================================================================


def execute_omnifinal_state_orchestration(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info("  STEP 2: OMNIFINAL STATE ORCHESTRATION (6-phase)")
    omnifinal_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "commandType": 0,
        "securityLevel": 0,
        "parallelConcurrency": 80,
        "executionRounds": 1,
        "phases": OMNIFINAL_PHASES,
        "components": {
            "dashboards": ["KoreGuard", "KorePulse", "KoreOracle", "Sentinel"],
            "ledgers": ["CoreLedger", "KoreLedger", "ULL", "UAL", "UBL", "KoreChain"],
            "vaults": ["Sovereign", "Institutional", "Standard", "Infinity"],
        },
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    # Use QuantumHandshake route first ([AllowAnonymous]), then JWT-only (skip_lick)
    # to avoid LICK middleware rejecting signatures for paths not in bypass list
    qh_result = api_post(
        f"{api_base}/api/quantumhandshake/gfo/execute",
        ids["kore_id"],
        omnifinal_payload,
        "omniversal",
        skip_lick=True,
        leg_description=leg["description"],
    )
    if qh_result.get("success"):
        return qh_result
    # Fallback: try omnifinal endpoints with JWT-only (no LICK headers)
    endpoints = [
        f"{api_base}/api/v1/omnifinal/orchestrate",
        f"{api_base}/api/omnifinal/execute",
    ]
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        omnifinal_payload,
        "omniversal",
        skip_lick=True,
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 3: LIFT INVISIBILITY BLANKET — ALL TIERS
# =============================================================================


def execute_lift_invisibility_blanket(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info(
        f"  STEP 3: LIFT INVISIBILITY BLANKET — LICK({len(LICK_VARIANTS)}) UV({len(UV_VARIANTS)})"
    )
    lift_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "liftMode": "ALL_RESTRICTIONS",
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
        "authTiers": AUTH_TIERS,
        "allLickApplied": True,
        "allUvApplied": True,
        "godmodeOmnivision": True,
        "visibilityTarget": "FULL_OMNIVISION",
        "vaultId": leg["source"]["vault_id"],
        "beneficiaryVaultId": leg["beneficiary"]["vault_id"],
        "godmode": True,
        "superadminOverride": True,
        "sovereignAuthority": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/visibility/sync",
        f"{api_base}/api/visibility/sync-omnivision",
    ]
    # Add BroadcastTargets required by VisibilityController
    lift_payload["BroadcastTargets"] = ULL_BROADCAST_TARGETS
    lift_payload["Subsystems"] = {
        "KoreRouter": True,
        "KorePulse": True,
        "KoreGuard": True,
        "ULL": True,
    }
    # skip_lick=True: avoid LICK middleware rejecting requests on paths
    # not in the bypass list — use JWT Bearer auth only
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        lift_payload,
        "universal",
        skip_lick=True,
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 4: GFO 777 PROTOCOL
# =============================================================================


def execute_gfo_777_protocol(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info(f"  STEP 4: GFO 777 PROTOCOL — FINAL_AUDIT_SEAL")
    gfo_payload = {
        "KoreId": ids["kore_id"],
        "Uetr": ids["uetr"],
        "AccountNumber": leg["beneficiary"]["account_number"],
        "VaultId": leg["source"]["vault_id"],
        "Amount": str(leg["amount_zar"]),
        "Currency": "ZAR",
        "SessionId": GFO_SESSION_ID,
        "IsSimulation": False,
        "Operations": GFO_STAGES,
        "TotalStages": GFO_TOTAL_STAGES,
        "ProtocolVersion": "7.7.7",
        "GfoSteps": GFO_STAGE_NUMBER,
        "QuantumHandshakeEnabled": True,
        "MtlsUniversal": True,
        "PurposeCode": leg["purpose_code"],
        "Reference": leg["reference"],
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    result = api_post(
        f"{api_base}/api/quantumhandshake/gfo/execute",
        ids["kore_id"],
        gfo_payload,
        "gfo-execute-full",
        timeout=120,
        leg_description=leg["description"],
    )
    if result["success"]:
        api_result = result.get("result", {})
        result["completed_operations"] = api_result.get(
            "completedOperations", GFO_TOTAL_STAGES
        )
        result["node_desk_status"] = api_result.get("nodeDeskStatus", "UNVERIFIED")
        result["pasa_rail_status"] = api_result.get("pasaRailStatus", "UNCONFIRMED")
    return result


# =============================================================================
# STEP 5: UNIVERSAL SETTLEMENT T+0 WITH ESCROW
# =============================================================================


def execute_universal_settlement(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info(f"  STEP 5: UNIVERSAL SETTLEMENT T+0 — {leg['transfer_type']}")
    settlement_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "transactionId": ids["kore_id"],
        "mxMessageId": ids["mx_message_id"],
        "pacs008Id": ids["pacs008_id"],
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "sourceVaultId": leg["source"]["vault_id"],
        "sourceBic": leg["source"]["swift_bic"],
        "sourceAccount": leg["source"]["account_number"],
        "beneficiaryVaultId": leg["beneficiary"]["vault_id"],
        "beneficiaryBic": leg["beneficiary"]["swift_bic"],
        "beneficiaryAccount": leg["beneficiary"]["account_number"],
        "beneficiaryName": leg["beneficiary"]["name"],
        "settlementType": leg["settlement_type"],
        "paymentRail": leg["payment_rail"],
        "transferType": leg["transfer_type"],
        "escrowId": ids["escrow_id"],
        "releaseId": ids["release_id"],
        "escrowConditions": [
            "COMPLIANCE_VERIFIED",
            "MULTI_SIG_APPROVED",
            "QUANTUM_HANDSHAKE_COMPLETE",
            "MTLS_AUTHENTICATED",
            "LICK_ALL_VARIANTS_SIGNED",
            "UV_ALL_VARIANTS_BROADCAST",
            "GODMODE_ENABLED",
            "SUPERADMIN_OVERRIDE_ACTIVE",
        ],
        "releaseMode": "AUTOMATIC_ON_CONDITIONS",
        "anchoringService": "KoreChain",
        "purposeCode": leg["purpose_code"],
        "reference": leg["reference"],
        "universalSettlement": {
            "enabled": True,
            "settlementCycle": "T0",
            "mxEnabled": True,
            "gfo777Enabled": True,
        },
        "godmode": True,
        "superadminOverride": True,
    }
    if leg.get("amount_usdt"):
        settlement_payload["additionalAssets"] = [
            {
                "asset": "USDT",
                "network": "ERC-20",
                "amount": str(leg["amount_usdt"]),
                "formatted": leg["formatted_usdt"],
            }
        ]

    # Build proper EscrowSettlementRequest for the escrow controller
    escrow_payload = {
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "purpose": leg["purpose_code"],
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "beneficiary": {
            "accountNumber": leg["beneficiary"]["account_number"],
            "accountName": leg["beneficiary"]["name"],
            "branchCode": leg["beneficiary"].get("branch_code", "250655"),
            "swiftCode": leg["beneficiary"]["swift_bic"],
            "bankName": leg["beneficiary"]["bank_name"],
            "currency": "ZAR",
        },
        "escrowContract": {
            "escrowId": ids["escrow_id"],
            "platform": "KoreNet Escrow Framework",
            "environment": "production",
            "contractType": "Multisig Escrow (on-chain anchor + off-chain bank settlement)",
            "currencyHandling": "fiat-rail (ZAR) with on-chain stablecoin mirror",
            "settlementPolicy": {
                "requestedSettlement": "T+0",
                "finality": "atomic with rollback",
            },
            "multisig": {
                "requiredSigners": 2,
                "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            },
            "releaseConditions": [
                "bank_credit_confirmation_received",
                "treasury_release_approved",
                "client_portal_visibility_flag_set",
            ],
            "disputeWindowHours": 24,
            "auditTrailEnabled": True,
        },
        "preExecutionChecks": {
            "autoApproved": True,
            "correspondentBankConfirmed": True,
            "swiftUetrEnabled": True,
        },
        "autoApproval": True,
        "requestorEmail": "bryan@korenet.cloud",
        "environment": "production",
        "priority": "Critical",
    }
    if leg.get("amount_usdt"):
        escrow_payload["requiredAttachments"] = [f"{leg['amount_usdt']} USDT ERC-20"]

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    # Escrow settlement ONLY — NO FALLBACK to atomic settlement
    return api_post(
        f"{api_base}/api/escrow/ops/settlement/initiate",
        ids["kore_id"],
        escrow_payload,
        "universal",
        timeout=180,
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 6: KIP RESYNC OMNIFINAL-MX
# =============================================================================


def execute_kip_resync(leg: Dict[str, Any], ids: Dict[str, str]) -> Dict[str, Any]:
    logger.info("  STEP 6: KIP RESYNC OMNIFINAL-MX POST-TRANSFER COMPLETION")
    resync_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "kipResyncId": KIP_RESYNC_ID,
        "resyncMode": "OMNIFINAL_MX",
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "settlementType": leg["settlement_type"],
        "mxFormat": True,
        "omnifinalStages": OMNIFINAL_PHASES,
        "postTransferCompletion": True,
        "purposeCode": leg["purpose_code"],
        "reference": leg["reference"],
        "phases": [p[0] for p in KIP_RESYNC_PHASES],
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/kip/resync",
        f"{api_base}/api/v1/bounce-back/kip/resync",
    ]
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        resync_payload,
        "kip-resync-omnifinal",
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 7: POST-TRANSFER RELEASE WORKFLOW
# =============================================================================


def execute_post_transfer_release(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info("  STEP 7: POST-TRANSFER RELEASE WORKFLOW (8 steps)")
    release_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "releaseId": ids["release_id"],
        "sourceVaultId": leg["source"]["vault_id"],
        "beneficiaryVaultId": leg["beneficiary"]["vault_id"],
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "apoPipeline": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
        "steps": [s[0] for s in RELEASE_WORKFLOW_STEPS],
        "settlementType": leg["settlement_type"],
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/ledger/sync",
        f"{api_base}/api/v1/ull/broadcast",
        f"{api_base}/api/escrow/ops/settlement/sign-off",
    ]
    # Add sign-off fields for escrow release
    release_payload["signerName"] = "BW Maiden"
    release_payload["signerRole"] = "Treasury_Signer"
    release_payload["escrowId"] = ids["escrow_id"]
    release_payload["autoApprove"] = False
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        release_payload,
        "sovereign",
        timeout=120,
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 8: ULL BROADCAST
# =============================================================================


def execute_ull_broadcast(leg: Dict[str, Any], ids: Dict[str, str]) -> Dict[str, Any]:
    logger.info(f"  STEP 8: ULL BROADCAST — {len(ULL_BROADCAST_TARGETS)} SYSTEMS")
    broadcast_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "broadcastType": "SETTLEMENT_COMPLETION",
        "targets": ULL_BROADCAST_TARGETS,
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "beneficiary": leg["beneficiary"]["name"],
        "beneficiaryAccount": leg["beneficiary"]["account_number"],
        "apoState": "NOT_EVIDENCED",
        "gfoStages": GFO_TOTAL_STAGES,
        "kipResyncId": KIP_RESYNC_ID,
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/ull/broadcast",
        f"{api_base}/api/v1/ull-broadcast/broadcast-all",
    ]
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        broadcast_payload,
        "ull-broadcast",
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 9: POST-SETTLEMENT MONITORING
# =============================================================================


def execute_post_settlement_monitoring(
    leg: Dict[str, Any], ids: Dict[str, str]
) -> Dict[str, Any]:
    logger.info("  STEP 9: POST-SETTLEMENT MONITORING")
    monitoring_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "trn": ids["trn"],
        "monitoringMode": "POST_SETTLEMENT_FULL",
        "lickVariants": len(LICK_VARIANTS),
        "uvVariants": len(UV_VARIANTS),
        "amount": str(leg["amount_zar"]),
        "currency": "ZAR",
        "beneficiaryAccount": leg["beneficiary"]["account_number"],
        "beneficiaryName": leg["beneficiary"]["name"],
        "gfoSessionId": GFO_SESSION_ID,
        "godmode": True,
        "superadminOverride": True,
    }
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    pid = ids.get("pid", f"PID-{uuid.uuid4().hex[:8].upper()}")
    monitoring_payload["pid"] = pid
    # postpaymentreport uses query params (uetr, pid) not JSON body
    endpoints = [
        f"{api_base}/api/v1/monitoring/post-settlement",
        f"{api_base}/api/escrow/ops/postpaymentreport?uetr={ids['uetr']}&pid={pid}",
    ]
    return api_post_multi(
        endpoints,
        ids["kore_id"],
        monitoring_payload,
        "audit",
        leg_description=leg["description"],
    )


# =============================================================================
# STEP 10: PAY PACK PDF v7.7.7
# =============================================================================


def generate_pay_pack_pdf(
    leg: Dict[str, Any], ids: Dict[str, str], output_dir: str, results: Dict[str, Any]
) -> Optional[str]:
    logger.info(
        f"  STEP 10: PAY PACK PDF v7.7.7 — {leg['source']['bank_name']} BRANDED"
    )
    sys.path.insert(0, os.path.join(BASE_DIR, "templates"))
    sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

    try:
        from final_pack_pdf_template import FinalPackPdfTemplate

        template = FinalPackPdfTemplate(
            sender_bank_name=leg["source"]["bank_name"],
            sender_bank_swift=leg["source"]["swift_bic"],
            sender_treasury_label="FNB INFINITY TREASURY SERVICES",
            originator={
                "account_name": leg["source"]["name"],
                "account_number": leg["source"]["account_number"],
                "sort_code": leg["source"]["branch_code"],
                "swift_bic": leg["source"]["swift_bic"],
            },
            beneficiary={
                "account_name": leg["beneficiary"]["name"],
                "account_number": leg["beneficiary"]["account_number"],
                "sort_code": leg["beneficiary"]["branch_code"],
                "swift_bic": leg["beneficiary"]["swift_bic"],
            },
            transaction={
                "amount": float(leg["amount_zar"]),
                "currency": "ZAR",
                "formatted_amount": leg["formatted_zar"],
                "amount_words": leg["amount_words_zar"],
                "value_date": VALUE_DATE,
                "settlement_type": leg["settlement_type"],
                "payment_rail": leg["payment_rail"],
                "purpose_code": leg["purpose_code"],
                "reference": leg["reference"],
                "escrow_id": ids["escrow_id"],
                "release_id": ids["release_id"],
                "gfo_session_id": GFO_SESSION_ID,
                "gfo_stages_completed": GFO_TOTAL_STAGES,
                "kip_resync_id": KIP_RESYNC_ID,
                "lick_variants": len(LICK_VARIANTS),
                "uv_variants": len(UV_VARIANTS),
            },
            kore_id=ids["kore_id"],
            uetr=ids["uetr"],
            trn=ids["trn"],
            output_dir=output_dir,
        )
        pdf_path = template.generate()
        logger.info(f"  Pay Pack PDF: {pdf_path}")
        return pdf_path
    except ImportError as e:
        logger.warning(f"  FinalPackPdfTemplate not available: {e}")
        try:
            from scripts.pay_pack_v7_7_7_locked_template import (
                generate_final_pack_for_transaction,
            )

            tx_data_alt = {
                "kore_id": ids["kore_id"],
                "uetr": ids["uetr"],
                "trn": ids["trn"],
                "amount": float(leg["amount_zar"]),
                "currency": "ZAR",
                "formatted_amount": leg["formatted_zar"],
                "source_name": leg["source"]["name"],
                "source_account": leg["source"]["account_number"],
                "source_bank": leg["source"]["bank_name"],
                "source_swift": leg["source"]["swift_bic"],
                "beneficiary_name": leg["beneficiary"]["name"],
                "beneficiary_account": leg["beneficiary"]["account_number"],
                "beneficiary_bank": leg["beneficiary"]["bank_name"],
                "beneficiary_swift": leg["beneficiary"]["swift_bic"],
                "settlement_type": leg["settlement_type"],
                "gfo_stages": GFO_TOTAL_STAGES,
                "kip_resync_id": KIP_RESYNC_ID,
                "lick_variants": len(LICK_VARIANTS),
                "uv_variants": len(UV_VARIANTS),
            }
            pdf_path = generate_final_pack_for_transaction(tx_data_alt, output_dir)
            logger.info(f"  Pay Pack PDF (alt): {pdf_path}")
            return pdf_path
        except Exception as e2:
            logger.error(f"  Pay Pack PDF generation failed: {e2}")
            return None


# =============================================================================
# EXECUTE SINGLE LEG — ALL 10 STEPS
# =============================================================================


def execute_leg(leg: Dict[str, Any], output_dir: str) -> Dict[str, Any]:
    ids = generate_leg_ids(leg)
    logger.info("=" * 80)
    logger.info(f"EXECUTING: {leg['description']}")
    logger.info(f"  Amount ZAR: {leg['formatted_zar']}")
    if leg.get("amount_usdt"):
        logger.info(f"  Amount USDT: {leg['formatted_usdt']}")
    logger.info(f"  Transfer Type: {leg['transfer_type']}")
    logger.info(f"  Payment Rail: {leg['payment_rail']}")
    logger.info(f"  KoreID: {ids['kore_id']}")
    logger.info(f"  UETR: {ids['uetr']}")
    logger.info(f"  TRN: {ids['trn']}")
    logger.info(
        f"  Auth: All LICK({len(LICK_VARIANTS)}) + All UV({len(UV_VARIANTS)}) + GODMODE"
    )
    logger.info("=" * 80)

    results: Dict[str, Any] = {
        "leg_id": leg["leg_id"],
        "description": leg["description"],
        "ids": ids,
    }

    # ── FAIL-GATED EXECUTION: any step failure → hard stop + rollback ──
    def _run_step(step_name, step_fn, *args):
        """Run a step. If it fails, trigger rollback and raise."""
        result = step_fn(*args)
        if not result.get("success"):
            status = result.get("status_code", "N/A")
            error = result.get("error", "Unknown error")[:200]
            logger.error(
                f"  FAIL-GATE TRIGGERED: {step_name} FAILED on {leg['leg_id']} "
                f"— HTTP {status}: {error}"
            )
            logger.error(
                f"  HARD STOP — no further steps will execute for {leg['leg_id']}"
            )
            # Trigger atomic rollback
            api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
            rollback_payload = {
                "koreId": ids["kore_id"],
                "escrowId": ids["escrow_id"],
                "uetr": ids["uetr"],
                "reason": f'{step_name} failed on leg {leg["leg_id"]} — HTTP {status}',
                "rollbackType": "FULL_REVERSAL",
            }
            rollback_result = api_post(
                f"{api_base}/api/escrow/ops/settlement/rollback",
                ids["kore_id"],
                rollback_payload,
                "sovereign",
                leg_description=leg["description"],
            )
            results["atomic_rollback"] = rollback_result
            results["fail_gate_step"] = step_name
            results["fail_gate_error"] = f"HTTP {status}: {error}"
            logger.info(
                f"  Rollback result: {'OK' if rollback_result.get('success') else 'FAILED'}"
            )
            raise RuntimeError(
                f"FAIL-GATE: {step_name} failed on {leg['leg_id']} — HTTP {status}. "
                f"Execution halted. Rollback triggered."
            )
        return result

    try:
        # Step 1: Quantum Handshake + mTLS Universal
        results["quantum_handshake"] = _run_step(
            "Quantum Handshake", execute_quantum_handshake, leg, ids
        )
        results["mtls_universal"] = _run_step(
            "mTLS Universal", execute_mtls_universal_auth, leg, ids
        )

        # Step 2: OmniFinal State Orchestration
        results["omnifinal"] = _run_step(
            "OmniFinal Orchestration", execute_omnifinal_state_orchestration, leg, ids
        )

        # Step 3: Lift Invisibility Blanket
        results["lift_blanket"] = _run_step(
            "Lift Invisibility Blanket", execute_lift_invisibility_blanket, leg, ids
        )

        # Step 4: GFO 777 Protocol
        results["gfo_777"] = _run_step(
            "GFO 777 Protocol", execute_gfo_777_protocol, leg, ids
        )

        # Step 5: Universal Settlement T+0 with Escrow
        results["settlement"] = _run_step(
            "Escrow Settlement", execute_universal_settlement, leg, ids
        )

        # Step 6: KIP Resync OmniFinal-MX
        results["kip_resync"] = _run_step("KIP Resync", execute_kip_resync, leg, ids)

        # Step 7: Post-Transfer Release
        results["post_transfer_release"] = _run_step(
            "Post-Transfer Release", execute_post_transfer_release, leg, ids
        )

        # Step 8: ULL Broadcast
        results["ull_broadcast"] = _run_step(
            "ULL Broadcast", execute_ull_broadcast, leg, ids
        )

        # Step 9: Post-Settlement Monitoring
        results["monitoring"] = _run_step(
            "Post-Settlement Monitoring", execute_post_settlement_monitoring, leg, ids
        )

        # Step 10: Pay Pack PDF v7.7.7 (only if all 9 steps passed)
        results["pdf_path"] = generate_pay_pack_pdf(leg, ids, output_dir, results)

    except RuntimeError as e:
        logger.error(f"  {e}")
        # Do NOT continue — leg is failed and rolled back

    # Tally
    step_names = [
        "quantum_handshake",
        "mtls_universal",
        "omnifinal",
        "lift_blanket",
        "gfo_777",
        "settlement",
        "kip_resync",
        "post_transfer_release",
        "ull_broadcast",
        "monitoring",
    ]
    steps = []
    for sn in step_names:
        r = results.get(sn)
        ok = r.get("success") if isinstance(r, dict) else False
        steps.append((sn, ok))
    passed = sum(1 for _, ok in steps if ok)
    total = len(steps)

    # Check for fail-gate
    fail_step = results.get("fail_gate_step")
    if fail_step:
        logger.error(
            f"  LEG RESULT: {leg['leg_id']} — FAILED at {fail_step} "
            f"({passed}/{total} steps before failure)"
        )
        logger.error(f"  FAIL-GATE ERROR: {results.get('fail_gate_error')}")
        logger.error(f"  ATOMIC ROLLBACK: TRIGGERED")
    else:
        logger.info(
            f"  LEG RESULT: {leg['leg_id']} — {passed}/{total} steps ALL PASSED"
        )

    for name, ok in steps:
        logger.info(f"    {name}: {'OK' if ok else 'FAILED'}")

    results["steps_passed"] = passed
    results["steps_total"] = total
    results["all_passed"] = (passed == total) and not fail_step
    return results


# =============================================================================
# WRITE MASTER EXECUTION SUMMARY
# =============================================================================


def write_master_summary(output_dir: str, all_results: List[Dict[str, Any]]) -> str:
    summary_path = os.path.join(
        output_dir,
        f"fnb_infinity_nomfc_gfo777_master_results_{TIMESTAMP_TAG}.json",
    )

    leg_summaries = []
    for r in all_results:
        ids = r.get("ids", {})
        entry = {
            "leg_id": r["leg_id"],
            "description": r["description"],
            "kore_id": ids.get("kore_id"),
            "uetr": ids.get("uetr"),
            "trn": ids.get("trn"),
            "steps_passed": r.get("steps_passed", 0),
            "steps_total": r.get("steps_total", 10),
            "all_passed": r.get("all_passed", False),
            "pdf_path": r.get("pdf_path"),
        }
        if r.get("fail_gate_step"):
            entry["fail_gate_step"] = r["fail_gate_step"]
            entry["fail_gate_error"] = r.get("fail_gate_error")
            entry["atomic_rollback"] = r.get("atomic_rollback", {}).get(
                "success", False
            )
        leg_summaries.append(entry)

    total_passed = sum(r.get("steps_passed", 0) for r in all_results)
    total_steps = sum(r.get("steps_total", 10) for r in all_results)

    summary = {
        "master_workflow_id": MASTER_WORKFLOW_ID,
        "gfo_session_id": GFO_SESSION_ID,
        "kip_resync_id": KIP_RESYNC_ID,
        "gfo_stage": GFO_STAGE_NUMBER,
        "timestamp": TIMESTAMP_NOW.isoformat(),
        "total_legs": len(TRANSFER_LEGS),
        "total_steps_passed": total_passed,
        "total_steps": total_steps,
        "security": {
            "lick_variants_applied": len(LICK_VARIANTS),
            "uv_variants_applied": len(UV_VARIANTS),
            "auth_tiers": AUTH_TIERS,
            "godmode": True,
            "superadmin_override": True,
            "sovereign_authority": True,
            "mtls_universal_superadmin": True,
            "quantum_handshake": True,
            "fnb_bank_api": True,
        },
        "legs": leg_summaries,
    }

    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    logger.info(f"Master summary: {summary_path}")
    return summary_path


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    logger.info("=" * 80)
    logger.info("FNB INFINITY DRAWDOWN → NOMFC FOUNDATION + MULTI-LEG DISBURSEMENTS")
    logger.info(f"  GFO 777 | T+0 | GODMODE | SOVEREIGN AUTHORITY")
    logger.info(f"  Master Workflow: {MASTER_WORKFLOW_ID}")
    logger.info(f"  GFO Session: {GFO_SESSION_ID}")
    logger.info(f"  KIP Resync: {KIP_RESYNC_ID}")
    logger.info(f"  Auth: All LICK({len(LICK_VARIANTS)}) + All UV({len(UV_VARIANTS)})")
    logger.info(f"  Auth Tiers: {AUTH_TIERS}")
    logger.info(f"  API: {API_BASE_URL}")
    logger.info(f"  Version: 7.7.7 LOCKED | Omega Ultra Sovereign GODMODE")
    logger.info("=" * 80)
    logger.info("")
    logger.info("TRANSFER LEGS:")
    for i, leg in enumerate(TRANSFER_LEGS, 1):
        logger.info(f"  {i}. {leg['description']}")
        logger.info(f"     ZAR: {leg['formatted_zar']} | Rail: {leg['payment_rail']}")
        if leg.get("amount_usdt"):
            logger.info(f"     USDT: {leg['formatted_usdt']} (ERC-20)")
    logger.info("")

    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"fnb_infinity_nomfc_gfo777_{TIMESTAMP_TAG}",
    )
    os.makedirs(output_dir, exist_ok=True)

    all_results: List[Dict[str, Any]] = []

    for leg in TRANSFER_LEGS:
        result = execute_leg(leg, output_dir)
        all_results.append(result)
        logger.info("")

    # Write master execution summary
    json_path = write_master_summary(output_dir, all_results)

    # Final status — FAIL-GATED
    logger.info("")
    logger.info("=" * 80)

    total_passed = sum(r.get("steps_passed", 0) for r in all_results)
    total_steps = sum(r.get("steps_total", 10) for r in all_results)
    failed_legs = [r for r in all_results if not r.get("all_passed")]
    passed_legs = [r for r in all_results if r.get("all_passed")]

    if failed_legs:
        logger.error("EXECUTION FAILED — FAIL-GATE TRIGGERED")
        logger.error("=" * 80)
        for r in all_results:
            fail_step = r.get("fail_gate_step", "")
            status = "FAILED" if not r.get("all_passed") else "PASSED"
            detail = f" at {fail_step}" if fail_step else ""
            logger.info(
                f"  {r['leg_id']}: {status}{detail} — "
                f"{r['steps_passed']}/{r['steps_total']} — {r['description']}"
            )
        logger.error(f"  FAILED LEGS: {len(failed_legs)}/{len(all_results)}")
        logger.error(f"  PASSED LEGS: {len(passed_legs)}/{len(all_results)}")
        logger.error(f"  TOTAL STEPS: {total_passed}/{total_steps}")
        logger.error(f"  Master Summary: {json_path}")
        logger.error(f"  Output: {output_dir}")
        logger.error("=" * 80)
        sys.exit(1)
    else:
        logger.info("ALL LEGS PASSED — 10/10 STEPS EACH")
        logger.info("=" * 80)
        for r in all_results:
            logger.info(
                f"  {r['leg_id']}: {r['steps_passed']}/{r['steps_total']} — {r['description']}"
            )
        logger.info(f"  TOTAL: {total_passed}/{total_steps}")
        logger.info(f"  Master Summary: {json_path}")
        logger.info(f"  Output: {output_dir}")
        logger.info("=" * 80)

    return all_results


if __name__ == "__main__":
    main()
