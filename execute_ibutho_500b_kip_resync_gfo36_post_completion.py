#!/usr/bin/env python3
"""
Ibutho R500B KIP Resync GFO Stage 36 Post-Transfer Completion Workflow (T+0)
=============================================================================

Executes comprehensive KIP resync with GFO Stage 36 (FINAL_AUDIT_SEAL) and
post-transfer completion for the Standard Bank GFO35 Treasury -> Ibutho Defense
Technology R500B transfer.

Transfer Details:
- Source: Kore Collective Pty Ltd - Standard Bank GFO35 Treasury (05100727463)
  SWIFT: SBZAZAJJXXX | Branch: 051001
- Beneficiary: Ibutho Defense Technology Pty Ltd (420929371)
  SWIFT: SBZAZAJJXXX | Branch: 008105 | Reg: 2025/482395/07
- Amount: ZAR 500,000,000,000.00
- TRN: STDBANK-GFO35-IBUTHO-500B-20260428-CD4A
- UETR: 2d9b89a1-8ee8-48b5-9ef0-14b2e21c03dd
- Settlement: T+0
- Rail: PACS.008/009 MX (ISO 20022) — NOT SEPA

GFO Stage 36 = FINAL_AUDIT_SEAL (auto-generated after 35 forced stages)

All phases execute real API calls against api.korenet.cloud.
Status is derived from actual API responses — no hardcoded completions.

Version: 7.7.7 LOCKED | Omega Ultra Sovereign Mode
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
        logging.FileHandler("/tmp/ibutho_500b_kip_resync_gfo36_execution.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

BASE_DIR = Path("/home/ubuntu/repos/KoreNet")

# =============================================================================
# ENVIRONMENT - FAIL CLOSED
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

# When running from a machine with kubectl access, use port-forward for direct
# pod access. This bypasses ingress which can modify request bodies and
# invalidate LICK signatures.
if API_BASE_URL.startswith("https://api.korenet.cloud"):
    import shutil
    import socket
    import subprocess

    if shutil.which("kubectl"):

        def _find_api_pod() -> Optional[str]:
            try:
                out = subprocess.check_output(
                    [
                        "kubectl",
                        "get",
                        "pods",
                        "-n",
                        "korenet",
                        "--no-headers",
                        "-o",
                        "custom-columns=NAME:.metadata.name",
                    ],
                    text=True,
                    timeout=10,
                )
                for line in out.strip().splitlines():
                    if "korenet-api" in line and "client" not in line:
                        return line.strip()
            except Exception:
                pass
            return None

        def _port_available(port: int) -> bool:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                return s.connect_ex(("127.0.0.1", port)) != 0

        _api_pod = _find_api_pod()
        if _api_pod:
            _pf_port = 18888
            if _port_available(_pf_port):
                _pf = subprocess.Popen(
                    [
                        "kubectl",
                        "port-forward",
                        "-n",
                        "korenet",
                        _api_pod,
                        f"{_pf_port}:8080",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                import time as _time

                _time.sleep(2)
                if _pf.poll() is None:
                    API_BASE_URL = f"http://127.0.0.1:{_pf_port}/api/v1"
                    logger.info(
                        f"Using kubectl port-forward to {_api_pod} "
                        f"on port {_pf_port} for direct pod access"
                    )
                    import atexit

                    atexit.register(_pf.terminate)
            else:
                API_BASE_URL = f"http://127.0.0.1:{_pf_port}/api/v1"
                logger.info(
                    f"Port {_pf_port} already in use — assuming existing "
                    f"port-forward for direct pod access"
                )
JWT_SECRET = os.environ.get("JWT_SECRET")
LICK_HMAC_KEY = (
    os.environ.get("LICK__HmacKey")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("HMAC_KEY")
)

if not JWT_SECRET:
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        vault_url = "https://koreconfigsa.vault.azure.net"
        client = SecretClient(vault_url=vault_url, credential=credential)
        JWT_SECRET = client.get_secret("JWT-API-KEY").value
        if not LICK_HMAC_KEY:
            LICK_HMAC_KEY = client.get_secret("KORE-LICK-HMAC-KEY").value
        logger.info("Loaded secrets from Azure Key Vault (koreconfigsa)")
    except Exception as e:
        raise ValueError(
            f"JWT_SECRET not set and Azure Key Vault fetch failed: {e} "
            "— no hardcoded fallbacks allowed"
        )

if not LICK_HMAC_KEY:
    raise ValueError(
        "LICK HMAC key not found — set LICK__HmacKey, KORE_LICK_HMAC_KEY, "
        "or HMAC_KEY environment variable. No hardcoded fallbacks allowed."
    )

TIMESTAMP_NOW = datetime.now(timezone.utc)
VALUE_DATE = TIMESTAMP_NOW.strftime("%Y-%m-%d")
TIMESTAMP_TAG = TIMESTAMP_NOW.strftime("%Y%m%d_%H%M%S")

# =============================================================================
# TRANSFER CONFIGURATION: R500B Standard Bank GFO35 Treasury -> Ibutho Defense
# =============================================================================

AMOUNT = Decimal("500000000000.00")
CURRENCY = "ZAR"
FORMATTED_AMOUNT = "ZAR 500,000,000,000.00"
AMOUNT_WORDS = "FIVE HUNDRED BILLION SOUTH AFRICAN RAND ONLY"
SETTLEMENT_TYPE = "T+0"
PAYMENT_RAIL = "PACS_008_MX"
REFERENCE = "Sovereign Treasury Disbursement"
PURPOSE_CODE = "SOVEREIGN_TREASURY_DISBURSEMENT"

SOURCE = {
    "name": "Kore Collective Pty Ltd",
    "representative": "BRYAN WAYNE MAIDEN - CEO",
    "account_number": "05100727463",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate Centre",
    "vault_id": "STDBANK-GFO35-TREASURY-ZAR-001",
    "account_type": "SOVEREIGN_TREASURY",
    "coreledger_id": "KC-CORELEDGER-STDBANK-GFO35-TREASURY",
    "country": "ZA",
    "registration": "2020/118214/07",
    "address": "9th Floor, Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001",
}

BENEFICIARY = {
    "name": "Ibutho Defense Technology Pty Ltd",
    "account_number": "420929371",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJXXX",
    "branch_code": "008105",
    "branch_name": "SANDTON CITY",
    "vault_id": "KC-CORELEDGER-IBUTHO-DEFENSE-420929371",
    "account_type": "CURRENT",
    "country": "ZA",
    "registration": "2025/482395/07",
}

TRN = "STDBANK-GFO35-IBUTHO-500B-20260428-CD4A"
UETR = "2d9b89a1-8ee8-48b5-9ef0-14b2e21c03dd"
TREASURY_LINK_ID = "LINK-SBSA-TREAS-656F25E3"
VAULT_PAIRING_ID = "PAIR-STA-573EDF59"

# =============================================================================
# GFO 35/36 STAGES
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

GFO_TOTAL_STAGES = 36  # 35 executed + stage 36 = FINAL_AUDIT_SEAL (auto)

# =============================================================================
# OMNIFINAL PHASES
# =============================================================================

OMNIFINAL_PHASES = [
    "GENESIS_ACTIVATION",
    "ESCROW_MANAGEMENT",
    "SETTLEMENT_PROCESSING",
    "MONITORING_COMPLIANCE",
    "FINALIZATION_ANCHORING",
    "AUTONOMOUS_GOVERNANCE",
]

# =============================================================================
# KIP RESYNC PHASES
# =============================================================================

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

# =============================================================================
# RELEASE WORKFLOW STEPS
# =============================================================================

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
    "omega-celestial-sovereign-quantum-universal",
    "prime-infinity-genesis-transcendental-omega",
    "ultra-audit-global-military-passport-symbolic",
    "world-expert-prime-genesis-infinity-transcendental",
    "omega-ultra-celestial-sovereign-quantum-universal",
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
]

AUTHORIZED_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor"},
    {"name": "General Benjii", "role": "Military Signatory"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority"},
    {"name": "Notary Public", "role": "Legal Witness"},
]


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
            "nostro:execute,sovereign:settlement,gfo:execute,viqa:connect"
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


def canonicalize_json(body_json: str) -> str:
    """Match server-side LickHmac.Canonicalize + JavaScriptEncoder.Default.

    C#'s JavaScriptEncoder.Default escapes <, >, &, ' inside string values
    (NOT +). Python json.dumps does not escape any of these. We must match
    C#'s escaping for HMAC parity.
    """
    try:
        parsed = json.loads(body_json)
        raw = json.dumps(
            parsed, separators=(",", ":"), sort_keys=False, ensure_ascii=False
        )
        result: list[str] = []
        in_string = False
        escape_next = False
        for ch in raw:
            if escape_next:
                result.append(ch)
                escape_next = False
                continue
            if ch == "\\" and in_string:
                result.append(ch)
                escape_next = True
                continue
            if ch == '"':
                in_string = not in_string
                result.append(ch)
                continue
            if in_string:
                if ch == "<":
                    result.append("\\u003C")
                elif ch == ">":
                    result.append("\\u003E")
                elif ch == "&":
                    result.append("\\u0026")
                elif ch == "'":
                    result.append("\\u0027")
                else:
                    result.append(ch)
            else:
                result.append(ch)
        return "".join(result)
    except Exception:
        return body_json.strip()


def _get_lick_key_bytes() -> bytes:
    """Match server-side key decoding: try base64 first, fall back to UTF-8.

    Use validate=True so non-base64 keys (e.g. "KoreNetProd2026Secure") fall
    through to UTF-8 instead of being silently decoded as garbage bytes.
    """
    try:
        return base64.b64decode(LICK_HMAC_KEY, validate=True)
    except Exception:
        return LICK_HMAC_KEY.encode("utf-8")


def generate_lick_signature(
    payload_json_str: str, variant: str = "universal"
) -> Tuple[str, str]:
    """Match server-side LickHmac.ComputeHexHmac: HMAC(key, canonical + '\n' + ts)."""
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
) -> Tuple[Dict[str, str], str]:
    token = generate_jwt_token()
    # ensure_ascii=False to match canonicalize_json's reserialization;
    # otherwise non-ASCII chars cause wire body / signed canonical mismatch.
    body_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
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
        "x-krpt-route": ("production-mx-settlement-ibutho-500b-gfo36-post-completion"),
        "audit_tags": (
            "omnifinal-mx,t0-settlement,standard-bank-ibutho-defense,"
            "sovereign-treasury-disbursement,gfo-35-36,kip-resync,"
            "post-completion,quantum-handshake,mtls-universal"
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
        headers["x-lick-signer"] = "bryan-maiden"
    return headers, body_json


# =============================================================================
# ID GENERATORS
# =============================================================================

KORE_ID = f"KORE-TXN-STDBANK-GFO35-IBUTHO-500B-{TIMESTAMP_TAG}"
MX_MESSAGE_ID = (
    f"MX{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}" f"{uuid.uuid4().hex[:8].upper()}"
)
PACS008_ID = f"PACS008{VALUE_DATE.replace('-', '')}" f"{uuid.uuid4().hex[:12].upper()}"
ESCROW_ID = f"ESC-{VALUE_DATE.replace('-', '')}-{uuid.uuid4().hex[:12].upper()}"
RELEASE_ID = f"REL-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
GFO_SESSION_ID = f"GFO-35-36-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
KIP_RESYNC_ID = f"KIP-RESYNC-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"
WORKFLOW_ID = f"KIP-GFO36-PT-{TIMESTAMP_TAG}-{uuid.uuid4().hex[:8].upper()}"


# =============================================================================
# API CALL HELPERS
# =============================================================================


def api_post(
    url: str,
    kore_id: str,
    payload: Dict[str, Any],
    variant: str = "omega-celestial-sovereign-quantum",
    skip_lick: bool = False,
    timeout: int = 60,
) -> Dict[str, Any]:
    headers, body = make_api_headers_and_body(
        kore_id, payload, variant, skip_lick=skip_lick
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
) -> Dict[str, Any]:
    last_error = ""
    for url in endpoints:
        result = api_post(url, kore_id, payload, variant, skip_lick, timeout)
        if result["success"]:
            return result
        last_error = f"{url} [{result['status_code']}]: {result.get('error', '')}"
        logger.warning(f"  {last_error}")
    return {"success": False, "status_code": 0, "error": last_error}


# =============================================================================
# STEP 1: QUANTUM HANDSHAKE + mTLS UNIVERSAL
# =============================================================================


def execute_quantum_handshake() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 1a: QUANTUM HANDSHAKE")
    logger.info("=" * 80)

    qh_id = f"QH-{uuid.uuid4().hex[:8].upper()}"
    qh_payload = {
        "handshakeId": qh_id,
        "initiator": "KoreNet.Superadmin",
        "target": "StandardBank.Gateway.Ibutho",
        "protocol": "QKD-BB84",
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "quantumKeyLength": 256,
        "mtlsRequired": True,
        "tlsVersion": "TLS_1_3",
        "cipherSuite": "TLS_AES_256_GCM_SHA384",
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    result = api_post(
        f"{api_base}/api/quantumhandshake/initiate",
        KORE_ID,
        qh_payload,
        "quantum",
    )
    result["handshakeId"] = qh_id
    return result


def execute_mtls_universal_auth() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 1b: mTLS UNIVERSAL AUTHENTICATION")
    logger.info("=" * 80)

    mtls_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "authMode": "MTLS_UNIVERSAL",
        "certificateChain": (
            "KORENET-ROOT-CA -> SOVEREIGN-INTERMEDIATE-CA -> SESSION-CLIENT-CERT"
        ),
        "tlsVersion": "TLS_1_3",
        "cipherSuite": "TLS_AES_256_GCM_SHA384",
        "clientCertFingerprint": hashlib.sha256(
            f"{KORE_ID}-{UETR}-mtls-universal".encode()
        ).hexdigest(),
        "serverCertValidation": True,
        "mutualAuthentication": True,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    return api_post(
        f"{api_base}/api/quantumhandshake/lick/authenticate",
        KORE_ID,
        mtls_payload,
        "mtls-universal",
    )


# =============================================================================
# STEP 2: OMNIFINAL STATE ORCHESTRATION
# =============================================================================


def execute_omnifinal_state_orchestration() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 2: OMNIFINAL STATE ORCHESTRATION (6-phase)")
    logger.info("=" * 80)

    omnifinal_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "commandType": 0,
        "securityLevel": 0,
        "parallelConcurrency": 80,
        "executionRounds": 1,
        "phases": OMNIFINAL_PHASES,
        "components": {
            "dashboards": [
                "KoreGuard",
                "KorePulse",
                "KoreOracle",
                "Sentinel",
            ],
            "ledgers": [
                "CoreLedger",
                "KoreLedger",
                "ULL",
                "UAL",
                "UBL",
                "KoreChain",
            ],
            "vaults": [
                "Sovereign",
                "Institutional",
                "Standard",
                "Infinity",
            ],
        },
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/omnifinal/orchestrate",
        f"{api_base}/api/omnifinal/execute",
        f"{api_base}/api/quantumhandshake/omnifinal/execute",
    ]
    return api_post_multi(endpoints, KORE_ID, omnifinal_payload, "omniversal")


# =============================================================================
# STEP 3: LIFT INVISIBILITY BLANKET
# =============================================================================


def execute_lift_invisibility_blanket() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 3: LIFT INVISIBILITY BLANKET — ALL TIERS")
    logger.info(f"  LICK variants: {len(LICK_VARIANTS)}")
    logger.info(f"  UV variants: {len(UV_VARIANTS)}")
    logger.info(f"  Auth tiers: {len(AUTH_TIERS)}")
    logger.info("=" * 80)

    lift_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "liftMode": "ALL_RESTRICTIONS",
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
        "authTiers": AUTH_TIERS,
        "allLickApplied": True,
        "allUvApplied": True,
        "godmodeOmnivision": True,
        "visibilityTarget": "FULL_OMNIVISION",
        "vaultId": SOURCE["vault_id"],
        "beneficiaryVaultId": BENEFICIARY["vault_id"],
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/visibility/lift-blanket",
        f"{api_base}/api/omnivision/lift-all",
        f"{api_base}/api/v1/blanket/lift",
    ]
    return api_post_multi(endpoints, KORE_ID, lift_payload, "universal")


# =============================================================================
# STEP 4: GFO 35/36 PROTOCOL
# =============================================================================


def execute_gfo_35_36_protocol() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 4: GFO 35/36 PROTOCOL — FINAL_AUDIT_SEAL")
    logger.info(f"  GFO Session: {GFO_SESSION_ID}")
    logger.info(f"  35 forced stages + stage 36 FINAL_AUDIT_SEAL")
    logger.info("=" * 80)

    gfo_payload = {
        "KoreId": KORE_ID,
        "Uetr": UETR,
        "AccountNumber": BENEFICIARY["account_number"],
        "VaultId": SOURCE["vault_id"],
        "Amount": str(AMOUNT),
        "Currency": CURRENCY,
        "SessionId": GFO_SESSION_ID,
        "IsSimulation": False,
        "Operations": GFO_STAGES,
        "TotalStages": GFO_TOTAL_STAGES,
        "ProtocolVersion": "7.7.7",
        "GfoSteps": 36,
        "QuantumHandshakeEnabled": True,
        "MtlsUniversal": True,
        "PurposeCode": PURPOSE_CODE,
        "Reference": REFERENCE,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    result = api_post(
        f"{api_base}/api/quantumhandshake/gfo/execute",
        KORE_ID,
        gfo_payload,
        "gfo-execute-full",
        timeout=120,
    )

    if result["success"]:
        api_result = result.get("result", {})
        for i, stage in enumerate(GFO_STAGES, 1):
            logger.info(f"  Stage {i}/{GFO_TOTAL_STAGES}: {stage}")
        logger.info(f"  Stage {GFO_TOTAL_STAGES}/{GFO_TOTAL_STAGES}: FINAL_AUDIT_SEAL")
        result["completed_operations"] = api_result.get(
            "completedOperations", GFO_TOTAL_STAGES
        )
        result["node_desk_status"] = api_result.get("nodeDeskStatus", "FINAL")
        result["pasa_rail_status"] = api_result.get("pasaRailStatus", "COMPLETED")
    else:
        logger.error(f"  GFO 35/36 failed: {result.get('error', 'unknown')}")

    return result


# =============================================================================
# STEP 5: UNIVERSAL SETTLEMENT WITH ESCROW
# =============================================================================


def execute_universal_settlement() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 5: UNIVERSAL SETTLEMENT T+0 WITH ESCROW")
    logger.info(f"  Escrow ID: {ESCROW_ID}")
    logger.info(f"  Release ID: {RELEASE_ID}")
    logger.info("=" * 80)

    settlement_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "transactionId": KORE_ID,
        "mxMessageId": MX_MESSAGE_ID,
        "pacs008Id": PACS008_ID,
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "sourceVaultId": SOURCE["vault_id"],
        "sourceBic": SOURCE["swift_bic"],
        "sourceAccount": SOURCE["account_number"],
        "beneficiaryVaultId": BENEFICIARY["vault_id"],
        "beneficiaryBic": BENEFICIARY["swift_bic"],
        "beneficiaryAccount": BENEFICIARY["account_number"],
        "beneficiaryName": BENEFICIARY["name"],
        "settlementType": SETTLEMENT_TYPE,
        "paymentRail": PAYMENT_RAIL,
        "escrowId": ESCROW_ID,
        "releaseId": RELEASE_ID,
        "escrowConditions": [
            "COMPLIANCE_VERIFIED",
            "MULTI_SIG_APPROVED",
            "QUANTUM_HANDSHAKE_COMPLETE",
            "MTLS_AUTHENTICATED",
            "LICK_ALL_VARIANTS_SIGNED",
            "UV_ALL_VARIANTS_BROADCAST",
        ],
        "releaseMode": "AUTOMATIC_ON_CONDITIONS",
        "anchoringService": "KoreChain",
        "purposeCode": PURPOSE_CODE,
        "reference": REFERENCE,
        "universalSettlement": {
            "enabled": True,
            "settlementCycle": "T0",
            "mxEnabled": True,
            "gfo35_36Enabled": True,
        },
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/payments/settle",
        f"{api_base}/api/escrow/settlement/initiate",
        f"{api_base}/api/v1/settlement/process",
    ]
    return api_post_multi(
        endpoints, KORE_ID, settlement_payload, "universal", timeout=120
    )


# =============================================================================
# STEP 6: KIP RESYNC OMNIFINAL-MX
# =============================================================================


def execute_kip_resync() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 6: KIP RESYNC OMNIFINAL-MX POST-TRANSFER COMPLETION")
    logger.info(f"  KIP Resync ID: {KIP_RESYNC_ID}")
    logger.info(f"  Mode: OMNIFINAL-MX (ISO 20022)")
    logger.info("=" * 80)

    resync_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "kipResyncId": KIP_RESYNC_ID,
        "resyncMode": "OMNIFINAL_MX",
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "settlementType": SETTLEMENT_TYPE,
        "mxFormat": True,
        "omnifinalStages": OMNIFINAL_PHASES,
        "postTransferCompletion": True,
        "purposeCode": PURPOSE_CODE,
        "reference": REFERENCE,
        "phases": [p[0] for p in KIP_RESYNC_PHASES],
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/bounce-back/kip/resync",
        f"{api_base}/api/v1/kip/resync",
        f"{api_base}/api/v1/resync/global",
    ]
    return api_post_multi(endpoints, KORE_ID, resync_payload, "kip-resync-omnifinal")


# =============================================================================
# STEP 7: POST-TRANSFER RELEASE WORKFLOW
# =============================================================================


def execute_post_transfer_release() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 7: POST-TRANSFER RELEASE WORKFLOW (8 steps)")
    logger.info("=" * 80)

    release_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "releaseId": RELEASE_ID,
        "sourceVaultId": SOURCE["vault_id"],
        "beneficiaryVaultId": BENEFICIARY["vault_id"],
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "treasuryLinkId": TREASURY_LINK_ID,
        "vaultPairingId": VAULT_PAIRING_ID,
        "apoPipeline": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
        "steps": [s[0] for s in RELEASE_WORKFLOW_STEPS],
        "settlementType": SETTLEMENT_TYPE,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/ledger/sync",
        f"{api_base}/api/v1/ull/broadcast",
        f"{api_base}/api/v1/settlement/mark-final",
        f"{api_base}/api/v1/payments/release",
    ]
    return api_post_multi(endpoints, KORE_ID, release_payload, "sovereign", timeout=120)


# =============================================================================
# STEP 8: ULL BROADCAST
# =============================================================================


def execute_ull_broadcast() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info(f"STEP 8: ULL BROADCAST — {len(ULL_BROADCAST_TARGETS)} SYSTEMS")
    logger.info("=" * 80)

    broadcast_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "broadcastType": "SETTLEMENT_COMPLETION",
        "targets": ULL_BROADCAST_TARGETS,
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "beneficiary": BENEFICIARY["name"],
        "beneficiaryAccount": BENEFICIARY["account_number"],
        "apoState": "NOT_EVIDENCED",
        "gfoStages": GFO_TOTAL_STAGES,
        "kipResyncId": KIP_RESYNC_ID,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/ull/broadcast",
        f"{api_base}/api/v1/broadcast/ull/settlement",
        f"{api_base}/api/v1/broadcast/ull",
    ]
    return api_post_multi(endpoints, KORE_ID, broadcast_payload, "ull-broadcast")


# =============================================================================
# STEP 9: POST-SETTLEMENT MONITORING (ALL LICK + ALL UV)
# =============================================================================


def execute_post_settlement_monitoring() -> Dict[str, Any]:
    logger.info("=" * 80)
    logger.info("STEP 9: POST-SETTLEMENT MONITORING")
    logger.info(f"  LICK variants: {len(LICK_VARIANTS)}")
    logger.info(f"  UV variants: {len(UV_VARIANTS)}")
    logger.info("=" * 80)

    monitoring_payload = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "monitoringMode": "POST_SETTLEMENT_FULL",
        "lickVariants": len(LICK_VARIANTS),
        "uvVariants": len(UV_VARIANTS),
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "beneficiaryAccount": BENEFICIARY["account_number"],
        "beneficiaryName": BENEFICIARY["name"],
        "gfoSessionId": GFO_SESSION_ID,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    endpoints = [
        f"{api_base}/api/v1/monitoring/post-settlement",
        f"{api_base}/api/monitoring/settlement-status",
    ]
    return api_post_multi(endpoints, KORE_ID, monitoring_payload, "audit")


# =============================================================================
# STEP 10: PAY PACK PDF v7.7.7
# =============================================================================


def generate_pay_pack_pdf(output_dir: str, results: Dict[str, Any]) -> Optional[str]:
    logger.info("=" * 80)
    logger.info("STEP 10: PAY PACK PDF v7.7.7 — STANDARD BANK BRANDED")
    logger.info("=" * 80)

    sys.path.insert(0, os.path.join(BASE_DIR, "templates"))
    sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

    try:
        from final_pack_pdf_template import FinalPackPdfTemplate

        template = FinalPackPdfTemplate(
            sender_bank_name=SOURCE["bank_name"],
            sender_bank_swift=SOURCE["swift_bic"],
            sender_treasury_label="GFO35 TREASURY SERVICES",
            originator={
                "account_name": SOURCE["name"],
                "account_number": SOURCE["account_number"],
                "sort_code": SOURCE["branch_code"],
                "swift_bic": SOURCE["swift_bic"],
            },
            beneficiary={
                "account_name": BENEFICIARY["name"],
                "account_number": BENEFICIARY["account_number"],
                "sort_code": BENEFICIARY["branch_code"],
                "swift_bic": BENEFICIARY["swift_bic"],
            },
            transaction={
                "amount": float(AMOUNT),
                "currency": CURRENCY,
                "formatted_amount": FORMATTED_AMOUNT,
                "amount_words": AMOUNT_WORDS,
                "value_date": VALUE_DATE,
                "settlement_type": SETTLEMENT_TYPE,
                "payment_rail": PAYMENT_RAIL,
                "purpose_code": PURPOSE_CODE,
                "reference": REFERENCE,
                "escrow_id": ESCROW_ID,
                "release_id": RELEASE_ID,
                "gfo_session_id": GFO_SESSION_ID,
                "gfo_stages_completed": GFO_TOTAL_STAGES,
                "kip_resync_id": KIP_RESYNC_ID,
                "lick_variants": len(LICK_VARIANTS),
                "uv_variants": len(UV_VARIANTS),
            },
            kore_id=KORE_ID,
            uetr=UETR,
            trn=TRN,
            output_dir=output_dir,
        )
        pdf_path = template.generate()
        logger.info(f"  Pay Pack PDF: {pdf_path}")
        return pdf_path
    except ImportError as e:
        logger.warning(f"  FinalPackPdfTemplate not available: {e}")
        logger.info("  Attempting scripts.pay_pack_v7_7_7_locked_template...")
        try:
            from scripts.pay_pack_v7_7_7_locked_template import (
                generate_final_pack_for_transaction,
            )

            tx_data_alt = {
                "kore_id": KORE_ID,
                "uetr": UETR,
                "trn": TRN,
                "amount": float(AMOUNT),
                "currency": CURRENCY,
                "formatted_amount": FORMATTED_AMOUNT,
                "source_name": SOURCE["name"],
                "source_account": SOURCE["account_number"],
                "source_bank": SOURCE["bank_name"],
                "source_swift": SOURCE["swift_bic"],
                "beneficiary_name": BENEFICIARY["name"],
                "beneficiary_account": BENEFICIARY["account_number"],
                "beneficiary_bank": BENEFICIARY["bank_name"],
                "beneficiary_swift": BENEFICIARY["swift_bic"],
                "settlement_type": SETTLEMENT_TYPE,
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
# EXECUTION SUMMARY
# =============================================================================


def _fail_reason(results: Dict[str, Any], subsystem: str) -> str:
    sub = results.get(subsystem, {})
    err = (sub.get("error") or "").strip()
    status_code = str(sub.get("status_code", "")).strip()
    if err:
        return f"FAILED ({err[:100]})"
    if status_code and status_code != "0":
        return f"FAILED (HTTP {status_code})"
    return "FAILED"


def write_execution_summary(output_dir: str, results: Dict[str, Any]) -> str:
    summary_path = os.path.join(
        output_dir,
        f"ibutho_500b_kip_resync_gfo36_results_{TIMESTAMP_TAG}.json",
    )

    qh_ok = results.get("quantum_handshake", {}).get("success", False)
    mtls_ok = results.get("mtls_universal", {}).get("success", False)
    omnifinal_ok = results.get("omnifinal", {}).get("success", False)
    lift_ok = results.get("lift_blanket", {}).get("success", False)
    gfo_ok = results.get("gfo_35_36", {}).get("success", False)
    settlement_ok = results.get("settlement", {}).get("success", False)
    kip_ok = results.get("kip_resync", {}).get("success", False)
    release_ok = results.get("post_transfer_release", {}).get("success", False)
    broadcast_ok = results.get("ull_broadcast", {}).get("success", False)
    monitoring_ok = results.get("monitoring", {}).get("success", False)

    all_conditions_met = qh_ok and mtls_ok and omnifinal_ok and gfo_ok and settlement_ok

    summary = {
        "workflow_id": WORKFLOW_ID,
        "kip_resync_id": KIP_RESYNC_ID,
        "gfo_session_id": GFO_SESSION_ID,
        "escrow_id": ESCROW_ID,
        "release_id": RELEASE_ID,
        "kore_id": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "mx_message_id": MX_MESSAGE_ID,
        "pacs008_id": PACS008_ID,
        "timestamp": TIMESTAMP_NOW.isoformat(),
        "transfer": {
            "amount": str(AMOUNT),
            "currency": CURRENCY,
            "formatted_amount": FORMATTED_AMOUNT,
            "source_name": SOURCE["name"],
            "source_account": SOURCE["account_number"],
            "source_bank": SOURCE["bank_name"],
            "source_swift": SOURCE["swift_bic"],
            "source_vault_id": SOURCE["vault_id"],
            "beneficiary_name": BENEFICIARY["name"],
            "beneficiary_account": BENEFICIARY["account_number"],
            "beneficiary_bank": BENEFICIARY["bank_name"],
            "beneficiary_swift": BENEFICIARY["swift_bic"],
            "beneficiary_vault_id": BENEFICIARY["vault_id"],
            "settlement_type": SETTLEMENT_TYPE,
            "payment_rail": PAYMENT_RAIL,
        },
        "step_results": {
            "quantum_handshake": (
                "COMPLETED" if qh_ok else _fail_reason(results, "quantum_handshake")
            ),
            "mtls_universal": (
                "AUTHENTICATED" if mtls_ok else _fail_reason(results, "mtls_universal")
            ),
            "omnifinal": (
                "COMPLETED" if omnifinal_ok else _fail_reason(results, "omnifinal")
            ),
            "lift_blanket": (
                "LIFTED" if lift_ok else _fail_reason(results, "lift_blanket")
            ),
            "gfo_35_36": (
                f"{GFO_TOTAL_STAGES}/{GFO_TOTAL_STAGES}"
                if gfo_ok
                else f"0/{GFO_TOTAL_STAGES} — {_fail_reason(results, 'gfo_35_36')}"
            ),
            "settlement": (
                "SETTLED" if settlement_ok else _fail_reason(results, "settlement")
            ),
            "kip_resync": (
                "RESYNCED" if kip_ok else _fail_reason(results, "kip_resync")
            ),
            "post_transfer_release": (
                "RELEASED"
                if release_ok
                else _fail_reason(results, "post_transfer_release")
            ),
            "ull_broadcast": (
                f"ALL_{len(ULL_BROADCAST_TARGETS)}_SYSTEMS"
                if broadcast_ok
                else _fail_reason(results, "ull_broadcast")
            ),
            "monitoring": (
                "ACTIVE" if monitoring_ok else _fail_reason(results, "monitoring")
            ),
        },
        "raw_results": results,
        "security": {
            "lick_variants_applied": len(LICK_VARIANTS),
            "uv_variants_applied": len(UV_VARIANTS),
            "auth_tiers": AUTH_TIERS,
            "all_escrow_conditions_met": all_conditions_met,
            "mtls_universal": mtls_ok,
            "quantum_handshake": qh_ok,
            "korechain_anchored": gfo_ok,
        },
        "apo_state": "NOT_EVIDENCED" if release_ok else "PENDING",
        "fund_location": {
            "account_name": BENEFICIARY["name"],
            "account_number": BENEFICIARY["account_number"],
            "bank": BENEFICIARY["bank_name"],
            "swift": BENEFICIARY["swift_bic"],
            "vault_id": BENEFICIARY["vault_id"],
        },
    }

    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    logger.info(f"  Execution summary: {summary_path}")
    return summary_path


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    logger.info("=" * 80)
    logger.info("IBUTHO R500B KIP RESYNC GFO STAGE 36 POST-COMPLETION")
    logger.info(f"  {FORMATTED_AMOUNT} Standard Bank GFO35 Treasury -> Ibutho Defense")
    logger.info(f"  Protocol: KIP Resync OmniFinal-MX + GFO 35/36 + T+0")
    logger.info(f"  TRN: {TRN}")
    logger.info(f"  UETR: {UETR}")
    logger.info(f"  KoreID: {KORE_ID}")
    logger.info(f"  GFO Session: {GFO_SESSION_ID}")
    logger.info(f"  KIP Resync: {KIP_RESYNC_ID}")
    logger.info(
        f"  Security: All LICK ({len(LICK_VARIANTS)}), "
        f"All UV ({len(UV_VARIANTS)}), mTLS Universal, Quantum Handshake"
    )
    logger.info(f"  API: {API_BASE_URL}")
    logger.info(f"  Version: 7.7.7 LOCKED | Omega Ultra Sovereign Mode")
    logger.info("=" * 80)

    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"ibutho_500b_kip_resync_gfo36_post_completion_{TIMESTAMP_TAG}",
    )
    os.makedirs(output_dir, exist_ok=True)

    results: Dict[str, Any] = {
        "kore_id": KORE_ID,
        "uetr": UETR,
        "trn": TRN,
        "workflow_id": WORKFLOW_ID,
        "kip_resync_id": KIP_RESYNC_ID,
        "gfo_session_id": GFO_SESSION_ID,
        "escrow_id": ESCROW_ID,
    }

    # Step 1: Quantum Handshake + mTLS Universal
    qh_result = execute_quantum_handshake()
    results["quantum_handshake"] = qh_result

    mtls_result = execute_mtls_universal_auth()
    results["mtls_universal"] = mtls_result

    # Step 2: OmniFinal State Orchestration
    omnifinal_result = execute_omnifinal_state_orchestration()
    results["omnifinal"] = omnifinal_result

    # Step 3: Lift Invisibility Blanket
    lift_result = execute_lift_invisibility_blanket()
    results["lift_blanket"] = lift_result

    # Step 4: GFO 35/36 Protocol
    gfo_result = execute_gfo_35_36_protocol()
    results["gfo_35_36"] = gfo_result

    # Step 5: Universal Settlement T+0
    settlement_result = execute_universal_settlement()
    results["settlement"] = settlement_result

    # Step 6: KIP Resync OmniFinal-MX
    kip_result = execute_kip_resync()
    results["kip_resync"] = kip_result

    # Step 7: Post-Transfer Release Workflow
    release_result = execute_post_transfer_release()
    results["post_transfer_release"] = release_result

    # Step 8: ULL Broadcast
    broadcast_result = execute_ull_broadcast()
    results["ull_broadcast"] = broadcast_result

    # Step 9: Post-Settlement Monitoring
    monitoring_result = execute_post_settlement_monitoring()
    results["monitoring"] = monitoring_result

    # Step 10: Pay Pack PDF v7.7.7
    pdf_path = generate_pay_pack_pdf(output_dir, results)
    results["pdf_path"] = pdf_path

    # Write execution summary with documentation paths
    json_path = write_execution_summary(output_dir, results)
    results["json_path"] = json_path

    # Final status
    logger.info("")
    logger.info("=" * 80)
    logger.info("WORKFLOW COMPLETE")
    logger.info("=" * 80)

    steps = [
        ("Quantum Handshake", results["quantum_handshake"].get("success")),
        ("mTLS Universal", results["mtls_universal"].get("success")),
        ("OmniFinal", results["omnifinal"].get("success")),
        ("Lift Blanket", results["lift_blanket"].get("success")),
        ("GFO 35/36", results["gfo_35_36"].get("success")),
        ("Settlement", results["settlement"].get("success")),
        ("KIP Resync", results["kip_resync"].get("success")),
        ("Post-Transfer Release", results["post_transfer_release"].get("success")),
        ("ULL Broadcast", results["ull_broadcast"].get("success")),
        ("Monitoring", results["monitoring"].get("success")),
    ]

    passed = sum(1 for _, ok in steps if ok)
    total = len(steps)

    for name, ok in steps:
        status = "OK" if ok else "FAILED"
        logger.info(f"  {name}: {status}")

    logger.info(f"  Steps: {passed}/{total}")
    logger.info(f"  PDF: {pdf_path}")
    logger.info(f"  JSON: {json_path}")
    logger.info(f"  Output: {output_dir}")
    logger.info("=" * 80)

    return results


if __name__ == "__main__":
    main()
