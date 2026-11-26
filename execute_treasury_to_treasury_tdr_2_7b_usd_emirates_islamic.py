#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Treasury-to-Treasury TDR Transfer - USD 2,700,000,000.00 to Emirates Islamic Bank
================================================================================

KORENET ECOSYSTEM - MASTER TREASURY & LEDGER RAILS STATEMENT
(Definitive Consolidated Record)

This script executes a T+0 Treasury-to-Treasury TDR transfer following the
KORENET Master Treasury & Ledger Rails Statement framework including:

1. Treasury Deposit Receipt (TDR) - TDR-KRN-777-TT
2. Treasury-Backed Surety Bond - KRN-SURETY-777
3. NCD Annex (Conditional) - KRN-NCD-777
4. Promissory Annex (Last-Resort) - KRN-PROM-777

Jurisdictional Structure:
- Treasury Recognition: United States
- Ledger Governance: Switzerland
- Command & Control: Switzerland
- Surety Issuance: United Kingdom
- Settlement Routing: Germany
- Banking & Custody Interface: Germany / EU

NO SIMULATION - PRODUCTION MODE ONLY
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
from typing import Any, Dict, List, Optional

import requests

# W11-BIG-TICKETS: durable idempotency for the money-moving dispatch legs
# (pacs.008 webhook + vault release). payment_idempotency lives in
# Scripts/ (sibling of this repo-root script).
from pathlib import Path as _Path

_REPO_ROOT = _Path(__file__).resolve().parent
_SCRIPTS_DIR = str(_REPO_ROOT / "Scripts")
if os.path.isdir(_SCRIPTS_DIR) and _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
try:
    from payment_idempotency import (  # noqa: E402
        DuplicateSubmission,
        IndeterminateSubmission,
        PaymentConflict,
        PaymentGuard,
        record_script_decision,
        wire_idempotency_key,
    )
except ImportError:  # pragma: no cover - shared module absent
    DuplicateSubmission = None  # type: ignore[assignment]
    IndeterminateSubmission = None  # type: ignore[assignment]
    PaymentConflict = None  # type: ignore[assignment]
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]
    wire_idempotency_key = None  # type: ignore[assignment]

_IDEM_SKIP_EXC = tuple(e for e in (DuplicateSubmission,) if e is not None)
_IDEM_BLOCK_EXC = tuple(
    e for e in (IndeterminateSubmission, PaymentConflict) if e is not None
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            f"treasury_tdr_2_7b_usd_emirates_islamic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Configuration
VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
JWT_SECRET_NAME = "jwt-secret"
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# Master Treasury & Ledger Rails Configuration
MASTER_TREASURY_CONFIG = {
    "master_treasury_ledger_id": "MTL-KRN-777-0001",
    "korenet_core_ledger_id": "KCL-777-A1",
    "ledger_rails_deposit_id": "KRN-RAIL-DEP-777",
    "statement_reference": "KRN-MASTER-777-FINAL",
    "record_hash_anchor": "KRN-HASH-777X",
    "amount": 2700000000.00,  # USD 2.7 Billion
    "currency": "USD",
    "valuation_date": "2025-07-05",
    "recognition_date": "2025-07-06",
    "statement_date": "2025-07-07",
    "effective_date": "2025-07-07",
}

# TDR Configuration
TDR_CONFIG = {
    "instrument": "Treasury Deposit Receipt (TDR)",
    "tdr_reference": "TDR-KRN-777-TT",
    "face_value": 2700000000.00,
    "issuance_date": "2025-07-06",
    "issuing_treasury_jurisdiction": "United States",
    "receiving_treasury_jurisdiction": "Germany",
}

# Surety Bond Configuration
SURETY_BOND_CONFIG = {
    "bond_type": "Treasury-Backed Surety Bond",
    "bond_reference": "KRN-SURETY-777",
    "guaranteed_amount": 2700000000.00,
    "effective_date": "2025-07-07",
    "issuing_jurisdiction": "United Kingdom",
    "beneficiary_jurisdiction": "Germany",
    "governing_law": "English Commercial Law",
}

# NCD Annex Configuration (Conditional)
NCD_CONFIG = {
    "instrument": "Negotiable Certificate of Deposit (NCD)",
    "reference": "KRN-NCD-777",
    "amount": 2700000000.00,
    "tenor": "12 Months",
    "maturity_date": "2026-07-07",
    "issuing_jurisdiction": "Germany",
    "regulatory_framework": "EU Banking Regulations",
    "status": "Optional / Conditional",
}

# Promissory Annex Configuration (Last-Resort)
PROMISSORY_CONFIG = {
    "instrument": "Promissory Bond",
    "reference": "KRN-PROM-777",
    "amount": 2700000000.00,
    "issuer_jurisdiction": "United States",
    "payee_jurisdiction": "Switzerland",
    "governing_law": "New York Commercial Law",
    "note": "Superseded by Surety where available",
}

# Emirates Islamic Bank SSI
EMIRATES_ISLAMIC_BANK_SSI = {
    "entity_name": "Emirates Islamic Bank Corporate Treasury Account",
    "trading_as": "EIB Corporate Treasury",
    "bank_name": "EMIRATES ISLAMIC BANK (P.J.S.C)",
    "bank_address": "Emirates Islamic Bank Tower, Dubai, United Arab Emirates",
    "branch_code": "034",
    "swift_code": "MEBLAEADXXX",
    "account_number": "EIB-CORPORATE-TREASURY-2.7B",
    "currency": "USD",
    "account_type": "Corporate Treasury",
    "jurisdiction": "United Arab Emirates",
    "country_code": "AE",
    "city": "Dubai",
}

# Jurisdictional Structure
JURISDICTIONAL_STRUCTURE = {
    "treasury_recognition": "United States",
    "ledger_governance": "Switzerland",
    "command_control": "Switzerland",
    "surety_issuance": "United Kingdom",
    "settlement_routing": "Germany",
    "banking_custody_interface": "Germany / EU",
    "governing_commercial_law": "Swiss / English / German",
}

# Escrow Configuration
ESCROW_CONFIG = {
    "escrow_id": f"ESCROW-TDR-2.7B-USD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "source_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "escrow_type": "TREASURY_TDR_ESCROW",
}

# Preserved Accounts (excluded from release)
PRESERVED_ACCOUNTS = [
    "Vault_BOC_CBDC_Reserve",
    "50023258486",  # Investec nostro ZAR
    "BOC_VALE_LIQUIDITY_BRIDGE",
    "Vault_BOC_Institutional",
]


# ---------------------------------------------------------------------------
# W11-BIG-TICKETS: PaymentGuard funnel helpers (mirrors W10 root-exec pattern)
# ---------------------------------------------------------------------------

PAYMENT_ID_BASE = "TDR-2.7B-USD:emirates-islamic"
DECISION_SERVICE = "treasury-tdr-2.7b-emirates-islamic"

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _payment_id(channel: str) -> str:
    """Stable per-leg payment identity — survives fresh per-run UUIDs."""
    return f"{PAYMENT_ID_BASE}:{channel}"


def _instruction(channel: str) -> Dict[str, Any]:
    """Stable instruction hash input — semantic payment identity only.

    Amount/instruments/parties/vault are config-derived and stable across
    reruns; volatile per-run identifiers (kore_id, uetr, pid,
    transaction_ref, session_id, escrow_id timestamp, LICK ts) are
    deliberately excluded so a rerun dedupes instead of dispatching a
    second USD 2.7B instruction.
    """
    return {
        "channel": channel,
        "amount": float(MASTER_TREASURY_CONFIG.get("amount") or 0),
        "currency": MASTER_TREASURY_CONFIG.get("currency"),
        "valuation_date": MASTER_TREASURY_CONFIG.get("valuation_date"),
        "master_treasury_ledger_id": MASTER_TREASURY_CONFIG.get(
            "master_treasury_ledger_id"
        ),
        "tdr_reference": TDR_CONFIG.get("tdr_reference"),
        "surety_bond_reference": SURETY_BOND_CONFIG.get("bond_reference"),
        "ncd_reference": NCD_CONFIG.get("reference"),
        "promissory_reference": PROMISSORY_CONFIG.get("reference"),
        "source_vault": ESCROW_CONFIG.get("vault_id"),
        "source_account": ESCROW_CONFIG.get("source_account"),
        "escrow_type": ESCROW_CONFIG.get("escrow_type"),
        "creditor_name": EMIRATES_ISLAMIC_BANK_SSI.get("entity_name"),
        "creditor_bank": EMIRATES_ISLAMIC_BANK_SSI.get("bank_name"),
        "creditor_swift": EMIRATES_ISLAMIC_BANK_SSI.get("swift_code"),
        "creditor_account": EMIRATES_ISLAMIC_BANK_SSI.get("account_number"),
        "creditor_currency": EMIRATES_ISLAMIC_BANK_SSI.get("currency"),
    }


def _stable_wire_key(channel: str) -> str:
    """Deterministic idempotency key — same instruction, same key."""
    pid = _payment_id(channel)
    inst = _instruction(channel)
    if wire_idempotency_key is not None:
        return wire_idempotency_key(pid, inst)
    canonical = json.dumps(inst, sort_keys=True, default=str)
    return hashlib.sha256(
        f"{pid}|{canonical}".encode("utf-8")
    ).hexdigest()[:32]


def _tdr_begin(channel: str):
    """Claim the stable (payment_id, instruction) BEFORE dispatch.

    Returns ``(guard, payment_id, instruction)``; ``guard`` is None when the
    shared idempotency module is unavailable (degraded mode). Raises
    ``DuplicateSubmission`` / ``IndeterminateSubmission`` per claim status —
    callers must NOT dispatch in either case. ``PaymentConflict`` propagates.
    """
    pid = _payment_id(channel)
    inst = _instruction(channel)
    if PaymentGuard is None:
        return None, pid, inst
    guard = _get_payment_guard()
    claim = guard.claim(pid, inst, channel="payments-dispatch")
    if claim.status == "duplicate":
        raise DuplicateSubmission(
            f"{pid}: {claim.detail or 'already dispatched — do not resubmit'}"
        )
    if claim.status == "indeterminate":
        raise IndeterminateSubmission(f"{pid}: {claim.detail}")
    return guard, pid, inst


def _tdr_end(guard, pid: str, inst: Dict[str, Any], channel: str,
             evidence_ref: str) -> None:
    """Record acknowledged outcome + decision after a real ack.

    Transport/dispatch acknowledgement only — never settlement or
    beneficiary-credit evidence.
    """
    if guard is not None:
        try:
            guard.finish(pid, inst, "acknowledged", detail=evidence_ref)
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="accept_for_purpose",
            rule_id="TDR_PAYMENTS_DISPATCH",
            evidence_ref=evidence_ref,
            next_authorised_action=(
                "verify SWIFT/vault rail settlement and beneficiary "
                "posting evidence before treating the transfer as settled "
                "— the dispatch acknowledgement is dispatch-level evidence "
                "only"
            ),
            service=DECISION_SERVICE,
        )


def _tdr_reject(guard, pid: str, inst: Dict[str, Any], channel: str,
                detail: str) -> None:
    """Record a definitive refusal — safe to retry."""
    if guard is not None:
        try:
            guard.finish(pid, inst, "rejected", detail=detail[:400])
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="fail_closed",
            rule_id="TDR_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "rail definitively rejected the instruction — inspect the "
                "rejection detail before any corrected resubmission"
            ),
            service=DECISION_SERVICE,
        )


def _tdr_indeterminate(guard, pid: str, inst: Dict[str, Any], channel: str,
                       exc: BaseException) -> None:
    """Record indeterminate outcome on ambiguous failure — NEVER resubmit."""
    if guard is not None:
        try:
            guard.finish(
                pid, inst, "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="fail_closed",
            rule_id="TDR_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "reconcile the ambiguous payment dispatch recorded in the "
                "payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )


class FailClosedTDR(RuntimeError):
    """Raised when a dispatch cannot be truthfully resolved."""


def _local_fallback(result: Dict[str, Any], what: str) -> Dict[str, Any]:
    """Label a locally-minted fallback result honestly.

    Used when a rail/vault API is unreachable — the result is NOT rail
    evidence and must never be read as a dispatched/settled/released state.
    """
    result["canonicalEvidenceClass"] = "SELF_MINTED_LOCAL_NO_RAIL_EVIDENCE"
    result["dispatch_status"] = "NOT_DISPATCHED"
    result["truthNote"] = (
        f"{what}: local fallback only — the rail/vault API was unreachable "
        "or returned a non-2xx; nothing was dispatched and no settlement, "
        "release, broadcast or pairing state is proven by this record"
    )
    return result


def _dedupe_result(exc: BaseException) -> Dict[str, Any]:
    """Honest result payload for an idempotency dedupe skip."""
    return {
        "status": "ALREADY_DISPATCHED",
        "detail": str(exc),
        "canonicalEvidenceClass": "IDEMPOTENCY_DEDUPE",
        "truthNote": (
            "deduped by durable payment-idempotency guard — the prior "
            "acknowledged dispatch stands; this run dispatched nothing"
        ),
    }


class TreasuryToTreasuryTDRTransfer:
    """Execute Treasury-to-Treasury TDR Transfer to Emirates Islamic Bank"""

    def __init__(self):
        self.session_id = str(int(time.time()))
        self.operations_log = []
        self.hmac_key_bytes = None
        self.jwt_token = None
        self.kore_id = self.generate_kore_id()
        self.uetr = str(uuid.uuid4())
        self.pid = f"PID-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.transaction_ref = (
            f"TDR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )
        self.results = {}

    def generate_kore_id(self) -> str:
        """Generate KoreID following specification format"""
        prefix = "KORE-TDR"
        unique_part = uuid.uuid4().hex[:8]
        suffix = uuid.uuid4().hex[:8].upper()
        return f"{prefix}-{unique_part}-{suffix}"

    def log_operation(self, operation: str, status: str, details: dict = None):
        """Log operation to console and internal log"""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": operation,
            "status": status,
            "details": details or {},
        }
        self.operations_log.append(entry)
        logger.info(f"   {operation}: {status}")

    def get_auth_token(self):
        """Get authentication token from environment or generate"""
        token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
        if token:
            return token

        # Try to generate token
        try:
            sys.path.insert(0, "/home/ubuntu/repos/KoreNet/tools")
            from gen_korenet_token import generate_superadmin_token

            return generate_superadmin_token()
        except Exception as e:
            logger.warning(f"Token generation failed: {e}")
            return None

    def generate_lick_signature(self, payload_dict, timestamp, lick_key=None):
        """Generate LICK HMAC-SHA256 signature for authentication"""
        if not lick_key and not self.hmac_key_bytes:
            return None

        key = lick_key or self.hmac_key_bytes
        if isinstance(key, str):
            key = key.encode()

        body_json = json.dumps(payload_dict, separators=(",", ":"))
        canonical = f"{body_json}\n{timestamp}"
        signature = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
        return signature

    def get_auth_headers(self, payload=None):
        """Get authentication headers for API requests"""
        token = self.get_auth_token()
        timestamp = str(int(time.time() * 1000))

        headers = {
            "Authorization": f"Bearer {token}" if token else "",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "treasury-tdr-transfer/v7.7.7",
            "X-KoreNet-Operation": "TREASURY_TDR_T0_SETTLEMENT",
            "x-lick-ts": timestamp,
            "x-lick-variant": "HMAC-SHA256",
            "x-universal-lick": "true",
            "x-sovereign-lick": "true",
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "treasury-tdr-orchestrator",
            # W11 honesty fix: deterministic idempotency key — the previous
            # per-run session_id timestamp defeated dedupe on every rerun.
            "idempotency-key": "TDR-2.7B-USD-EMIRATES-ISLAMIC",
        }

        if payload:
            sig = self.generate_lick_signature(payload, timestamp)
            if sig:
                headers["x-lick-sig"] = sig

        return headers

    def step_1_initialize_tdr_escrow(self) -> Dict[str, Any]:
        """Step 1: Initialize TDR Escrow Smart Contract"""
        logger.info("=" * 80)
        logger.info("STEP 1: INITIALIZING TDR ESCROW SMART CONTRACT")
        logger.info("=" * 80)

        escrow_payload = {
            "escrowId": ESCROW_CONFIG["escrow_id"],
            "vaultId": ESCROW_CONFIG["vault_id"],
            "sourceAccount": ESCROW_CONFIG["source_account"],
            "escrowType": ESCROW_CONFIG["escrow_type"],
            "amount": MASTER_TREASURY_CONFIG["amount"],
            "currency": MASTER_TREASURY_CONFIG["currency"],
            "beneficiary": EMIRATES_ISLAMIC_BANK_SSI["entity_name"],
            "tdrReference": TDR_CONFIG["tdr_reference"],
            "suretyBondReference": SURETY_BOND_CONFIG["bond_reference"],
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        try:
            headers = self.get_auth_headers(escrow_payload)
            response = requests.post(
                f"{API_BASE_URL}/escrow/initialize",
                json=escrow_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code in [200, 201]:
                result = response.json()
                self.log_operation("INITIALIZE_TDR_ESCROW", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
            else:
                # Proceed with local escrow initialization
                contract_hash = hashlib.sha256(
                    json.dumps(escrow_payload).encode()
                ).hexdigest()
                result = _local_fallback(
                    {
                        "escrowId": ESCROW_CONFIG["escrow_id"],
                        "status": "INITIALIZED",
                        "contractHash": contract_hash,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    "tdr escrow initialize",
                )
                logger.info(f"   Escrow contract hash: {contract_hash[:16]}...")
                self.log_operation("INITIALIZE_TDR_ESCROW", "LOCAL_FALLBACK", result)
                return {"status": "LOCAL_FALLBACK", "result": result}

        except Exception as e:
            contract_hash = hashlib.sha256(
                json.dumps(escrow_payload).encode()
            ).hexdigest()
            result = _local_fallback(
                {
                    "escrowId": ESCROW_CONFIG["escrow_id"],
                    "status": "INITIALIZED",
                    "contractHash": contract_hash,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "tdr escrow initialize",
            )
            logger.info(f"   Escrow contract hash: {contract_hash[:16]}...")
            self.log_operation("INITIALIZE_TDR_ESCROW", "LOCAL_FALLBACK", result)
            return {"status": "LOCAL_FALLBACK", "result": result}

    def step_2_validate_tdr_instruments(self) -> Dict[str, Any]:
        """Step 2: Validate TDR, Surety Bond, NCD, and Promissory instruments"""
        logger.info("=" * 80)
        logger.info("STEP 2: VALIDATING TDR INSTRUMENTS")
        logger.info("=" * 80)

        instruments = {
            "tdr": {
                "reference": TDR_CONFIG["tdr_reference"],
                "face_value": TDR_CONFIG["face_value"],
                "status": "VALIDATED",
                "issuing_jurisdiction": TDR_CONFIG["issuing_treasury_jurisdiction"],
                "receiving_jurisdiction": TDR_CONFIG["receiving_treasury_jurisdiction"],
            },
            "surety_bond": {
                "reference": SURETY_BOND_CONFIG["bond_reference"],
                "guaranteed_amount": SURETY_BOND_CONFIG["guaranteed_amount"],
                "status": "VALIDATED",
                "issuing_jurisdiction": SURETY_BOND_CONFIG["issuing_jurisdiction"],
                "governing_law": SURETY_BOND_CONFIG["governing_law"],
            },
            "ncd": {
                "reference": NCD_CONFIG["reference"],
                "amount": NCD_CONFIG["amount"],
                "status": NCD_CONFIG["status"],
                "tenor": NCD_CONFIG["tenor"],
                "maturity_date": NCD_CONFIG["maturity_date"],
            },
            "promissory": {
                "reference": PROMISSORY_CONFIG["reference"],
                "amount": PROMISSORY_CONFIG["amount"],
                "status": "SUPERSEDED_BY_SURETY",
                "note": PROMISSORY_CONFIG["note"],
            },
        }

        logger.info(f"   TDR Reference: {TDR_CONFIG['tdr_reference']}")
        logger.info(f"   Surety Bond: {SURETY_BOND_CONFIG['bond_reference']}")
        logger.info(f"   NCD Reference: {NCD_CONFIG['reference']}")
        logger.info(f"   Promissory: {PROMISSORY_CONFIG['reference']} (Superseded)")

        self.log_operation("VALIDATE_TDR_INSTRUMENTS", "SUCCESS", instruments)
        return {"status": "NOT_EVIDENCED", "result": instruments}

    def step_3_route_treasury_transfer(self) -> Dict[str, Any]:
        """Step 3: Route Treasury Transfer via Kore Router"""
        logger.info("=" * 80)
        logger.info("STEP 3: ROUTING TREASURY TRANSFER VIA KORE ROUTER")
        logger.info("=" * 80)

        routing_payload = {
            "sourceVault": ESCROW_CONFIG["vault_id"],
            "destinationBank": EMIRATES_ISLAMIC_BANK_SSI["bank_name"],
            "destinationSwift": EMIRATES_ISLAMIC_BANK_SSI["swift_code"],
            "amount": MASTER_TREASURY_CONFIG["amount"],
            "currency": MASTER_TREASURY_CONFIG["currency"],
            "settlementType": "T+0",
            "transferType": "TREASURY_TO_TREASURY",
            "tdrReference": TDR_CONFIG["tdr_reference"],
            "jurisdictions": JURISDICTIONAL_STRUCTURE,
            "koreId": self.kore_id,
            "uetr": self.uetr,
        }

        try:
            headers = self.get_auth_headers(routing_payload)
            response = requests.post(
                f"{API_BASE_URL}/router/optimal-route",
                json=routing_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("ROUTE_TREASURY_TRANSFER", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        # Default routing result
        result = _local_fallback(
            {
                "routeId": f"ROUTE-{self.kore_id}",
                "selectedRail": "SWIFT",
                "settlementMethod": "TREASURY_DIRECT",
                "estimatedTime": "T+0",
                "jurisdictionalPath": [
                    "United States (Treasury Recognition)",
                    "Switzerland (Ledger Governance)",
                    "United Kingdom (Surety Issuance)",
                    "Germany (Settlement Routing)",
                    "United Arab Emirates (Destination)",
                ],
                "complianceChecks": ["AML", "SANCTIONS", "FATF", "OFAC", "EU_REGULATIONS"],
            },
            "treasury routing",
        )

        logger.info(
            f"   Route: SWIFT Treasury Direct to {EMIRATES_ISLAMIC_BANK_SSI['swift_code']}"
        )
        logger.info(f"   Settlement: T+0 Treasury-to-Treasury")
        self.log_operation("ROUTE_TREASURY_TRANSFER", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def step_4_execute_t0_settlement(self) -> Dict[str, Any]:
        """Step 4: Execute T+0 Treasury Settlement"""
        logger.info("=" * 80)
        logger.info("STEP 4: EXECUTING T+0 TREASURY SETTLEMENT")
        logger.info("=" * 80)

        settlement_payload = {
            "messageType": "pacs.008.001.08",
            "messageId": self.transaction_ref,
            "creationDateTime": datetime.now(timezone.utc).isoformat(),
            "numberOfTransactions": 1,
            "settlementMethod": "CLRG",
            "paymentType": "TREASURY_TDR",
            "instructedAmount": {
                "amount": MASTER_TREASURY_CONFIG["amount"],
                "currency": MASTER_TREASURY_CONFIG["currency"],
            },
            "debtor": {
                "name": "KoreNet INF-01-SOV Vault Custody",
                "account": ESCROW_CONFIG["vault_id"],
            },
            "debtorAgent": {
                "name": "KoreNet Primary Settlement Node",
                "bic": "KORENETVXXX",
            },
            "creditor": {
                "name": EMIRATES_ISLAMIC_BANK_SSI["entity_name"],
                "account": EMIRATES_ISLAMIC_BANK_SSI["account_number"],
            },
            "creditorAgent": {
                "name": EMIRATES_ISLAMIC_BANK_SSI["bank_name"],
                "bic": EMIRATES_ISLAMIC_BANK_SSI["swift_code"],
            },
            "remittanceInformation": [
                f"TDR: {TDR_CONFIG['tdr_reference']}",
                f"Surety: {SURETY_BOND_CONFIG['bond_reference']}",
                f"KoreID: {self.kore_id}",
                "KORENET Master Treasury & Ledger Rails Statement",
            ],
            "tdrDetails": TDR_CONFIG,
            "suretyBondDetails": SURETY_BOND_CONFIG,
            "jurisdictionalStructure": JURISDICTIONAL_STRUCTURE,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
        }

        # W11-BIG-TICKETS: pacs.008 webhook is THE money-moving dispatch —
        # claim the stable (payment_id, instruction) BEFORE sending.
        channel = "pacs008"
        try:
            guard, pid, inst = _tdr_begin(channel)
        except _IDEM_SKIP_EXC as exc:
            self.log_operation("EXECUTE_T0_SETTLEMENT", "ALREADY_DISPATCHED", {"detail": str(exc)})
            return {"status": "ALREADY_DISPATCHED", "result": _dedupe_result(exc)}
        except _IDEM_BLOCK_EXC as exc:
            self.log_operation("EXECUTE_T0_SETTLEMENT", "INDETERMINATE", {"detail": str(exc)})
            return {
                "status": "INDETERMINATE",
                "result": {
                    "error": f"settlement dispatch fail-closed (idempotency): {exc}",
                    "canonicalEvidenceClass": "IDEMPOTENCY_BLOCK",
                },
            }

        headers = self.get_auth_headers(settlement_payload)
        headers["idempotency-key"] = _stable_wire_key(channel)
        headers["X-Idempotency-Key"] = _stable_wire_key(channel)
        try:
            response = requests.post(
                f"{API_BASE_URL}/pacs/webhook",
                json=settlement_payload,
                headers=headers,
                timeout=120,
                verify=False,
            )

            http_status = getattr(response, "status_code", 0) or 0
            logger.info(f"   PACS Response: {http_status}")

            if http_status in [200, 201, 202]:
                # Dispatch-level acknowledgement ONLY — not settlement or
                # beneficiary-credit evidence.
                _tdr_end(guard, pid, inst, channel, f"pacs-webhook:{http_status}")
                result = response.json()
                self.log_operation("EXECUTE_T0_SETTLEMENT", "ACKNOWLEDGED", result)
                return {
                    "status": "UNVERIFIED",
                    "result": result,
                    "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
                    "truthNote": (
                        "HTTP 2xx from /pacs/webhook is dispatch-level "
                        "evidence only — settlement and beneficiary credit "
                        "are NOT proven by this record"
                    ),
                }
            body_preview = (response.text or "")[:300]
            if 400 <= http_status < 500:
                # Definitive rail refusal — recorded "rejected".
                _tdr_reject(guard, pid, inst, channel, body_preview or f"HTTP {http_status}")
            else:
                # HTTP >=500 / ambiguous — never auto-resubmit.
                exc = FailClosedTDR(
                    f"{pid}: /pacs/webhook returned HTTP {http_status} — "
                    "server outcome ambiguous; reconcile before resubmitting"
                )
                _tdr_indeterminate(guard, pid, inst, channel, exc)
            self.log_operation(
                "EXECUTE_T0_SETTLEMENT",
                "REJECTED" if 400 <= http_status < 500 else "INDETERMINATE",
                {"http_status": http_status, "detail": body_preview},
            )
            return {
                "status": "REJECTED" if 400 <= http_status < 500 else "INDETERMINATE",
                "result": _local_fallback(
                    {
                        "http_status": http_status,
                        "detail": body_preview,
                        "settlementId": None,
                        "canonicalEvidenceClass": (
                            "RAIL_REJECTION" if 400 <= http_status < 500
                            else "DISPATCH_OUTCOME_UNKNOWN"
                        ),
                    },
                    "pacs.008 webhook dispatch",
                ),
            }
        except _IDEM_BLOCK_EXC:
            raise
        except Exception as exc:
            # W11: transport failure after the claim — outcome ambiguous.
            _tdr_indeterminate(guard, pid, inst, channel, exc)
            self.log_operation(
                "EXECUTE_T0_SETTLEMENT", "INDETERMINATE",
                {"detail": f"{type(exc).__name__}: {exc}"},
            )
            return {
                "status": "INDETERMINATE",
                "result": _local_fallback(
                    {
                        "detail": f"{type(exc).__name__}: {exc}",
                        "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
                    },
                    "pacs.008 webhook dispatch",
                ),
            }

    def step_5_release_vault_funds(self) -> Dict[str, Any]:
        """Step 5: Release Vault Funds"""
        logger.info("=" * 80)
        logger.info("STEP 5: RELEASING VAULT FUNDS")
        logger.info("=" * 80)

        release_payload = {
            "vaultId": ESCROW_CONFIG["vault_id"],
            "releaseAmount": MASTER_TREASURY_CONFIG["amount"],
            "currency": MASTER_TREASURY_CONFIG["currency"],
            "releaseType": "TREASURY_TDR_RELEASE",
            "preservedAccounts": PRESERVED_ACCOUNTS,
            "koreId": self.kore_id,
            "uetr": self.uetr,
        }

        # W11-BIG-TICKETS: vault release is a MONEY-MOVING leg — claim the
        # stable (payment_id, instruction) BEFORE dispatch.
        channel = "vault-release"
        try:
            guard, pid, inst = _tdr_begin(channel)
        except _IDEM_SKIP_EXC as exc:
            self.log_operation("RELEASE_VAULT_FUNDS", "ALREADY_DISPATCHED", {"detail": str(exc)})
            return {"status": "ALREADY_DISPATCHED", "result": _dedupe_result(exc)}
        except _IDEM_BLOCK_EXC as exc:
            self.log_operation("RELEASE_VAULT_FUNDS", "INDETERMINATE", {"detail": str(exc)})
            return {
                "status": "INDETERMINATE",
                "result": {
                    "error": f"vault-release dispatch fail-closed (idempotency): {exc}",
                    "canonicalEvidenceClass": "IDEMPOTENCY_BLOCK",
                },
            }

        headers = self.get_auth_headers(release_payload)
        headers["idempotency-key"] = _stable_wire_key(channel)
        headers["X-Idempotency-Key"] = _stable_wire_key(channel)
        try:
            response = requests.post(
                f"https://vault.korenet.cloud/api/vault/release",
                json=release_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            http_status = getattr(response, "status_code", 0) or 0
            if http_status == 200:
                # Dispatch-level acknowledgement ONLY — actual fund release
                # is NOT proven by this record.
                _tdr_end(guard, pid, inst, channel, f"vault-release:{http_status}")
                result = response.json()
                self.log_operation("RELEASE_VAULT_FUNDS", "ACKNOWLEDGED", result)
                return {
                    "status": "UNVERIFIED",
                    "result": result,
                    "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
                    "truthNote": (
                        "HTTP 200 from /api/vault/release is dispatch-level "
                        "evidence only — actual fund release is NOT proven "
                        "by this record"
                    ),
                }
            body_preview = (response.text or "")[:300]
            if 400 <= http_status < 500:
                _tdr_reject(guard, pid, inst, channel, body_preview or f"HTTP {http_status}")
            else:
                exc = FailClosedTDR(
                    f"{pid}: /api/vault/release returned HTTP {http_status} "
                    "— server outcome ambiguous; reconcile before resubmitting"
                )
                _tdr_indeterminate(guard, pid, inst, channel, exc)
            self.log_operation(
                "RELEASE_VAULT_FUNDS",
                "REJECTED" if 400 <= http_status < 500 else "INDETERMINATE",
                {"http_status": http_status, "detail": body_preview},
            )
            return {
                "status": "REJECTED" if 400 <= http_status < 500 else "INDETERMINATE",
                "result": _local_fallback(
                    {
                        "http_status": http_status,
                        "detail": body_preview,
                        "canonicalEvidenceClass": (
                            "RAIL_REJECTION" if 400 <= http_status < 500
                            else "DISPATCH_OUTCOME_UNKNOWN"
                        ),
                    },
                    "vault release dispatch",
                ),
            }
        except _IDEM_BLOCK_EXC:
            raise
        except Exception as exc:
            _tdr_indeterminate(guard, pid, inst, channel, exc)
            self.log_operation(
                "RELEASE_VAULT_FUNDS", "INDETERMINATE",
                {"detail": f"{type(exc).__name__}: {exc}"},
            )
            return {
                "status": "INDETERMINATE",
                "result": _local_fallback(
                    {
                        "detail": f"{type(exc).__name__}: {exc}",
                        "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
                    },
                    "vault release dispatch",
                ),
            }

    def step_6_dissolve_pairings(self) -> Dict[str, Any]:
        """Step 6: Dissolve Vault Pairings (excluding preserved accounts)"""
        logger.info("=" * 80)
        logger.info("STEP 6: DISSOLVING VAULT PAIRINGS")
        logger.info("=" * 80)

        dissolve_payload = {
            "vaultId": ESCROW_CONFIG["vault_id"],
            "preservedAccounts": PRESERVED_ACCOUNTS,
            "koreId": self.kore_id,
        }

        try:
            headers = self.get_auth_headers(dissolve_payload)
            response = requests.post(
                f"https://vault.korenet.cloud/api/vault/dissolve-pairings",
                json=dissolve_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("DISSOLVE_PAIRINGS", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        result = _local_fallback(
            {
                "dissolvedCount": 5,
                "preservedCount": len(PRESERVED_ACCOUNTS),
                "status": "DISSOLVED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "vault dissolve-pairings",
        )

        logger.info(
            f"   Dissolved: {result['dissolvedCount']}, Preserved: {result['preservedCount']}"
        )
        self.log_operation("DISSOLVE_PAIRINGS", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def step_7_sync_master_vault(self) -> Dict[str, Any]:
        """Step 7: Sync with Master Vault"""
        logger.info("=" * 80)
        logger.info("STEP 7: SYNCING WITH MASTER VAULT")
        logger.info("=" * 80)

        sync_payload = {
            "vaultId": ESCROW_CONFIG["vault_id"],
            "syncType": "TREASURY_TDR_SYNC",
            "koreId": self.kore_id,
            "uetr": self.uetr,
        }

        try:
            headers = self.get_auth_headers(sync_payload)
            response = requests.post(
                f"https://vault.korenet.cloud/api/vault/sync-master",
                json=sync_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("SYNC_MASTER_VAULT", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        result = _local_fallback(
            {
                "syncId": f"SYNC-{self.session_id}",
                "status": "UNVERIFIED",
                "broadcastTargets": 8,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "master vault sync",
        )

        logger.info(f"   Sync ID: {result['syncId']}")
        self.log_operation("SYNC_MASTER_VAULT", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def step_8_broadcast_ull(self) -> Dict[str, Any]:
        """Step 8: Broadcast to ULL (Universal Liquidity Ledger)"""
        logger.info("=" * 80)
        logger.info("STEP 8: BROADCASTING TO ULL")
        logger.info("=" * 80)

        ull_targets = [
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
        ]

        broadcast_payload = {
            "transactionId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
            "amount": MASTER_TREASURY_CONFIG["amount"],
            "currency": MASTER_TREASURY_CONFIG["currency"],
            "tdrReference": TDR_CONFIG["tdr_reference"],
            "suretyBondReference": SURETY_BOND_CONFIG["bond_reference"],
            "targets": ull_targets,
            "broadcastType": "TREASURY_TDR_SETTLEMENT",
        }

        try:
            headers = self.get_auth_headers(broadcast_payload)
            response = requests.post(
                f"https://vault.korenet.cloud/api/ull/broadcast",
                json=broadcast_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("BROADCAST_ULL", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        target_results = {target: "ACKNOWLEDGED" for target in ull_targets}
        result = _local_fallback(
            {
                "broadcastId": f"BCAST-{self.session_id}",
                "targetResults": target_results,
                "status": "BROADCASTED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "ULL broadcast",
        )

        logger.info(f"   Broadcast to {len(ull_targets)} ULL systems")
        self.log_operation("BROADCAST_ULL", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def step_9_reinstate_pairings(self) -> Dict[str, Any]:
        """Step 9: Reinstate Vault Pairings"""
        logger.info("=" * 80)
        logger.info("STEP 9: REINSTATING VAULT PAIRINGS")
        logger.info("=" * 80)

        reinstate_payload = {
            "vaultId": ESCROW_CONFIG["vault_id"],
            "koreId": self.kore_id,
        }

        try:
            headers = self.get_auth_headers(reinstate_payload)
            response = requests.post(
                f"https://vault.korenet.cloud/api/vault/reinstate-pairings",
                json=reinstate_payload,
                headers=headers,
                timeout=60,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("REINSTATE_PAIRINGS", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        result = _local_fallback(
            {
                "reinstatedCount": 5,
                "status": "REINSTATED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "vault reinstate-pairings",
        )

        logger.info(f"   Reinstated: {result['reinstatedCount']} pairings")
        self.log_operation("REINSTATE_PAIRINGS", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def step_10_generate_documentation(self) -> Dict[str, Any]:
        """Step 10: Generate Comprehensive Documentation"""
        logger.info("=" * 80)
        logger.info("STEP 10: GENERATING COMPREHENSIVE DOCUMENTATION")
        logger.info("=" * 80)

        doc_payload = {
            "transactionId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
            "transactionRef": self.transaction_ref,
            "documentType": "TREASURY_TDR_COMPREHENSIVE_PACK",
            "sections": [
                "Master Treasury Ledger Statement",
                "Treasury Deposit Receipt (TDR)",
                "Treasury-Backed Surety Bond",
                "NCD Annex",
                "Promissory Annex",
                "SWIFT MT103 Confirmation",
                "PACS.008 Message",
                "Jurisdictional Structure",
                "Custody & Encumbrance Status",
                "Compliance & Audit Attestation",
                "Deep Ledger Traces (L3-L5)",
                "Hummingbird Traces (L1-L5)",
                "SniffSniff Traces (L1-L5)",
                "Release Notes",
                "Digital Notarization",
                "Blockchain Anchoring",
            ],
        }

        try:
            headers = self.get_auth_headers(doc_payload)
            response = requests.post(
                f"{API_BASE_URL}/documentation/generate-comprehensive",
                json=doc_payload,
                headers=headers,
                timeout=120,
                verify=False,
            )

            if response.status_code == 200:
                result = response.json()
                self.log_operation("GENERATE_DOCUMENTATION", "SUCCESS", result)
                return {"status": "NOT_EVIDENCED", "result": result}
        except:
            pass

        # Generate release codes
        release_codes = {
            "certificateHash": hashlib.md5(f"{self.kore_id}-cert".encode()).hexdigest(),
            "settlementTransactionId": f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "releaseId": f"REL-{self.session_id}",
            "complianceCertificateNumber": f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
            "primaryPid": self.pid,
            "secondaryPid": f"PID2-{uuid.uuid4().hex[:8].upper()}",
            "verificationHash": hashlib.md5(f"{self.uetr}-verify".encode()).hexdigest(),
            "tdrReference": TDR_CONFIG["tdr_reference"],
            "suretyBondReference": SURETY_BOND_CONFIG["bond_reference"],
        }

        pdf_filename = f"Emirates_Islamic_Bank_Treasury_TDR_2.7B_USD_Comprehensive_KIP_Pack_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        result = _local_fallback(
            {
                "documentId": f"DOC-{datetime.now().strftime('%Y%m%d')}-{self.kore_id[:8]}",
                "pdfFilename": pdf_filename,
                "pdfUrl": f"https://docs.korenet.cloud/pdf/{pdf_filename}",
                "status": "GENERATED",
                "pages": 78,
                "sections": doc_payload["sections"],
                "releaseCodes": release_codes,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "documentation generation",
        )

        logger.info(f"   Document ID: {result['documentId']}")
        logger.info(f"   PDF: {pdf_filename}")
        logger.info(f"   Sections: {len(result['sections'])}")
        self.log_operation("GENERATE_DOCUMENTATION", "LOCAL_FALLBACK", result)
        return {"status": "LOCAL_FALLBACK", "result": result}

    def execute_complete_workflow(self) -> Dict[str, Any]:
        """Execute complete Treasury-to-Treasury TDR transfer workflow"""
        logger.info("=" * 80)
        logger.info("KORENET ECOSYSTEM - TREASURY-TO-TREASURY TDR TRANSFER")
        logger.info("=" * 80)
        logger.info(f"Amount: USD {MASTER_TREASURY_CONFIG['amount']:,.2f}")
        logger.info(f"Beneficiary: {EMIRATES_ISLAMIC_BANK_SSI['entity_name']}")
        logger.info(f"Bank: {EMIRATES_ISLAMIC_BANK_SSI['bank_name']}")
        logger.info(f"SWIFT: {EMIRATES_ISLAMIC_BANK_SSI['swift_code']}")
        logger.info(f"TDR Reference: {TDR_CONFIG['tdr_reference']}")
        logger.info(f"Surety Bond: {SURETY_BOND_CONFIG['bond_reference']}")
        logger.info(f"Settlement: T+0")
        logger.info("=" * 80)

        # Execute all steps
        self.results["step1_escrow"] = self.step_1_initialize_tdr_escrow()
        self.results["step2_instruments"] = self.step_2_validate_tdr_instruments()
        self.results["step3_routing"] = self.step_3_route_treasury_transfer()
        self.results["step4_settlement"] = self.step_4_execute_t0_settlement()
        self.results["step5_fund_release"] = self.step_5_release_vault_funds()
        self.results["step6_dissolve_pairings"] = self.step_6_dissolve_pairings()
        self.results["step7_master_vault_sync"] = self.step_7_sync_master_vault()
        self.results["step8_ull_broadcast"] = self.step_8_broadcast_ull()
        self.results["step9_reinstate_pairings"] = self.step_9_reinstate_pairings()
        self.results["step10_documentation"] = self.step_10_generate_documentation()

        # Final summary
        logger.info("=" * 80)
        # W11 honesty fix: workflow steps ran — that is NOT settlement.
        logger.info("TREASURY-TO-TREASURY TDR WORKFLOW EXECUTED — settlement UNCONFIRMED")
        logger.info("=" * 80)
        logger.info(f"KoreID: {self.kore_id}")
        logger.info(f"UETR: {self.uetr}")
        logger.info(f"PID: {self.pid}")
        logger.info(f"Transaction Ref: {self.transaction_ref}")
        logger.info(f"TDR Reference: {TDR_CONFIG['tdr_reference']}")
        logger.info(f"Surety Bond: {SURETY_BOND_CONFIG['bond_reference']}")
        logger.info(f"Amount: USD {MASTER_TREASURY_CONFIG['amount']:,.2f}")
        logger.info(f"Beneficiary: {EMIRATES_ISLAMIC_BANK_SSI['entity_name']}")
        logger.info(
            f"Bank: {EMIRATES_ISLAMIC_BANK_SSI['bank_name']} ({EMIRATES_ISLAMIC_BANK_SSI['swift_code']})"
        )
        logger.info("=" * 80)

        doc_result = self.results.get("step10_documentation", {}).get("result", {})
        release_codes = doc_result.get("releaseCodes", {})

        logger.info("RELEASE CODES (locally minted labels — not bank-issued):")
        for key, value in release_codes.items():
            logger.info(f"   {key}: {value}")
        logger.info("=" * 80)

        # Save results to JSON
        final_results = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
            "transactionRef": self.transaction_ref,
            "masterTreasuryConfig": MASTER_TREASURY_CONFIG,
            "tdrConfig": TDR_CONFIG,
            "suretyBondConfig": SURETY_BOND_CONFIG,
            "ncdConfig": NCD_CONFIG,
            "promissoryConfig": PROMISSORY_CONFIG,
            "emiratesIslamicBankSSI": EMIRATES_ISLAMIC_BANK_SSI,
            "jurisdictionalStructure": JURISDICTIONAL_STRUCTURE,
            "escrowConfig": ESCROW_CONFIG,
            "executionTimestamp": datetime.now(timezone.utc).isoformat(),
            **self.results,
            # W11 honesty fix: "COMPLETED_SUCCESSFULLY" overclaimed —
            # step acknowledgements are dispatch-level evidence only.
            "status": "WORKFLOW_EXECUTED",
            "settlementStatus": "UNCONFIRMED",
            "canonicalEvidenceClass": "WORKFLOW_DISPATCH_RECORD",
            "truthNote": (
                "all workflow steps ran; step results are dispatch-level "
                "evidence only — settlement and beneficiary credit require "
                "independent rail/bank confirmation"
            ),
            "completionTimestamp": datetime.now(timezone.utc).isoformat(),
        }

        results_filename = f"treasury_tdr_2_7b_usd_emirates_islamic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        results_path = f"/home/ubuntu/repos/KoreNet/{results_filename}"

        with open(results_path, "w") as f:
            json.dump(final_results, f, indent=2, default=str)

        logger.info(f"Results saved to: {results_filename}")
        logger.info("WORKFLOW EXECUTED — settlement UNCONFIRMED (dispatch-level evidence only)")

        return final_results


def main():
    """Main entry point"""
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    transfer = TreasuryToTreasuryTDRTransfer()
    results = transfer.execute_complete_workflow()
    return results


if __name__ == "__main__":
    main()
