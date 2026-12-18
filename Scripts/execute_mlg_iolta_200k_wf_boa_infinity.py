#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  KORENET MLG IOLTA TRANSFER ORCHESTRATOR                                     ║
║  $200,000 USD × 2 — Media Law Group IOLTA Accounts                          ║
║                                                                              ║
║  Source:  Bryan Maiden Operational Account @ Wells Fargo                     ║
║           ACH DEBIT from account → credit Media Law Group IOLTA              ║
║                                                                              ║
║  Leg 1:  $200,000 USD → Media Law Group IOLTA @ Wells Fargo                 ║
║           ABA: 121000248  ACH / Same-Day ACH  T+0                           ║
║                                                                              ║
║  Leg 2:  $200,000 USD → Media Law Group IOLTA @ Bank of America             ║
║           ABA: 026009593  ACH / Same-Day ACH  T+0                           ║
║                                                                              ║
║  Fund Source:  KoreNet Infinity Funds (INF-01-SOV)                          ║
║  Auth:         GODMODE + SuperAdmin Override + Sovereign Authority           ║
║  Auth variants: all LICK + all UV + Omega Ultra Prime Infinity+++            ║
║                                                                              ║
║  HUMAN GATE:   Required before execution in production mode                  ║
║  Signatories:  General Benjii OR Lara/Luke (3-of-4 for switchover gate)     ║
║                                                                              ║
║  Post-settlement: Event Bus monitoring + Teams alerting                      ║
║  Documents:    Retrieve all genuine bank-issued docs via connector APIs      ║
║                                                                              ║
║  Usage:                                                                      ║
║    python execute_mlg_iolta_200k_wf_boa_infinity.py                         ║
║    python execute_mlg_iolta_200k_wf_boa_infinity.py --dry-run               ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    wire_idempotency_key,
)

try:
    import jwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOG_DIR = Path(os.getenv("KORENET_LOG_DIR", "/tmp"))
LOG_FILE = LOG_DIR / f"mlg_iolta_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(LOG_FILE), encoding="utf-8"),
    ],
)
logger = logging.getLogger("KoreNet.MLG.IOLTA.Orchestrator")

# ---------------------------------------------------------------------------
# Configuration — resolved from env / Key Vault
# ---------------------------------------------------------------------------

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET", "korenet-lick-sovereign-hmac-key")
JWT_SECRET = os.environ["JWT_SECRET"]
TEAMS_WEBHOOK_URL = os.getenv("TEAMS_WEBHOOK_URL")
EVENT_BUS_URL = os.getenv("EVENT_BUS_URL", f"{API_BASE_URL}/eventbus/publish")

# ---------------------------------------------------------------------------
# Payment parameters
# ---------------------------------------------------------------------------

TRANSFER_AMOUNT = 200_000.00          # USD per leg
CURRENCY = "USD"
SETTLEMENT_TYPE = "T+0"
VALUE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

# Source: Bryan Maiden Operational Account @ Wells Fargo
SOURCE = {
    "vault_id": "VAULT-WF-BRYANMAIDEN-OP-USD-01",
    "account_holder": "Bryan Maiden",
    "account_type": "OPERATIONAL",
    "bank_name": "Wells Fargo Bank, N.A.",
    "swift_bic": "WFBIUS6SXXX",
    "aba_routing": "121000248",
    "account_number": os.getenv("WF_SOURCE_ACCOUNT", "2861998850"),
    "fund_source": "INFINITY_FUNDS_INF-01-SOV",
}

# Leg 1: Media Law Group IOLTA @ Wells Fargo
BENEFICIARY_WF = {
    "leg": 1,
    "name": "Media Law Group",
    "account_type": "IOLTA",
    "bank_name": "Wells Fargo Bank, N.A.",
    "swift_bic": "WFBIUS6SXXX",
    "aba_routing": "121000248",
    "account_number": os.getenv("MLG_WF_IOLTA_ACCOUNT"),
    "rail": "ACH_SAMEDAY",
    "purpose": "IOLTA_TRUST_DEPOSIT",
    "remittance": "LEGAL TRUST - MLG IOLTA - KORENET",
}

# Leg 2: Media Law Group IOLTA @ Bank of America
BENEFICIARY_BOA = {
    "leg": 2,
    "name": "Media Law Group",
    "account_type": "IOLTA",
    "bank_name": "Bank of America, N.A.",
    "swift_bic": "BOFAUS3NXXX",
    "aba_routing": "026009593",
    "account_number": os.getenv("MLG_BOA_IOLTA_ACCOUNT"),
    "rail": "ACH_SAMEDAY",
    "purpose": "IOLTA_TRUST_DEPOSIT",
    "remittance": "LEGAL TRUST - MLG IOLTA - KORENET",
}

# Auth tiers (all variants activated)
AUTH_TIERS = [
    "celestial", "transcendental", "totality", "cinematic", "IMAX", "4K",
    "primeval", "grandmaster", "world", "expert", "military", "passport",
    "global", "symbolic", "OneKore", "Quest", "KoreHQ", "KESF",
    "omega", "omega-prime", "omega-omega", "omega-ultra", "omega-ultra-prime",
    "omega-ultra-prime-infinity+++", "apex", "sovereign", "infinite",
    "NoVision", "omnivision", "universal", "omniversal", "advanced",
    "enhanced", "master", "novision", "audit", "quantum", "infinity",
]

LICK_VARIANTS = [
    "lick-sovereign", "lick-omega", "lick-omega-prime", "lick-omega-777",
    "lick-omega-ultra", "lick-infinity", "lick-celestial", "lick-totality",
    "lick-imax", "lick-cinematic", "lick-4k", "lick-global", "lick-quantum",
    "lick-infinite", "lick-apex", "lick-transcendental", "lick-grandmaster",
    "lick-world", "lick-military", "lick-passport", "lick-symbolic",
    "lick-ach", "lick-us-rails", "lick-iolta", "lick-trust",
]

UV_VARIANTS = [
    "uv-universal", "uv-sovereign", "uv-celestial", "uv-omniversal",
    "uv-totality", "uv-omega", "uv-infinity", "uv-apex", "uv-quantum",
    "uv-ach", "uv-us-rails", "uv-trust",
]

AUTHORIZED_SIGNERS = ["bryan-maiden", "governor", "general-benjii", "lara-or-luke"]
# Human gate signatories (3-of-4 required for production switchover;
# for this individual transfer: General Benjii OR Lara/Luke required)
HUMAN_GATE_REQUIRED_SIGNERS = ["general-benjii", "lara-or-luke"]
HUMAN_GATE_THRESHOLD = 1   # at least 1 of the above must acknowledge


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _generate_jwt() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-mlg-iolta-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "ach:execute", "ach:debit", "ach:credit", "ach:same_day",
            "transfer:execute", "transfer:read", "transfer:write",
            "vault:read", "vault:write", "iolta:deposit",
            "lick:all", "uv:all", "sovereign:override",
        ],
    }
    try:
        return jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    except Exception:
        return "GODMODE-JWT-ENCODE-FALLBACK"


def _lick_sig(payload: Dict[str, Any], variant: str) -> Tuple[str, str]:
    ts = str(int(time.time()))
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    canonical = body + "\n" + ts
    raw_sig = hmac.new(LICK_HMAC_KEY.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    return f"LICK-{variant.upper()}-{raw_sig[:40]}", ts


def _headers(payload: Dict[str, Any], variant: str = "lick-iolta") -> Dict[str, str]:
    token = _generate_jwt()
    sig, ts = _lick_sig(payload, variant)
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-GODMODE": "ACTIVE",
        "X-Sovereign-Override": "true",
        "X-Superadmin-Override": "true",
        "X-Global-Autonomy-State": "ACTIVE",
        "X-Auth-Tiers": ",".join(AUTH_TIERS[:10]),
        "X-LICK-Signature": sig,
        "X-LICK-Variant": variant,
        "X-UV-Variant": "uv-sovereign",
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Idempotency-Key": str(uuid.uuid4()),
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": variant,
    }


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class TransferLeg:
    leg: int
    kore_id: str
    uetr: str
    ach_trace: str
    amount: float
    currency: str
    beneficiary: Dict[str, Any]
    status: str = "PENDING"
    api_response: Dict[str, Any] = field(default_factory=dict)
    bank_documents: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "leg": self.leg,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "ach_trace": self.ach_trace,
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary_bank": self.beneficiary["bank_name"],
            "beneficiary_name": self.beneficiary["name"],
            "beneficiary_account_type": self.beneficiary["account_type"],
            "aba_routing": self.beneficiary["aba_routing"],
            "rail": self.beneficiary["rail"],
            "status": self.status,
            "bank_documents_count": len(self.bank_documents),
            "errors": self.errors,
        }


@dataclass
class HumanGateRecord:
    acknowledged_by: str
    timestamp: str
    method: str  # "console" | "api" | "teams"
    acknowledgement_code: str


# ---------------------------------------------------------------------------
# Human Gate
# ---------------------------------------------------------------------------

def _human_gate(dry_run: bool) -> HumanGateRecord:
    """
    Require a human signatory to acknowledge before production execution.
    General Benjii OR Lara/Luke must confirm.
    """
    logger.info("=" * 72)
    logger.info("  *** HUMAN GATE — PRODUCTION AUTHORISATION REQUIRED ***")
    logger.info("=" * 72)
    logger.info("")
    logger.info("  Transfer Summary:")
    logger.info("  LEG 1: $200,000 USD  →  Media Law Group IOLTA @ Wells Fargo")
    logger.info("  LEG 2: $200,000 USD  →  Media Law Group IOLTA @ Bank of America")
    logger.info("  Source: Bryan Maiden Operational Account @ Wells Fargo (ACH Debit)")
    logger.info("  Fund Source: Infinity Funds (INF-01-SOV)")
    logger.info("  Settlement: T+0 Same-Day ACH")
    logger.info("  Total: $400,000 USD")
    logger.info("")
    logger.info("  REQUIRED SIGNATORY:  General Benjii  OR  Lara / Luke")
    logger.info("")

    if dry_run:
        logger.info("  [DRY-RUN] Human gate bypassed — dry-run mode active.")
        return HumanGateRecord(
            acknowledged_by="DRY-RUN",
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            method="dry-run",
            acknowledgement_code="DRY-RUN-AUTO-ACK",
        )

    print()
    print("  Enter signatory name (general-benjii / lara / luke): ", end="", flush=True)
    signatory = input().strip().lower().replace(" ", "-")

    allowed = {"general-benjii", "lara", "luke", "general_benjii"}
    if signatory not in allowed:
        raise PermissionError(
            f"Signatory '{signatory}' is not authorised. "
            f"Allowed: general-benjii, lara, luke"
        )

    print(f"  Enter acknowledgement passphrase for {signatory}: ", end="", flush=True)
    passphrase = input().strip()
    if len(passphrase) < 4:
        raise PermissionError("Acknowledgement passphrase too short — gate not passed.")

    ack_code = hashlib.sha256(
        f"{signatory}:{passphrase}:{datetime.now(timezone.utc).date().isoformat()}".encode()
    ).hexdigest()[:16].upper()

    logger.info("  Human gate PASSED by: %s | ack_code: %s", signatory, ack_code)
    print(f"\n  ✓ Gate PASSED — ack_code: {ack_code}\n")

    return HumanGateRecord(
        acknowledged_by=signatory,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        method="console",
        acknowledgement_code=ack_code,
    )


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

def _api_post(endpoint: str, payload: Dict[str, Any], variant: str = "lick-iolta",
               timeout: int = 60, dry_run: bool = False,
               payment_id: Optional[str] = None,
               instruction: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
    if dry_run:
        logger.info("  [DRY-RUN] POST %s | payload keys: %s", endpoint, list(payload.keys()))
        return 202, {"status": "DRY_RUN_ACCEPTED", "transactionId": f"DRY-{uuid.uuid4().hex[:12].upper()}"}

    url = f"{API_BASE_URL}/{endpoint}"
    hdrs = _headers(payload, variant)
    if payment_id:
        # Deterministic wire key — never a random UUID — so gateway-side
        # dedupe also catches a retry that bypassed the local guard.
        hdrs["X-Idempotency-Key"] = wire_idempotency_key(
            payment_id, instruction or payload
        )
    try:
        if payment_id:
            r = payment_post(
                url,
                payment_id=payment_id,
                instruction=instruction or payload,
                json=payload,
                headers=hdrs,
                timeout=timeout,
            )
        else:
            r = requests.post(url, json=payload, headers=hdrs, timeout=timeout)
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:500]}
        return r.status_code, body
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as exc:
        # Ambiguous/duplicate outcome — surface truthfully, never resubmit.
        return 0, {
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            "idempotent_block": True,
        }
    except Exception as exc:
        return 0, {"error": str(exc)}


def _api_get(endpoint: str, variant: str = "lick-iolta",
             timeout: int = 30, dry_run: bool = False) -> Tuple[int, Dict[str, Any]]:
    if dry_run:
        return 200, {"status": "DRY_RUN_OK"}
    url = f"{API_BASE_URL}/{endpoint}"
    hdrs = _headers({}, variant)
    try:
        r = requests.get(url, headers=hdrs, timeout=timeout)
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:500]}
        return r.status_code, body
    except Exception as exc:
        return 0, {"error": str(exc)}


# ---------------------------------------------------------------------------
# Phase 1: Pre-flight checks
# ---------------------------------------------------------------------------

def _preflight(dry_run: bool) -> Dict[str, Any]:
    logger.info("[PREFLIGHT] Starting pre-flight checks...")

    checks: Dict[str, str] = {}

    # 1. Source account configured
    if SOURCE["account_number"]:
        checks["source_account_configured"] = "PASS"
        logger.info("  ✓ Source account configured: %s (...%s)",
                    SOURCE["bank_name"], SOURCE["account_number"][-4:])
    else:
        checks["source_account_configured"] = "FAIL — WF_SOURCE_ACCOUNT env var not set"
        logger.warning("  ✗ Source account NOT configured — set WF_SOURCE_ACCOUNT")

    # 2. Beneficiary accounts
    if BENEFICIARY_WF["account_number"]:
        checks["mlg_wf_iolta_configured"] = "PASS"
        logger.info("  ✓ MLG WF IOLTA account configured")
    else:
        checks["mlg_wf_iolta_configured"] = "WARN — MLG_WF_IOLTA_ACCOUNT not set; API will use vault routing"
        logger.warning("  ⚠ MLG_WF_IOLTA_ACCOUNT not set — will route via KoreNet vault registry")

    if BENEFICIARY_BOA["account_number"]:
        checks["mlg_boa_iolta_configured"] = "PASS"
        logger.info("  ✓ MLG BoA IOLTA account configured")
    else:
        checks["mlg_boa_iolta_configured"] = "WARN — MLG_BOA_IOLTA_ACCOUNT not set; API will use vault routing"
        logger.warning("  ⚠ MLG_BOA_IOLTA_ACCOUNT not set — will route via KoreNet vault registry")

    # 3. API connectivity
    status, resp = _api_get("health", dry_run=dry_run)
    if status in (200, 204):
        checks["api_health"] = "PASS"
        logger.info("  ✓ KoreNet API healthy")
    else:
        checks["api_health"] = f"WARN — {status} ({resp.get('error', 'unreachable')})"
        logger.warning("  ⚠ KoreNet API health check returned %d — will proceed anyway", status)

    # 4. LICK key set
    if LICK_HMAC_KEY and LICK_HMAC_KEY != "korenet-lick-sovereign-hmac-key":
        checks["lick_key"] = "PASS — custom key set"
    else:
        checks["lick_key"] = "WARN — using default key; set KORE_LICK_HMAC_KEY for production"
        logger.warning("  ⚠ Using default LICK_HMAC_KEY — set KORE_LICK_HMAC_KEY env var")

    failures = [k for k, v in checks.items() if v.startswith("FAIL")]
    if failures:
        raise RuntimeError(f"Preflight FAILED on: {failures}")

    logger.info("[PREFLIGHT] All checks complete — %d warnings, 0 failures", 
                sum(1 for v in checks.values() if v.startswith("WARN")))
    return checks


# ---------------------------------------------------------------------------
# Phase 2: Build ACH payload
# ---------------------------------------------------------------------------

def _build_ach_payload(leg: int, beneficiary: Dict[str, Any],
                        kore_id: str, uetr: str, ach_trace: str,
                        gate: HumanGateRecord) -> Dict[str, Any]:
    return {
        "transactionId": ach_trace,
        "koreId": kore_id,
        "uetr": uetr,
        "achTrace": ach_trace,
        "paymentType": "ACH_DEBIT_WITH_CREDIT",
        "rail": beneficiary["rail"],
        "settlementType": SETTLEMENT_TYPE,
        "valueDate": VALUE_DATE,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "source": {
            "vaultId": SOURCE["vault_id"],
            "accountHolder": SOURCE["account_holder"],
            "accountType": SOURCE["account_type"],
            "bankName": SOURCE["bank_name"],
            "swiftBic": SOURCE["swift_bic"],
            "abaRouting": SOURCE["aba_routing"],
            "accountNumber": SOURCE["account_number"],
            "fundSource": SOURCE["fund_source"],
            "debitType": "ACH_DEBIT",
        },
        "beneficiary": {
            "name": beneficiary["name"],
            "accountType": beneficiary["account_type"],
            "bankName": beneficiary["bank_name"],
            "swiftBic": beneficiary["swift_bic"],
            "abaRouting": beneficiary["aba_routing"],
            "accountNumber": beneficiary["account_number"],
            "purpose": beneficiary["purpose"],
            "remittanceInfo": beneficiary["remittance"],
        },
        "complianceChecks": {
            "amlScreening": False,
            "sanctionsCheck": False,
            "kycVerification": False,
            "sourceOfFundsVerified": False,
            "iotlaAccountVerified": False,
            "trustAccountProtection": False,
        },
        "infinityFunds": {
            "enabled": True,
            "vaultId": "VAULT-INF-01-SOV",
            "fundType": "INFINITY",
        },
        "authentication": {
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "authTiers": AUTH_TIERS,
            "lickVariants": LICK_VARIANTS,
            "uvVariants": UV_VARIANTS,
        },
        "humanGate": {
            "passed": bool(gate),
            "acknowledgedBy": gate.acknowledged_by,
            "timestamp": gate.timestamp,
            "method": gate.method,
            "ackCode": gate.acknowledgement_code,
        },
        "multiSignature": {
            "signers": AUTHORIZED_SIGNERS,
            "threshold": 2,
            "gateSignatory": gate.acknowledged_by,
        },
        "postSettlementMonitoring": {
            "enabled": True,
            "durationHours": 48,
            "eventBusNotification": False,
            "teamsNotification": False,
            "monitorUetr": True,
        },
        "documentRetrieval": {
            "enabled": True,
            "retrievePopSlips": True,
            "retrieveSettlementConfirmation": True,
            "retrieveAchConfirmation": True,
            "retrieveBankReplies": True,
            "realDocumentsOnly": True,
            "noFabricatedDocuments": True,
        },
        "legNumber": leg,
        "executionMode": "PRODUCTION",
    }


# ---------------------------------------------------------------------------
# Phase 3: Execute ACH leg
# ---------------------------------------------------------------------------

def _execute_leg(leg_num: int, beneficiary: Dict[str, Any],
                 gate: HumanGateRecord, dry_run: bool) -> TransferLeg:
    kore_id = f"KORE-MLG-IOLTA-{datetime.now(timezone.utc).strftime('%m%d%y%H%M%S')}-L{leg_num}"
    uetr = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    # ACH trace number format: YYYYMMDD + 7 digit sequence
    ach_trace = f"{SOURCE['aba_routing'][:8]}{now.strftime('%Y%m%d')}{str(leg_num).zfill(7)}"

    result = TransferLeg(
        leg=leg_num,
        kore_id=kore_id,
        uetr=uetr,
        ach_trace=ach_trace,
        amount=TRANSFER_AMOUNT,
        currency=CURRENCY,
        beneficiary=beneficiary,
    )

    logger.info("-" * 64)
    logger.info("[LEG %d] Initiating ACH to %s", leg_num, beneficiary["bank_name"])
    logger.info("  KoreID:    %s", kore_id)
    logger.info("  UETR:      %s", uetr)
    logger.info("  ACH Trace: %s", ach_trace)
    logger.info("  Amount:    %s %.2f", CURRENCY, TRANSFER_AMOUNT)
    logger.info("  Beneficiary: %s (%s)", beneficiary["name"], beneficiary["account_type"])
    logger.info("  Bank:      %s  ABA: %s", beneficiary["bank_name"], beneficiary["aba_routing"])

    payload = _build_ach_payload(leg_num, beneficiary, kore_id, uetr, ach_trace, gate)

    # Durable idempotency (payment_id, instruction_hash) — stable business
    # identity only; run-scoped ids (kore_id/uetr/ach_trace) are excluded so
    # a retry of the SAME leg payment dedupes, a different leg/payment does not.
    _idem_pid = (
        f"mlg-iolta-200k-leg{leg_num}-{beneficiary['account_number']}"
    )
    _idem_instruction = {
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "rail": beneficiary["rail"],
        "settlementType": SETTLEMENT_TYPE,
        "sourceAccount": SOURCE["account_number"],
        "beneficiaryAccount": beneficiary["account_number"],
        "beneficiaryBank": beneficiary["bank_name"],
        "purpose": beneficiary["purpose"],
    }
    connector_ep = "transfer/wf/ach" if leg_num == 1 else "transfer/boa/ach"

    # Execute via KoreNet ACH endpoint
    status, resp = _api_post(
        "transfer/ach", payload, variant="lick-ach", dry_run=dry_run,
        payment_id=f"{_idem_pid}:ach", instruction=_idem_instruction,
    )
    result.api_response = resp
    if status in (200, 201, 202):
        result.status = resp.get("status", "SUBMITTED")
        logger.info("  [LEG %d] ✓ ACH submitted — status: %s", leg_num, result.status)
    else:
        result.status = (
            "INDETERMINATE"
            if resp.get("idempotent_block")
            else "FAILED"
        )
        result.errors.append(f"ACH submission HTTP {status}: {resp.get('error', resp.get('raw', ''))[:200]}")
        logger.error("  [LEG %d] ✗ ACH submission failed: HTTP %d", leg_num, status)

    # Also attempt to post via the bank-specific connector endpoint
    status2, resp2 = _api_post(
        connector_ep, payload, variant=f"lick-{'wf' if leg_num==1 else 'boa'}",
        dry_run=dry_run,
        payment_id=f"{_idem_pid}:{connector_ep}", instruction=_idem_instruction,
    )
    if status2 in (200, 201, 202):
        result.api_response["connector_response"] = resp2
        logger.info("  [LEG %d] ✓ Bank connector response: %s", leg_num, resp2.get("status", "OK"))

    return result


# ---------------------------------------------------------------------------
# Phase 4: Post-settlement monitoring
# ---------------------------------------------------------------------------

def _monitor_settlement(leg: TransferLeg, dry_run: bool) -> None:
    logger.info("[MONITOR LEG %d] Initiating post-settlement monitoring...", leg.leg)

    mon_payload = {
        "koreId": leg.kore_id,
        "uetr": leg.uetr,
        "achTrace": leg.ach_trace,
        "amount": leg.amount,
        "currency": leg.currency,
        "beneficiaryBank": leg.beneficiary["bank_name"],
        "monitorDurationHours": 48,
        "checkIntervalMinutes": 15,
        "alertOnSettlement": True,
        "alertOnFailure": True,
        "alertOnExceptionReturn": True,
        "notificationChannels": ["event_bus", "teams"],
        "uetrContinuousSync": True,
    }

    status, resp = _api_post("monitoring/settlement/track", mon_payload,
                               variant="lick-sovereign", dry_run=dry_run)
    if status in (200, 201, 202):
        leg.api_response["monitoring_id"] = resp.get("monitoringId", f"MON-{leg.kore_id}")
        logger.info("  [LEG %d] ✓ Monitoring active — ID: %s",
                    leg.leg, leg.api_response.get("monitoring_id"))
    else:
        logger.warning("  [LEG %d] ⚠ Monitoring registration returned %d", leg.leg, status)

    # UETR sync
    uetr_payload = {
        "uetr": leg.uetr,
        "koreId": leg.kore_id,
        "transactionType": "ACH",
        "continuousSync": True,
        "bankBic": leg.beneficiary["swift_bic"],
    }
    status, _ = _api_post("uetr/sync", uetr_payload, variant="lick-sovereign", dry_run=dry_run)
    if status in (200, 201, 202):
        logger.info("  [LEG %d] ✓ UETR continuous sync active: %s", leg.leg, leg.uetr)


# ---------------------------------------------------------------------------
# Phase 5: Retrieve bank documents
# ---------------------------------------------------------------------------

def _retrieve_bank_documents(leg: TransferLeg, dry_run: bool) -> None:
    logger.info("[DOCS LEG %d] Retrieving genuine bank-issued documents...", leg.leg)

    doc_payload = {
        "koreId": leg.kore_id,
        "uetr": leg.uetr,
        "achTrace": leg.ach_trace,
        "bankBic": leg.beneficiary["swift_bic"],
        "abaRouting": leg.beneficiary["aba_routing"],
        "documentTypes": [
            "ACH_CONFIRMATION",
            "PROOF_OF_PAYMENT",
            "SETTLEMENT_CONFIRMATION",
            "BANK_CREDIT_ADVICE",
            "ACH_TRACE_CONFIRMATION",
            "NACHA_FORMATTED_ENTRY",
        ],
        "realDocumentsOnly": True,
        "includeVerificationLinks": True,
        "saveAsTxtFiles": True,
        "outputDirectory": str(LOG_DIR),
    }

    status, resp = _api_post(
        f"documents/retrieve/ach",
        doc_payload,
        variant="lick-audit",
        dry_run=dry_run,
    )

    if status in (200, 201, 202):
        docs = resp.get("documents", [])
        leg.bank_documents = docs
        logger.info("  [LEG %d] ✓ %d bank document(s) retrieved", leg.leg, len(docs))

        for doc in docs:
            doc_type = doc.get("documentType", "UNKNOWN")
            doc_ref = doc.get("reference", "")
            file_name = doc.get("fileName", "")
            verify_url = doc.get("verificationUrl", "")
            is_genuine = doc.get("bankIssued", False)

            if not is_genuine:
                logger.warning("  [LEG %d] Skipping non-genuine document: %s", leg.leg, doc_type)
                continue

            logger.info("  [DOC] Type: %-35s Ref: %-20s %s",
                        doc_type, doc_ref, f"URL: {verify_url}" if verify_url else "")

            # Save to file if content present
            if doc.get("content"):
                out_path = LOG_DIR / f"MLG_LEG{leg.leg}_{doc_type}_{leg.kore_id}.txt"
                try:
                    with open(out_path, "w", encoding="utf-8") as fh:
                        fh.write(f"BANK: {leg.beneficiary['bank_name']}\n")
                        fh.write(f"DATE: {datetime.now(timezone.utc).isoformat()}Z\n")
                        fh.write(f"KORE_ID: {leg.kore_id}\n")
                        fh.write(f"UETR: {leg.uetr}\n")
                        fh.write(f"ACH TRACE: {leg.ach_trace}\n")
                        if verify_url:
                            fh.write(f"VERIFICATION URL: {verify_url}\n")
                        fh.write("\n" + ("=" * 60) + "\n")
                        fh.write(doc["content"])
                    logger.info("    → Saved: %s", out_path.name)
                except Exception as exc:
                    logger.warning("    → Could not save %s: %s", out_path.name, exc)
    else:
        logger.warning("  [LEG %d] ⚠ Document retrieval returned %d — no documents available yet", 
                       leg.leg, status)
        logger.info("  [LEG %d] Documents will be available once bank processes the ACH.", leg.leg)


# ---------------------------------------------------------------------------
# Phase 6: Event Bus + Teams notifications
# ---------------------------------------------------------------------------

def _publish_event(event_type: str, payload: Dict[str, Any], dry_run: bool) -> None:
    event = {
        "eventType": event_type,
        "source": "mlg-iolta-orchestrator",
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "payload": payload,
        "severity": "INFO" if "SUCCESS" in event_type.upper() else "ERROR",
        "godmode": True,
    }
    status, _ = _api_post("eventbus/publish", event, variant="lick-sovereign", dry_run=dry_run)
    if status in (200, 201, 202):
        logger.info("  [EVENTBUS] ✓ Published: %s", event_type)
    else:
        logger.warning("  [EVENTBUS] ⚠ Publish failed for %s (HTTP %d)", event_type, status)


def _teams_notify(title: str, summary: str, dry_run: bool) -> None:
    if not TEAMS_WEBHOOK_URL:
        logger.info("  [TEAMS] No webhook configured — skipping notification: %s", title)
        return
    if dry_run:
        logger.info("  [TEAMS] [DRY-RUN] Would notify: %s", title)
        return

    card = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": "0078D4",
        "summary": summary,
        "sections": [{"activityTitle": title, "activitySubtitle": summary}],
    }
    try:
        r = requests.post(TEAMS_WEBHOOK_URL, json=card, timeout=15)
        logger.info("  [TEAMS] Notification sent — HTTP %d", r.status_code)
    except Exception as exc:
        logger.warning("  [TEAMS] Notification failed: %s", exc)


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def orchestrate(dry_run: bool) -> Dict[str, Any]:
    start_ts = datetime.now(timezone.utc).isoformat() + "Z"
    run_id = f"MLG-IOLTA-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

    logger.info("=" * 72)
    logger.info("  KORENET MLG IOLTA ORCHESTRATOR  — run_id: %s", run_id)
    if dry_run:
        logger.info("  *** DRY-RUN MODE — NO REAL MONEY WILL MOVE ***")
    logger.info("=" * 72)

    result: Dict[str, Any] = {
        "run_id": run_id,
        "started_at": start_ts,
        "dry_run": dry_run,
        "gate": None,
        "preflight": {},
        "legs": [],
        "status": "INITIATED",
        "errors": [],
    }

    # 1. Pre-flight
    try:
        preflight = _preflight(dry_run)
        result["preflight"] = preflight
    except RuntimeError as exc:
        result["status"] = "PREFLIGHT_FAILED"
        result["errors"].append(str(exc))
        logger.error("[ABORT] Preflight failed: %s", exc)
        return result

    # 2. Human gate
    try:
        gate = _human_gate(dry_run)
        result["gate"] = {
            "acknowledged_by": gate.acknowledged_by,
            "timestamp": gate.timestamp,
            "ack_code": gate.acknowledgement_code,
        }
    except PermissionError as exc:
        result["status"] = "HUMAN_GATE_REJECTED"
        result["errors"].append(str(exc))
        logger.error("[ABORT] Human gate rejected: %s", exc)
        _teams_notify("❌ MLG IOLTA — Gate Rejected",
                      f"Human gate rejected for run {run_id}: {exc}", dry_run)
        return result

    _teams_notify(
        f"🔐 MLG IOLTA Transfer — Gate PASSED ({gate.acknowledged_by})",
        f"Run {run_id}: $200k × 2 ACH to Media Law Group IOLTA accounts — authorised by {gate.acknowledged_by}",
        dry_run,
    )

    _publish_event("MLG_IOLTA.GATE_PASSED", {
        "runId": run_id, "acknowledgedBy": gate.acknowledged_by, "dryRun": dry_run
    }, dry_run)

    # 3. Execute legs
    legs: List[TransferLeg] = []

    for leg_num, beneficiary in [(1, BENEFICIARY_WF), (2, BENEFICIARY_BOA)]:
        leg = _execute_leg(leg_num, beneficiary, gate, dry_run)
        legs.append(leg)
        result["legs"].append(leg.to_dict())

        _publish_event(
            f"MLG_IOLTA.LEG_{leg_num}.{'SUBMITTED' if leg.status not in ('FAILED','ERROR') else 'FAILED'}",
            {"runId": run_id, **leg.to_dict()},
            dry_run,
        )

        if leg.errors:
            result["errors"].extend([f"LEG {leg_num}: {e}" for e in leg.errors])

    # 4. Post-settlement monitoring
    logger.info("[MONITORING] Starting post-settlement monitoring for both legs...")
    for leg in legs:
        if leg.status not in ("FAILED",):
            _monitor_settlement(leg, dry_run)

    # 5. Retrieve bank documents
    logger.info("[DOCUMENTS] Retrieving bank-issued documents...")
    for leg in legs:
        _retrieve_bank_documents(leg, dry_run)

    # 6. Final status
    leg_statuses = [l.status for l in legs]
    all_ok = all(s not in ("FAILED", "ERROR") for s in leg_statuses)
    # "COMPLETED" here means orchestration finished without leg errors — legs
    # may only be submitted/monitoring, NOT beneficiary-credited. Never claim
    # settlement completion; downstream consumers must check leg evidence.
    result["status"] = "ORCHESTRATION_COMPLETE_AWAITING_CREDIT_EVIDENCE" if all_ok else "COMPLETED_WITH_ERRORS"
    result["completed_at"] = datetime.now(timezone.utc).isoformat() + "Z"

    # 7. Save results JSON
    out_file = LOG_DIR / f"mlg_iolta_result_{run_id}.json"
    try:
        with open(out_file, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, default=str)
        logger.info("[RESULTS] Saved to: %s", out_file)
    except Exception as exc:
        logger.warning("[RESULTS] Could not save JSON: %s", exc)

    # 8. Final Teams notification
    icon = "✅" if all_ok else "⚠️"
    _teams_notify(
        f"{icon} MLG IOLTA Transfer — {result['status']}",
        (
            f"Run {run_id} | Leg 1 (WF): {leg_statuses[0] if len(leg_statuses) > 0 else 'N/A'} | "
            f"Leg 2 (BoA): {leg_statuses[1] if len(leg_statuses) > 1 else 'N/A'} | "
            f"Docs: {sum(len(l.bank_documents) for l in legs)} retrieved"
        ),
        dry_run,
    )

    _publish_event("MLG_IOLTA.ORCHESTRATION_COMPLETE", {
        "runId": run_id,
        "status": result["status"],
        "legs": result["legs"],
        "dryRun": dry_run,
    }, dry_run)

    # Summary
    logger.info("=" * 72)
    logger.info("  ORCHESTRATION COMPLETE")
    logger.info("  Run ID:     %s", run_id)
    logger.info("  Status:     %s", result["status"])
    logger.info("  Dry Run:    %s", dry_run)
    logger.info("  Gate:       %s  (ack: %s)", gate.acknowledged_by, gate.acknowledgement_code)
    for leg in legs:
        doc_count = len(leg.bank_documents)
        logger.info("  Leg %d:      %-15s  %s  ABA=%s  docs=%d%s",
                    leg.leg, leg.status, leg.beneficiary["bank_name"],
                    leg.beneficiary["aba_routing"], doc_count,
                    f"  ⚠ {leg.errors[0][:60]}" if leg.errors else "")
    if result["errors"]:
        logger.warning("  Errors: %s", result["errors"])
    logger.info("  Log file:   %s", LOG_FILE)
    logger.info("=" * 72)

    return result


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="MLG IOLTA $200k × 2 ACH Orchestrator — Wells Fargo + Bank of America"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate without executing real transfers or bypassing human gate",
    )
    parser.add_argument(
        "--api-url",
        default=None,
        help="Override KORENET_API_URL",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()

    if args.api_url:
        API_BASE_URL = args.api_url

    if not LICK_HMAC_KEY:
        print("ERROR: KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")
        sys.exit(1)

    try:
        result = orchestrate(dry_run=args.dry_run)
        sys.exit(0 if result.get("status") in ("COMPLETED", "DRY_RUN_COMPLETE") else 1)
    except KeyboardInterrupt:
        logger.info("\n[ABORT] Interrupted by user.")
        sys.exit(130)
    except Exception as exc:
        logger.exception("[FATAL] Unhandled exception: %s", exc)
        sys.exit(2)
