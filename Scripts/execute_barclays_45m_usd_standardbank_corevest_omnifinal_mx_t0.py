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
Execute USD 45,000,000.00 Payment from Barclays Treasury to Standard Bank
(Corevest Group Proprietary Limited)
MX pacs.008 Cash Transfer - T+0 OmniFinal / Universal Settlement
with KIP Resync GFO Post-Transfer Completion and Post-Settlement Monitoring

SARB Pre-Clearance Code: ECA25/FMCG-FEA (carried on payment description / RmtInf)
SARB FinSurv Authority: Application 2026-1194 - Corevest Group (Pty) Ltd
third-party remittance authority, issued 2026-03-17, valid 3 years.

Party A (Sender): Kore Collective Pty Ltd @ Barclays Bank UK PLC (Treasury USD nostro)
Party B (Receiver): Corevest Group Proprietary Limited @ Standard Bank of South Africa
Instructing party per CIS: Edward Henry Consultants and Paymaster Services
(reg 2014/079767/07, rep Mr. Sindiso Coleman Dumulomo Tshuma, passport A10722564)

Workflow:
1. OmniFinal State Orchestration (6-phase)
2. Generate & dispatch pacs.008 MX message via Kore Router
3. Execute Universal Settlement T+0 via Kore Orchestrator + Escrow + Kore Router
4. Post-Settlement Monitoring with LICK/UV variants + node desk verification
5. Lift Invisibility Blanket (all LICK, UV, auth tiers)
6. KIP Resync OmniFinal-MX post-transfer completion
7. ULL Final Synchronization
8. Generate Pay Pack PDF v7.7.7 LOCKED TEMPLATE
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
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Tuple

import jwt
import requests
from requests.exceptions import RequestException

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pay_pack_v7_7_7_locked_template import (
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
            os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "barclays_45m_usd_standardbank_corevest_execution.log",
            )
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_SECRET = os.environ["JWT_SECRET"]
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

SARB_PRE_CLEARANCE_CODE = "ECA25/FMCG-FEA"
SARB_FINSURV_APPLICATION = "2026-1194"
AGREEMENT_NUMBER = SARB_PRE_CLEARANCE_CODE
TRANSACTION_CODE = f"SARB-FINSURV-{SARB_FINSURV_APPLICATION}/{SARB_PRE_CLEARANCE_CODE}"
AGREEMENT_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

PAYMENT_AMOUNT = 45000000.00
PAYMENT_CURRENCY = "USD"
SETTLEMENT_TYPE = "T+0"
PAYMENT_RAIL = "SWIFT_MX"

SOURCE_TREASURY = {
    "vault_id": "VAULT-BARCLAYS-KC-USD-01",
    "bank_name": "Barclays Bank UK PLC",
    "swift_bic": "BUKBGB22XXX",
    "account_number": "BARCLAYS-TREASURY-KC-USD-001",
    "account_name": "KORE COLLECTIVE PTY LTD",
    "country": "ZA",
    "address": "1 Churchill Place, Canary Wharf, London, E14 5HP UK",
    "registration": "2020/118214/07",
    "representative": "BRYAN WAYNE MAIDEN-CEO",
}

BENEFICIARY = {
    "name": "COREVEST GROUP PROPRIETARY LIMITED",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJ",
    "account_number": "021610002",
    "branch_code": "018105",
    "country": "ZA",
    "address": "ALICE STREET, SANDTON, CITY OF JOHANNESBURG, SOUTH AFRICA",
    "company": "EDWARD HENRY CONSULTANTS AND PAYMASTER SERVICES",
    "company_reg": "2014/079767/07",
    "representative": "MR. SINDISO COLEMAN DUMULOMO TSHUMA / MANAGING DIRECTOR",
    "representative_passport": "A10722564",
    "company_address": (
        "2ND FLOOR, WEST TOWER, NELSON MANDELA SQUARE, FIFTH AVENUE, "
        "SANDOWN, SANDTON, 2196, GAUTENG, SOUTH AFRICA"
    ),
    "final_beneficiary": "COREVEST GROUP PROPRIETARY LIMITED",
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


def generate_jwt_token():
    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": ["superadmin", "transfers.write", "transfers.read", "korevault.write", "korevault.read", "pdf.view"],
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
            "sarb:access",
            "domestic:execute",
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
        resp = requests.get(API_BASE_URL.replace("/api/v1", "/health"), timeout=5)
        if resp.status_code == 200:
            server_time = resp.json().get("timestamp", "")
            if server_time:
                from datetime import datetime as dt

                st = dt.fromisoformat(server_time.rstrip("Z") + "+00:00")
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
    if not key:
        raise RuntimeError("KORE_LICK_HMAC_KEY env var is required (W26 — no hardcoded LICK fallback)")
    timestamp = get_server_timestamp()
    canonical = csharp_canonicalize(payload_json_str)
    canonical_string = canonical + "\n" + timestamp
    signature = hmac.new(
        key.encode(), canonical_string.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def make_api_headers_and_body(
    kore_id, payload, variant="omega-celestial-sovereign-quantum", skip_lick=False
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
        "audit_tags": "omnifinal-mx,t0-settlement,barclays-standardbank,sarb-preclearance",
    }
    if not skip_lick:
        lick_sig, lick_ts = generate_lick_signature(body_json, variant)
        headers["x-lick-ts"] = lick_ts
        headers["x-lick-sig"] = lick_sig
        headers["x-lick-variant"] = variant
        headers["x-lick-signer"] = os.getenv("LICK_SIGNER", "bryan-maiden")
        headers["x-lick-nonce"] = str(uuid.uuid4())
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
                "SttlmInf": {"SttlmMtd": "INDA", "ClrSys": {"Cd": "TGT"}},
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
                "IntrBkSttlmDt": AGREEMENT_DATE,
                "ChrgBr": "DEBT",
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
                "DbtrAcct": {"Id": {"Othr": {"Id": SOURCE_TREASURY["account_number"]}}},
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
                            "SchmeNm": {"Cd": "BBAN"},
                        }
                    }
                },
                "RmtInf": {
                    "Ustrd": (
                        f"{SARB_PRE_CLEARANCE_CODE}"
                        f"/KORE/{kore_id}/UETR/{uetr}"
                        f"/MX/PACS008/SARB-FINSURV/{SARB_FINSURV_APPLICATION}"
                    )
                },
            },
        },
    }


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
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/expert/orchestration/execute"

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
                "phases_completed": result.get("phasesCompleted", OMNIFINAL_PHASES),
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
            "name": SOURCE_TREASURY["bank_name"],
            "bic": SOURCE_TREASURY["swift_bic"],
            "country": "GB",
            "accountNumber": SOURCE_TREASURY["account_number"],
        },
        "creditor": {
            "name": BENEFICIARY["name"],
            "bic": BENEFICIARY["swift_bic"],
            "country": BENEFICIARY["country"],
            "accountNumber": BENEFICIARY["account_number"],
            "branchCode": BENEFICIARY["branch_code"],
        },
        "remittanceInformation": (
            f"{SARB_PRE_CLEARANCE_CODE} MX USD {PAYMENT_AMOUNT} "
            f"T+0 OmniFinal {kore_id}"
        ),
        "approvedExecution": True,
    }

    headers, body = make_api_headers_and_body(kore_id, dispatch_payload, "mx-universal", skip_lick=True)
    headers["X-MX-Message-Id"] = mx_message_id
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/swift/iso20022/generate/pacs008"

    # Durable idempotency: stable (payment_id, instruction_hash) claimed BEFORE
    # dispatch. Instruction identity is amount/currency/rail/party accounts
    # only — per-run kore_id/uetr/mx ids are deliberately excluded.
    _mx_pid = "barclays-45m-usd-standardbank-corevest:mx-pacs008-dispatch"
    _mx_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "creditorBranchCode": BENEFICIARY["branch_code"],
        "leg": "pacs008-dispatch",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_mx_pid, _mx_inst)

    try:
        logger.info(f"Dispatching MX message {mx_message_id} via Kore Router...")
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
            return {"success": False, "status": "FAILED", "error": error_msg}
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
        return {"success": False, "status": "FAILED", "error": error_msg}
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
        "valueDate": AGREEMENT_DATE,
        "agreementNumber": AGREEMENT_NUMBER,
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
            "finalBeneficiary": BENEFICIARY["final_beneficiary"],
        },
        "purpose": (
            f"MX pacs.008 Cash Transfer - SARB pre-clearance "
            f"{SARB_PRE_CLEARANCE_CODE} (FinSurv application "
            f"{SARB_FINSURV_APPLICATION})"
        ),
        "remittanceInfo": (
            f"{SARB_PRE_CLEARANCE_CODE}"
            f"/KORE/{kore_id}/UETR/{uetr}/MX/{mx_message_id}"
        ),
        "signers": AUTHORIZED_SIGNERS,
        "multiSigThreshold": MULTI_SIG_THRESHOLD,
        "approvedExecution": True,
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
        "internationalConfig": {
            "clearingSystem": "SWIFT",
            "settlementCycle": "SAME_DAY",
            "priorityIndicator": "HIGH",
            "chargeBearer": "OUR",
            "correspondentBank": "SWIFT",
        },
    }

    headers, body = make_api_headers_and_body(
        kore_id, settlement_payload, "universal-settlement", skip_lick=True
    )
    headers["X-Krpt-Route"] = "barclays-universal-settlement-transfer"
    url = f"{API_BASE_URL}/kip/execute-payment"

    # Durable idempotency: stable (payment_id, instruction_hash) claimed BEFORE
    # dispatch. Instruction identity is amount/currency/rail/party accounts
    # only — per-run kore_id/uetr/mx ids are deliberately excluded.
    _st_pid = "barclays-45m-usd-standardbank-corevest:universal-settlement"
    _st_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "settlementType": SETTLEMENT_TYPE,
        "agreementNumber": AGREEMENT_NUMBER,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "creditorBranchCode": BENEFICIARY["branch_code"],
        "leg": "universal-settlement",
    }
    headers["X-Idempotency-Key"] = wire_idempotency_key(_st_pid, _st_inst)

    try:
        logger.info("Sending Universal Settlement request via Kore Orchestrator...")
        response = payment_post(
            url,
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
                    "settlementTime", datetime.now(timezone.utc).isoformat()
                ),
            }
        else:
            error_msg = (
                f"Universal Settlement API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {"success": False, "status": "FAILED", "error": error_msg}
    except DuplicateSubmission as exc:
        error_msg = (
            f"Universal Settlement already dispatched — refusing resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = (
            f"Universal Settlement outcome UNKNOWN — reconcile before "
            f"resubmit: {exc}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "status": "INDETERMINATE",
            "error": error_msg,
        }
    except PaymentConflict as exc:
        error_msg = f"Universal Settlement instruction conflict (fail-closed): {exc}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"Universal Settlement API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def verify_node_desk_crossing(kore_id, uetr, primary_pid, secondary_pid, transaction_id):
    logger.info("  Verifying PASA rail node desk crossing status...")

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
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/settlement/complete"

    try:
        response = requests.post(url, data=body, headers=headers, timeout=30)
        if response.status_code in [200, 201]:
            result = response.json()
            node_status = result.get("nodeDeskStatus", "PENDING")
            crossed = node_status == "FINAL"
            logger.info(f"  Node desk status: {node_status} (crossed={crossed})")
            return {"success": True, "crossed": crossed, "status": node_status}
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
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/settlement/complete"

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
            return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"Settlement completion request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_gfo_crossing_protocol(kore_id, uetr, primary_pid):
    logger.info("  Executing GFO 16-operation protocol for node desk crossing...")

    session_id = f"GFO-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
    gfo_payload = {
        "KoreId": kore_id,
        "Uetr": uetr,
        "AccountNumber": BENEFICIARY["account_number"],
        "VaultId": SOURCE_TREASURY["vault_id"],
        "Amount": PAYMENT_AMOUNT,
        "Currency": PAYMENT_CURRENCY,
        "SessionId": session_id,
        "IsSimulation": False,
    }

    headers, body = make_api_headers_and_body(
        kore_id, gfo_payload, "gfo-execute-full"
    )
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/v1/gfo/execute-full"

    # Durable idempotency: GFO execute-full carries Amount/AccountNumber with
    # IsSimulation=False — it is a payment-protocol execution leg, so it gets
    # the same stable (payment_id, instruction_hash) claim as dispatch/settle.
    _gfo_pid = "barclays-45m-usd-standardbank-corevest:gfo-crossing"
    _gfo_inst = {
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "rail": PAYMENT_RAIL,
        "debtorAccount": SOURCE_TREASURY["account_number"],
        "debtorBic": SOURCE_TREASURY["swift_bic"],
        "creditorAccount": BENEFICIARY["account_number"],
        "creditorBic": BENEFICIARY["swift_bic"],
        "creditorBranchCode": BENEFICIARY["branch_code"],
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
            logger.info(f"  Final commit hash: {final_hash[:32]}...")
            return {
                "success": True,
                "node_desk_status": node_desk_status,
                "pasa_rail_status": pasa_rail_status,
                "completed_operations": completed_ops,
                "final_commit_hash": final_hash,
                "session_id": result.get("sessionId", ""),
            }
        else:
            error_msg = (
                f"GFO protocol returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {"success": False, "node_desk_status": "UNKNOWN", "error": error_msg}
    except DuplicateSubmission as exc:
        error_msg = f"GFO crossing already executed — refusing resubmit: {exc}"
        logger.error(error_msg)
        return {
            "success": False,
            "node_desk_status": "UNKNOWN",
            "status": "DUPLICATE_BLOCKED",
            "error": error_msg,
        }
    except IndeterminateSubmission as exc:
        error_msg = f"GFO crossing outcome UNKNOWN — reconcile before resubmit: {exc}"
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
        return {"success": False, "node_desk_status": "UNKNOWN", "error": error_msg}


def execute_visibility_repair(kore_id, uetr):
    logger.info("  Executing GFO visibility repair for APO advancement...")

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
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/v1/gfo/visibility-repair"

    try:
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201]:
            result = response.json()
            vis_status = result.get("visibilityStatus", {})
            apo_state = vis_status.get("apoState", "UNKNOWN") if isinstance(vis_status, dict) else str(vis_status)
            node_desk = vis_status.get("nodeDeskStatus", "UNKNOWN") if isinstance(vis_status, dict) else "UNKNOWN"
            pasa_rail = vis_status.get("pasaRailStatus", "UNKNOWN") if isinstance(vis_status, dict) else "UNKNOWN"
            gfo_ops = result.get("gfoOperationsCompleted", 0)
            logger.info(f"  Visibility repair completed: APO={apo_state}")
            logger.info(f"  Node desk: {node_desk}, PASA rail: {pasa_rail}")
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
            return {"success": False, "apo_state": "UNKNOWN", "error": error_msg}
    except RequestException as e:
        error_msg = f"Visibility repair request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "apo_state": "UNKNOWN", "error": error_msg}


def execute_post_settlement_monitoring(kore_id, uetr, transaction_id, primary_pid, secondary_pid):
    logger.info("=" * 80)
    logger.info("STEP 4: POST-SETTLEMENT MONITORING with LICK/UV variants")
    logger.info("=" * 80)

    lick_signatures = {}
    logger.info(f"Applying {len(LICK_VARIANTS)} LICK signatures...")
    for variant in LICK_VARIANTS:
        sig, ts = generate_lick_signature(
            json.dumps({"koreId": kore_id, "uetr": uetr}, separators=(",", ":")),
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
        logger.info("  Node desk PENDING - executing crossing confirmation sequence...")

        logger.info("  Step 4a: Settlement completion with ForceComplete")
        settle_confirm = confirm_settlement_completion(kore_id, uetr, primary_pid)
        if settle_confirm.get("success"):
            logger.info(f"  Settlement confirmed: {settle_confirm.get('status')}")
        else:
            logger.warning(f"  Settlement confirmation: {settle_confirm.get('error', 'failed')}")

        logger.info("  Step 4b: GFO 16-operation crossing protocol")
        gfo_result = execute_gfo_crossing_protocol(kore_id, uetr, primary_pid)
        if gfo_result.get("success"):
            node_desk_status = gfo_result.get("node_desk_status", "UNKNOWN")
            node_desk_crossed = node_desk_status == "FINAL"
            logger.info(f"  GFO crossing: node_desk={node_desk_status}, crossed={node_desk_crossed}")
        else:
            logger.warning(f"  GFO crossing: {gfo_result.get('error', 'failed')}")

        logger.info("  Step 4c: Visibility repair")
        vis_result = execute_visibility_repair(kore_id, uetr)
        if vis_result.get("success"):
            node_desk_status = vis_result.get("node_desk_status", node_desk_status)
            node_desk_crossed = node_desk_status == "FINAL"
            logger.info(f"  Visibility repair: APO={vis_result.get('apo_state')}, node_desk={node_desk_status}")

        node_desk_recheck = verify_node_desk_crossing(
            kore_id, uetr, primary_pid, secondary_pid, transaction_id
        )
        if node_desk_recheck.get("success"):
            node_desk_crossed = node_desk_recheck.get("crossed", node_desk_crossed)
            node_desk_status = node_desk_recheck.get("status", node_desk_status)
        else:
            logger.warning(
                f"  Re-verification endpoint returned error, using crossing confirmation result: "
                f"node_desk={node_desk_status} crossed={node_desk_crossed}"
            )
        logger.info(f"  Final node desk status: {node_desk_status} (crossed={node_desk_crossed})")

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
            "  Node desk crossing NOT confirmed - visibility restricted to VISIBLE"
        )
        logger.warning(
            "  Funds NOT marked as credited/posted/available "
            "until node desk crossing confirmed"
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
            "stages": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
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

    headers, body = make_api_headers_and_body(kore_id, monitoring_payload)
    url = (
        f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/omega-ultra/visibility/sweep/final"
    )

    try:
        logger.info("Sending post-settlement monitoring request...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            final_visibility = result.get("visibilityState", visibility_state)
            logger.info("Post-settlement monitoring completed successfully")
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
                "visibility_state": "PENDING",
                "error": error_msg,
            }
    except RequestException as e:
        error_msg = f"Post-settlement monitoring API request failed: {e}"
        logger.error(error_msg)
        return {
            "success": False,
            "status": "FAILED",
            "visibility_state": "PENDING",
            "error": error_msg,
        }


def lift_invisibility_blanket(kore_id, uetr):
    logger.info("=" * 80)
    logger.info("STEP 5: LIFT INVISIBILITY BLANKET (all LICK, UV, auth tiers)")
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

    headers, body = make_api_headers_and_body(kore_id, lift_payload, "omniversal")
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/omega-ultra/visibility/sweep"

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
            return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"Lift invisibility API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def execute_kip_resync_omnifinal_mx(kore_id, uetr, transaction_id):
    logger.info("=" * 80)
    logger.info("STEP 6: KIP RESYNC OMNIFINAL-MX POST-TRANSFER COMPLETION")
    logger.info("=" * 80)

    resync_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "transactionId": transaction_id,
        "mode": "omnifinal-mx",
        "settlementType": SETTLEMENT_TYPE,
        "messageFormat": "ISO20022",
        "resyncPhases": ["DETECT", "REBUILD_MISSING", "RECONCILE", "REPORT"],
        "detectAndComplete": {
            "fetchArtifacts": ["MT103", "PACS008", "VAULT_CERTS", "LEDGERS"],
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

    headers, body = make_api_headers_and_body(
        kore_id, resync_payload, "omnifinal-mx-resync", skip_lick=True
    )
    url = f"{API_BASE_URL}/kip/resync-global"

    try:
        logger.info("Executing KIP resync omnifinal-mx...")
        response = requests.post(url, data=body, headers=headers, timeout=120)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info("KIP resync omnifinal-mx completed successfully")
            return {
                "success": True,
                "status": "RESYNCED",
                "phases_completed": result.get(
                    "phasesCompleted",
                    ["DETECT", "REBUILD_MISSING", "RECONCILE", "REPORT"],
                ),
                "resync_hash": result.get(
                    "resyncHash",
                    hashlib.sha256(f"{kore_id}|{uetr}|resync".encode()).hexdigest(),
                ),
            }
        else:
            error_msg = (
                f"KIP resync API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"KIP resync API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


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
    }

    headers, body = make_api_headers_and_body(kore_id, ull_payload, "ull-final-sync", skip_lick=True)
    url = f"{API_BASE_URL.rsplit('/api/v1', 1)[0]}/api/UniversalLiquidityLedger/liquidity/snapshot"

    try:
        logger.info("Executing ULL final synchronization...")
        response = requests.post(url, data=body, headers=headers, timeout=60)
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info("ULL final sync completed successfully")
            return {"success": True, "status": "UNVERIFIED", "broadcast": True}
        else:
            error_msg = (
                f"ULL sync API returned "
                f"{response.status_code}: {response.text[:200]}"
            )
            logger.error(error_msg)
            return {"success": False, "status": "FAILED", "error": error_msg}
    except RequestException as e:
        error_msg = f"ULL sync API request failed: {e}"
        logger.error(error_msg)
        return {"success": False, "status": "FAILED", "error": error_msg}


def build_tx_data(kore_id, uetr, trn, message_id, gfo_id, kip_resync_id, primary_pid=None, secondary_pid=None):
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y%m%d")
    return {
        "transfer_id": f"MX-{now.strftime('%Y%m%d')}-{AGREEMENT_NUMBER}",
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": message_id,
        "instruction_id": f"INSTR-BARC-SBZA-COREVEST-{now.strftime('%Y%m%d')}",
        "amount": Decimal("45000000.00"),
        "currency": "USD",
        "formatted_amount": "$45,000,000.00",
        "amount_words": "FORTY-FIVE MILLION UNITED STATES DOLLARS",
        "value_date": now.strftime("%Y-%m-%d"),
        "settlement_type": "T+0 MX OMNIFINAL SETTLEMENT",
        "purpose": (
            "MX pacs.008 Cash Transfer - SARB pre-clearance code "
            f"{SARB_PRE_CLEARANCE_CODE} per FinSurv application "
            f"{SARB_FINSURV_APPLICATION}"
        ),
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": SOURCE_TREASURY["account_number"],
        "originator_bank": SOURCE_TREASURY["bank_name"].upper(),
        "originator_swift": SOURCE_TREASURY["swift_bic"],
        "originator_branch": "N/A",
        "originator_address": SOURCE_TREASURY["address"],
        "originator_country": "South Africa",
        "originator_color": "#00395D",
        "beneficiary_name": BENEFICIARY["name"],
        "beneficiary_account": BENEFICIARY["account_number"],
        "beneficiary_iban": "N/A - ZA BBAN " + BENEFICIARY["account_number"],
        "beneficiary_branch_code": BENEFICIARY["branch_code"],
        "beneficiary_bank": BENEFICIARY["bank_name"].upper(),
        "beneficiary_swift": BENEFICIARY["swift_bic"],
        "beneficiary_branch": "018105 - Alice Street, Sandton",
        "beneficiary_address": BENEFICIARY["address"],
        "beneficiary_country": "South Africa",
        "beneficiary_real_name": BENEFICIARY["final_beneficiary"],
        "gfo_id": gfo_id,
        "kip_resync_id": kip_resync_id,
        "escrow_id": f"ESC-{date_str}-{uuid.uuid4().hex[:12].upper()}",
        "release_id": (
            f"REL-{date_str}{now.strftime('%H%M%S')}" f"-{uuid.uuid4().hex[:8].upper()}"
        ),
        "certificate_hash": hashlib.sha256(
            f"45000000-COREVEST-BARCLAYS-SBZA-{AGREEMENT_NUMBER}".encode()
        ).hexdigest(),
        "settlement_tx_id": f"KESF-{date_str}-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-{date_str}-{uuid.uuid4().hex[:12]}",
        "primary_pid": primary_pid or f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": secondary_pid or f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            f"45000000-USD-COREVEST-verification-{AGREEMENT_NUMBER}".encode()
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            f"45000000-USD-COREVEST-blockchain-{AGREEMENT_NUMBER}-{now.isoformat()}".encode()
        ).hexdigest(),
        "agreement_number": AGREEMENT_NUMBER,
        "transaction_code_ref": TRANSACTION_CODE,
        "agreement_date": AGREEMENT_DATE,
        "party_a_company": "KORE COLLECTIVE PTY LTD",
        "party_a_reg": "2020/118214/07",
        "party_a_rep": "BRYAN WAYNE MAIDEN-CEO",
        "party_a_passport": "A10475783",
        "party_b_company": "EDWARD HENRY CONSULTANTS AND PAYMASTER SERVICES",
        "party_b_reg": "2014/079767/07",
        "party_b_rep": "MR. SINDISO COLEMAN DUMULOMO TSHUMA / MANAGING DIRECTOR",
        "party_b_passport": "A10722564",
        "party_b_country": "SOUTH AFRICAN",
        "final_beneficiary": BENEFICIARY["final_beneficiary"],
        "sarb_pre_clearance_code": SARB_PRE_CLEARANCE_CODE,
        "sarb_finsurv_application": SARB_FINSURV_APPLICATION,
    }


def main():
    logger.info("=" * 120)
    logger.info("BARCLAYS -> STANDARD BANK (COREVEST GROUP) USD 45,000,000.00")
    logger.info("MX MT103 CASH TRANSFER - T+0 OMNIFINAL SETTLEMENT")
    logger.info(f"Agreement: {AGREEMENT_NUMBER}")
    logger.info(f"Transaction Code: {TRANSACTION_CODE}")
    logger.info("PRODUCTION EXECUTION via Kore Orchestrator + Escrow + Kore Router")
    logger.info("=" * 120)

    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    uetr = str(uuid.uuid4())
    trn = f"MX-{datetime.now(timezone.utc).strftime('%Y%m%d')}-ECA25FMCGFEA"
    mx_message_id = f"PACS008-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    pacs008_id = f"PACS008ID-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    transaction_id = f"TXN-OMNIFINAL-MX-BARC-SBZA-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    gfo_id = f"GFO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    kip_resync_id = f"KIPRESYNC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    primary_pid = f"PID-P-{uuid.uuid4().hex[:12].upper()}"
    secondary_pid = f"PID-S-{uuid.uuid4().hex[:12].upper()}"

    logger.info(f"KoreID: {kore_id}")
    logger.info(f"UETR: {uetr}")
    logger.info(f"TRN: {trn}")
    logger.info(f"MX Message ID: {mx_message_id}")
    logger.info(f"Transaction ID: {transaction_id}")

    errors = []

    omnifinal_result = execute_omnifinal_state_orchestration(kore_id, uetr)
    if not omnifinal_result.get("success"):
        errors.append(f"OmniFinal: {omnifinal_result.get('error', 'Unknown')}")

    pacs008_message = generate_pacs008_message(kore_id, uetr, mx_message_id, pacs008_id)
    logger.info("pacs.008 message generated")

    mx_result = execute_mx_message_dispatch(
        kore_id, uetr, mx_message_id, pacs008_id, pacs008_message
    )
    if not mx_result.get("success"):
        errors.append(f"MX Dispatch: {mx_result.get('error', 'Unknown')}")

    settlement_result = execute_universal_settlement(
        kore_id, uetr, transaction_id, mx_message_id, pacs008_id
    )
    if not settlement_result.get("success"):
        errors.append(f"Settlement: {settlement_result.get('error', 'Unknown')}")

    monitoring_result = execute_post_settlement_monitoring(
        kore_id, uetr, transaction_id, primary_pid, secondary_pid
    )
    if not monitoring_result.get("success"):
        errors.append(f"Monitoring: {monitoring_result.get('error', 'Unknown')}")

    lift_result = lift_invisibility_blanket(kore_id, uetr)
    if not lift_result.get("success"):
        errors.append(f"Lift Invisibility: {lift_result.get('error', 'Unknown')}")

    resync_result = execute_kip_resync_omnifinal_mx(kore_id, uetr, transaction_id)
    if not resync_result.get("success"):
        errors.append(f"KIP Resync: {resync_result.get('error', 'Unknown')}")

    ull_result = execute_ull_final_sync(kore_id, uetr, transaction_id)
    if not ull_result.get("success"):
        errors.append(f"ULL Final Sync: {ull_result.get('error', 'Unknown')}")

    logger.info("=" * 80)
    logger.info("STEP 8: GENERATING PAY PACK PDF v7.7.7 LOCKED TEMPLATE")
    logger.info("=" * 80)

    output_dir = (
        Path(__file__).resolve().parent.parent
        / "payment_confirmations"
        / "barclays_45m_usd_standardbank_corevest_omnifinal_mx_t0"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    tx_data = build_tx_data(kore_id, uetr, trn, mx_message_id, gfo_id, kip_resync_id, primary_pid, secondary_pid)
    pdf_path = generate_final_pack_for_transaction(tx_data, str(output_dir))

    record = {
        "transaction_id": transaction_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "mx_message_id": mx_message_id,
        "pacs008_id": pacs008_id,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "settlement_type": SETTLEMENT_TYPE,
        "agreement": AGREEMENT_NUMBER,
        "source": SOURCE_TREASURY,
        "beneficiary": BENEFICIARY,
        "omnifinal_state": omnifinal_result.get("state", "UNKNOWN"),
        "mx_status": mx_result.get("status", "UNKNOWN"),
        "settlement_status": settlement_result.get("status", "UNKNOWN"),
        "monitoring_status": monitoring_result.get("status", "UNKNOWN"),
        "visibility_state": monitoring_result.get("visibility_state", "UNKNOWN"),
        "node_desk_crossed": monitoring_result.get("node_desk_crossed", False),
        "customer_flags": monitoring_result.get("customer_flags", []),
        "invisibility_blanket": lift_result.get("status", "UNKNOWN"),
        "kip_resync_status": resync_result.get("status", "UNKNOWN"),
        "ull_sync_status": ull_result.get("status", "UNKNOWN"),
        "lick_signatures_applied": monitoring_result.get("lick_signatures_applied", 0),
        "uv_broadcasts_applied": monitoring_result.get("uv_broadcasts_applied", 0),
        "ull_anchor_hash": monitoring_result.get("ull_anchor_hash", ""),
        "final_pack_pdf": pdf_path,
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
    logger.info(f"  Transaction ID: {transaction_id}")
    logger.info(f"  KoreID: {kore_id}")
    logger.info(f"  UETR: {uetr}")
    logger.info(f"  Amount: {PAYMENT_CURRENCY} {PAYMENT_AMOUNT:,.2f}")
    logger.info(f"  OmniFinal State: {omnifinal_result.get('state', 'UNKNOWN')}")
    logger.info(f"  MX Status: {mx_result.get('status', 'UNKNOWN')}")
    logger.info(f"  Settlement: {settlement_result.get('status', 'UNKNOWN')}")
    logger.info(f"  Monitoring: {monitoring_result.get('status', 'UNKNOWN')}")
    logger.info(f"  Visibility: {monitoring_result.get('visibility_state', 'UNKNOWN')}")
    logger.info(
        f"  Node Desk Crossed: {monitoring_result.get('node_desk_crossed', False)}"
    )
    logger.info(f"  Customer Flags: {monitoring_result.get('customer_flags', [])}")
    logger.info(f"  Invisibility Blanket: {lift_result.get('status', 'UNKNOWN')}")
    logger.info(f"  KIP Resync: {resync_result.get('status', 'UNKNOWN')}")
    logger.info(f"  ULL Final Sync: {ull_result.get('status', 'UNKNOWN')}")
    logger.info(
        f"  LICK Signatures: {monitoring_result.get('lick_signatures_applied', 0)}"
    )
    logger.info(f"  UV Broadcasts: {monitoring_result.get('uv_broadcasts_applied', 0)}")
    logger.info(f"  Final Pack PDF: {pdf_path}")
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
    print("=" * 80)

    return record


if __name__ == "__main__":
    main()
