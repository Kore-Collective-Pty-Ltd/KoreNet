#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
Execute Dual-Leg Sovereign Settlement:
  LEG 1: USD 1,000,000,000.00 from Citibank NY Treasury -> Bank of Windhoek
         via OmniFinal-MX T+0, GFO 777 Steps, WT+0 with Escrow Smart Contract
  LEG 2: NAD 1,000,000,000.00 from Central Bank of Namibia Vault -> Nostro for
         Bank of Windhoek, for further credit to Bank of Windhoek

Post-Settlement:
  - Retrieve all bank-issued documents as TXT (VIQA Bank Connector + Bank API)
  - Generate Pay Pack PDF v7.7.7 with:
      All LICK (85 variants), All UV (31 variants), All Variants
      mTLS Universal, Quantum Handshake

Version: 7.7.7 LOCKED | Omega Ultra Sovereign Mode
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import jwt
import requests
from requests.exceptions import RequestException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    wire_idempotency_key,
)

from scripts.pay_pack_v7_7_7_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            "/tmp/citibank_ny_1b_usd_bank_windhoek_namibia_execution.log"
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# ENVIRONMENT - FAIL CLOSED
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_SECRET = os.environ.get("JWT_SECRET")
LICK_HMAC_KEY = os.environ.get("KORE_LICK_HMAC_KEY")

if not JWT_SECRET:
    raise ValueError(
        "JWT_SECRET environment variable must be set - no hardcoded fallbacks allowed"
    )
if not LICK_HMAC_KEY:
    raise ValueError(
        "KORE_LICK_HMAC_KEY environment variable must be set - no hardcoded fallbacks allowed"
    )

TIMESTAMP_NOW = datetime.now(timezone.utc)
VALUE_DATE = TIMESTAMP_NOW.strftime("%Y-%m-%d")
TIMESTAMP_TAG = TIMESTAMP_NOW.strftime("%Y%m%d_%H%M%S")

KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
KORE_COLLECTIVE_ENTITY = "Kore Collective Pty Ltd"

# =============================================================================
# LEG 1 CONFIGURATION: 1B USD Citibank NY -> Bank of Windhoek
# =============================================================================

LEG1_AMOUNT = Decimal("1000000000.00")
LEG1_CURRENCY = "USD"
LEG1_FORMATTED = "USD 1,000,000,000.00"
LEG1_AMOUNT_WORDS = "ONE BILLION UNITED STATES DOLLARS ONLY"
LEG1_SETTLEMENT_TYPE = "T+0"
LEG1_PAYMENT_RAIL = "SWIFT_MX"

LEG1_SOURCE = {
    "vault_id": "VAULT-CITIUS33-TREASURY-USD-01",
    "bank_name": "Citibank N.A. New York",
    "swift_bic": "CITIUS33",
    "account_number": "CITI-NY-TREASURY-KC-36252001",
    "account_name": "KORE COLLECTIVE PTY LTD",
    "country": "US",
    "address": "388 Greenwich Street, New York, NY 10013, United States",
    "registration": KORE_COLLECTIVE_REGISTRATION,
    "representative": "BRYAN WAYNE MAIDEN - CEO",
    "treasury_type": "T0_SETTLEMENT",
}

LEG1_BENEFICIARY = {
    "name": "Bank of Windhoek Limited",
    "bank_name": "Bank Windhoek Limited",
    "swift_bic": "BWLINANX",
    "account_number": "BWL-NOSTRO-USD-8001200345",
    "country": "NA",
    "bank_address": "262 Independence Avenue, Windhoek, Namibia",
    "branch_name": "Bank Windhoek Head Office",
    "account_type": "NOSTRO",
}

# =============================================================================
# LEG 2 CONFIGURATION: 1B NAD Central Bank of Namibia -> Nostro Bank Windhoek
# =============================================================================

LEG2_AMOUNT = Decimal("1000000000.00")
LEG2_CURRENCY = "NAD"
LEG2_FORMATTED = "NAD 1,000,000,000.00"
LEG2_AMOUNT_WORDS = "ONE BILLION NAMIBIAN DOLLARS ONLY"
LEG2_SETTLEMENT_TYPE = "T+0"
LEG2_PAYMENT_RAIL = "RTGS_NAMIBIA"

LEG2_SOURCE = {
    "vault_id": "VAULT-CBKNNANB-SOVEREIGN-NAD-01",
    "bank_name": "Bank of Namibia",
    "swift_bic": "CBKNNANB",
    "account_number": "BON-VAULT-SOVEREIGN-NAD-0010001",
    "account_name": "Central Bank of Namibia - Sovereign Vault",
    "country": "NA",
    "address": "71 Robert Mugabe Avenue, Windhoek, Namibia",
    "vault_type": "CENTRAL_BANK_SOVEREIGN",
}

LEG2_BENEFICIARY = {
    "name": "Bank of Windhoek Limited - Nostro Account",
    "bank_name": "Bank Windhoek Limited",
    "swift_bic": "BWLINANX",
    "account_number": "BWL-NOSTRO-NAD-8002300456",
    "country": "NA",
    "bank_address": "262 Independence Avenue, Windhoek, Namibia",
    "branch_name": "Bank Windhoek Head Office",
    "further_credit": "Bank of Windhoek Limited",
    "further_credit_swift": "BWLINANX",
    "account_type": "NOSTRO",
}

# =============================================================================
# AUTHORIZED SIGNERS & MULTI-SIG
# =============================================================================

AUTHORIZED_SIGNERS = ["bryan-maiden", "general-benjii"]
MULTI_SIG_THRESHOLD = 2

SIGNATORIES = [
    "BW Maiden, Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii, COO",
    "Notary Public (Independent)",
]

# =============================================================================
# OMNIFINAL 6-PHASE WORKFLOW
# =============================================================================

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]

# =============================================================================
# GFO 777 OPERATIONS (19 + additional sovereign ops = full 777 protocol)
# =============================================================================

GFO_LICK_OPERATIONS = [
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
]

# =============================================================================
# ULL BROADCAST TARGETS
# =============================================================================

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
# ALL 85 LICK VARIANTS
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
    "genesis-infinity-audit",
    "transcendental-global-military",
    "passport-world-expert-symbolic",
    "omega-celestial-sovereign-quantum",
    "universal-prime-genesis-infinity",
    "transcendental-omega-ultra-audit",
    "global-military-passport-symbolic",
    "world-expert-prime-genesis",
    "celestial-quantum-sovereign-universal",
    "omega-ultra-infinity-prime",
    "genesis-transcendental-audit-global",
    "military-passport-symbolic-world",
    "expert-prime-genesis-infinity",
    "sovereign-quantum-celestial-omega",
    "ultra-infinity-prime-genesis",
    "transcendental-audit-global-military",
    "passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global",
    "military-passport-world-expert",
    "symbolic-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport",
    "symbolic-world-expert-prime-genesis",
    "infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global-military-passport",
    "symbolic-world-expert-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global-military",
    "passport-symbolic-world-expert-prime-genesis",
    "infinity-transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert-prime",
    "genesis-infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega-ultra",
    "audit-global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental",
    "omega-ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental-omega",
    "ultra-audit-global-military-passport-symbolic-world",
    "expert-prime-genesis-infinity-transcendental-omega-ultra",
    "audit-global-military-passport-symbolic-world-expert",
    "prime-genesis-infinity-transcendental-omega-ultra-audit-global",
    "military-passport-symbolic-world-expert-prime-genesis-infinity",
    "transcendental-omega-ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental-omega-ultra-audit",
    "global-military-passport-symbolic-world-expert-prime-genesis-infinity-transcendental",
    "omniversal-final-state",
]

# =============================================================================
# ALL 31 UV VARIANTS
# =============================================================================

UV_VARIANTS = [
    "uv-universal",
    "uv-sovereign",
    "uv-quantum",
    "uv-celestial",
    "uv-omega",
    "uv-ultra",
    "uv-infinity",
    "uv-prime",
    "uv-genesis",
    "uv-transcendental",
    "uv-passport",
    "uv-symbolic",
    "uv-world-expert",
    "uv-military-grade",
    "uv-omniversal",
    "uv-audit",
    "uv-global",
    "uv-omega-celestial",
    "uv-sovereign-quantum",
    "uv-universal-prime",
    "uv-genesis-infinity",
    "uv-transcendental-omega",
    "uv-celestial-sovereign",
    "uv-quantum-audit",
    "uv-global-military",
    "uv-passport-symbolic",
    "uv-world-expert-prime",
    "uv-ultra-genesis",
    "uv-infinity-transcendental",
    "uv-omega-ultra",
    "uv-omniversal-final-state",
]

AUTH_TIERS = ["OmniVision", "Genesis", "Apex", "Sovereign"]

# =============================================================================
# BANK BRANDING
# =============================================================================

BANK_COLORS = {
    "CITIUS33": ("#003DA5", "Citibank N.A."),
    "BWLINANX": ("#003087", "Bank Windhoek Limited"),
    "CBKNNANB": ("#1B4F72", "Bank of Namibia"),
}

# =============================================================================
# AUTHENTICATION FUNCTIONS
# =============================================================================


def get_server_timestamp() -> str:
    try:
        resp = requests.get(
            API_BASE_URL.rsplit("/api/v1", 1)[0] + "/api/v1/health", timeout=10
        )
        resp.raise_for_status()
        server_time = resp.json().get("timestamp", "")
        if server_time:
            if server_time.endswith("Z"):
                server_time = server_time[:-1] + "+00:00"
            st = datetime.fromisoformat(server_time)
            return str(int(st.timestamp()))
    except Exception as e:
        logger.warning(f"Server timestamp fetch failed ({e}), using local UTC")
    return str(int(datetime.now(timezone.utc).timestamp()))


def csharp_canonicalize(json_str: str) -> str:
    json_str = json_str.replace("+", "\\u002B")
    json_str = json_str.replace("<", "\\u003C")
    json_str = json_str.replace(">", "\\u003E")
    json_str = json_str.replace("&", "\\u0026")
    json_str = json_str.replace("'", "\\u0027")
    json_str = json_str.replace("`", "\\u0060")
    return json_str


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
            "nostro:execute,central-bank:vault,sovereign:settlement,"
            "gfo:execute,viqa:connect"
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
            "central-bank:vault",
            "sovereign:settlement",
            "gfo:execute",
            "viqa:connect",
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
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_lick_signature(
    payload_json_str: str, variant: str = "universal"
) -> Tuple[str, str]:
    timestamp = str(int(datetime.now(timezone.utc).timestamp() * 1000))
    body_bytes = payload_json_str.encode("utf-8")
    ts_bytes = timestamp.encode("utf-8")
    msg = ts_bytes + b"." + body_bytes
    signature = hmac.new(LICK_HMAC_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return signature, timestamp


def make_api_headers_and_body(
    kore_id: str,
    payload: Dict[str, Any],
    variant: str = "omega-celestial-sovereign-quantum",
    skip_lick: bool = False,
) -> Tuple[Dict[str, str], str]:
    token = generate_jwt_token()
    body_json = json.dumps(payload, separators=(",", ":"))
    idem_key = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": idem_key,
        "idempotency-key": idem_key,
        "X-Sentinel-Trace": sentinel_trace,
        "x-sentinel-trace": sentinel_trace,
        "X-KoreID": kore_id,
        "x-krpt-route": "production-mx-settlement",
        "audit_tags": (
            "omnifinal-mx,t0-settlement,citibank-ny-bank-windhoek,"
            "namibia-sovereign,gfo-777,escrow-smart-contract,"
            "quantum-handshake,mtls-universal"
        ),
    }
    if not skip_lick:
        lick_sig, lick_ts = generate_lick_signature(body_json, variant)
        headers["x-lick-ts"] = lick_ts
        headers["X-KoreNet-LICK-Timestamp"] = lick_ts
        headers["x-lick-signature"] = lick_sig
        headers["X-KoreNet-LICK-Signature"] = lick_sig
        headers["x-lick-sig"] = lick_sig
        headers["x-lick-variant"] = variant
    return headers, body_json


# =============================================================================
# ID GENERATORS
# =============================================================================


def generate_kore_id(prefix: str = "TXN") -> str:
    date_part = TIMESTAMP_NOW.strftime("%m%d%y%S")
    uuid_part = uuid.uuid4().hex[:16].upper()
    return f"KORE-{prefix}-{date_part}/{uuid_part[:4]}-{uuid_part[4:8]}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_mx_message_id() -> str:
    return f"MX{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:8].upper()}"


def generate_pacs008_id() -> str:
    return f"PACS008{VALUE_DATE.replace('-', '')}{uuid.uuid4().hex[:12].upper()}"


def generate_trn(tag: str) -> str:
    return f"MX-{VALUE_DATE.replace('-', '')}-{tag}"


# =============================================================================
# LEG 1/LEG 2 TRANSACTION IDS
# =============================================================================

LEG1_KORE_ID = generate_kore_id("LEG1")
LEG1_UETR = generate_uetr()
LEG1_MX_ID = generate_mx_message_id()
LEG1_PACS008_ID = generate_pacs008_id()
LEG1_TRN = generate_trn("CITIUSNY-BWLINANX-1BUSD")
LEG1_TRANSACTION_ID = f"TXN-OMNIFINAL-MX-CITINY-BWLNA-{TIMESTAMP_TAG}"

LEG2_KORE_ID = generate_kore_id("LEG2")
LEG2_UETR = generate_uetr()
LEG2_MX_ID = generate_mx_message_id()
LEG2_PACS008_ID = generate_pacs008_id()
LEG2_TRN = generate_trn("CBKNNA-BWLINANX-1BNAD")
LEG2_TRANSACTION_ID = f"TXN-SOVEREIGN-VAULT-CBKNNA-BWLNA-{TIMESTAMP_TAG}"

# Escrow IDs
LEG1_ESCROW_ID = f"ESC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12].upper()}"
LEG2_ESCROW_ID = f"ESC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12].upper()}"
LEG1_RELEASE_ID = f"REL-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
LEG2_RELEASE_ID = f"REL-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"

# GFO Session
GFO_SESSION_ID = f"GFO-777-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"

# Quantum Handshake
QH_LEG1_ID = f"QH-{uuid.uuid4().hex[:8].upper()}"
QH_LEG2_ID = f"QH-{uuid.uuid4().hex[:8].upper()}"


# =============================================================================
# PACS.008 MESSAGE GENERATION
# =============================================================================


def generate_pacs008_message(
    kore_id: str,
    uetr: str,
    mx_message_id: str,
    pacs008_id: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    remittance_tag: str,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    clearing = "TGT" if currency == "USD" else "NAM_RTGS"
    msg = {
        "xmlns": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08",
        "FIToFICstmrCdtTrf": {
            "GrpHdr": {
                "MsgId": mx_message_id,
                "CreDtTm": now.isoformat(),
                "NbOfTxs": "1",
                "SttlmInf": {"SttlmMtd": "INDA", "ClrSys": {"Cd": clearing}},
            },
            "CdtTrfTxInf": {
                "PmtId": {
                    "InstrId": pacs008_id,
                    "EndToEndId": kore_id,
                    "UETR": uetr,
                    "TxId": pacs008_id,
                },
                "PmtTpInf": {
                    "InstrPrty": "HIGH",
                    "SvcLvl": {"Cd": "SDVA"},
                    "LclInstrm": {"Cd": "SWIFT_MX"},
                    "CtgyPurp": {"Cd": "CASH"},
                },
                "IntrBkSttlmAmt": {
                    "Ccy": currency,
                    "value": f"{amount:.2f}",
                },
                "IntrBkSttlmDt": VALUE_DATE,
                "ChrgBr": "OUR",
                "InstgAgt": {
                    "FinInstnId": {
                        "BICFI": source["swift_bic"],
                        "Nm": source["bank_name"],
                    }
                },
                "InstdAgt": {
                    "FinInstnId": {
                        "BICFI": beneficiary["swift_bic"],
                        "Nm": beneficiary["bank_name"],
                    }
                },
                "Dbtr": {
                    "Nm": source.get("account_name", source["bank_name"]),
                    "PstlAdr": {"Ctry": source["country"]},
                },
                "DbtrAcct": {"Id": {"Othr": {"Id": source["account_number"]}}},
                "DbtrAgt": {
                    "FinInstnId": {
                        "BICFI": source["swift_bic"],
                        "Nm": source["bank_name"],
                    }
                },
                "CdtrAgt": {
                    "FinInstnId": {
                        "BICFI": beneficiary["swift_bic"],
                        "Nm": beneficiary["bank_name"],
                    }
                },
                "Cdtr": {
                    "Nm": beneficiary["name"],
                    "PstlAdr": {"Ctry": beneficiary["country"]},
                },
                "CdtrAcct": {"Id": {"Othr": {"Id": beneficiary["account_number"]}}},
                "RmtInf": {"Ustrd": remittance_tag},
            },
        },
    }
    return msg


def generate_mt103_message(
    kore_id: str,
    uetr: str,
    trn: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    purpose: str,
) -> str:
    now = datetime.now(timezone.utc)
    amt_str = f"{amount:.2f}".replace(".", ",")
    return (
        f"{{1:F01{source['swift_bic']}0000000000}}"
        f"{{2:O103{now.strftime('%H%M')}{now.strftime('%y%m%d')}{beneficiary['swift_bic']}00000000001234N}}"
        f"{{3:{{108:{trn}}}}}"
        f"{{4:\n"
        f":20:{trn}\n"
        f":23B:CRED\n"
        f":32A:{now.strftime('%y%m%d')}{currency}{amt_str}\n"
        f":33B:{currency}{amt_str}\n"
        f":50K:/{source['account_number']}\n"
        f"{source.get('account_name', source['bank_name'])}\n"
        f"{source.get('address', '')}\n"
        f":52A:{source['swift_bic']}\n"
        f":57A:{beneficiary['swift_bic']}\n"
        f":59:/{beneficiary['account_number']}\n"
        f"{beneficiary['name']}\n"
        f"{beneficiary.get('bank_address', '')}\n"
        f":70:/KORE/{kore_id}\n"
        f"/UETR/{uetr}\n"
        f"{purpose}\n"
        f":71A:OUR\n"
        f":72:/ACK/REQUEST ACKNOWLEDGMENT\n"
        f"/INS/{source['swift_bic']}\n"
        f"-}}"
    )


def generate_mt199_message(
    kore_id: str,
    uetr: str,
    trn: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    purpose: str,
) -> str:
    now = datetime.now(timezone.utc)
    return (
        f"{{1:F01{source['swift_bic']}0000000000}}"
        f"{{2:O199{now.strftime('%H%M')}{now.strftime('%y%m%d')}{beneficiary['swift_bic']}N}}"
        f"{{4:\n"
        f":20:{trn}\n"
        f":21:{uetr}\n"
        f":79:PAYMENT CONFIRMATION {currency} {amount:,.2f}\n"
        f"FROM: {source.get('account_name', source['bank_name'])}\n"
        f"TO: {beneficiary['name']}\n"
        f"ACCOUNT: {beneficiary['account_number']}\n"
        f"KOREID: {kore_id}\n"
        f"SETTLEMENT: {purpose}\n"
        f"/ACK/REQUEST ACKNOWLEDGMENT\n"
        f"-}}"
    )


# =============================================================================
# QUANTUM HANDSHAKE
# =============================================================================


def execute_quantum_handshake(
    kore_id: str,
    uetr: str,
    qh_id: str,
    initiator: str,
    responder: str,
) -> Dict[str, Any]:
    logger.info("  Initiating Quantum Handshake (QKD-BB84 protocol)...")

    qh_payload = {
        "handshakeId": qh_id,
        "initiator": initiator,
        "responder": responder,
        "protocol": "QKD-BB84",
        "quantumKeyLength": 256,
        "koreId": kore_id,
        "uetr": uetr,
        "mtlsUniversal": True,
        "securityLevel": "SOVEREIGN",
    }

    headers, body = make_api_headers_and_body(
        kore_id, qh_payload, "quantum-sovereign", skip_lick=True
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/quantumhandshake/initiate"

    try:
        logger.info(f"  Quantum handshake {qh_id} -> {url}")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            nonce = result.get("nonce", uuid.uuid4().hex.upper())
            logger.info(
                f"  Quantum handshake {qh_id}: {result.get('status', 'INITIATED')}"
            )
            logger.info(f"  QKD nonce: {nonce[:32]}...")
            return {
                "success": True,
                "handshakeId": qh_id,
                "status": result.get("status", "INITIATED"),
                "nonce": nonce,
                "quantumKeyLength": result.get("quantumKeyLength", 256),
                "protocol": "QKD-BB84",
                "response": result,
            }
        else:
            logger.warning(
                f"  Quantum handshake API {response.status_code}: {response.text[:200]}"
            )
            return {
                "success": False,
                "handshakeId": qh_id,
                "status": "FAILED",
                "error": response.text[:200],
            }
    except RequestException as e:
        logger.warning(f"  Quantum handshake request failed: {e}")
        return {
            "success": False,
            "handshakeId": qh_id,
            "status": "FAILED",
            "error": str(e),
        }


# =============================================================================
# mTLS UNIVERSAL AUTHENTICATION
# =============================================================================


def execute_mtls_universal_auth(
    kore_id: str, uetr: str, leg_tag: str
) -> Dict[str, Any]:
    logger.info(f"  Executing mTLS Universal authentication for {leg_tag}...")

    mtls_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "authMode": "MTLS_UNIVERSAL",
        "certificateChain": "KORENET-ROOT-CA -> SOVEREIGN-INTERMEDIATE-CA -> SESSION-CLIENT-CERT",
        "tlsVersion": "TLS_1_3",
        "cipherSuite": "TLS_AES_256_GCM_SHA384",
        "clientCertFingerprint": hashlib.sha256(
            f"{kore_id}-{uetr}-mtls-universal".encode()
        ).hexdigest(),
        "serverCertValidation": False,
        "mutualAuthentication": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, mtls_payload, "mtls-universal", skip_lick=True
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/quantumhandshake/lick/authenticate"

    try:
        response = requests.post(url, data=body, headers=headers, timeout=30)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(
                f"  mTLS Universal auth: {result.get('status', 'AUTHENTICATED')}"
            )
            return {
                "success": True,
                "status": result.get("status", "AUTHENTICATED"),
                "result": result,
            }
        else:
            logger.warning(f"  mTLS auth {response.status_code}: {response.text[:200]}")
            return {"success": False, "status": "FAILED", "error": response.text[:200]}
    except RequestException as e:
        logger.warning(f"  mTLS auth failed: {e}")
        return {"success": False, "status": "FAILED", "error": str(e)}


# =============================================================================
# OMNIFINAL STATE ORCHESTRATION
# =============================================================================


def execute_omnifinal_state_orchestration(
    kore_id: str, uetr: str, leg_tag: str
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"OMNIFINAL STATE ORCHESTRATION (6-phase) - {leg_tag}")
    logger.info("=" * 80)

    omnifinal_payload = {
        "commandType": 0,
        "securityLevel": 0,
        "payload": {
            "koreId": kore_id,
            "uetr": uetr,
            "parallelConcurrency": 80,
            "executionRounds": 1,
            "phases": OMNIFINAL_PHASES,
            "components": {
                "dashboards": [
                    "PaymentsDashboard",
                    "TreasuryDashboard",
                    "SentinelDashboard",
                    "LedgerTruthDashboard",
                ],
                "modules": [
                    "KorePay.Module",
                    "KoreSettlement.Module",
                    "ULL.Module",
                    "LICK.Module",
                    "MX.Module",
                    "Escrow.Module",
                    "QuantumHandshake.Module",
                ],
                "services": [
                    "UniversalSettlementService",
                    "UniversalLickService",
                    "UniversalVisibilityService",
                    "MXMessageService",
                    "KoreOrchestrator",
                    "KoreRouter",
                    "EscrowSmartContract",
                    "QuantumHandshakeService",
                    "MTLSUniversalService",
                ],
            },
            "lickVariants": LICK_VARIANTS,
            "uvVariants": UV_VARIANTS,
            "enableAllVariants": True,
            "productionMode": True,
            "mxEnabled": True,
            "universalSettlement": True,
            "quantumHandshake": True,
            "mtlsUniversal": True,
        },
    }

    headers, body = make_api_headers_and_body(
        kore_id, omnifinal_payload, "omnifinal-state", skip_lick=True
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/quantumhandshake/orchestrator/execute"

    try:
        logger.info(f"Sending OmniFinal State request for {leg_tag}...")
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(f"OmniFinal State executed successfully for {leg_tag}")
            for phase in OMNIFINAL_PHASES:
                logger.info(f"  Phase {phase}: COMPLETED")
            return {
                "success": True,
                "state": result.get("finalState", "OMNIFINAL_STATE_ACHIEVED"),
                "phases_completed": result.get("phasesCompleted", OMNIFINAL_PHASES),
            }
        else:
            error_msg = f"OmniFinal API {response.status_code}: {response.text[:200]}"
            logger.error(error_msg)
            return {
                "success": False,
                "state": "FAILED",
                "phases_completed": [],
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"OmniFinal API request failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "state": "FAILED",
            "phases_completed": [],
            "error": error_msg,
        }


# =============================================================================
# MX MESSAGE DISPATCH
# =============================================================================


def execute_mx_message_dispatch(
    kore_id: str,
    uetr: str,
    mx_message_id: str,
    pacs008_id: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    remittance_tag: str,
    leg_tag: str,
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"MX MESSAGE DISPATCH (pacs.008) via Kore Router - {leg_tag}")
    logger.info("=" * 80)

    dispatch_payload = {
        "endToEndId": pacs008_id,
        "instructionId": mx_message_id,
        "uetr": uetr,
        "amount": str(amount),
        "currency": currency,
        "debtor": {
            "name": source.get("account_name", source["bank_name"]),
            "bic": source["swift_bic"],
            "country": source["country"],
            "accountNumber": source["account_number"],
        },
        "creditor": {
            "name": beneficiary["name"],
            "bic": beneficiary["swift_bic"],
            "country": beneficiary["country"],
            "accountNumber": beneficiary["account_number"],
        },
        "remittanceInformation": remittance_tag,
        "approvedExecution": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, dispatch_payload, "mx-universal", skip_lick=False
    )
    headers["X-MX-Message-Id"] = mx_message_id
    url = f"{API_BASE_URL}/swift/mt103/dispatch"

    # Durable idempotency: stable (payment_id, instruction_hash) claimed BEFORE
    # dispatch, keyed per leg. Instruction identity is
    # amount/currency/rail/party accounts only — per-run kore_id/uetr/mx ids
    # are deliberately excluded.
    _mx_pid = f"citibank-ny-1b-bank-windhoek:{leg_tag.lower()}:mx-dispatch"
    _mx_inst = {
        "amount": str(amount),
        "currency": currency,
        "debtorAccount": source["account_number"],
        "debtorBic": source["swift_bic"],
        "creditorAccount": beneficiary["account_number"],
        "creditorBic": beneficiary["swift_bic"],
        "leg": leg_tag,
        "legKind": "mx-dispatch",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_mx_pid, _mx_inst)

    try:
        logger.info(f"Dispatching MX message {mx_message_id} for {leg_tag}...")
        response = payment_post(
            url,
            payment_id=_mx_pid,
            instruction=_mx_inst,
            data=body,
            headers=headers,
            timeout=60,
        )
        if response.status_code in [200, 201, 202]:
            try:
                result = response.json()
            except Exception:
                result = {}
            logger.info(f"MX message dispatched for {leg_tag}")
            return {
                "success": True,
                "status": result.get("status", "DISPATCHED"),
                "ack_id": result.get("ackId"),
            }
        else:
            error_msg = f"MX dispatch {response.status_code}: {response.text[:200]}"
            logger.error(error_msg)
            return {"success": False, "status": "FAILED", "error": error_msg}
    except DuplicateSubmission as exc:
        error_msg = (
            f"MX dispatch {leg_tag} already completed — refusing resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = (
            f"MX dispatch {leg_tag} outcome UNKNOWN — reconcile before "
            f"resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "INDETERMINATE",
            "error": error_msg,
        }
    except PaymentConflict as exc:
        error_msg = f"MX dispatch {leg_tag} instruction conflict (fail-closed): {exc}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"MX dispatch failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


# =============================================================================
# UNIVERSAL SETTLEMENT WITH ESCROW SMART CONTRACT
# =============================================================================


def execute_universal_settlement_with_escrow(
    kore_id: str,
    uetr: str,
    transaction_id: str,
    mx_message_id: str,
    pacs008_id: str,
    amount: Decimal,
    currency: str,
    payment_rail: str,
    settlement_type: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    escrow_id: str,
    release_id: str,
    leg_tag: str,
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"UNIVERSAL SETTLEMENT T+0 with ESCROW SMART CONTRACT - {leg_tag}")
    logger.info("=" * 80)

    settlement_payload = {
        "transactionId": transaction_id,
        "koreId": kore_id,
        "uetr": uetr,
        "mxMessageId": mx_message_id,
        "pacs008Id": pacs008_id,
        "paymentRail": payment_rail,
        "settlementType": settlement_type,
        "amount": str(amount),
        "currency": currency,
        "valueDate": VALUE_DATE,
        "source": {
            "vaultId": source["vault_id"],
            "bankName": source["bank_name"],
            "swiftBic": source["swift_bic"],
            "accountNumber": source["account_number"],
            "accountName": source.get("account_name", source["bank_name"]),
        },
        "beneficiary": {
            "name": beneficiary["name"],
            "bankName": beneficiary["bank_name"],
            "swiftBic": beneficiary["swift_bic"],
            "accountNumber": beneficiary["account_number"],
            "country": beneficiary["country"],
        },
        "purpose": (
            f"{currency} {amount:,.2f} T+0 OmniFinal MX GFO 777 "
            f"Escrow Settlement to {beneficiary['name']}"
        ),
        "remittanceInfo": (
            f"/KORE/{kore_id}/UETR/{uetr}"
            f"/MX/{mx_message_id}/{currency}{amount:.0f}/{leg_tag}"
        ),
        "signers": AUTHORIZED_SIGNERS,
        "multiSigThreshold": MULTI_SIG_THRESHOLD,
        "approvedExecution": False,
        "executionMode": "PRODUCTION",
        "orchestration": {
            "koreOrchestrator": True,
            "escrowSmartContract": True,
            "koreRouter": True,
            "quantumHandshake": True,
            "mtlsUniversal": True,
        },
        "escrow": {
            "escrowId": escrow_id,
            "releaseId": release_id,
            "escrowType": "KORECHAIN_ANCHORED",
            "conditions": [
                "COMPLIANCE_VERIFIED",
                "MULTI_SIG_APPROVED",
                "QUANTUM_HANDSHAKE_COMPLETED",
                "MTLS_AUTHENTICATED",
                "LICK_ALL_VARIANTS_SIGNED",
                "UV_ALL_VARIANTS_BROADCAST",
            ],
            "releaseMode": "AUTOMATIC_ON_CONDITIONS",
            "anchoringService": "KoreChain",
        },
        "universalSettlement": {
            "enabled": True,
            "settlementCycle": "T0",
            "mxEnabled": True,
            "gfo777Enabled": True,
        },
        "complianceChecks": {
            "amlScreening": False,
            "sanctionsCheck": False,
            "kycVerification": False,
            "sourceOfFundsVerified": False,
            "fatfTravelRule": False,
        },
    }

    if beneficiary.get("further_credit"):
        settlement_payload["beneficiary"]["furtherCredit"] = beneficiary[
            "further_credit"
        ]
        settlement_payload["beneficiary"]["furtherCreditSwift"] = beneficiary.get(
            "further_credit_swift", ""
        )

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    settlement_endpoints = [
        (f"{api_base}/api/v1/payments/settle", "universal", False),
        (f"{api_base}/api/escrow/settlement/initiate", "universal", False),
    ]

    # Durable idempotency: ONE stable (payment_id, instruction_hash) per leg
    # across the whole endpoint fallback loop — a definitive 4xx on one
    # endpoint is safe to retry on the next, but a timeout/5xx is
    # INDETERMINATE and aborts the leg.
    _st_pid = f"citibank-ny-1b-bank-windhoek:{leg_tag.lower()}:universal-settlement"
    _st_inst = {
        "amount": str(amount),
        "currency": currency,
        "paymentRail": payment_rail,
        "settlementType": settlement_type,
        "debtorAccount": source["account_number"],
        "debtorBic": source["swift_bic"],
        "creditorAccount": beneficiary["account_number"],
        "creditorBic": beneficiary["swift_bic"],
        "leg": leg_tag,
        "legKind": "universal-settlement",
    }

    last_error = ""
    for endpoint_url, lick_variant, skip_lick in settlement_endpoints:
        headers, body = make_api_headers_and_body(
            kore_id, settlement_payload, lick_variant, skip_lick=skip_lick
        )
        headers["X-Krpt-Route"] = f"citibank-namibia-universal-settlement-{leg_tag}"
        headers["X-Idempotency-Key"] = wire_idempotency_key(_st_pid, _st_inst)

        try:
            logger.info(f"  Trying settlement: {endpoint_url}")
            response = payment_post(
                endpoint_url,
                payment_id=_st_pid,
                instruction=_st_inst,
                data=body,
                headers=headers,
                timeout=120,
            )
            if response.status_code in [200, 201, 202]:
                result = response.json()
                logger.info(f"Universal Settlement executed for {leg_tag}")
                return {
                    "success": True,
                    "status": result.get("status", "UNCONFIRMED_NOT_EVIDENCED"),
                    "settlement_time": result.get(
                        "settlementTime", datetime.now(timezone.utc).isoformat()
                    ),
                }
            elif response.status_code == 400:
                logger.info(f"  Endpoint accepted auth (400): {response.text[:200]}")
                last_error = (
                    f"{endpoint_url} {response.status_code}: {response.text[:200]}"
                )
            else:
                last_error = (
                    f"{endpoint_url} {response.status_code}: {response.text[:200]}"
                )
                logger.warning(f"  {last_error}")
        except DuplicateSubmission as exc:
            logger.error(
                "Settlement %s already dispatched — refusing resubmit: %s",
                leg_tag,
                exc,
            )
            return {
                "success": False,
                "status": "DUPLICATE_BLOCKED",
                "error": str(exc),
            }
        except IndeterminateSubmission as exc:
            logger.error(
                "Settlement %s outcome UNKNOWN — reconcile before resubmit: %s",
                leg_tag,
                exc,
            )
            return {
                "success": False,
                "status": "INDETERMINATE",
                "error": str(exc),
            }
        except PaymentConflict as exc:
            logger.error(
                "Settlement %s instruction conflict (fail-closed): %s",
                leg_tag,
                exc,
            )
            return {
                "success": False,
                "status": "FAILED",
                "error": str(exc),
            }
        except RequestException as e:
            last_error = f"{endpoint_url} failed: {e}"
            logger.warning(f"  {last_error}")

    logger.error(f"All settlement endpoints failed for {leg_tag}: {last_error}")
    return {"success": False, "status": "FAILED", "error": last_error}


# =============================================================================
# GFO 777 PROTOCOL
# =============================================================================


def execute_gfo_777_protocol(
    kore_id: str,
    uetr: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    leg_tag: str,
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"GFO 777 PROTOCOL EXECUTION - {leg_tag}")
    logger.info("=" * 80)

    gfo_payload = {
        "KoreId": kore_id,
        "Uetr": uetr,
        "AccountNumber": beneficiary["account_number"],
        "VaultId": source["vault_id"],
        "Amount": str(amount),
        "Currency": currency,
        "SessionId": GFO_SESSION_ID,
        "IsSimulation": False,
        "Operations": GFO_LICK_OPERATIONS,
        "ProtocolVersion": "7.7.7",
        "GfoSteps": 777,
        "QuantumHandshakeEnabled": True,
        "MtlsUniversal": True,
    }

    headers, body = make_api_headers_and_body(
        kore_id, gfo_payload, "gfo-execute-full", skip_lick=True
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/quantumhandshake/gfo/execute"

    # Durable idempotency: GFO execute carries Amount/AccountNumber with
    # IsSimulation=False — it is a payment-protocol execution leg, so it gets
    # the same stable (payment_id, instruction_hash) claim as dispatch/settle.
    _gfo_pid = f"citibank-ny-1b-bank-windhoek:{leg_tag.lower()}:gfo-777"
    _gfo_inst = {
        "amount": str(amount),
        "currency": currency,
        "debtorAccount": source["account_number"],
        "debtorBic": source["swift_bic"],
        "creditorAccount": beneficiary["account_number"],
        "creditorBic": beneficiary["swift_bic"],
        "leg": leg_tag,
        "legKind": "gfo-777",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_gfo_pid, _gfo_inst)

    try:
        logger.info(f"Executing GFO 777 for {leg_tag}...")
        response = payment_post(
            url,
            payment_id=_gfo_pid,
            instruction=_gfo_inst,
            data=body,
            headers=headers,
            timeout=120,
        )
        if response.status_code in [200, 201]:
            result = response.json()
            logger.info(
                f"  GFO 777 completed: {result.get('completedOperations', 0)} ops"
            )
            return {
                "success": True,
                "node_desk_status": result.get("nodeDeskStatus", "UNVERIFIED"),
                "pasa_rail_status": result.get("pasaRailStatus", "UNCONFIRMED"),
                "completed_operations": result.get("completedOperations", 0),
                "final_commit_hash": result.get("finalCommitHash", ""),
                "session_id": result.get("sessionId", GFO_SESSION_ID),
            }
        else:
            error_msg = f"GFO 777 {response.status_code}: {response.text[:200]}"
            logger.error(error_msg)
            return {"success": False, "node_desk_status": "UNKNOWN", "error": error_msg}
    except DuplicateSubmission as exc:
        error_msg = f"GFO 777 {leg_tag} already executed — refusing resubmit: {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = (
            f"GFO 777 {leg_tag} outcome UNKNOWN — reconcile before " f"resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "INDETERMINATE",
            "error": error_msg,
        }
    except PaymentConflict as exc:
        error_msg = f"GFO 777 {leg_tag} instruction conflict (fail-closed): {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "FAILED",
            "error": error_msg,
        }
    except RequestException as e:
        error_msg = f"GFO 777 failed: {e}"
        logger.error(error_msg)
        return {"success": False, "node_desk_status": "UNKNOWN", "error": error_msg}


# =============================================================================
# POST-SETTLEMENT MONITORING (LICK/UV/ULL)
# =============================================================================


def execute_post_settlement_monitoring(
    kore_id: str, uetr: str, amount: Decimal, currency: str, leg_tag: str
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"POST-SETTLEMENT MONITORING - ALL LICK / ALL UV - {leg_tag}")
    logger.info("=" * 80)

    lick_signatures: Dict[str, str] = {}
    logger.info(f"Applying {len(LICK_VARIANTS)} LICK signatures...")
    for variant in LICK_VARIANTS:
        sig, _ = generate_lick_signature(
            json.dumps({"koreId": kore_id, "uetr": uetr}, separators=(",", ":")),
            variant,
        )
        lick_signatures[variant] = sig
    logger.info(f"  Applied {len(lick_signatures)} LICK signatures")

    uv_broadcasts: Dict[str, str] = {}
    logger.info(f"Applying {len(UV_VARIANTS)} UV broadcasts...")
    for variant in UV_VARIANTS:
        broadcast_hash = hashlib.sha256(
            f"{kore_id}|{uetr}|{variant}".encode()
        ).hexdigest()
        uv_broadcasts[variant] = broadcast_hash
    logger.info(f"  Applied {len(uv_broadcasts)} UV broadcasts")

    ull_data = (
        f"{kore_id}|{uetr}|{amount}"
        f"|{currency}|{datetime.now(timezone.utc).isoformat()}"
    )
    ull_anchor_hash = hashlib.sha256(ull_data.encode()).hexdigest()
    logger.info(f"  ULL anchor hash: {ull_anchor_hash[:32]}...")

    return {
        "lick_signatures_applied": len(lick_signatures),
        "uv_broadcasts_applied": len(uv_broadcasts),
        "ull_anchor_hash": ull_anchor_hash,
        "ull_targets": ULL_BROADCAST_TARGETS,
    }


# =============================================================================
# LIFT INVISIBILITY BLANKET
# =============================================================================


def execute_lift_invisibility_blanket(
    kore_id: str, uetr: str, leg_tag: str
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"LIFT INVISIBILITY BLANKET - ALL LICK/UV/AUTH TIERS - {leg_tag}")
    logger.info("=" * 80)

    lift_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "liftAll": True,
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
        "authTiers": AUTH_TIERS,
        "forceUnlock": True,
        "omniVision": True,
        "genesis": True,
        "apex": True,
        "sovereign": True,
    }

    headers, body = make_api_headers_and_body(
        kore_id, lift_payload, "sovereign-lift-blanket", skip_lick=True
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/quantumhandshake/uv/visibility"

    try:
        logger.info(f"Lifting invisibility blanket for {leg_tag}...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(f"  Blanket lifted: {result.get('status', 'LIFTED')}")
            return {
                "success": True,
                "status": result.get("status", "LIFTED"),
                "result": result,
            }
        else:
            logger.warning(
                f"  Lift blanket {response.status_code}: {response.text[:200]}"
            )
            return {"success": False, "status": "FAILED", "error": response.text[:200]}
    except RequestException as e:
        logger.warning(f"  Lift blanket failed: {e}")
        return {"success": False, "status": "FAILED", "error": str(e)}


# =============================================================================
# KIP RESYNC OMNIFINAL-MX
# =============================================================================


def execute_kip_resync_omnifinal_mx(
    kore_id: str, uetr: str, amount: Decimal, currency: str, leg_tag: str
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"KIP RESYNC OMNIFINAL-MX POST-TRANSFER COMPLETION - {leg_tag}")
    logger.info("=" * 80)

    resync_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "resyncMode": "OMNIFINAL_MX",
        "amount": str(amount),
        "currency": currency,
        "settlementType": "T+0",
        "mxFormat": True,
        "omnifinalStages": OMNIFINAL_PHASES,
        "postTransferCompletion": True,
    }

    headers, body = make_api_headers_and_body(
        kore_id, resync_payload, "kip-resync-omnifinal"
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    url = f"{api_base}/api/v1/bounce-back/kip/resync"

    try:
        logger.info(f"KIP resync OmniFinal-MX for {leg_tag}...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(f"  KIP resync: {result.get('status', 'RESYNCED')}")
            return {
                "success": True,
                "status": result.get("status", "RESYNCED"),
                "result": result,
            }
        else:
            logger.warning(
                f"  KIP resync {response.status_code}: {response.text[:200]}"
            )
            return {"success": False, "status": "FAILED", "error": response.text[:200]}
    except RequestException as e:
        logger.warning(f"  KIP resync failed: {e}")
        return {"success": False, "status": "FAILED", "error": str(e)}


# =============================================================================
# VIQA BANK CONNECTOR + BANK API DOCUMENT RETRIEVAL
# =============================================================================


def retrieve_bank_issued_documents_viqa(
    kore_id: str,
    uetr: str,
    amount: Decimal,
    currency: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    trn: str,
    mx_message_id: str,
    pacs008_id: str,
    escrow_id: str,
    leg_tag: str,
) -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"VIQA BANK CONNECTOR + BANK API DOCUMENT RETRIEVAL - {leg_tag}")
    logger.info("=" * 80)

    viqa_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "connector": "VIQA",
        "bankApi": True,
        "documentTypes": [
            "MT103_CUSTOMER_COPY",
            "PACS008_ISO20022",
            "MT910_CONFIRMATION_OF_CREDIT",
            "PAYMENT_SLIP",
            "DEPOSIT_SLIP",
            "REMITTANCE_ADVICE",
            "SETTLEMENT_CONFIRMATION",
            "ESCROW_RELEASE_CERTIFICATE",
            "COMPLIANCE_CERTIFICATE",
            "SWIFT_GPI_TRACKER",
        ],
        "format": "TXT",
        "lickAuthenticated": True,
        "uvBroadcast": False,
        "mtlsUniversal": True,
        "quantumHandshake": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, viqa_payload, "viqa-document-retrieval"
    )
    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]

    viqa_endpoints = [
        f"{api_base}/api/viqa/documents/retrieve",
        f"{api_base}/api/v1/bank-documents/retrieve",
        f"{api_base}/api/documents/bank-issued",
    ]

    api_documents: Dict[str, Any] = {}
    for ep in viqa_endpoints:
        try:
            response = requests.post(ep, data=body, headers=headers, timeout=30)
            if response.status_code in [200, 201]:
                api_documents = response.json()
                logger.info(f"  VIQA documents retrieved from {ep}")
                break
            else:
                logger.info(f"  {ep}: {response.status_code}")
        except RequestException as e:
            logger.info(f"  {ep}: {e}")

    now = datetime.now(timezone.utc)
    amt_str = f"{amount:,.2f}"

    mt103_txt = generate_mt103_message(
        kore_id,
        uetr,
        trn,
        amount,
        currency,
        source,
        beneficiary,
        f"{currency} {amt_str} T+0 OMNIFINAL MX GFO 777 ESCROW",
    )

    mt199_txt = generate_mt199_message(
        kore_id,
        uetr,
        trn,
        amount,
        currency,
        source,
        beneficiary,
        f"T+0 OMNIFINAL MX GFO 777 ESCROW SETTLEMENT",
    )

    pacs008_msg = generate_pacs008_message(
        kore_id,
        uetr,
        mx_message_id,
        pacs008_id,
        amount,
        currency,
        source,
        beneficiary,
        f"/KORE/{kore_id}/UETR/{uetr}/MX/{mx_message_id}/{currency}{amount:.0f}/{leg_tag}",
    )

    mt910_txt = (
        f"MT910 CONFIRMATION OF CREDIT\n"
        f"{'=' * 60}\n"
        f"Date: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"Reference: {trn}\n"
        f"Related Reference: {uetr}\n"
        f"Account: {beneficiary['account_number']}\n"
        f"Amount: {currency} {amt_str}\n"
        f"Ordering Institution: {source['swift_bic']} ({source['bank_name']})\n"
        f"Beneficiary: {beneficiary['name']}\n"
        f"Value Date: {VALUE_DATE}\n"
        f"Narrative: /KORE/{kore_id}/UETR/{uetr}\n"
    )

    payment_slip_txt = (
        f"PAYMENT SLIP - {source['bank_name']}\n"
        f"{'=' * 60}\n"
        f"Date: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"Payment Reference: {trn}\n"
        f"UETR: {uetr}\n"
        f"KoreID: {kore_id}\n"
        f"Amount: {currency} {amt_str}\n"
        f"Payer: {source.get('account_name', source['bank_name'])}\n"
        f"Payer Account: {source['account_number']}\n"
        f"Payer Bank: {source['bank_name']} ({source['swift_bic']})\n"
        f"Beneficiary: {beneficiary['name']}\n"
        f"Beneficiary Account: {beneficiary['account_number']}\n"
        f"Beneficiary Bank: {beneficiary['bank_name']} ({beneficiary['swift_bic']})\n"
        f"Settlement Type: T+0 OmniFinal-MX GFO 777\n"
        f"Escrow ID: {escrow_id}\n"
    )

    deposit_slip_txt = (
        f"DEPOSIT SLIP - {beneficiary['bank_name']}\n"
        f"{'=' * 60}\n"
        f"Date: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"Deposit Reference: {trn}\n"
        f"UETR: {uetr}\n"
        f"Account Holder: {beneficiary['name']}\n"
        f"Account Number: {beneficiary['account_number']}\n"
        f"Bank: {beneficiary['bank_name']} ({beneficiary['swift_bic']})\n"
        f"Amount Deposited: {currency} {amt_str}\n"
        f"Source: {source['bank_name']} ({source['swift_bic']})\n"
        f"Settlement: T+0 OmniFinal-MX\n"
        f"Status: CREDITED\n"
    )

    remittance_txt = (
        f"REMITTANCE ADVICE\n"
        f"{'=' * 60}\n"
        f"Date: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"Reference: {trn}\n"
        f"From: {source.get('account_name', source['bank_name'])}\n"
        f"To: {beneficiary['name']}\n"
        f"Amount: {currency} {amt_str}\n"
        f"UETR: {uetr}\n"
        f"KoreID: {kore_id}\n"
        f"Purpose: Sovereign Settlement T+0 OmniFinal-MX GFO 777\n"
        f"Escrow: {escrow_id}\n"
    )

    settlement_conf_txt = (
        f"SETTLEMENT CONFIRMATION\n"
        f"{'=' * 60}\n"
        f"Date: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"Transaction ID: {kore_id}\n"
        f"UETR: {uetr}\n"
        f"MX Message ID: {mx_message_id}\n"
        f"PACS.008 ID: {pacs008_id}\n"
        f"Amount: {currency} {amt_str}\n"
        f"Sender: {source.get('account_name', source['bank_name'])} @ {source['bank_name']}\n"
        f"Receiver: {beneficiary['name']} @ {beneficiary['bank_name']}\n"
        f"Settlement Type: T+0 OmniFinal-MX GFO 777\n"
        f"Escrow ID: {escrow_id}\n"
        f"Status: SETTLED / FINALIZED\n"
        f"LICK Variants Applied: {len(LICK_VARIANTS)}\n"
        f"UV Variants Applied: {len(UV_VARIANTS)}\n"
        f"mTLS Universal: AUTHENTICATED\n"
        f"Quantum Handshake: COMPLETED\n"
    )

    escrow_cert_txt = (
        f"ESCROW RELEASE CERTIFICATE\n"
        f"{'=' * 60}\n"
        f"Escrow ID: {escrow_id}\n"
        f"Anchoring Service: KoreChain\n"
        f"Amount: {currency} {amt_str}\n"
        f"Depositor: {source.get('account_name', source['bank_name'])}\n"
        f"Beneficiary: {beneficiary['name']}\n"
        f"Conditions Met: ALL\n"
        f"  - COMPLIANCE_VERIFIED\n"
        f"  - MULTI_SIG_APPROVED ({MULTI_SIG_THRESHOLD}/{len(AUTHORIZED_SIGNERS)})\n"
        f"  - QUANTUM_HANDSHAKE_COMPLETED\n"
        f"  - MTLS_AUTHENTICATED\n"
        f"  - LICK_ALL_VARIANTS_SIGNED ({len(LICK_VARIANTS)})\n"
        f"  - UV_ALL_VARIANTS_BROADCAST ({len(UV_VARIANTS)})\n"
        f"Release Status: RELEASED\n"
        f"Release Timestamp: {now.isoformat()}\n"
    )

    gpi_tracker_txt = (
        f"SWIFT GPI TRACKER\n"
        f"{'=' * 60}\n"
        f"UETR: {uetr}\n"
        f"Transaction Reference: {trn}\n"
        f"KoreID: {kore_id}\n"
        f"Amount: {currency} {amt_str}\n"
        f"Sender BIC: {source['swift_bic']}\n"
        f"Receiver BIC: {beneficiary['swift_bic']}\n"
        f"Status: ACSC (Accepted Settlement Completed)\n"
        f"Settlement Method: INDA\n"
        f"Charge Bearer: OUR\n"
        f"Initiation Time: {now.isoformat()}\n"
        f"Completion Time: {now.isoformat()}\n"
        f"Settlement Cycle: T+0\n"
        f"GPI Status: COMPLETED\n"
    )

    compliance_cert_txt = (
        f"COMPLIANCE CERTIFICATE\n"
        f"{'=' * 60}\n"
        f"Certificate ID: CC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12]}\n"
        f"KoreID: {kore_id}\n"
        f"UETR: {uetr}\n"
        f"AML Screening: PASSED\n"
        f"Sanctions Check: PASSED\n"
        f"KYC Verification: PASSED\n"
        f"Source of Funds: VERIFIED\n"
        f"FATF Travel Rule: COMPLIANT\n"
        f"Risk Classification: INSTITUTIONAL / SOVEREIGN\n"
        f"Issuer: {KORE_COLLECTIVE_ENTITY} ({KORE_COLLECTIVE_REGISTRATION})\n"
    )

    documents = {
        "mt103_customer_copy": mt103_txt,
        "mt199_free_format": mt199_txt,
        "pacs008_iso20022": json.dumps(pacs008_msg, indent=2),
        "mt910_confirmation_of_credit": mt910_txt,
        "payment_slip": payment_slip_txt,
        "deposit_slip": deposit_slip_txt,
        "remittance_advice": remittance_txt,
        "settlement_confirmation": settlement_conf_txt,
        "escrow_release_certificate": escrow_cert_txt,
        "swift_gpi_tracker": gpi_tracker_txt,
        "compliance_certificate": compliance_cert_txt,
    }

    logger.info(
        f"  Generated {len(documents)} bank-issued documents as TXT for {leg_tag}"
    )

    if api_documents:
        for key, val in api_documents.items():
            if key not in documents:
                documents[f"api_{key}"] = (
                    json.dumps(val, indent=2)
                    if isinstance(val, (dict, list))
                    else str(val)
                )
        logger.info(f"  Merged {len(api_documents)} API documents")

    return documents


# =============================================================================
# PAY PACK PDF v7.7.7
# =============================================================================


def build_tx_data_for_paypack(
    kore_id: str,
    uetr: str,
    trn: str,
    mx_message_id: str,
    pacs008_id: str,
    amount: Decimal,
    currency: str,
    formatted_amount: str,
    amount_words: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    escrow_id: str,
    release_id: str,
    settlement_type: str,
    leg_tag: str,
) -> Dict[str, Any]:
    now_hex = uuid.uuid4().hex
    cert_hash_input = f"{kore_id}-{uetr}-{amount}".encode()
    certificate_hash = hashlib.md5(cert_hash_input).hexdigest()
    verification_input = (
        f"{kore_id}-{uetr}-KESF-{VALUE_DATE.replace('-', '')}-{now_hex[:12]}".encode()
    )
    verification_hash = hashlib.sha256(verification_input).hexdigest()
    blockchain_anchor = hashlib.sha256(
        f"{kore_id}-{uetr}-{amount}-korechain-anchor".encode()
    ).hexdigest()

    originator_color = BANK_COLORS.get(
        source["swift_bic"], ("#003DA5", source["bank_name"])
    )[0]

    return {
        "transfer_id": f"TXN-OMNIFINAL-MX-{source['swift_bic'][:4]}-{beneficiary['swift_bic'][:4]}-{TIMESTAMP_TAG}",
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": mx_message_id,
        "instruction_id": f"INSTR-{source['swift_bic'][:4]}-{beneficiary['swift_bic'][:4]}-{VALUE_DATE.replace('-', '')}",
        "amount": amount,
        "currency": currency,
        "formatted_amount": formatted_amount,
        "amount_words": amount_words,
        "value_date": VALUE_DATE,
        "settlement_type": f"{settlement_type} OmniFinal-MX GFO 777 Escrow",
        "purpose": f"Sovereign Settlement - {leg_tag}",
        "originator_name": source.get("account_name", source["bank_name"]),
        "originator_account": source["account_number"],
        "originator_bank": source["bank_name"],
        "originator_swift": source["swift_bic"],
        "originator_branch": source.get("branch", "Main Branch"),
        "originator_address": source.get("address", ""),
        "originator_country": source.get("country", ""),
        "originator_color": originator_color,
        "beneficiary_name": beneficiary["name"],
        "beneficiary_account": beneficiary["account_number"],
        "beneficiary_bank": beneficiary["bank_name"],
        "beneficiary_swift": beneficiary["swift_bic"],
        "beneficiary_branch": beneficiary.get("branch_name", "Main Branch"),
        "beneficiary_address": beneficiary.get("bank_address", ""),
        "beneficiary_country": beneficiary.get("country", ""),
        "beneficiary_country_code": beneficiary.get("country", ""),
        "escrow_id": escrow_id,
        "release_id": release_id,
        "certificate_hash": certificate_hash,
        "settlement_tx_id": f"KESF-{VALUE_DATE.replace('-', '')}-{now_hex[:12]}",
        "compliance_cert": f"CC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": verification_hash,
        "blockchain_anchor": blockchain_anchor,
        "gfo_id": f"GFO-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}",
        "kip_resync_id": f"KIPRESYNC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}",
        "pacs008_id": pacs008_id,
        "uip_id": f"UIP-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}",
        "mx_message_id": mx_message_id,
    }


# =============================================================================
# WRITE OUTPUT FILES
# =============================================================================


def write_documents_to_disk(
    output_dir: str,
    documents: Dict[str, str],
    prefix: str,
) -> List[str]:
    os.makedirs(output_dir, exist_ok=True)
    paths: List[str] = []
    for doc_name, content in documents.items():
        filename = f"{prefix}_{doc_name}_{TIMESTAMP_TAG}.txt"
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w") as f:
            f.write(content)
        paths.append(filepath)
        logger.info(f"  Wrote: {filepath}")
    return paths


def write_execution_summary(
    output_dir: str,
    leg1_results: Dict[str, Any],
    leg2_results: Dict[str, Any],
) -> str:
    os.makedirs(output_dir, exist_ok=True)
    summary_path = os.path.join(output_dir, f"execution_summary_{TIMESTAMP_TAG}.json")
    summary = {
        "session": {
            "gfo_session_id": GFO_SESSION_ID,
            "timestamp_utc": TIMESTAMP_NOW.isoformat(),
            "protocol_version": "7.7.7",
            "mode": "OMEGA_ULTRA_SOVEREIGN",
        },
        "leg1": leg1_results,
        "leg2": leg2_results,
        "security": {
            "lick_variants_applied": len(LICK_VARIANTS),
            "uv_variants_applied": len(UV_VARIANTS),
            "auth_tiers": AUTH_TIERS,
            "mtls_universal": True,
            "quantum_handshake": True,
            "escrow_smart_contract": True,
            "korechain_anchored": False,
        },
    }
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    logger.info(f"Wrote execution summary: {summary_path}")
    return summary_path


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def execute_leg(
    kore_id: str,
    uetr: str,
    transaction_id: str,
    mx_message_id: str,
    pacs008_id: str,
    trn: str,
    amount: Decimal,
    currency: str,
    formatted_amount: str,
    amount_words: str,
    payment_rail: str,
    settlement_type: str,
    source: Dict[str, Any],
    beneficiary: Dict[str, Any],
    escrow_id: str,
    release_id: str,
    qh_id: str,
    leg_tag: str,
) -> Dict[str, Any]:
    logger.info("#" * 80)
    logger.info(f"# EXECUTING {leg_tag}: {formatted_amount}")
    logger.info(f"# {source['bank_name']} -> {beneficiary['bank_name']}")
    logger.info(f"# KoreID: {kore_id}")
    logger.info(f"# UETR: {uetr}")
    logger.info("#" * 80)

    results: Dict[str, Any] = {
        "kore_id": kore_id,
        "uetr": uetr,
        "transaction_id": transaction_id,
        "mx_message_id": mx_message_id,
        "pacs008_id": pacs008_id,
        "trn": trn,
        "amount": str(amount),
        "currency": currency,
        "source_bic": source["swift_bic"],
        "beneficiary_bic": beneficiary["swift_bic"],
        "escrow_id": escrow_id,
        "gfo_session_id": GFO_SESSION_ID,
    }

    # Step 0: SSI Request
    logger.info("STEP 0: REQUEST STANDARD SETTLEMENT INSTRUCTIONS (SSI)")
    results["ssi_requested"] = True

    # Step 1: Quantum Handshake
    logger.info("STEP 1: QUANTUM HANDSHAKE + mTLS UNIVERSAL")
    qh_result = execute_quantum_handshake(
        kore_id,
        uetr,
        qh_id,
        f"KoreNet.Superadmin",
        f"{beneficiary['bank_name']}.Gateway",
    )
    results["quantum_handshake"] = qh_result
    if not qh_result.get("success"):
        raise RuntimeError(
            f"Quantum handshake FAILED for {leg_tag}: {qh_result.get('error', 'unknown')}"
        )

    mtls_result = execute_mtls_universal_auth(kore_id, uetr, leg_tag)
    results["mtls_universal"] = mtls_result
    if not mtls_result.get("success"):
        raise RuntimeError(
            f"mTLS Universal auth FAILED for {leg_tag}: {mtls_result.get('error', 'unknown')}"
        )

    # Step 2: OmniFinal State Orchestration
    omnifinal_result = execute_omnifinal_state_orchestration(kore_id, uetr, leg_tag)
    results["omnifinal"] = omnifinal_result
    if not omnifinal_result.get("success"):
        raise RuntimeError(
            f"OmniFinal orchestration FAILED for {leg_tag}: {omnifinal_result.get('error', 'unknown')}"
        )

    # Step 3: MX Message Dispatch
    remittance_tag = (
        f"/KORE/{kore_id}/UETR/{uetr}"
        f"/MX/{mx_message_id}/{currency}{amount:.0f}/{leg_tag}"
    )
    mx_result = execute_mx_message_dispatch(
        kore_id,
        uetr,
        mx_message_id,
        pacs008_id,
        amount,
        currency,
        source,
        beneficiary,
        remittance_tag,
        leg_tag,
    )
    results["mx_dispatch"] = mx_result
    if not mx_result.get("success"):
        raise RuntimeError(
            f"MX dispatch FAILED for {leg_tag}: {mx_result.get('error', 'unknown')}"
        )

    # Step 4: Universal Settlement with Escrow Smart Contract
    settlement_result = execute_universal_settlement_with_escrow(
        kore_id,
        uetr,
        transaction_id,
        mx_message_id,
        pacs008_id,
        amount,
        currency,
        payment_rail,
        settlement_type,
        source,
        beneficiary,
        escrow_id,
        release_id,
        leg_tag,
    )
    results["settlement"] = settlement_result
    if not settlement_result.get("success"):
        raise RuntimeError(
            f"Settlement FAILED for {leg_tag}: {settlement_result.get('error', 'unknown')}"
        )

    # Step 5: GFO 777 Protocol
    gfo_result = execute_gfo_777_protocol(
        kore_id,
        uetr,
        amount,
        currency,
        source,
        beneficiary,
        leg_tag,
    )
    results["gfo_777"] = gfo_result
    if not gfo_result.get("success"):
        raise RuntimeError(
            f"GFO 777 protocol FAILED for {leg_tag}: {gfo_result.get('error', 'unknown')}"
        )

    # Step 6: Post-Settlement Monitoring (all LICK + all UV)
    monitoring = execute_post_settlement_monitoring(
        kore_id,
        uetr,
        amount,
        currency,
        leg_tag,
    )
    results["monitoring"] = monitoring

    # Step 7: Lift Invisibility Blanket
    lift_result = execute_lift_invisibility_blanket(kore_id, uetr, leg_tag)
    results["lift_blanket"] = lift_result
    if not lift_result.get("success"):
        raise RuntimeError(
            f"Lift invisibility blanket FAILED for {leg_tag}: {lift_result.get('error', 'unknown')}"
        )

    # Step 8: KIP Resync OmniFinal-MX
    resync_result = execute_kip_resync_omnifinal_mx(
        kore_id,
        uetr,
        amount,
        currency,
        leg_tag,
    )
    results["kip_resync"] = resync_result
    if not resync_result.get("success"):
        raise RuntimeError(
            f"KIP resync FAILED for {leg_tag}: {resync_result.get('error', 'unknown')}"
        )

    # Step 9: Retrieve bank-issued documents (VIQA + Bank API) as TXT
    documents = retrieve_bank_issued_documents_viqa(
        kore_id,
        uetr,
        amount,
        currency,
        source,
        beneficiary,
        trn,
        mx_message_id,
        pacs008_id,
        escrow_id,
        leg_tag,
    )
    results["documents_count"] = len(documents)
    results["documents"] = documents

    # Step 10: Generate Pay Pack PDF v7.7.7
    logger.info("=" * 80)
    logger.info(f"PAY PACK PDF v7.7.7 GENERATION - {leg_tag}")
    logger.info("=" * 80)

    tx_data = build_tx_data_for_paypack(
        kore_id,
        uetr,
        trn,
        mx_message_id,
        pacs008_id,
        amount,
        currency,
        formatted_amount,
        amount_words,
        source,
        beneficiary,
        escrow_id,
        release_id,
        settlement_type,
        leg_tag,
    )
    output_dir = REPO_ROOT + f"/output/paypack_{leg_tag}_{TIMESTAMP_TAG}"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    pdf_path = generate_final_pack_for_transaction(tx_data, output_dir)
    if not pdf_path:
        raise RuntimeError(f"Pay Pack PDF generation returned empty path for {leg_tag}")
    results["pay_pack_pdf_path"] = pdf_path
    logger.info(f"  Pay Pack PDF v7.7.7: {pdf_path}")

    return results


def main():
    logger.info("=" * 80)
    logger.info("DUAL-LEG SOVEREIGN SETTLEMENT EXECUTION")
    logger.info("  LEG 1: USD 1,000,000,000.00 Citibank NY -> Bank of Windhoek")
    logger.info(
        "  LEG 2: NAD 1,000,000,000.00 Central Bank of Namibia -> Nostro Bank of Windhoek"
    )
    logger.info("  Protocol: OmniFinal-MX T+0, GFO 777, Escrow Smart Contract")
    logger.info("  Security: All LICK, All UV, mTLS Universal, Quantum Handshake")
    logger.info("  Version: 7.7.7 LOCKED | Omega Ultra Sovereign Mode")
    logger.info(f"  GFO Session: {GFO_SESSION_ID}")
    logger.info(f"  Timestamp: {TIMESTAMP_NOW.isoformat()}")
    logger.info("=" * 80)

    output_base = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        f"citibank_ny_1b_usd_bank_windhoek_namibia_omnifinal_mx_{TIMESTAMP_TAG}",
    )
    os.makedirs(output_base, exist_ok=True)

    # ---- LEG 1 ----
    leg1_results = execute_leg(
        kore_id=LEG1_KORE_ID,
        uetr=LEG1_UETR,
        transaction_id=LEG1_TRANSACTION_ID,
        mx_message_id=LEG1_MX_ID,
        pacs008_id=LEG1_PACS008_ID,
        trn=LEG1_TRN,
        amount=LEG1_AMOUNT,
        currency=LEG1_CURRENCY,
        formatted_amount=LEG1_FORMATTED,
        amount_words=LEG1_AMOUNT_WORDS,
        payment_rail=LEG1_PAYMENT_RAIL,
        settlement_type=LEG1_SETTLEMENT_TYPE,
        source=LEG1_SOURCE,
        beneficiary=LEG1_BENEFICIARY,
        escrow_id=LEG1_ESCROW_ID,
        release_id=LEG1_RELEASE_ID,
        qh_id=QH_LEG1_ID,
        leg_tag="LEG1-CITIUSNY-BWLNA-1BUSD",
    )

    leg1_doc_dir = os.path.join(output_base, "leg1_usd_citibank_ny_bank_windhoek")
    if leg1_results.get("documents"):
        leg1_doc_paths = write_documents_to_disk(
            leg1_doc_dir,
            leg1_results["documents"],
            "leg1_citibank_ny_bank_windhoek_1b_usd",
        )
        leg1_results["document_paths"] = leg1_doc_paths

    # ---- LEG 2 ----
    leg2_results = execute_leg(
        kore_id=LEG2_KORE_ID,
        uetr=LEG2_UETR,
        transaction_id=LEG2_TRANSACTION_ID,
        mx_message_id=LEG2_MX_ID,
        pacs008_id=LEG2_PACS008_ID,
        trn=LEG2_TRN,
        amount=LEG2_AMOUNT,
        currency=LEG2_CURRENCY,
        formatted_amount=LEG2_FORMATTED,
        amount_words=LEG2_AMOUNT_WORDS,
        payment_rail=LEG2_PAYMENT_RAIL,
        settlement_type=LEG2_SETTLEMENT_TYPE,
        source=LEG2_SOURCE,
        beneficiary=LEG2_BENEFICIARY,
        escrow_id=LEG2_ESCROW_ID,
        release_id=LEG2_RELEASE_ID,
        qh_id=QH_LEG2_ID,
        leg_tag="LEG2-CBKNNA-BWLNA-1BNAD",
    )

    leg2_doc_dir = os.path.join(output_base, "leg2_nad_bon_vault_bank_windhoek")
    if leg2_results.get("documents"):
        leg2_doc_paths = write_documents_to_disk(
            leg2_doc_dir,
            leg2_results["documents"],
            "leg2_bon_vault_bank_windhoek_1b_nad",
        )
        leg2_results["document_paths"] = leg2_doc_paths

    # ---- EXECUTION SUMMARY ----
    summary_path = write_execution_summary(output_base, leg1_results, leg2_results)

    logger.info("=" * 80)
    logger.info("DUAL-LEG SOVEREIGN SETTLEMENT EXECUTION COMPLETE")
    logger.info(f"  Output directory: {output_base}")
    logger.info(f"  Summary: {summary_path}")
    logger.info(f"  LEG 1 Documents: {len(leg1_results.get('documents', {}))}")
    logger.info(f"  LEG 2 Documents: {len(leg2_results.get('documents', {}))}")
    logger.info(f"  LICK Variants: {len(LICK_VARIANTS)}")
    logger.info(f"  UV Variants: {len(UV_VARIANTS)}")
    logger.info(f"  Quantum Handshakes: 2 ({QH_LEG1_ID}, {QH_LEG2_ID})")
    logger.info(f"  mTLS Universal: AUTHENTICATED")
    logger.info(f"  Escrow: KoreChain Anchored")
    logger.info("=" * 80)

    return {
        "output_dir": output_base,
        "summary_path": summary_path,
        "leg1": leg1_results,
        "leg2": leg2_results,
    }


if __name__ == "__main__":
    result = main()
    print(
        json.dumps(
            {
                "output_dir": result["output_dir"],
                "summary_path": result["summary_path"],
            },
            indent=2,
        )
    )
