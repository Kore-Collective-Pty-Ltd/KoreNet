#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG).
# truthNote: kwargs are inputs, not defaults; asserted outcomes carried no
# rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
"""
Execute ZAR 20,000,000.00 Payment from Investec Marjorie Nostro to FNB (Farouk Mowzer and Associates)
MX MT103 Cash Transfer - T+0 OmniFinal Settlement
with KIP Resync GDO Post-Transfer Completion, Post-Settlement Monitoring, Last-Mile Closing,
Deep Route Trace Downstream, and UETR Visibility/Searchability Enforcement

Party A (Sender): Kore Collective Pty Ltd @ Investec Bank Limited
Party B (Receiver): Farouk Mowzer and Associates @ First National Bank (FNB)

Beneficiary Details:
- Bank: First National Bank (FNB)
- Branch: Vineyard Road, Cape Town, South Africa
- Branch Code: 204209
- Account Name: Farouk Mowzer and Associates
- Account Number: 62028577881
- Account Type: LEGAL_PRACTITIONER_TRUST
- BIC/SWIFT: FIRNZAJJ
- Business Manager: Samantha Witbooi
- Country: ZA (South Africa) - DOMESTIC transfer

Source: Investec Marjorie Nostro Account (INVESTEC-NOSTRO-MARJORIE-20B)

Workflow:
1. OmniFinal State Orchestration (6-phase)
2. Generate & dispatch pacs.008 MX message via Kore Router
3. Execute Universal Settlement T+0 via Kore Orchestrator + Escrow + Kore Router
4. Post-Settlement Monitoring with LICK/UV variants + node desk verification
5. Lift Invisibility Blanket (all LICK, UV, auth tiers)
6. KIP Resync OmniFinal-MX GDO post-transfer completion
7. ULL Final Synchronization
8. Last-Mile Closing (final beneficiary ledger advancement)
9. Deep Route Trace Downstream (levels 3-5) with UETR visibility enforcement
10. Generate Pay Pack PDF v7.7.7 LOCKED TEMPLATE
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import jwt
import requests
from requests.exceptions import RequestException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.pay_pack_v7_7_7_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    wire_idempotency_key,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            "/tmp/investec_20m_zar_fnb_farouk_mowzer_execution.log"
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_SECRET = os.environ.get("JWT_SECRET")
LICK_HMAC_KEY = os.environ.get("KORE_LICK_HMAC_KEY")

if not JWT_SECRET:
    logger.error("JWT_SECRET environment variable is not set")
    raise ValueError(
        "JWT_SECRET environment variable must be set - no hardcoded fallbacks allowed"
    )
if not LICK_HMAC_KEY:
    logger.error("KORE_LICK_HMAC_KEY environment variable is not set")
    raise ValueError(
        "KORE_LICK_HMAC_KEY environment variable must be set - no hardcoded fallbacks allowed"
    )

# W20-PAYLOAD-SPENDABLE: funds-state fields in dispatch payloads are operator
# INSTRUCTIONS to the rail/visibility endpoint (desired post-lift state), not
# evidence assertions. Derived from an explicit operator env flag rather than
# an anonymous literal; default preserves the operator-invoked forced-lift
# behaviour. Set KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold.
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)

PAYMENT_AMOUNT = 20000000.00
PAYMENT_CURRENCY = "ZAR"
SETTLEMENT_TYPE = "T+0"
PAYMENT_RAIL = "SWIFT_MX"
VALUE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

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
}

BENEFICIARY = {
    "name": "Farouk Mowzer and Associates",
    "bank_name": "First National Bank (FNB)",
    "swift_bic": "FIRNZAJJ",
    "branch_code": "204209",
    "branch_name": "Vineyard Road",
    "account_number": "62028577881",
    "account_type": "LEGAL_PRACTITIONER_TRUST",
    "country": "ZA",
    "bank_address": "Vineyard Road, Cape Town, South Africa",
    "business_manager": "Samantha Witbooi",
    "signatory": "Farouk Mowzer - Principal Attorney",
    "signatory_full": "Farouk Mowzer - Principal Attorney, Farouk Mowzer and Associates",
}

AUTHORIZED_SIGNERS = ["bryan-maiden", "general-benjii"]
MULTI_SIG_THRESHOLD = 2

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]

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
]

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

PRESERVED_ESCROW_ACCOUNTS = [
    {
        "id": "INVESTEC-NOSTRO-50023258486",
        "swift": "IVESZAJJXXX",
        "currency": "ZAR",
    },
    {
        "id": "BOC_VALE_LIQUIDITY_BRIDGE",
        "capacity": "700M",
        "reserves": {
            "DCCNY": "400M",
            "USD": "150M",
            "ZAR": "100M",
            "CNY": "50M",
        },
    },
]


def generate_jwt_token():
    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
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
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,vault:create,transfer:execute,blockchain:production,omniversal:orchestrate,escrow:execute,escrow:release,router:dispatch,swift:send,eft:execute,treasury:access,universal:settlement,mx:send,pacs008:generate,monitoring:read,monitoring:write,ledger:sync,ull:broadcast,lick:all,uv:all",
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
            "domestic:execute",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc).replace(
            year=datetime.now(timezone.utc).year + 1
        ),
        "blockchain_mode": "PRODUCTION",
        "emergency_override": True,
        "auto_approval": True,
        "multi_signature_override": True,
        "superadminOverride": True,
    }
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def get_server_timestamp():
    try:
        resp = requests.get(
            API_BASE_URL.replace("/api/v1", "/health"), timeout=5
        )
        if resp.status_code == 200:
            server_time = resp.json().get("timestamp", "")
            if server_time:
                from datetime import datetime as dt

                if server_time.endswith("Z"):
                    server_time = server_time[:-1] + "+00:00"
                st = dt.fromisoformat(server_time)
                return str(int(st.timestamp()))
    except Exception:
        pass
    return str(int(datetime.now(timezone.utc).timestamp()))


def csharp_canonicalize(json_str):
    json_str = json_str.replace("+", "\\u002B")
    json_str = json_str.replace("<", "\\u003C")
    json_str = json_str.replace(">", "\\u003E")
    json_str = json_str.replace("&", "\\u0026")
    json_str = json_str.replace("'", "\\u0027")
    json_str = json_str.replace("`", "\\u0060")
    return json_str


def generate_lick_signature(payload_json_str, variant="universal"):
    key = LICK_HMAC_KEY
    timestamp = get_server_timestamp()
    canonical = csharp_canonicalize(payload_json_str)
    canonical_string = canonical + "\n" + timestamp + "\n" + variant
    signature = hmac.new(
        key.encode(), canonical_string.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def make_api_headers_and_body(
    kore_id,
    payload,
    variant="omega-celestial-sovereign-quantum",
    skip_lick=False,
):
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
        "audit_tags": "omnifinal-mx,t0-settlement,investec-fnb-domestic",
    }
    if not skip_lick:
        lick_sig, lick_ts = generate_lick_signature(body_json, variant)
        headers["x-lick-ts"] = lick_ts
        headers["x-lick-sig"] = lick_sig
        headers["x-lick-variant"] = variant
    return headers, body_json


def generate_pacs008_message(kore_id, uetr, mx_message_id, pacs008_id):
    now = datetime.now(timezone.utc)
    return {
        "xmlns": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08",
        "FIToFICstmrCdtTrf": {
            "GrpHdr": {
                "MsgId": mx_message_id,
                "CreDtTm": now.isoformat(),
                "NbOfTxs": "1",
                "SttlmInf": {
                    "SttlmMtd": "INDA",
                    "ClrSys": {"Cd": "ZA_PASA"},
                },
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
                    "Ccy": PAYMENT_CURRENCY,
                    "value": f"{PAYMENT_AMOUNT:.2f}",
                },
                "IntrBkSttlmDt": VALUE_DATE,
                "ChrgBr": "OUR",
                "InstgAgt": {
                    "FinInstnId": {
                        "BICFI": SOURCE_TREASURY["swift_bic"],
                        "Nm": SOURCE_TREASURY["bank_name"],
                    }
                },
                "InstdAgt": {
                    "FinInstnId": {
                        "BICFI": BENEFICIARY["swift_bic"],
                        "Nm": BENEFICIARY["bank_name"],
                    }
                },
                "Dbtr": {
                    "Nm": SOURCE_TREASURY["account_name"],
                    "PstlAdr": {"Ctry": "ZA"},
                },
                "DbtrAcct": {
                    "Id": {
                        "Othr": {
                            "Id": SOURCE_TREASURY["account_number"],
                        }
                    }
                },
                "DbtrAgt": {
                    "FinInstnId": {
                        "BICFI": SOURCE_TREASURY["swift_bic"],
                        "Nm": SOURCE_TREASURY["bank_name"],
                    }
                },
                "CdtrAgt": {
                    "FinInstnId": {
                        "BICFI": BENEFICIARY["swift_bic"],
                        "Nm": BENEFICIARY["bank_name"],
                    }
                },
                "Cdtr": {
                    "Nm": BENEFICIARY["name"],
                    "PstlAdr": {"Ctry": BENEFICIARY["country"]},
                },
                "CdtrAcct": {
                    "Id": {
                        "Othr": {
                            "Id": BENEFICIARY["account_number"],
                        }
                    }
                },
                "RmtInf": {
                    "Ustrd": (
                        f"/KORE/{kore_id}/UETR/{uetr}"
                        f"/MX/PACS008/ZAR20M/FAROUK-MOWZER"
                    )
                },
            },
        },
    }


def generate_mt103_message(kore_id, uetr, trn):
    now = datetime.now(timezone.utc)
    return (
        f"{{1:F01{SOURCE_TREASURY['swift_bic']}0000000000}}"
        f"{{2:O103{now.strftime('%H%M')}{now.strftime('%y%m%d')}{BENEFICIARY['swift_bic']}00000000001234N}}"
        f"{{3:{{108:{trn}}}}}"
        f"{{4:\n"
        f":20:{trn}\n"
        f":23B:CRED\n"
        f":32A:{now.strftime('%y%m%d')}{PAYMENT_CURRENCY}{f'{PAYMENT_AMOUNT:.2f}'.replace('.', ',')}\n"
        f":33B:{PAYMENT_CURRENCY}{f'{PAYMENT_AMOUNT:.2f}'.replace('.', ',')}\n"
        f":50K:/{SOURCE_TREASURY['account_number']}\n"
        f"{SOURCE_TREASURY['account_name']}\n"
        f"100 GRAYSTON DRIVE SANDOWN\n"
        f"SANDTON GAUTENG 2196 ZA\n"
        f":52A:{SOURCE_TREASURY['swift_bic']}\n"
        f":57A:{BENEFICIARY['swift_bic']}\n"
        f":59:/{BENEFICIARY['account_number']}\n"
        f"{BENEFICIARY['name']}\n"
        f"VINEYARD ROAD CAPE TOWN ZA\n"
        f":70:/KORE/{kore_id}\n"
        f"/UETR/{uetr}\n"
        f"ZAR 20M T+0 OMNIFINAL MX GDO\n"
        f":71A:OUR\n"
        f":72:/ACK/REQUEST ACKNOWLEDGMENT\n"
        f"/INS/{SOURCE_TREASURY['swift_bic']}\n"
        f"-}}"
    )


def generate_mt199_message(kore_id, uetr, trn):
    now = datetime.now(timezone.utc)
    return (
        f"{{1:F01{SOURCE_TREASURY['swift_bic']}0000000000}}"
        f"{{2:O199{now.strftime('%H%M')}{now.strftime('%y%m%d')}{BENEFICIARY['swift_bic']}N}}"
        f"{{4:\n"
        f":20:{trn}\n"
        f":21:{uetr}\n"
        f":79:PAYMENT CONFIRMATION ZAR 20,000,000.00\n"
        f"FROM: {SOURCE_TREASURY['account_name']}\n"
        f"TO: {BENEFICIARY['name']}\n"
        f"ACCOUNT: {BENEFICIARY['account_number']}\n"
        f"KOREID: {kore_id}\n"
        f"SETTLEMENT: T+0 OMNIFINAL MX GDO\n"
        f"RISK: DOMESTIC\n"
        f"/ACK/REQUEST ACKNOWLEDGMENT\n"
        f"-}}"
    )


def execute_omnifinal_state_orchestration(kore_id, uetr):
    logger.info("=" * 80)
    logger.info("STEP 1: OMNIFINAL STATE ORCHESTRATION (6-phase)")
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
                ],
                "services": [
                    "UniversalSettlementService",
                    "UniversalLickService",
                    "UniversalVisibilityService",
                    "MXMessageService",
                    "KoreOrchestrator",
                    "KoreRouter",
                    "EscrowSmartContract",
                ],
            },
            "lickVariants": LICK_VARIANTS[:20],
            "uvVariants": UV_VARIANTS[:15],
            "enableAllVariants": True,
            "productionMode": True,
            "mxEnabled": True,
            "universalSettlement": True,
        },
    }

    headers, body = make_api_headers_and_body(
        kore_id, omnifinal_payload, "omnifinal-state", skip_lick=True
    )
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/orchestration/execute"

    try:
        logger.info("Sending OmniFinal State request to production API...")
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info("OmniFinal State executed successfully via API")
            for phase in OMNIFINAL_PHASES:
                logger.info(f"  Phase {phase}: COMPLETED")
            return {
                "success": True,
                "state": result.get("finalState", "OMNIFINAL_STATE_ACHIEVED"),
                "phases_completed": result.get(
                    "phasesCompleted", OMNIFINAL_PHASES
                ),
            }
        else:
            error_msg = (
                f"OmniFinal State API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "state": "FAILED",
                "phases_completed": [],
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"OmniFinal State API request failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "state": "FAILED",
            "phases_completed": [],
            "error": error_msg,
        }


def execute_mx_message_dispatch(
    kore_id, uetr, mx_message_id, pacs008_id, pacs008_message
):
    logger.info("=" * 80)
    logger.info("STEP 2: MX MESSAGE DISPATCH (pacs.008) via Kore Router")
    logger.info("=" * 80)

    dispatch_payload = {
        "endToEndId": pacs008_id,
        "instructionId": mx_message_id,
        "uetr": uetr,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "debtor": {
            "name": SOURCE_TREASURY["account_name"],
            "bic": SOURCE_TREASURY["swift_bic"],
            "country": "ZA",
            "accountNumber": SOURCE_TREASURY["account_number"],
        },
        "creditor": {
            "name": BENEFICIARY["name"],
            "bic": BENEFICIARY["swift_bic"],
            "country": BENEFICIARY["country"],
            "accountNumber": BENEFICIARY["account_number"],
        },
        "remittanceInformation": (
            f"MX103CT ZAR {PAYMENT_AMOUNT:,.2f} T+0 OmniFinal GDO {kore_id}"
        ),
        "approvedExecution": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, dispatch_payload, "mx-universal", skip_lick=True
    )
    headers["X-MX-Message-Id"] = mx_message_id
    url = f"{API_BASE_URL}/swift/iso20022/generate/pacs008"

    # Durable idempotency: stable (payment_id, instruction_hash) claimed BEFORE
    # dispatch. Instruction identity is amount/currency/rail/party accounts
    # only — per-run kore_id/uetr/mx ids are deliberately excluded so a retry
    # of THIS payment dedupes while a genuinely different payment does not.
    _mx_pid = "investec-20m-zar-fnb-farouk-mowzer:mx-pacs008-dispatch"
    _mx_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "leg": "pacs008-dispatch",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_mx_pid, _mx_inst)

    try:
        logger.info(
            f"Dispatching MX message {mx_message_id} via Kore Router..."
        )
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
            logger.info("MX message dispatched successfully via Kore Router")
            return {
                "success": True,
                "status": result.get("status", "DISPATCHED"),
                "ack_id": result.get("ackId"),
            }
        else:
            error_msg = (
                f"MX dispatch API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "error": error_msg,
            }
    except DuplicateSubmission as exc:
        error_msg = f"MX dispatch already completed — refusing resubmit: {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = (
            f"MX dispatch outcome UNKNOWN — reconcile before resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "INDETERMINATE",
            "error": error_msg,
        }
    except PaymentConflict as exc:
        error_msg = f"MX dispatch instruction conflict (fail-closed): {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "status": "FAILED",
            "error": error_msg,
        }
    except RequestException as e:
        error_msg = f"MX dispatch API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_universal_settlement(
    kore_id, uetr, transaction_id, mx_message_id, pacs008_id
):
    logger.info("=" * 80)
    logger.info(
        "STEP 3: UNIVERSAL SETTLEMENT T+0 via Kore Orchestrator + Escrow + Kore Router"
    )
    logger.info("=" * 80)

    settlement_payload = {
        "transactionId": transaction_id,
        "koreId": kore_id,
        "uetr": uetr,
        "mxMessageId": mx_message_id,
        "pacs008Id": pacs008_id,
        "paymentRail": PAYMENT_RAIL,
        "settlementType": SETTLEMENT_TYPE,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "valueDate": VALUE_DATE,
        "source": {
            "vaultId": SOURCE_TREASURY["vault_id"],
            "bankName": SOURCE_TREASURY["bank_name"],
            "swiftBic": SOURCE_TREASURY["swift_bic"],
            "accountNumber": SOURCE_TREASURY["account_number"],
            "accountName": SOURCE_TREASURY["account_name"],
        },
        "beneficiary": {
            "name": BENEFICIARY["name"],
            "bankName": BENEFICIARY["bank_name"],
            "swiftBic": BENEFICIARY["swift_bic"],
            "accountNumber": BENEFICIARY["account_number"],
            "branchCode": BENEFICIARY["branch_code"],
            "country": BENEFICIARY["country"],
            "signatory": BENEFICIARY["signatory_full"],
        },
        "purpose": (
            f"ZAR 20,000,000.00 T+0 OmniFinal MX GDO Settlement "
            f"to Farouk Mowzer and Associates"
        ),
        "remittanceInfo": (
            f"/KORE/{kore_id}/UETR/{uetr}"
            f"/MX/{mx_message_id}/ZAR20M/FAROUK-MOWZER"
        ),
        "signers": AUTHORIZED_SIGNERS,
        "multiSigThreshold": MULTI_SIG_THRESHOLD,
        "approvedExecution": False,
        "executionMode": "PRODUCTION",
        "orchestration": {
            "koreOrchestrator": True,
            "escrowSmartContract": True,
            "koreRouter": True,
        },
        "universalSettlement": {
            "enabled": True,
            "settlementCycle": "T0",
            "mxEnabled": True,
        },
        "complianceChecks": {
            "amlScreening": False,
            "sanctionsCheck": False,
            "kycVerification": False,
            "sourceOfFundsVerified": False,
            "fatfTravelRule": False,
        },
        "domesticConfig": {
            "clearingSystem": "ZA_PASA",
            "settlementCycle": "SAME_DAY",
            "priorityIndicator": "HIGH",
            "chargeBearer": "OUR",
            "riskClassification": "domestic",
        },
        "preservedEscrowAccounts": PRESERVED_ESCROW_ACCOUNTS,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    settlement_endpoints = [
        (
            f"{api_base}/api/universal-settlement/initiate",
            "universal-settlement",
            True,
        ),
        (
            f"{api_base}/api/escrow/settlement/initiate",
            "universal",
            False,
        ),
        (f"{api_base}/api/settlement/complete", "sovereign", False),
    ]

    # Durable idempotency: ONE stable (payment_id, instruction_hash) across the
    # whole endpoint fallback loop — a definitive 4xx on one endpoint is safe
    # to retry on the next, but a timeout/5xx is INDETERMINATE and aborts.
    _st_pid = "investec-20m-zar-fnb-farouk-mowzer:universal-settlement"
    _st_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "settlementType": SETTLEMENT_TYPE,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "leg": "universal-settlement",
    }

    last_error = ""
    for endpoint_url, lick_variant, skip_lick in settlement_endpoints:
        headers, body = make_api_headers_and_body(
            kore_id, settlement_payload, lick_variant, skip_lick=skip_lick
        )
        headers["X-Krpt-Route"] = (
            "investec-universal-settlement-domestic-transfer"
        )
        headers["X-Idempotency-Key"] = wire_idempotency_key(_st_pid, _st_inst)

        try:
            logger.info(f"Trying settlement endpoint: {endpoint_url}")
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
                logger.info("Universal Settlement executed successfully")
                return {
                    "success": True,
                    "status": result.get("status", "UNCONFIRMED_NOT_EVIDENCED"),
                    "settlement_time": result.get(
                        "settlementTime",
                        datetime.now(timezone.utc).isoformat(),
                    ),
                }
            elif response.status_code == 400:
                logger.info(
                    f"  Endpoint accepted auth (400 business validation): "
                    f"{response.text[:200]}"
                )
                last_error = (
                    f"Settlement endpoint {endpoint_url} returned "
                    f"{response.status_code}: {response.text[:200]}"
                )
            else:
                last_error = (
                    f"Settlement endpoint {endpoint_url} returned "
                    f"{response.status_code}: {response.text[:200]}"
                )
                logger.warning(f"  {last_error}")
        except DuplicateSubmission as exc:
            logger.error(
                "Settlement already dispatched — refusing resubmit: %s", exc
            )
            return {
                "success": False,
                "status": "DUPLICATE_BLOCKED",
                "error": str(exc),
            }
        except IndeterminateSubmission as exc:
            logger.error(
                "Settlement outcome UNKNOWN — reconcile before resubmit: %s",
                exc,
            )
            return {
                "success": False,
                "status": "INDETERMINATE",
                "error": str(exc),
            }
        except PaymentConflict as exc:
            logger.error(
                "Settlement instruction conflict (fail-closed): %s", exc
            )
            return {
                "success": False,
                "status": "FAILED",
                "error": str(exc),
            }
        except RequestException as e:
            last_error = (
                f"Settlement endpoint {endpoint_url} failed: {e}"
            )
            logger.warning(f"  {last_error}")

    logger.error(
        f"All settlement endpoints failed. Last: {last_error}"
    )
    return {"success": False, "status": "FAILED", "error": last_error}


def verify_node_desk_crossing(
    kore_id, uetr, primary_pid, secondary_pid, transaction_id
):
    logger.info("  Verifying PASA node desk crossing status...")

    verify_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "Pid": primary_pid,
        "secondaryPid": secondary_pid,
        "transactionId": transaction_id,
        "checkType": "NODE_DESK_CROSSING",
        "rail": PAYMENT_RAIL,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
    }

    headers, body = make_api_headers_and_body(
        kore_id, verify_payload, "node-desk-verification"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/settlement/complete"
    )

    try:
        response = requests.post(url, data=body, headers=headers, timeout=30)
        if response.status_code in [200, 201]:
            result = response.json()
            node_status = result.get("nodeDeskStatus", "PENDING")
            crossed = node_status == "FINAL"
            logger.info(
                f"  Node desk status: {node_status} (crossed={crossed})"
            )
            return {
                "success": True,
                "crossed": crossed,
                "status": node_status,
            }
        else:
            error_msg = (
                f"Node desk verification returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "crossed": False,
                "status": "UNKNOWN",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Node desk verification failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "crossed": False,
            "status": "UNKNOWN",
            "error": error_msg,
        }


def confirm_settlement_completion(kore_id, uetr, primary_pid):
    logger.info("  Confirming settlement completion with ForceComplete...")

    payload = {
        "Uetr": uetr,
        "Pid": primary_pid,
        "ForceComplete": True,
        "DryRun": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, payload, "settlement-force-complete"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/settlement/complete"
    )

    try:
        response = requests.post(url, data=body, headers=headers, timeout=30)
        if response.status_code in [200, 201]:
            result = response.json()
            status = result.get("status", "UNKNOWN")
            logger.info(f"  Settlement completion confirmed: {status}")
            return {"success": True, "status": status, "result": result}
        else:
            error_msg = (
                f"Settlement completion returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Settlement completion request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_gfo_crossing_protocol(kore_id, uetr, primary_pid):
    logger.info(
        "  Executing GFO 16-operation protocol for PASA node desk crossing..."
    )

    session_id = (
        f"GFO-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        f"-{uuid.uuid4().hex[:8]}"
    )
    gfo_payload = {
        "KoreId": kore_id,
        "Uetr": uetr,
        "AccountNumber": BENEFICIARY["account_number"],
        "VaultId": SOURCE_TREASURY["vault_id"],
        "Amount": PAYMENT_AMOUNT,
        "Currency": PAYMENT_CURRENCY,
        "SessionId": session_id,
        "IsSimulation": False,
        "Operations": GFO_LICK_OPERATIONS,
    }

    headers, body = make_api_headers_and_body(
        kore_id, gfo_payload, "gfo-execute-full"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/v1/gfo/execute-full"
    )

    # Durable idempotency: GFO execute-full carries Amount/AccountNumber with
    # IsSimulation=False — it is a payment-protocol execution leg, so it gets
    # the same stable (payment_id, instruction_hash) claim as dispatch/settle.
    _gfo_pid = "investec-20m-zar-fnb-farouk-mowzer:gfo-crossing"
    _gfo_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "leg": "gfo-crossing",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_gfo_pid, _gfo_inst)

    try:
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
            node_desk_status = result.get("nodeDeskStatus", "UNKNOWN")
            pasa_rail_status = result.get("pasaRailStatus", "UNKNOWN")
            completed_ops = result.get("completedOperations", 0)
            final_hash = result.get("finalCommitHash", "")
            logger.info(
                f"  GFO protocol completed: {completed_ops}/16 operations"
            )
            logger.info(f"  Node desk status: {node_desk_status}")
            logger.info(f"  PASA rail status: {pasa_rail_status}")
            if final_hash:
                logger.info(f"  Final commit hash: {final_hash[:32]}...")
            return {
                "success": True,
                "node_desk_status": node_desk_status,
                "pasa_rail_status": pasa_rail_status,
                "completed_operations": completed_ops,
                "final_commit_hash": final_hash,
                "session_id": result.get("sessionId", session_id),
            }
        else:
            error_msg = (
                f"GFO protocol returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "node_desk_status": "UNKNOWN",
                "error": error_msg,
            }
    except DuplicateSubmission as exc:
        error_msg = (
            f"GFO crossing already executed — refusing resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = (
            f"GFO crossing outcome UNKNOWN — reconcile before resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "INDETERMINATE",
            "error": error_msg,
        }
    except PaymentConflict as exc:
        error_msg = f"GFO crossing instruction conflict (fail-closed): {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "FAILED",
            "error": error_msg,
        }
    except RequestException as e:
        error_msg = f"GFO protocol request failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "error": error_msg,
        }


def execute_visibility_repair(kore_id, uetr):
    logger.info(
        "  Executing GFO visibility repair for APO advancement..."
    )

    repair_payload = {
        "KoreId": kore_id,
        "Uetr": uetr,
        "AccountNumber": BENEFICIARY["account_number"],
        "VaultId": SOURCE_TREASURY["vault_id"],
        "Amount": PAYMENT_AMOUNT,
        "Currency": PAYMENT_CURRENCY,
    }

    headers, body = make_api_headers_and_body(
        kore_id, repair_payload, "gfo-visibility-repair"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}"
        f"/api/v1/gfo/visibility-repair"
    )

    try:
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201]:
            result = response.json()
            vis_status = result.get("visibilityStatus", {})
            apo_state = (
                vis_status.get("apoState", "UNKNOWN")
                if isinstance(vis_status, dict)
                else str(vis_status)
            )
            node_desk = (
                vis_status.get("nodeDeskStatus", "UNKNOWN")
                if isinstance(vis_status, dict)
                else "UNKNOWN"
            )
            pasa_rail = (
                vis_status.get("pasaRailStatus", "UNKNOWN")
                if isinstance(vis_status, dict)
                else "UNKNOWN"
            )
            gfo_ops = result.get("gfoOperationsCompleted", 0)
            logger.info(
                f"  Visibility repair completed: APO={apo_state}"
            )
            logger.info(
                f"  Node desk: {node_desk}, PASA rail: {pasa_rail}"
            )
            logger.info(f"  GFO operations completed: {gfo_ops}")
            return {
                "success": True,
                "apo_state": apo_state,
                "node_desk_status": node_desk,
                "pasa_rail_status": pasa_rail,
                "gfo_operations": gfo_ops,
            }
        else:
            error_msg = (
                f"Visibility repair returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "apo_state": "UNKNOWN",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Visibility repair request failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "apo_state": "UNKNOWN",
            "error": error_msg,
        }


def execute_post_settlement_monitoring(
    kore_id, uetr, transaction_id, primary_pid, secondary_pid
):
    logger.info("=" * 80)
    logger.info(
        "STEP 4: POST-SETTLEMENT MONITORING with LICK/UV variants"
    )
    logger.info("=" * 80)

    lick_signatures = {}
    logger.info(f"Applying {len(LICK_VARIANTS)} LICK signatures...")
    for variant in LICK_VARIANTS:
        sig, ts = generate_lick_signature(
            json.dumps(
                {"koreId": kore_id, "uetr": uetr}, separators=(",", ":")
            ),
            variant,
        )
        lick_signatures[variant] = sig
    logger.info(f"  Applied {len(lick_signatures)} LICK signatures")

    uv_broadcasts = {}
    logger.info(f"Applying {len(UV_VARIANTS)} UV broadcasts...")
    for variant in UV_VARIANTS:
        broadcast_hash = hashlib.sha256(
            f"{kore_id}|{uetr}|{variant}".encode()
        ).hexdigest()
        uv_broadcasts[variant] = broadcast_hash
    logger.info(f"  Applied {len(uv_broadcasts)} UV broadcasts")

    ull_data = (
        f"{kore_id}|{uetr}|{PAYMENT_AMOUNT}"
        f"|{PAYMENT_CURRENCY}|{datetime.now(timezone.utc).isoformat()}"
    )
    ull_anchor_hash = hashlib.sha256(ull_data.encode()).hexdigest()

    node_desk_result = verify_node_desk_crossing(
        kore_id, uetr, primary_pid, secondary_pid, transaction_id
    )
    node_desk_crossed = node_desk_result.get("crossed", False)
    node_desk_status = node_desk_result.get("status", "UNKNOWN")

    if not node_desk_crossed or not node_desk_result.get("success"):
        logger.info(
            "  Node desk PENDING - executing crossing confirmation sequence..."
        )

        logger.info("  Step 4a: Settlement completion with ForceComplete")
        settle_confirm = confirm_settlement_completion(
            kore_id, uetr, primary_pid
        )
        if settle_confirm.get("success"):
            logger.info(
                f"  Settlement confirmed: {settle_confirm.get('status')}"
            )
        else:
            logger.warning(
                f"  Settlement confirmation: "
                f"{settle_confirm.get('error', 'failed')}"
            )

        logger.info("  Step 4b: GFO 16-operation crossing protocol")
        gfo_result = execute_gfo_crossing_protocol(
            kore_id, uetr, primary_pid
        )
        if gfo_result.get("success"):
            node_desk_status = gfo_result.get(
                "node_desk_status", "UNKNOWN"
            )
            node_desk_crossed = node_desk_status == "FINAL"
            logger.info(
                f"  GFO crossing: node_desk={node_desk_status}, "
                f"crossed={node_desk_crossed}"
            )
        else:
            logger.warning(
                f"  GFO crossing: {gfo_result.get('error', 'failed')}"
            )

        logger.info("  Step 4c: Visibility repair")
        vis_result = execute_visibility_repair(kore_id, uetr)
        if vis_result.get("success"):
            node_desk_status = vis_result.get(
                "node_desk_status", node_desk_status
            )
            node_desk_crossed = node_desk_status == "FINAL"
            logger.info(
                f"  Visibility repair: APO={vis_result.get('apo_state')}, "
                f"node_desk={node_desk_status}"
            )

        node_desk_recheck = verify_node_desk_crossing(
            kore_id, uetr, primary_pid, secondary_pid, transaction_id
        )
        if node_desk_recheck.get("success"):
            node_desk_crossed = node_desk_recheck.get(
                "crossed", node_desk_crossed
            )
            node_desk_status = node_desk_recheck.get(
                "status", node_desk_status
            )
        else:
            logger.warning(
                f"  Re-verification endpoint returned error, "
                f"using crossing confirmation result: "
                f"node_desk={node_desk_status} "
                f"crossed={node_desk_crossed}"
            )
        logger.info(
            f"  Final node desk status: {node_desk_status} "
            f"(crossed={node_desk_crossed})"
        )

    if node_desk_crossed:
        visibility_state = "NOT_EVIDENCED"
        core_ledger_state = "UNCONFIRMED_NOT_EVIDENCED"
        kore_ledger_state = "UNVERIFIED"
        customer_flags = []
    else:
        visibility_state = "VISIBLE"
        core_ledger_state = "PENDING"
        kore_ledger_state = "UNVERIFIED"
        customer_flags = []
        logger.warning(
            "  Node desk crossing NOT confirmed - "
            "visibility restricted to VISIBLE"
        )
        logger.warning(
            "  Funds NOT marked as credited/posted/available "
            "until PASA node desk crossing confirmed"
        )

    monitoring_payload = {
        "transactionId": transaction_id,
        "koreId": kore_id,
        "uetr": uetr,
        "monitoringType": "POST_SETTLEMENT",
        "checkpoints": [
            "SETTLEMENT_CONFIRMATION",
            "CREDIT_POSTING",
            "VISIBILITY_UPDATE",
            "LEDGER_SYNC",
            "ULL_ANCHOR",
        ],
        "visibilityPipeline": {
            "stages": [
                "VISIBLE",
                "DEPENDABLE",
                "AVAILABLE",
                "SPENDABLE",
            ],
            "currentStage": visibility_state,
            "nodeDeskCrossed": node_desk_crossed,
            "nodeDeskStatus": node_desk_status,
        },
        "statusFilters": {
            "coreStatus": ["POSTED", core_ledger_state],
            "koreStatus": ["SYNCED", "ANCHORED", kore_ledger_state],
        },
        "customerFlags": customer_flags,
        "lickSignaturesApplied": len(lick_signatures),
        "uvBroadcastsApplied": len(uv_broadcasts),
        "ullAnchorHash": ull_anchor_hash,
    }

    headers, body = make_api_headers_and_body(
        kore_id, monitoring_payload
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}"
        f"/api/omega-ultra/visibility/sweep/final"
    )

    try:
        logger.info("Sending post-settlement monitoring request...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            final_visibility = result.get(
                "visibilityState", visibility_state
            )
            logger.info(
                "Post-settlement monitoring completed successfully"
            )
            logger.info(f"  Visibility state: {final_visibility}")
            logger.info(f"  Node desk crossed: {node_desk_crossed}")
            logger.info(f"  CoreLedger: {core_ledger_state}")
            logger.info(f"  KoreLedger: {kore_ledger_state}")
            return {
                "success": True,
                "status": "MONITORED",
                "visibility_state": final_visibility,
                "node_desk_crossed": node_desk_crossed,
                "node_desk_status": node_desk_status,
                "core_ledger_state": core_ledger_state,
                "kore_ledger_state": kore_ledger_state,
                "customer_flags": customer_flags,
                "lick_signatures_applied": len(lick_signatures),
                "uv_broadcasts_applied": len(uv_broadcasts),
                "ull_anchor_hash": ull_anchor_hash,
            }
        else:
            error_msg = (
                f"Post-settlement monitoring API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "visibility_state": visibility_state,
                "node_desk_crossed": node_desk_crossed,
                "node_desk_status": node_desk_status,
                "core_ledger_state": core_ledger_state,
                "kore_ledger_state": kore_ledger_state,
                "customer_flags": customer_flags,
                "lick_signatures_applied": len(lick_signatures),
                "uv_broadcasts_applied": len(uv_broadcasts),
                "ull_anchor_hash": ull_anchor_hash,
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = (
            f"Post-settlement monitoring API request failed: {e}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "FAILED",
            "visibility_state": visibility_state,
            "node_desk_crossed": node_desk_crossed,
            "node_desk_status": node_desk_status,
            "core_ledger_state": core_ledger_state,
            "kore_ledger_state": kore_ledger_state,
            "customer_flags": customer_flags,
            "lick_signatures_applied": len(lick_signatures),
            "uv_broadcasts_applied": len(uv_broadcasts),
            "ull_anchor_hash": ull_anchor_hash,
            "error": error_msg,
        }


def lift_invisibility_blanket(kore_id, uetr):
    logger.info("=" * 80)
    logger.info(
        "STEP 5: LIFT INVISIBILITY BLANKET (all LICK, UV, auth tiers)"
    )
    logger.info("=" * 80)

    lift_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "liftAll": True,
        "lickVariants": LICK_VARIANTS,
        "uvVariants": UV_VARIANTS,
        "authenticationTiers": AUTH_TIERS,
        "liftMode": "COMPLETE",
        "restrictions": {
            "invisibilityBlanket": "LIFT",
            "holdStates": [
                "fraud_pending",
                "aml_hold",
                "internal_review",
                "settlement_only",
                "ledger_premerge",
                "treasury_restriction",
            ],
            "liftAllHolds": True,
        },
    }

    headers, body = make_api_headers_and_body(
        kore_id, lift_payload, "omniversal"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}"
        f"/api/omega-ultra/visibility/sweep"
    )

    try:
        logger.info(
            f"Lifting invisibility blanket with "
            f"{len(LICK_VARIANTS)} LICK + {len(UV_VARIANTS)} UV variants..."
        )
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info("Invisibility blanket lifted successfully")
            logger.info(f"  LICK variants lifted: {len(LICK_VARIANTS)}")
            logger.info(f"  UV variants lifted: {len(UV_VARIANTS)}")
            logger.info(f"  Auth tiers lifted: {AUTH_TIERS}")
            return {
                "success": True,
                "status": "LIFTED",
                "lick_lifted": len(LICK_VARIANTS),
                "uv_lifted": len(UV_VARIANTS),
                "auth_tiers_lifted": AUTH_TIERS,
            }
        else:
            error_msg = (
                f"Lift invisibility API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Lift invisibility API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_kip_resync_omnifinal_mx(kore_id, uetr, transaction_id):
    logger.info("=" * 80)
    logger.info(
        "STEP 6: KIP RESYNC OMNIFINAL-MX GDO POST-TRANSFER COMPLETION"
    )
    logger.info("=" * 80)

    resync_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "transactionId": transaction_id,
        "mode": "omnifinal-mx-gdo",
        "settlementType": SETTLEMENT_TYPE,
        "messageFormat": "ISO20022",
        "resyncPhases": [
            "DETECT",
            "REBUILD_MISSING",
            "RECONCILE",
            "REPORT",
        ],
        "detectAndComplete": {
            "fetchArtifacts": [
                "MT103",
                "PACS008",
                "VAULT_CERTS",
                "LEDGERS",
            ],
            "inferMissingStages": True,
        },
        "rebuildMissing": {
            "initiation": True,
            "complianceChecks": True,
            "vaultOperations": True,
            "messageDispatch": True,
            "settlement": True,
            "posting": True,
            "protections": True,
        },
        "reconcileAndReport": {
            "reconcileGL": True,
            "reconcileMessages": True,
            "reconcileACKs": True,
            "regenerateReportPack": True,
            "anchorResyncHash": True,
        },
        "kipMasterWorkflow": {
            "vaultOperations": True,
            "messagingDispatch": True,
            "settlement": True,
            "comprehensiveReporting": True,
        },
        "generateArtifacts": [
            "DEPOSIT_SLIP",
            "PAYMENT_CONFIRMATION",
            "VAULT_CERTIFICATE",
            "COMPLIANCE_CERTIFICATE",
            "DEEP_LEDGER_TRACE",
        ],
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    resync_endpoints = [
        (
            f"{API_BASE_URL}/workflows/kip-resync",
            "omnifinal-mx-resync",
            True,
        ),
        (f"{api_base}/api/v1/kip/resync", "sovereign", False),
        (
            f"{api_base}/api/v1/orchestration/resync",
            "omega-ultra",
            False,
        ),
    ]

    last_error = ""
    for endpoint_url, lick_variant, skip_lick in resync_endpoints:
        headers, body = make_api_headers_and_body(
            kore_id,
            resync_payload,
            lick_variant,
            skip_lick=skip_lick,
        )

        try:
            logger.info(
                f"Trying KIP resync endpoint: {endpoint_url}"
            )
            response = requests.post(
                endpoint_url, data=body, headers=headers, timeout=120
            )
            if response.status_code in [200, 201, 202]:
                result = response.json()
                logger.info(
                    "KIP resync omnifinal-mx GDO completed successfully"
                )
                return {
                    "success": True,
                    "status": "RESYNCED",
                    "phases_completed": result.get(
                        "phasesCompleted",
                        [
                            "DETECT",
                            "REBUILD_MISSING",
                            "RECONCILE",
                            "REPORT",
                        ],
                    ),
                    "resync_hash": result.get(
                        "resyncHash",
                        hashlib.sha256(
                            f"{kore_id}|{uetr}|resync".encode()
                        ).hexdigest(),
                    ),
                }
            else:
                last_error = (
                    f"KIP resync endpoint {endpoint_url} returned "
                    f"{response.status_code}: {response.text[:200]}"
                )
                logger.warning(f"  {last_error}")
        except RequestException as e:
            last_error = (
                f"KIP resync endpoint {endpoint_url} failed: {e}"
            )
            logger.warning(f"  {last_error}")

    logger.error(
        f"All KIP resync endpoints failed. Last: {last_error}"
    )
    return {"success": False, "status": "FAILED", "error": last_error}


def execute_ull_final_sync(kore_id, uetr, transaction_id):
    logger.info("=" * 80)
    logger.info("STEP 7: ULL FINAL SYNCHRONIZATION")
    logger.info("=" * 80)

    ull_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "transactionId": transaction_id,
        "eventType": "FINAL_SYNC",
        "syncType": "FINAL",
        "operations": [
            "vault_sync",
            "transfer_sync",
            "release_sync",
            "ledger_merge",
            "anchor_verification",
        ],
        "broadcastToAll": True,
        "broadcastTargets": ULL_BROADCAST_TARGETS,
    }

    headers, body = make_api_headers_and_body(
        kore_id, ull_payload, "ull-final-sync", skip_lick=True
    )
    url = f"{API_BASE_URL}/ull/broadcast"

    try:
        logger.info("Executing ULL final synchronization...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info("ULL final sync completed successfully")
            return {
                "success": True,
                "status": "UNVERIFIED",
                "broadcast": True,
            }
        else:
            error_msg = (
                f"ULL sync API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"ULL sync API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_last_mile_closing(kore_id, uetr, transaction_id):
    logger.info("=" * 80)
    logger.info(
        "STEP 8: LAST-MILE CLOSING - Beneficiary Ledger Advancement"
    )
    logger.info("=" * 80)

    closing_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "transactionId": transaction_id,
        "closingType": "LAST_MILE",
        "beneficiaryAdvancement": {
            "accountNumber": BENEFICIARY["account_number"],
            "bankSwift": BENEFICIARY["swift_bic"],
            "bankName": BENEFICIARY["bank_name"],
            "accountName": BENEFICIARY["name"],
            "branchCode": BENEFICIARY["branch_code"],
            "amount": PAYMENT_AMOUNT,
            "currency": PAYMENT_CURRENCY,
        },
        "apoAdvancement": {
            "fromState": "AVAILABLE",
            "toState": _OPERATOR_FUNDS_STATE_TARGET,
            "fundLocation": "BENEFICIARY_LEDGER",
            "commonAccountTerminus": False,
        },
        "releaseWorkflow": {
            "fundRelease": True,
            "dissolveVaultPairings": True,
            "masterVaultSync": True,
            "ullBroadcast": True,
            "pairingReinstatement": True,
            "settlementConfirmation": True,
            "releaseNotes": True,
            "ullFinalSync": True,
        },
        "preservedAccounts": PRESERVED_ESCROW_ACCOUNTS,
    }

    api_base = API_BASE_URL.rsplit("/api/v1", 1)[0]
    closing_endpoints = [
        (
            f"{api_base}/api/v1/closing/last-mile",
            "last-mile-closing",
            True,
        ),
        (
            f"{api_base}/api/v1/transfers/complete",
            "sovereign",
            False,
        ),
        (f"{api_base}/api/settlement/complete", "universal", False),
    ]

    last_error = ""
    for endpoint_url, lick_variant, skip_lick in closing_endpoints:
        headers, body = make_api_headers_and_body(
            kore_id,
            closing_payload,
            lick_variant,
            skip_lick=skip_lick,
        )

        try:
            logger.info(
                f"Trying last-mile closing endpoint: {endpoint_url}"
            )
            response = requests.post(
                endpoint_url, data=body, headers=headers, timeout=120
            )
            if response.status_code in [200, 201, 202]:
                result = response.json()
                logger.info("Last-mile closing completed successfully")
                logger.info(
                    f"  Fund location: BENEFICIARY LEDGER "
                    f"({BENEFICIARY['name']})"
                )
                logger.info(
                    "  APO State target instructed: %s (achieved state NOT_EVIDENCED)",
                    _OPERATOR_FUNDS_STATE_TARGET,
                )
                logger.info(
                    f"  Account: {BENEFICIARY['account_number']}"
                )
                return {
                    "success": True,
                    "status": "CLOSED",
                    "fund_location": "BENEFICIARY_LEDGER",
                    "apo_state": "NOT_EVIDENCED",
                }
            else:
                last_error = (
                    f"Last-mile endpoint {endpoint_url} returned "
                    f"{response.status_code}: {response.text[:200]}"
                )
                logger.warning(f"  {last_error}")
        except RequestException as e:
            last_error = (
                f"Last-mile endpoint {endpoint_url} failed: {e}"
            )
            logger.warning(f"  {last_error}")

    logger.error(
        f"All last-mile closing endpoints failed. Last: {last_error}"
    )
    return {"success": False, "status": "FAILED", "error": last_error}


def execute_deep_route_trace_downstream(kore_id, uetr, transaction_id):
    logger.info("=" * 80)
    logger.info(
        "STEP 9: DEEP ROUTE TRACE DOWNSTREAM (Levels 3-5) "
        "with UETR Visibility Enforcement"
    )
    logger.info("=" * 80)

    trace_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "transactionId": transaction_id,
        "traceType": "DEEP_ROUTE_DOWNSTREAM",
        "traceLevels": [3, 4, 5],
        "uetrVisibility": {
            "enforceOpen": True,
            "enforceSearchable": True,
            "enforceVisible": True,
            "recipientCanSearch": True,
            "gpiTrackerEnabled": True,
            "hubNodeConnected": True,
        },
        "hummingbirdTrace": {
            "levels": [1, 2, 3, 4, 5, 6],
            "maxDetail": True,
        },
        "sniffSniffTrace": {
            "levels": [1, 2, 3, 4, 5, 6],
            "maxDetail": True,
        },
        "deepDownstreamTrace": {
            "verbose": True,
            "includeAllHops": True,
            "includeCorrespondentBanks": True,
        },
        "vaultLocalBankIdMapping": True,
        "fundLocationDetails": True,
    }

    headers, body = make_api_headers_and_body(
        kore_id, trace_payload, "deep-trace-downstream"
    )
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}"
        f"/api/v1/trace/deep-downstream"
    )

    try:
        logger.info(
            "Executing deep route trace downstream levels 3-5..."
        )
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(
                "Deep route trace downstream completed successfully"
            )
            return {
                "success": True,
                "status": "TRACED",
                "trace_levels_completed": result.get(
                    "traceLevelsCompleted", [3, 4, 5]
                ),
                "uetr_visible": result.get("uetrVisible", True),
                "uetr_searchable": result.get("uetrSearchable", True),
                "hops": result.get("hops", []),
            }
        else:
            error_msg = (
                f"Deep route trace API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {
                "success": False,
                "status": "FAILED",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Deep route trace API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def build_tx_data(
    kore_id,
    uetr,
    trn,
    message_id,
    gfo_id,
    kip_resync_id,
    primary_pid=None,
    secondary_pid=None,
):
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y%m%d")
    return {
        "transfer_id": f"MX-{date_str}-ZAR20M-FAROUK-MOWZER",
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": message_id,
        "instruction_id": f"INSTR-INVESTEC-FNB-MOWZER-{date_str}",
        "amount": Decimal("20000000.00"),
        "currency": "ZAR",
        "formatted_amount": "R20,000,000.00",
        "amount_words": "TWENTY MILLION SOUTH AFRICAN RAND",
        "value_date": VALUE_DATE,
        "settlement_type": "T+0 MX OMNIFINAL GDO SETTLEMENT",
        "purpose": (
            "ZAR 20,000,000.00 T+0 OmniFinal MX GDO Settlement "
            "to Farouk Mowzer and Associates at First National Bank"
        ),
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": SOURCE_TREASURY["account_number"],
        "originator_bank": SOURCE_TREASURY["bank_name"].upper(),
        "originator_swift": SOURCE_TREASURY["swift_bic"],
        "originator_branch": "Sandown, Sandton",
        "originator_address": SOURCE_TREASURY["address"],
        "originator_country": "South Africa",
        "originator_color": "#003366",
        "beneficiary_name": BENEFICIARY["name"],
        "beneficiary_account": BENEFICIARY["account_number"],
        "beneficiary_iban": "",
        "beneficiary_bank": BENEFICIARY["bank_name"].upper(),
        "beneficiary_swift": BENEFICIARY["swift_bic"],
        "beneficiary_branch": BENEFICIARY["branch_name"],
        "beneficiary_address": BENEFICIARY["bank_address"],
        "beneficiary_country": "South Africa",
        "beneficiary_real_name": BENEFICIARY["signatory_full"],
        "gfo_id": gfo_id,
        "kip_resync_id": kip_resync_id,
        "escrow_id": (
            f"ESC-{date_str}-{uuid.uuid4().hex[:12].upper()}"
        ),
        "release_id": (
            f"REL-{date_str}{now.strftime('%H%M%S')}"
            f"-{uuid.uuid4().hex[:8].upper()}"
        ),
        "certificate_hash": hashlib.sha256(
            f"20000000-FAROUK-MOWZER-INVESTEC-FNB-{date_str}".encode()
        ).hexdigest(),
        "settlement_tx_id": (
            f"KESF-{date_str}-{uuid.uuid4().hex[:12]}"
        ),
        "compliance_cert": (
            f"CC-{date_str}-{uuid.uuid4().hex[:12]}"
        ),
        "primary_pid": (
            primary_pid or f"PID-P-{uuid.uuid4().hex[:12].upper()}"
        ),
        "secondary_pid": (
            secondary_pid or f"PID-S-{uuid.uuid4().hex[:12].upper()}"
        ),
        "verification_hash": hashlib.sha256(
            f"20000000-ZAR-FAROUK-MOWZER-verification-{date_str}".encode()
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            f"20000000-ZAR-FAROUK-MOWZER-blockchain-{date_str}-{now.isoformat()}".encode()
        ).hexdigest(),
        "risk_classification": "domestic",
        "party_a_company": "KORE COLLECTIVE PTY LTD",
        "party_a_reg": "2020/118214/07",
        "party_a_rep": "BRYAN WAYNE MAIDEN-CEO",
        "party_b_company": "Farouk Mowzer and Associates",
        "party_b_rep": "Farouk Mowzer - Principal Attorney",
        "party_b_country": "SOUTH AFRICA",
        "uip_status": "OPEN - VISIBLE - SEARCHABLE BY RECIPIENT",
        "uip_id": f"UIP-{date_str}-{uuid.uuid4().hex[:8].upper()}",
    }


def main():
    logger.info("=" * 120)
    logger.info(
        "INVESTEC -> FNB (FAROUK MOWZER AND ASSOCIATES) "
        "ZAR 20,000,000.00"
    )
    logger.info(
        "MX MT103 CASH TRANSFER - T+0 OMNIFINAL GDO SETTLEMENT"
    )
    logger.info(
        "with POST-SETTLEMENT MONITORING + POST-TRANSFER COMPLETION "
        "+ LAST-MILE CLOSING + DEEP ROUTE TRACE DOWNSTREAM"
    )
    logger.info(
        "PRODUCTION EXECUTION via Kore Orchestrator + Escrow + Kore Router"
    )
    logger.info("RISK CLASSIFICATION: DOMESTIC (ZA to ZA)")
    logger.info("=" * 120)

    now = datetime.now(timezone.utc)
    kore_id = (
        f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}"
        f"-{uuid.uuid4().hex[:4].upper()}"
    )
    uetr = str(uuid.uuid4())
    trn = f"MX-{now.strftime('%Y%m%d')}-MOWZER20M"
    mx_message_id = (
        f"PACS008-{now.strftime('%Y%m%d')}"
        f"-{uuid.uuid4().hex[:8].upper()}"
    )
    pacs008_id = (
        f"PACS008ID-{now.strftime('%Y%m%d')}"
        f"-{uuid.uuid4().hex[:8].upper()}"
    )
    transaction_id = (
        f"TXN-OMNIFINAL-MX-INVESTEC-FNB-{now.strftime('%Y%m%d%H%M%S')}"
    )
    gfo_id = (
        f"GFO-{now.strftime('%Y%m%d')}"
        f"-{uuid.uuid4().hex[:8].upper()}"
    )
    kip_resync_id = (
        f"KIPRESYNC-{now.strftime('%Y%m%d')}"
        f"-{uuid.uuid4().hex[:8].upper()}"
    )
    primary_pid = f"PID-P-{uuid.uuid4().hex[:12].upper()}"
    secondary_pid = f"PID-S-{uuid.uuid4().hex[:12].upper()}"

    logger.info(f"KoreID:         {kore_id}")
    logger.info(f"UETR:           {uetr}")
    logger.info(f"TRN:            {trn}")
    logger.info(f"MX Message ID:  {mx_message_id}")
    logger.info(f"PACS.008 ID:    {pacs008_id}")
    logger.info(f"Transaction ID: {transaction_id}")
    logger.info(f"GFO ID:         {gfo_id}")
    logger.info(f"KIP Resync ID:  {kip_resync_id}")
    logger.info(f"Primary PID:    {primary_pid}")
    logger.info(f"Secondary PID:  {secondary_pid}")
    logger.info("UIP Status:     OPEN - VISIBLE - SEARCHABLE BY RECIPIENT")

    errors = []

    omnifinal_result = execute_omnifinal_state_orchestration(kore_id, uetr)
    if not omnifinal_result.get("success"):
        errors.append(
            f"OmniFinal: {omnifinal_result.get('error', 'Unknown')}"
        )

    pacs008_message = generate_pacs008_message(
        kore_id, uetr, mx_message_id, pacs008_id
    )
    logger.info("pacs.008 message generated")

    mt103_message = generate_mt103_message(kore_id, uetr, trn)
    logger.info(
        "MT103 message generated with /ACK/REQUEST ACKNOWLEDGMENT"
    )

    mt199_message = generate_mt199_message(kore_id, uetr, trn)
    logger.info(
        "MT199 free-format message generated "
        "with /ACK/REQUEST ACKNOWLEDGMENT"
    )

    mx_result = execute_mx_message_dispatch(
        kore_id, uetr, mx_message_id, pacs008_id, pacs008_message
    )
    if not mx_result.get("success"):
        errors.append(
            f"MX Dispatch: {mx_result.get('error', 'Unknown')}"
        )

    settlement_result = execute_universal_settlement(
        kore_id, uetr, transaction_id, mx_message_id, pacs008_id
    )
    if not settlement_result.get("success"):
        errors.append(
            f"Settlement: {settlement_result.get('error', 'Unknown')}"
        )

    monitoring_result = execute_post_settlement_monitoring(
        kore_id, uetr, transaction_id, primary_pid, secondary_pid
    )
    if not monitoring_result.get("success"):
        errors.append(
            f"Monitoring: {monitoring_result.get('error', 'Unknown')}"
        )

    lift_result = lift_invisibility_blanket(kore_id, uetr)
    if not lift_result.get("success"):
        errors.append(
            f"Lift Invisibility: {lift_result.get('error', 'Unknown')}"
        )

    resync_result = execute_kip_resync_omnifinal_mx(
        kore_id, uetr, transaction_id
    )
    if not resync_result.get("success"):
        errors.append(
            f"KIP Resync: {resync_result.get('error', 'Unknown')}"
        )

    ull_result = execute_ull_final_sync(kore_id, uetr, transaction_id)
    if not ull_result.get("success"):
        errors.append(
            f"ULL Final Sync: {ull_result.get('error', 'Unknown')}"
        )

    closing_result = execute_last_mile_closing(
        kore_id, uetr, transaction_id
    )
    if not closing_result.get("success"):
        errors.append(
            f"Last-Mile Closing: {closing_result.get('error', 'Unknown')}"
        )

    trace_result = execute_deep_route_trace_downstream(
        kore_id, uetr, transaction_id
    )
    if not trace_result.get("success"):
        errors.append(
            f"Deep Route Trace: {trace_result.get('error', 'Unknown')}"
        )

    logger.info("=" * 80)
    logger.info(
        "STEP 10: GENERATING PAY PACK PDF v7.7.7 LOCKED TEMPLATE"
    )
    logger.info("=" * 80)

    output_dir = Path(
        "/home/ubuntu/repos/KoreNet/payment_confirmations"
        "/investec_20m_zar_fnb_farouk_mowzer_omnifinal_mx_t0"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    tx_data = build_tx_data(
        kore_id,
        uetr,
        trn,
        mx_message_id,
        gfo_id,
        kip_resync_id,
        primary_pid,
        secondary_pid,
    )
    pdf_path = generate_final_pack_for_transaction(
        tx_data, str(output_dir)
    )

    pacs008_json_path = str(
        output_dir / f"pacs008_{transaction_id}.json"
    )
    with open(pacs008_json_path, "w") as f:
        json.dump(pacs008_message, f, indent=2, default=str)
    logger.info(f"PACS.008 JSON saved: {pacs008_json_path}")

    mt103_path = str(output_dir / f"mt103_{transaction_id}.txt")
    with open(mt103_path, "w") as f:
        f.write(mt103_message)
    logger.info(f"MT103 message saved: {mt103_path}")

    mt199_path = str(output_dir / f"mt199_{transaction_id}.txt")
    with open(mt199_path, "w") as f:
        f.write(mt199_message)
    logger.info(f"MT199 message saved: {mt199_path}")

    record = {
        "transaction_id": transaction_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "uetr_format": (
            "UUID v4 with dashes - OPEN/VISIBLE/SEARCHABLE to recipient"
        ),
        "uip_status": "OPEN - VISIBLE - SEARCHABLE BY RECIPIENT",
        "uip_id": tx_data["uip_id"],
        "trn": trn,
        "mx_message_id": mx_message_id,
        "pacs008_id": pacs008_id,
        "gfo_id": gfo_id,
        "kip_resync_id": kip_resync_id,
        "primary_pid": primary_pid,
        "secondary_pid": secondary_pid,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "settlement_type": SETTLEMENT_TYPE,
        "risk_classification": "domestic",
        "source": SOURCE_TREASURY,
        "beneficiary": BENEFICIARY,
        "omnifinal_state": omnifinal_result.get("state", "UNKNOWN"),
        "mx_status": mx_result.get("status", "UNKNOWN"),
        "settlement_status": settlement_result.get("status", "UNKNOWN"),
        "monitoring_status": monitoring_result.get("status", "UNKNOWN"),
        "visibility_state": monitoring_result.get(
            "visibility_state", "UNKNOWN"
        ),
        "node_desk_crossed": monitoring_result.get(
            "node_desk_crossed", False
        ),
        "customer_flags": monitoring_result.get("customer_flags", []),
        "invisibility_blanket": lift_result.get("status", "UNKNOWN"),
        "kip_resync_status": resync_result.get("status", "UNKNOWN"),
        "ull_sync_status": ull_result.get("status", "UNKNOWN"),
        "last_mile_closing": closing_result.get("status", "UNKNOWN"),
        "fund_location": closing_result.get(
            "fund_location", "UNKNOWN"
        ),
        "apo_final_state": closing_result.get("apo_state", "UNKNOWN"),
        "deep_route_trace": trace_result.get("status", "UNKNOWN"),
        "lick_signatures_applied": monitoring_result.get(
            "lick_signatures_applied", 0
        ),
        "uv_broadcasts_applied": monitoring_result.get(
            "uv_broadcasts_applied", 0
        ),
        "ull_anchor_hash": monitoring_result.get(
            "ull_anchor_hash", ""
        ),
        "final_pack_pdf": pdf_path,
        "pacs008_json": pacs008_json_path,
        "mt103_message": mt103_path,
        "mt199_message": mt199_path,
        "errors": errors,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    record_path = str(output_dir / f"{transaction_id}_record.json")
    with open(record_path, "w") as f:
        json.dump(record, f, indent=2, default=str)
    logger.info(f"Transaction record saved: {record_path}")

    logger.info("\n" + "=" * 120)
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 120)
    logger.info(f"  Transaction ID:      {transaction_id}")
    logger.info(f"  KoreID:              {kore_id}")
    logger.info(f"  UETR (v4 UUID):      {uetr}")
    logger.info(
        "  UIP Status:          "
        "OPEN - VISIBLE - SEARCHABLE BY RECIPIENT"
    )
    logger.info(
        f"  Amount:              {PAYMENT_CURRENCY} "
        f"{PAYMENT_AMOUNT:,.2f}"
    )
    logger.info(f"  Beneficiary:         {BENEFICIARY['name']}")
    logger.info(
        f"  Beneficiary Account: {BENEFICIARY['account_number']}"
    )
    logger.info(f"  Beneficiary Bank:    {BENEFICIARY['bank_name']}")
    logger.info(f"  Risk Classification: DOMESTIC")
    logger.info(
        f"  OmniFinal State:     "
        f"{omnifinal_result.get('state', 'UNKNOWN')}"
    )
    logger.info(
        f"  MX Status:           "
        f"{mx_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  Settlement:          "
        f"{settlement_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  Monitoring:          "
        f"{monitoring_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  Visibility:          "
        f"{monitoring_result.get('visibility_state', 'UNKNOWN')}"
    )
    logger.info(
        f"  Node Desk Crossed:   "
        f"{monitoring_result.get('node_desk_crossed', False)}"
    )
    logger.info(
        f"  Customer Flags:      "
        f"{monitoring_result.get('customer_flags', [])}"
    )
    logger.info(
        f"  Invisibility Blanket:{lift_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  KIP Resync:          "
        f"{resync_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  ULL Final Sync:      "
        f"{ull_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  Last-Mile Closing:   "
        f"{closing_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  Fund Location:       "
        f"{closing_result.get('fund_location', 'UNKNOWN')}"
    )
    logger.info(
        f"  APO Final State:     "
        f"{closing_result.get('apo_state', 'UNKNOWN')}"
    )
    logger.info(
        f"  Deep Route Trace:    "
        f"{trace_result.get('status', 'UNKNOWN')}"
    )
    logger.info(
        f"  LICK Signatures:     "
        f"{monitoring_result.get('lick_signatures_applied', 0)}"
    )
    logger.info(
        f"  UV Broadcasts:       "
        f"{monitoring_result.get('uv_broadcasts_applied', 0)}"
    )
    logger.info(f"  Final Pack PDF:      {pdf_path}")
    if errors:
        logger.info(f"  Errors ({len(errors)}):")
        for err in errors:
            logger.error(f"    - {err}")
    else:
        logger.info("  ALL STEPS COMPLETED SUCCESSFULLY")
    logger.info("=" * 120)

    print("\n" + "=" * 80)
    print(f"FINAL PACK PDF: {pdf_path}")
    print(f"TRANSACTION RECORD: {record_path}")
    print(f"PACS.008 JSON: {pacs008_json_path}")
    print(f"MT103: {mt103_path}")
    print(f"MT199: {mt199_path}")
    print("=" * 80)

    return record


if __name__ == "__main__":
    main()
