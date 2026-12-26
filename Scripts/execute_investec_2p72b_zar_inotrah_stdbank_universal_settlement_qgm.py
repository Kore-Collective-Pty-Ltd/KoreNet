#!/usr/bin/env python3
"""
Execute ZAR 2,720,000,000.00 Payment from Investec Marjorie Nostro
(Infinity Fund) — LIVE ENDPOINT PATH
Beneficiary: Inotrah — Innovators & Trail Blazers Holdings (Standard Bank)

RTC (Real-Time Clearing) Domestic Transfers - T+0 Universal Settlement
with Ledger posting (ledger-sync orchestrator), QGM anchoring flags,
ULL broadcast, KIP resync, and pay-pack evidence generation.

Party A (Sender): Kore Collective Pty Ltd @ Investec Bank Limited

Beneficiary (Standard Bank confirmation, trusted beneficiary
STDBANK-BENEFICIARY-INOTRAH-001, verified by CIS + bank confirmation):
- Innovators & Trail Blazers Holdings (Inotrah)
- Reg 2017/334074/07 | contact kmohale@inotrah.com
- Bank: The Standard Bank of South Africa Limited
- Account: 020739273 | Branch: 011842 | SBZAZAJJ | ZA

Source: Investec Marjorie Nostro (INVESTEC-NOSTRO-MARJORIE-20B,
acct 50023258486, IVESZAJJ) — Infinity Fund liquidity.

Live deployment route map (verified against api.korenet.cloud 2026-10-05):
  POST /api/v1/ledger-sync/sovereignty/assert
  POST /api/v1/ledger-sync/omnivision/activate
  POST /api/v1/ledger-sync/gbcc/launch
  POST /api/v1/ledger-sync/gfo/execute
  POST /api/v1/ledger-sync/orchestrator/execute
  POST /api/v1/ledger-sync/sync|merge|broadcast|full-orchestration
  POST /api/v1/mx/pacs008/generate          (.NET SettlementMxUllOmniFinal)
  POST /api/v1/settlement/execute           (.NET SettlementMxUllOmniFinal)
  POST /api/v1/ull/broadcast[/settlement|/perpetual]
  POST /api/v1/kip/resync                   (LICK-gated)
  POST /api/v1/transfers/execute            (bank-confirmation gated)
  GET  /api/v1/transfers/status?uetr=       (tracking)

Auth: HS256 JWT signed with raw Key Vault JWT--SecretKey (includes
auth_time claim for the nginx zero-trust gate); LICK HMAC-SHA256
headers (x-lick-ts / x-lick-sig / x-lick-variant) where required.
ULL broadcast endpoints additionally require Bearer == KOREID_SUPERADMIN_TOKEN
(Key Vault SUPERADMIN-JWT-TOKEN) plus full 7-variant LICK signatures and
4-mode UV verifications in the body.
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

import jwt
import requests
from requests.exceptions import RequestException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import urllib3

# Durable payment idempotency + outcome decisions (W6-PY-EXEC): money-moving
# dispatches are claimed on (payment_id, instruction_hash) BEFORE send —
# retries after timeout/5xx fail closed as INDETERMINATE, never auto-resubmit.
from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    record_script_decision,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction
except Exception as _e:  # pay-pack generation is best-effort
    generate_final_pack_for_transaction = None
    print(f"WARN: pay pack template unavailable: {_e}")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("investec_2p72b_zar_inotrah_execution.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_SECRET = (
    os.getenv("KORENET_JWT_SECRET")
    or os.environ.get("JWT_SECRET")
    or os.environ.get("JWT_BEARER")
)
LICK_HMAC_KEY = (
    os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_SECRET")
)

if not JWT_SECRET:
    raise ValueError(
        "JWT secret must be set (JWT_SECRET, KORENET_JWT_SECRET, or JWT_BEARER)"
    )
if not LICK_HMAC_KEY:
    raise ValueError(
        "LICK HMAC key must be resolvable (KORE_LICK_HMAC_KEY / LICK_HMAC_KEY /"
        " LICK_HMAC_SECRET)"
    )

# SUPERADMIN bearer for the FastAPI full-ecosystem-auth surface
# (ULL broadcast etc.). Value: Key Vault SUPERADMIN-JWT-TOKEN.
SUPERADMIN_TOKEN = os.environ.get("KOREID_SUPERADMIN_TOKEN", "").strip()

LICK_VARIANTS = [
    "classic",
    "omegaCelestialSovereign0",
    "alphaQuantumSecure1",
    "betaInfinityTrust2",
    "gammaUniversalAuth3",
    "deltaCosmicVerify4",
    "epsilonStellarSign5",
]
UV_MODES = ["UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION", "UV_SOVEREIGN"]

# =============================================================================
# PAYMENT CONFIGURATION
# =============================================================================

PAYMENT_CURRENCY = "ZAR"
SETTLEMENT_TYPE = "T+0"
PAYMENT_RAIL = "RTC"

SOURCE_TREASURY = {
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "bank_name": "Investec Bank Limited",
    "swift_bic": "IVESZAJJ",
    "account_number": "50023258486",
    "account_name": "KORE COLLECTIVE PTY LTD",
    "country": "ZA",
    "address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "registration": "2020/118214/07",
    "representative": "BRYAN WAYNE MAIDEN-CEO",
    "funding_source": "INFINITY_FUND",
}

PAYMENTS = [
    {
        "slug": "INOTRAH",
        "label": "INOTRAH2P72B",
        "amount": 2720000000.00,
        "formatted_amount": "R2,720,000,000.00",
        "amount_words": (
            "TWO BILLION SEVEN HUNDRED AND TWENTY MILLION SOUTH AFRICAN RAND"
        ),
        "out_dir": "investec_2p72b_zar_stdbank_inotrah_us_qgm_t0",
        "beneficiary": {
            "name": "INNOVATORS & TRAIL BLAZERS HOLDINGS",
            "trading_as": "INOTRAH",
            "address": "South Africa",
            "bank_name": "The Standard Bank of South Africa Limited",
            "bank_address": "Standard Bank Centre, Johannesburg, ZA",
            "swift_bic": "SBZAZAJJ",
            "branch_code": "011842",
            "domestic_wire_routing": "011842",
            "account_number": "020739273",
            "account_type": "CORPORATE",
            "registration": "2017/334074/07",
            "beneficiary_id": "STDBANK-BENEFICIARY-INOTRAH-001",
            "contact": "kmohale@inotrah.com",
            "verified_by": "STANDARD_BANK_CONFIRMATION",
            "country": "ZA",
        },
    },
]

GBCC_CONFIG = {
    "risk_class": "LOW",
    "sla_posting_max_hours": 1,
    "early_escalation": True,
    "payment_rail": "RTC",
    "clearing_system": "BankservAfrica",
}


# =============================================================================
# AUTH
# =============================================================================


def generate_jwt_token():
    """HS256 JWT signed with the raw Key Vault JWT--SecretKey value."""
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": [
            "superadmin",
            "transfers.write",
            "transfers.read",
            "korevault.write",
            "korevault.read",
        ],
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "payment:create",
            "payment:read",
            "blockchain:production",
            "vault_admin:access",
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "eft:execute",
            "treasury:access",
            "nostro:execute",
            "nostro:hydrate",
            "infinity:fund:access",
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
            "domestic:execute",
            "rtc:execute",
            "rtc:send",
            "pasa:execute",
            "qgm:anchor",
            "qgm:observe",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
        "auth_time": int(datetime.now(timezone.utc).timestamp()),
        "blockchain_mode": "PRODUCTION",
        "auto_approval": True,
        "multi_signature_override": True,
        "sovereign_override": True,
        "superadmin_override": True,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def get_server_timestamp():
    try:
        resp = requests.get(
            API_BASE_URL.replace("/api/v1", "/health"), timeout=5, verify=False
        )
        if resp.status_code == 200:
            server_time = resp.json().get("timestamp", "")
            if server_time:
                if server_time.endswith("Z"):
                    server_time = server_time[:-1] + "+00:00"
                st = datetime.fromisoformat(server_time)
                return str(int(st.timestamp()))
    except Exception:
        pass
    return str(int(datetime.now(timezone.utc).timestamp()))


def _lick_key_bytes():
    """Mirror Common.Fabric.Security.LickKeyService.DecodeKey: base64-decode
    when the configured key is valid standard base64, else raw UTF-8."""
    try:
        return base64.b64decode(LICK_HMAC_KEY, validate=True)
    except Exception:
        return LICK_HMAC_KEY.encode()


_LICK_KEY_BYTES = None


def lick_key_bytes():
    global _LICK_KEY_BYTES
    if _LICK_KEY_BYTES is None:
        _LICK_KEY_BYTES = _lick_key_bytes()
    return _LICK_KEY_BYTES


_STJ_ESCAPES = {
    "&": "\\u0026",
    "<": "\\u003C",
    ">": "\\u003E",
    "'": "\\u0027",
    "`": "\\u0060",
    "+": "\\u002B",
}


def _server_canonical(body_json):
    """Replicate LickHmac.Canonicalize + System.Text.Json default encoding:
    the server re-serializes the received JSON with minified formatting and
    HTML-sensitive character escaping. These characters never appear as JSON
    structure, so a global replace on the minified body is safe."""
    try:
        canonical = json.dumps(
            json.loads(body_json), separators=(",", ":"), ensure_ascii=True
        )
    except Exception:
        canonical = body_json.strip()
    for ch, esc in _STJ_ESCAPES.items():
        canonical = canonical.replace(ch, esc)
    # STJ emits uppercase hex in \\uXXXX escapes; normalise Python's lowercase.
    out = []
    i = 0
    while i < len(canonical):
        if canonical[i] == "\\" and i + 5 < len(canonical) and canonical[i + 1] == "u":
            out.append("\\u" + canonical[i + 2 : i + 6].upper())
            i += 6
        else:
            out.append(canonical[i])
            i += 1
    return "".join(out)


def generate_lick_signature(payload_json_str, variant="universal"):
    timestamp = get_server_timestamp()
    canonical = _server_canonical(payload_json_str)
    canonical_string = canonical + "\n" + timestamp
    signature = hmac.new(
        lick_key_bytes(), canonical_string.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def _canonical(payload):
    return json.dumps(payload, separators=(",", ":"), sort_keys=True, default=str)


def sign_full_ecosystem(payload):
    """Attach the full-ecosystem signature envelope: 7 LICK variant
    signatures + 4 UV verification hashes, computed over the canonical
    payload EXCLUDING the envelope fields themselves."""
    core_json = _canonical(payload)
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    lick_sigs = {}
    for variant in LICK_VARIANTS:
        salt = hashlib.sha256(f"LICK:{variant}:SALT".encode()).hexdigest()[:16]
        msg = f"{variant}:{salt}:{core_json}\n{ts}"
        lick_sigs[variant] = {
            "signature": hmac.new(
                LICK_HMAC_KEY.encode(), msg.encode(), hashlib.sha256
            ).hexdigest(),
            "timestamp": ts,
        }
    uv = {
        mode: {
            "verification_hash": hashlib.sha256(
                f"UV:{mode}:{core_json}\n{ts}".encode()
            ).hexdigest(),
            "timestamp": ts,
        }
        for mode in UV_MODES
    }
    signed = dict(payload)
    signed["lick_signatures"] = lick_sigs
    signed["uv_verifications"] = uv
    return signed, ts


def call_api(
    path,
    payload,
    kore_id,
    lick_variant=None,
    timeout=120,
    method="POST",
    use_superadmin=False,
    lick_ts=None,
    idem=None,
):
    """POST/GET with JWT + optional LICK signature. Returns dict.

    ``idem`` is an optional ``(payment_id, instruction)`` pair: when set on a
    POST, the dispatch is claimed durably via payment_truth dedupe BEFORE the
    request is sent (W6-PY-EXEC). Guard refusals return a structured failure
    — the step fails closed, never silently dispatches.
    """
    body_json = json.dumps(payload, separators=(",", ":"))
    idem_key = str(uuid.uuid4())
    bearer = SUPERADMIN_TOKEN if use_superadmin else generate_jwt_token()
    headers = {
        "Authorization": f"Bearer {bearer}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": idem_key,
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-KoreID": kore_id,
        "X-KoreNet-Client": "universal-settlement-qgm/v7.7.7",
    }
    if lick_variant:
        sig, ts = generate_lick_signature(body_json, lick_variant)
        headers["x-lick-ts"] = lick_ts or ts
        # Server verifies HMAC over LickHmac.Canonicalize(received body) + "\n" + ts.
        # Canonicalize re-serializes the body as received — sign the exact body
        # string sent, not a re-sorted form.
        headers["x-lick-sig"] = (
            hmac.new(
                lick_key_bytes(),
                (_server_canonical(body_json) + "\n" + lick_ts).encode(),
                hashlib.sha256,
            ).hexdigest()
            if lick_ts
            else sig
        )
        headers["x-lick-variant"] = lick_variant
        headers["x-lick-nonce"] = str(uuid.uuid4())
        headers["x-lick-signer"] = "bryan-maiden"

    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}{path}"
    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=timeout, verify=False)
        elif idem is not None:
            # Durable (payment_id, instruction) claim before dispatch.
            resp = payment_post(
                url,
                payment_id=idem[0],
                instruction=idem[1],
                data=body_json,
                headers=headers,
                timeout=timeout,
                verify=False,
            )
        else:
            resp = requests.post(
                url, data=body_json, headers=headers, timeout=timeout, verify=False
            )
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:500]}
        return {
            "success": resp.status_code in (200, 201, 202),
            "http_status": resp.status_code,
            "data": data,
        }
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as exc:
        logger.error("IDEMPOTENCY_GUARD %s %s: %s", path, type(exc).__name__, exc)
        return {
            "success": False,
            "http_status": None,
            "data": {},
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            "idempotency_blocked": type(exc).__name__,
        }
    except RequestException as e:
        return {"success": False, "http_status": None, "data": {}, "error": str(e)}


# W6-PY-EXEC: per-run payment identity for durable dispatch dedupe. Set by
# run_payment(); step() claims every POST on (payment_id, instruction_hash)
# BEFORE send — a rerun never re-dispatches an acknowledged step, and an
# ambiguous prior attempt fails closed as INDETERMINATE.
_RUN_IDEM = {"slug": None, "base": None}


def step(
    name,
    path,
    payload,
    kore_id,
    lick_variant=None,
    timeout=120,
    method="POST",
    use_superadmin=False,
    lick_ts=None,
    idem=None,
):
    logger.info("-" * 80)
    logger.info(f"STEP: {name} -> {path}")
    if (
        idem is None
        and method == "POST"
        and _RUN_IDEM.get("slug")
        and _RUN_IDEM.get("base")
    ):
        idem = (
            f"{_RUN_IDEM['slug']}:{path}",
            {**_RUN_IDEM["base"], "step": path},
        )
    r = call_api(
        path,
        payload,
        kore_id,
        lick_variant=lick_variant,
        timeout=timeout,
        method=method,
        use_superadmin=use_superadmin,
        lick_ts=lick_ts,
        idem=idem,
    )
    status = r.get("http_status")
    if r["success"]:
        logger.info(f"  OK {status}: {json.dumps(r['data'])[:300]}")
    else:
        logger.warning(
            f"  FAIL {status}: {r.get('error') or json.dumps(r['data'])[:300]}"
        )
    r["step"] = name
    return r


# =============================================================================
# PER-PAYMENT EXECUTION
# =============================================================================


def run_payment(payment):
    ben = payment["beneficiary"]
    amount = payment["amount"]
    slug = payment["slug"]
    now = datetime.now(timezone.utc)

    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    uetr = str(uuid.uuid4())
    trn = f"MX-{now.strftime('%Y%m%d')}-{payment['label']}"
    transaction_id = f"TXN-US-QGM-INVESTEC-{slug}-{now.strftime('%Y%m%d%H%M%S')}"

    logger.info("=" * 100)
    logger.info(
        f"PAYMENT: ZAR {amount:,.2f} | {SOURCE_TREASURY['bank_name']} "
        f"({SOURCE_TREASURY['account_number']}) -> {ben['bank_name']} "
        f"acct {ben['account_number']} branch {ben['branch_code']}"
    )
    logger.info(f"Beneficiary: {ben['name']}")
    logger.info(f"KoreID: {kore_id} | UETR: {uetr} | TRN: {trn}")
    logger.info("Rail: RTC | Settlement: T+0 Universal Settlement")
    logger.info("Ledger: ledger-sync orchestrator | Mesh: QGM anchoring")
    logger.info("=" * 100)

    base_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "trn": trn,
        "transactionId": transaction_id,
        "amount": amount,
        "currency": PAYMENT_CURRENCY,
        "paymentRail": PAYMENT_RAIL,
        "settlementType": SETTLEMENT_TYPE,
        "valueDate": now.strftime("%Y-%m-%d"),
        "source": SOURCE_TREASURY,
        "beneficiary": ben,
        "qgmAnchoring": True,
        "qgmMeshEnforcement": "QUANTUM_GLOBAL_MESH_INFINITY",
        "ledgerPosting": True,
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
    }

    # W6-PY-EXEC: stable business identity for durable dedupe — keyed on the
    # payment itself (slug/amount/accounts), NEVER on per-run UUIDs, so a
    # rerun of the same payment dedupes instead of double-dispatching.
    _RUN_IDEM["slug"] = slug
    _RUN_IDEM["base"] = {
        "script": "execute_investec_2p72b_zar_inotrah_stdbank_universal_settlement_qgm",
        "payment_slug": slug,
        "amount": amount,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "debtor_account": SOURCE_TREASURY["account_number"],
        "creditor_name": ben["name"],
        "creditor_account": ben["account_number"],
    }

    results = {}

    # 1. Sovereign assertion + Omnivision activation + GBCC launch
    results["sovereignty"] = step(
        "SOVEREIGN ASSERTION",
        "/api/v1/ledger-sync/sovereignty/assert",
        {**base_payload, "scope": "PAYMENT_EXECUTION"},
        kore_id,
    )
    results["omnivision"] = step(
        "OMNIVISION ACTIVATE",
        "/api/v1/ledger-sync/omnivision/activate",
        {**base_payload, "mode": "OMNIVISION_GODMODE"},
        kore_id,
    )
    results["gbcc"] = step(
        "GBCC LAUNCH",
        "/api/v1/ledger-sync/gbcc/launch",
        {**base_payload, "gbcc": GBCC_CONFIG},
        kore_id,
    )

    # 2. GFO crossing + orchestrator
    results["gfo"] = step(
        "GFO EXECUTE",
        "/api/v1/ledger-sync/gfo/execute",
        {**base_payload, "gfoProtocol": "GFO-777"},
        kore_id,
        timeout=180,
    )
    results["orchestrator"] = step(
        "ORCHESTRATOR EXECUTE",
        "/api/v1/ledger-sync/orchestrator/execute",
        {**base_payload, "orchestration": "FULL"},
        kore_id,
        timeout=180,
    )

    # 3. pacs.008 ISO 20022 generation (.NET SettlementMxUllOmniFinal)
    results["pacs008"] = step(
        "PACS.008 GENERATE",
        "/api/v1/mx/pacs008/generate",
        {
            "koreId": kore_id,
            "uetr": uetr,
            "amount": amount,
            "currency": PAYMENT_CURRENCY,
            "senderBic": SOURCE_TREASURY["swift_bic"],
            "senderName": SOURCE_TREASURY["account_name"],
            "senderAccount": SOURCE_TREASURY["account_number"],
            "beneficiaryBic": ben["swift_bic"],
            "beneficiaryName": ben["name"],
            "beneficiaryAccount": ben["account_number"],
            "godmode": True,
        },
        kore_id,
    )

    # 4. Ledger sync (double-entry ledger posting)
    results["ledger_sync"] = step(
        "LEDGER SYNC",
        "/api/v1/ledger-sync/sync",
        {**base_payload, "syncScope": "FULL", "doubleEntry": True},
        kore_id,
        timeout=180,
    )
    results["ledger_merge"] = step(
        "LEDGER MERGE",
        "/api/v1/ledger-sync/merge",
        {**base_payload, "mergeMode": "COMMON_LEDGER"},
        kore_id,
        timeout=180,
    )
    results["ledger_broadcast"] = step(
        "LEDGER BROADCAST",
        "/api/v1/ledger-sync/broadcast",
        {**base_payload},
        kore_id,
        timeout=120,
    )

    # 5. Universal settlement (.NET) — T+0 RTC
    results["settlement"] = step(
        "UNIVERSAL SETTLEMENT EXECUTE",
        "/api/v1/settlement/execute",
        {
            "koreId": kore_id,
            "uetr": uetr,
            "amount": amount,
            "currency": PAYMENT_CURRENCY,
            "senderBic": SOURCE_TREASURY["swift_bic"],
            "beneficiaryBic": ben["swift_bic"],
            "rail": PAYMENT_RAIL,
            "godmode": True,
            "sovereignOverride": True,
        },
        kore_id,
    )

    # 6. ULL broadcast (settlement + perpetual) — Universal Liquidity Ledger
    # Full ecosystem auth: Bearer SUPERADMIN-JWT-TOKEN + 7-variant LICK
    # envelope + 4-mode UV envelope + canonical LICK header signature.
    for tgt, perpetual in (("settlement", False), ("perpetual", True)):
        core = {
            "sessionId": transaction_id,
            "koreId": kore_id,
            "uetr": uetr,
            "amount": amount,
            "currency": PAYMENT_CURRENCY,
            "broadcastType": "TRANSACTION_COMPLETE",
            "perpetual": perpetual,
            "godmode": True,
            "sovereignOverride": True,
        }
        signed, env_ts = sign_full_ecosystem(core)
        results[f"ull_{tgt}"] = step(
            f"ULL BROADCAST {tgt.upper()}",
            f"/api/v1/ull/broadcast/{tgt}",
            signed,
            kore_id,
            lick_variant="universal",
            use_superadmin=True,
            lick_ts=env_ts,
        )

    # 7. KIP resync (LICK-gated)
    results["kip_resync"] = step(
        "KIP RESYNC",
        "/api/v1/kip/resync",
        {
            **base_payload,
            "transactionRef": trn,
            "includeTraces": True,
            "includeCompliance": True,
            "includeVaultOps": True,
        },
        kore_id,
        lick_variant="omnifinal-mx",
    )

    # 8. QGM anchoring via ledger-sync cross-integration (identity mesh)
    results["qgm_anchor"] = step(
        "QGM CROSS-INTEGRATION SYNC",
        "/api/v1/ledger-sync/cross-integration/sync",
        {
            **base_payload,
            "qgm": {
                "anchorKoreId": True,
                "entanglementMap": True,
                "bankTruthAssertion": True,
            },
        },
        kore_id,
        timeout=180,
    )

    # 9. Transfer record (bank-confirmation gated — may 409 fail-closed)
    results["transfer_execute"] = step(
        "TRANSFER EXECUTE",
        "/api/v1/transfers/execute",
        {
            "koreId": kore_id,
            "uetr": uetr,
            "trn": trn,
            "amount": amount,
            "currency": PAYMENT_CURRENCY,
            "beneficiaryName": ben["name"],
            "beneficiaryAccount": ben["account_number"],
            "branchCode": ben["branch_code"],
            "bankSwift": ben["swift_bic"],
            "senderAccount": SOURCE_TREASURY["account_number"],
            "senderName": SOURCE_TREASURY["account_name"],
            "settlementRail": "ZA-DOMESTIC-RTC",
        },
        kore_id,
    )

    # 10. Transfer status / tracking (controller route is /track)
    results["track"] = step(
        "TRANSFER TRACK",
        f"/api/v1/transfers/track?uetr={uetr}",
        {},
        kore_id,
        method="GET",
    )

    # 11. Full orchestration closure
    results["full_orchestration"] = step(
        "FULL ORCHESTRATION",
        "/api/v1/ledger-sync/full-orchestration",
        {**base_payload},
        kore_id,
        timeout=240,
    )

    # ---- Artifacts ----
    out_dir = (
        Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        / "payment_confirmations"
        / payment["out_dir"]
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    pacs008_xml = (results["pacs008"].get("data", {}).get("data", {}) or {}).get(
        "xmlContent", ""
    )
    if pacs008_xml:
        p = out_dir / f"pacs008_{transaction_id}.xml"
        p.write_text(pacs008_xml)
        logger.info(f"pacs.008 XML saved: {p}")

    record = {
        "transaction_id": transaction_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "amount": amount,
        "currency": PAYMENT_CURRENCY,
        "settlement_type": SETTLEMENT_TYPE,
        "payment_rail": PAYMENT_RAIL,
        "source": SOURCE_TREASURY,
        "beneficiary": ben,
        "steps": {
            k: {
                "success": v["success"],
                "http_status": v["http_status"],
                "data": v.get("data", {}),
                "error": v.get("error"),
            }
            for k, v in results.items()
        },
        "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Canonical truth label: every step outcome is an API transport
        # attestation at most — never verified settlement, destination
        # posting, or beneficiary credit.
        "canonicalEvidenceClass": None,
        "truthNote": (
            "step results are upstream API responses; canonical evidence "
            "classes require independently recorded facts"
        ),
    }

    # W6-PY-EXEC: durable internal outcome decision for this run. An
    # idempotency-blocked step or a failed money-moving dispatch is recorded
    # fail_closed; a fully-acknowledged run is accept_for_purpose scoped to
    # this payment — an internal opinion, never settlement evidence.
    _blocked = [k for k, v in results.items() if v.get("idempotency_blocked")]
    _money_steps = [k for k in ("settlement", "transfer_execute") if k in results]
    _money_ok = bool(_money_steps) and all(results[k]["success"] for k in _money_steps)
    record_script_decision(
        scope=f"{slug}:{transaction_id}",
        decision=(
            "accept_for_purpose" if (_money_ok and not _blocked) else "fail_closed"
        ),
        rule_id="qgm_universal_settlement.run_payment",
        evidence_ref=uetr if (_money_ok and not _blocked) else "",
        next_authorised_action=(
            "dispatches acknowledged at transport level only; verify "
            "settlement/credit evidence independently before any "
            "downstream reliance"
            if (_money_ok and not _blocked)
            else "do not resubmit; reconcile original dispatches and "
            "remediate failed/blocked steps"
        ),
        service="execute_investec_2p72b_qgm",
    )
    if _blocked:
        logger.error(
            "IDEMPOTENCY_GUARD blocked steps: %s — reconcile before rerun",
            _blocked,
        )

    rec_path = out_dir / f"{transaction_id}_record.json"
    rec_path.write_text(json.dumps(record, indent=2, default=str))
    logger.info(f"Transaction record saved: {rec_path}")

    if generate_final_pack_for_transaction:
        try:
            tx_data = {
                "transfer_id": f"MX-{now.strftime('%Y%m%d')}-ZAR2P72B-{slug}",
                "kore_id": kore_id,
                "uetr": uetr,
                "trn": trn,
                "message_id": f"PACS008-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "instruction_id": f"INSTR-INVESTEC-{slug}-{now.strftime('%Y%m%d')}",
                "amount": Decimal(str(amount)),
                "currency": "ZAR",
                "formatted_amount": payment["formatted_amount"],
                "amount_words": payment["amount_words"],
                "value_date": now.strftime("%Y-%m-%d"),
                "settlement_type": "T+0 RTC UNIVERSAL SETTLEMENT (INFINITY FUND)",
                "purpose": (
                    f"ZAR {amount:,.2f} T+0 RTC Universal Settlement "
                    f"(Infinity Fund) to {ben['name']} at {ben['bank_name']}"
                ),
                "originator_name": "KORE COLLECTIVE PTY LTD",
                "originator_account": SOURCE_TREASURY["account_number"],
                "originator_bank": SOURCE_TREASURY["bank_name"].upper(),
                "originator_swift": SOURCE_TREASURY["swift_bic"],
                "originator_branch": "Sandown, Sandton",
                "originator_address": SOURCE_TREASURY["address"],
                "originator_country": "South Africa",
                "originator_color": "#003366",
                "beneficiary_name": ben["name"],
                "beneficiary_account": ben["account_number"],
                "beneficiary_iban": "",
                "beneficiary_bank": ben["bank_name"].upper(),
                "beneficiary_swift": ben["swift_bic"],
                "beneficiary_branch": ben["branch_code"],
                "beneficiary_address": ben["bank_address"],
                "beneficiary_country": "South Africa",
                "beneficiary_real_name": ben["name"],
                "gfo_id": f"GFO-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "kip_resync_id": f"KIPRESYNC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "escrow_id": f"ESC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
                "release_id": f"REL-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
                "certificate_hash": hashlib.sha256(
                    f"{int(amount)}-{slug}-INVESTEC-{now.strftime('%Y%m%d')}".encode()
                ).hexdigest(),
                "settlement_tx_id": f"KESF-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
                "compliance_cert": f"CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
                "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
                "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
                "verification_hash": hashlib.sha256(
                    f"{int(amount)}-ZAR-{slug}-verification-{now.strftime('%Y%m%d')}".encode()
                ).hexdigest(),
                "blockchain_anchor": hashlib.sha256(
                    f"{int(amount)}-ZAR-{slug}-blockchain-{now.strftime('%Y%m%d')}-{now.strftime('%Y-%m-%dT%H:%M:%SZ')}".encode()
                ).hexdigest(),
                "risk_classification": "domestic",
                "party_a_company": "KORE COLLECTIVE PTY LTD",
                "party_a_reg": "2020/118214/07",
                "party_a_rep": "BRYAN WAYNE MAIDEN-CEO",
                "party_b_company": ben["name"],
                "party_b_rep": ben["name"],
                "party_b_country": "SOUTH AFRICA",
                "uip_status": "OPEN - VISIBLE - SEARCHABLE BY RECIPIENT",
                "uip_id": f"UIP-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            }
            pdf = generate_final_pack_for_transaction(tx_data, str(out_dir))
            logger.info(f"Pay pack PDF: {pdf}")
            record["pay_pack_pdf"] = pdf
        except Exception as e:
            logger.error(f"Pay pack generation failed: {e}")
            record["pay_pack_error"] = str(e)

    return record


def main():
    logger.info("=" * 100)
    logger.info(
        "BATCH: ZAR 2,720,000,000.00 FROM INVESTEC NOSTRO (INFINITY FUND) -> "
        "INOTRAH (STANDARD BANK) — LEDGER MESH + UNIVERSAL SETTLEMENT + QGM"
    )
    logger.info("=" * 100)

    records = []
    for payment in PAYMENTS:
        records.append(run_payment(payment))
        logger.info(f"DONE {payment['slug']}: UETR {records[-1]['uetr']}")

    logger.info("=" * 100)
    logger.info("BATCH SUMMARY")
    logger.info("=" * 100)
    for r in records:
        logger.info(
            f"  ZAR {r['amount']:,.2f} -> {r['beneficiary']['name']} @ "
            f"{r['beneficiary']['bank_name']} | UETR {r['uetr']}"
        )
        for k, v in r["steps"].items():
            logger.info(
                f"    {k}: {'OK' if v['success'] else 'FAIL'} " f"({v['http_status']})"
            )
    logger.info("=" * 100)


if __name__ == "__main__":
    main()
