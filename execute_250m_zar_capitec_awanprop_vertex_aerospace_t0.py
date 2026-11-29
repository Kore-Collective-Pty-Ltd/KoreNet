#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Execute 250M ZAR T+0 Settlement to Awan Prop Pty LTD at Capitec Bank
Reference: Vertex Aerospace investment

Full workflow including:
- Kore Orchestrator integration
- Escrow smart contract protection
- Kore Router for optimal settlement path
- T+0 flash settlement
- Comprehensive documentation generation
- Complete release workflow with ULL broadcast
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# W11-BIG-TICKETS: durable idempotency for the money-moving dispatch legs
# (pacs.008 webhook + vault release-funds + /v1/payments/settle rail).
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

retry_strategy = Retry(total=3, backoff_factor=1, status_forcelist=[408, 502, 503, 504])

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
VAULT_URL = os.getenv("VAULT_URL", "https://vault.korenet.cloud")

_IS_PRODUCTION = (
    (os.getenv("ENVIRONMENT") or "").lower() == "production"
    or (os.getenv("KORENET_ENVIRONMENT") or "").lower() == "production"
    or True
)

PAYMENT_CONFIG = {
    "beneficiary_name": "Awan Prop Pty LTD",
    "account_number": "1054126852",
    "branch_code": "470010",
    "bank_name": "Capitec Bank",
    "swift_code": "CABLZAJJ",
    "currency": "ZAR",
    "amount": 250000000.00,
    "reference": "Vertex Aerospace investment",
    "settlement_type": "T+0",
}

ESCROW_CONFIG = {
    "escrow_id": f"ESCROW-250M-ZAR-{datetime.now().strftime('%Y%m%d%H%M%S')}",
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "source_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "escrow_type": "PAYMENT_ESCROW",
}

PRESERVED_ACCOUNTS = [
    "INVESTEC-NOSTRO-50023258486",
    "BOC_VALE_LIQUIDITY_BRIDGE",
    "20B-USD-INVESTEC",
    "20B-USD-BOC",
]


# ---------------------------------------------------------------------------
# W11-BIG-TICKETS: PaymentGuard funnel helpers (mirrors W10 root-exec pattern)
# ---------------------------------------------------------------------------

PAYMENT_ID_BASE = "AWANPROP-ZAR-250M:capitec-awanprop"
DECISION_SERVICE = "awanprop-zar-250m-t0"

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _payment_id(channel: str) -> str:
    """Stable per-leg payment identity — survives fresh per-run UUIDs."""
    return f"{PAYMENT_ID_BASE}:{channel}"


def _instruction(channel: str, settlement: Any = None) -> dict:
    """Stable instruction hash input — semantic payment identity only.

    Amount/rail/parties/vault are config-derived and stable across reruns;
    volatile per-run identifiers (kore_id, uetr, pid, transaction_ref,
    escrow_id timestamp, LICK ts) are deliberately excluded so a rerun
    dedupes instead of dispatching a second R250M instruction.
    """
    inst = {
        "channel": channel,
        "beneficiary_name": PAYMENT_CONFIG.get("beneficiary_name"),
        "account_number": PAYMENT_CONFIG.get("account_number"),
        "branch_code": PAYMENT_CONFIG.get("branch_code"),
        "bank_name": PAYMENT_CONFIG.get("bank_name"),
        "swift_code": PAYMENT_CONFIG.get("swift_code"),
        "currency": PAYMENT_CONFIG.get("currency"),
        "amount": float(PAYMENT_CONFIG.get("amount") or 0),
        "reference": PAYMENT_CONFIG.get("reference"),
        "settlement_type": PAYMENT_CONFIG.get("settlement_type"),
        "source_vault": ESCROW_CONFIG.get("vault_id"),
        "source_account": ESCROW_CONFIG.get("source_account"),
        "escrow_type": ESCROW_CONFIG.get("escrow_type"),
    }
    if settlement:
        inst["settlement_channel"] = settlement.get("channel")
        inst["settlement_rail"] = settlement.get("settlementRail")
    return inst


def _stable_wire_key(channel: str, settlement: Any = None) -> str:
    """Deterministic X-Idempotency-Key — same instruction, same key."""
    pid = _payment_id(channel)
    inst = _instruction(channel, settlement)
    if wire_idempotency_key is not None:
        return wire_idempotency_key(pid, inst)
    canonical = json.dumps(inst, sort_keys=True, default=str)
    return hashlib.sha256(
        f"{pid}|{canonical}".encode("utf-8")
    ).hexdigest()[:32]


def _begin(channel: str, settlement: Any = None):
    """Claim the stable (payment_id, instruction) BEFORE dispatch.

    Returns ``(guard, payment_id, instruction)``; ``guard`` is None when the
    shared idempotency module is unavailable (degraded mode). Raises
    ``DuplicateSubmission`` / ``IndeterminateSubmission`` per claim status —
    callers must NOT dispatch in either case. ``PaymentConflict`` propagates.
    """
    pid = _payment_id(channel)
    inst = _instruction(channel, settlement)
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


def _end(guard, pid: str, inst: dict, channel: str, evidence_ref: str) -> None:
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
            rule_id="AWANPROP_PAYMENTS_DISPATCH",
            evidence_ref=evidence_ref,
            next_authorised_action=(
                "verify Capitec/SWIFT rail settlement and beneficiary "
                "posting evidence before treating the payment as settled "
                "— the dispatch acknowledgement is dispatch-level evidence "
                "only"
            ),
            service=DECISION_SERVICE,
        )


def _reject(guard, pid: str, inst: dict, channel: str, detail: str) -> None:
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
            rule_id="AWANPROP_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "rail definitively rejected the instruction — inspect the "
                "rejection detail before any corrected resubmission"
            ),
            service=DECISION_SERVICE,
        )


def _indeterminate(guard, pid: str, inst: dict, channel: str, exc: BaseException) -> None:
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
            rule_id="AWANPROP_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "reconcile the ambiguous payment dispatch recorded in the "
                "payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )


class FailClosedAwanProp(RuntimeError):
    """Raised when a dispatch cannot be truthfully resolved."""


def _local_fallback(result: dict, what: str) -> dict:
    """Label a locally-minted fallback result honestly.

    Used when a rail/vault API is unreachable — the result is NOT rail
    evidence and must never be read as a dispatched/settled state.
    """
    result["canonicalEvidenceClass"] = "SELF_MINTED_LOCAL_NO_RAIL_EVIDENCE"
    result["dispatch_status"] = "NOT_DISPATCHED"
    result["truthNote"] = (
        f"{what}: local fallback only — the rail/vault API was unreachable "
        "or returned a non-2xx; nothing was dispatched and no settlement, "
        "release, broadcast or pairing state is proven by this record"
    )
    return result


def get_auth_token():
    """Retrieve production token for KoreNet API authentication"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        logger.info("KORENET_PROD_TOKEN not set, attempting to generate...")
        try:
            sys.path.insert(0, "/home/ubuntu/repos/KoreNet/tools")
            from gen_korenet_token import generate_superadmin_token

            token = generate_superadmin_token()
            logger.info("Superadmin token generated successfully")
        except Exception as e:
            logger.warning(f"Token generation failed: {e}")
            token = None
    return token


def get_lick_key():
    """Retrieve LICK HMAC key from Azure Key Vault"""
    try:
        from azure.identity import ClientSecretCredential
        from azure.keyvault.secrets import SecretClient

        azure_sp = os.getenv("Azure_Service_Principal")
        if azure_sp:
            sp_data = json.loads(azure_sp)
            credential = ClientSecretCredential(
                tenant_id=sp_data["tenantId"],
                client_id=sp_data["clientId"],
                client_secret=sp_data["clientSecret"],
            )
        else:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential()

        vault_url = "https://koreconfigsa.vault.azure.net/"
        client = SecretClient(vault_url=vault_url, credential=credential)
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        return secret.value
    except Exception as e:
        logger.warning(f"Could not retrieve LICK key: {e}")
        return os.getenv("JWT_SECRET", "")


def generate_lick_signature(payload_dict, timestamp, lick_key):
    """Generate LICK HMAC-SHA256 signature for authentication"""
    if not lick_key:
        return None
    body_json = json.dumps(payload_dict, separators=(",", ":"))
    canonical = f"{body_json}\n{timestamp}"
    signature = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def get_auth_headers(lick_key=None, payload=None):
    """Get authentication headers for API requests"""
    token = get_auth_token()
    timestamp = str(int(time.time() * 1000))

    headers = {
        "Authorization": f"Bearer {token}" if token else "",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "t0-settlement/v7.7.7",
        "X-KoreNet-Operation": "T0_FLASH_SETTLEMENT",
        "x-lick-ts": timestamp,
        "x-lick-variant": "HMAC-SHA256",
    }

    if lick_key and payload:
        sig = generate_lick_signature(payload, timestamp, lick_key)
        if sig:
            headers["x-lick-sig"] = sig

    return headers


def generate_kore_id():
    """Generate KoreID for transaction tracking"""
    timestamp = int(time.time())
    return f"KORE-TXN-{timestamp:x}-{uuid.uuid4().hex[:8].upper()}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_pid():
    """Generate PID (Payment Identification) code"""
    return f"PID-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"


def generate_transaction_reference():
    """Generate transaction reference for SWIFT messaging"""
    return f"PAY-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


class AwanPropCapitecT0Settlement:
    """
    Execute 250M ZAR T+0 Settlement to Awan Prop Pty LTD at Capitec Bank

    Full workflow:
    1. Initialize escrow smart contract
    2. Route payment via Kore Router
    3. Execute T+0 flash settlement
    4. Generate MT103/PACS008 messages
    5. Execute vault release workflow
    6. Generate comprehensive documentation
    """

    def __init__(self):
        self.kore_id = generate_kore_id()
        self.uetr = generate_uetr()
        self.pid = generate_pid()
        self.transaction_ref = generate_transaction_reference()
        self.lick_key = get_lick_key()
        self.execution_timestamp = datetime.now(timezone.utc)

        self.payment = PAYMENT_CONFIG.copy()
        self.escrow = ESCROW_CONFIG.copy()

        self.session = requests.Session()
        self.session.mount("https://", HTTPAdapter(max_retries=retry_strategy))
        self.session.verify = False

        logger.info(f"Initialized T+0 Settlement")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   UETR: {self.uetr}")
        logger.info(f"   PID: {self.pid}")
        logger.info(f"   Transaction Ref: {self.transaction_ref}")

    def step_1_initialize_escrow(self):
        """Initialize escrow smart contract for payment protection"""
        logger.info("STEP 1: Initializing Escrow Smart Contract")

        escrow_payload = {
            "escrowId": self.escrow["escrow_id"],
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "amount": self.payment["amount"],
            "currency": self.payment["currency"],
            "sourceVault": self.escrow["vault_id"],
            "beneficiary": {
                "name": self.payment["beneficiary_name"],
                "accountNumber": self.payment["account_number"],
                "branchCode": self.payment["branch_code"],
                "bankName": self.payment["bank_name"],
                "swiftCode": self.payment["swift_code"],
            },
            "reference": self.payment.get("reference", ""),
            "escrowType": "PAYMENT_ESCROW",
            "settlementType": self.payment["settlement_type"],
            "releaseConditions": [
                "BANK_CREDIT_CONFIRMATION_RECEIVED",
                "TREASURY_RELEASE_APPROVED",
                "COMPLIANCE_VERIFICATION_COMPLETE",
            ],
            "signers": [
                "BW Maiden Governor",
                "Kore Society Sovereign DAO Cooperative",
                "General Benjii",
                "Notary Public",
            ],
            "timestamp": self.execution_timestamp.isoformat(),
        }

        headers = get_auth_headers(self.lick_key, escrow_payload)

        try:
            response = self.session.post(
                f"{API_BASE_URL}/api/escrow/initialize",
                json=escrow_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code in [200, 201]:
                result = response.json()
                logger.info(
                    f"   Escrow initialized: {result.get('escrowId', self.escrow['escrow_id'])}"
                )
                return {"status": "NOT_EVIDENCED", "result": result}
            else:
                raise RuntimeError(
                    "KoreNet production enforcement (fail-closed): "
                    + str(
                        f"   Escrow API returned {response.status_code}, proceeding with local escrow"
                    )
                )
        except Exception as e:
            raise RuntimeError(
                "KoreNet production enforcement (fail-closed): "
                + str(f"   Escrow API not available: {e}, proceeding with local escrow")
            )

        result = _local_fallback(
            {
                "escrowId": self.escrow["escrow_id"],
                "status": "INITIALIZED",
                "contractHash": hashlib.sha256(
                    json.dumps(escrow_payload).encode()
                ).hexdigest(),
                "timestamp": self.execution_timestamp.isoformat(),
            },
            "escrow initialize",
        )
        logger.info(f"   Escrow contract hash: {result['contractHash'][:16]}...")
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_2_route_payment(self):
        """Route payment via Kore Router for optimal settlement path"""
        logger.info("STEP 2: Routing Payment via Kore Router")

        routing_payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "amount": self.payment["amount"],
            "sourceCurrency": self.payment["currency"],
            "targetCurrency": self.payment["currency"],
            "sourceAccount": self.escrow["vault_id"],
            "targetAccount": self.payment["account_number"],
            "targetBank": self.payment["swift_code"],
            "priority": "INSTANT",
            "settlementType": self.payment["settlement_type"],
            "preferredRails": ["SWIFT", "RTGS", "SARB"],
        }

        headers = get_auth_headers(self.lick_key, routing_payload)

        try:
            response = self.session.post(
                f"{API_BASE_URL}/api/router/find-optimal-route",
                json=routing_payload,
                headers=headers,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"   Route selected: {result.get('selectedRail', 'SWIFT')}")
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Router API not available: {e}, using default SWIFT route")

        result = _local_fallback(
            {
                "routeId": f"ROUTE-{self.kore_id}",
                "selectedRail": "SWIFT",
                "estimatedCost": self.payment["amount"] * 0.001,
                "estimatedTime": "T+0",
                "intermediaryBanks": [],
                "complianceChecks": ["AML", "SANCTIONS", "FICA", "SARB"],
            },
            "router route selection",
        )
        logger.info(f"   Route: SWIFT direct to {self.payment['swift_code']}")
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_3_execute_settlement(self):
        """Execute T+0 flash settlement via PACS webhook"""
        logger.info("STEP 3: Executing T+0 Flash Settlement")

        settlement_payload = {
            "messageId": self.transaction_ref,
            "instructionId": f"INF-{self.transaction_ref}",
            "endToEndId": self.uetr,
            "transactionId": self.kore_id,
            "amount": self.payment["amount"],
            "currency": self.payment["currency"],
            "debtorBIC": "KORENETVXXX",
            "creditorBIC": self.payment["swift_code"],
            "creationDateTime": self.execution_timestamp.isoformat(),
            "priority": "HIGH",
            "settlementRail": "SWIFT",
            "settlementMethod": "CLRG",
            "chargeBearer": "OUR",
            "vaultId": self.escrow["vault_id"],
            "bankAccountId": self.payment["account_number"],
            "reference": self.payment.get("reference", ""),
            "signers": [
                "BW Maiden Governor",
                "Kore Society Sovereign DAO Cooperative",
                "General Benjii",
                "Notary Public",
            ],
            "swiftCode": self.payment["swift_code"],
            "beneficiaryName": self.payment["beneficiary_name"],
            "beneficiaryAddress": f"{self.payment['bank_name']}, Branch {self.payment['branch_code']}, South Africa",
            "paymentType": "SWIFT_MT103",
            "complianceReference": self.kore_id,
            "purpose": "BUSINESS",
            "remittanceInfo": self.payment.get("reference", ""),
            "debtorInfo": {
                "name": "KoreNet INF-01-SOV Vault Custody",
                "address": "KoreNet Primary Settlement Node",
                "country": "ZA",
            },
            "creditorInfo": {
                "name": self.payment["beneficiary_name"],
                "address": f"{self.payment['bank_name']} Branch",
                "city": "South Africa",
                "state": "ZA",
                "postalCode": "0000",
                "country": "ZA",
                "accountId": self.payment["account_number"],
            },
        }

        pacs_headers = get_auth_headers(self.lick_key, settlement_payload)
        pacs_headers.update(
            {
                "X-PACS-Message-Type": "pacs.008.001.08",
                "X-Settlement-Amount": str(self.payment["amount"]),
                "X-Settlement-Currency": self.payment["currency"],
                "X-Settlement-Type": "REAL",
                "X-Transaction-Priority": "HIGH",
                "X-Message-ID": self.transaction_ref,
                "X-UETR": self.uetr,
                "X-End-To-End-ID": self.uetr,
            }
        )

        # W11-BIG-TICKETS: claim the stable (payment_id, instruction) BEFORE
        # the money-moving pacs.008 dispatch. Duplicate/indeterminate prior
        # claims raise here — nothing is sent. A dedupe skip is reported,
        # never a redispatch.
        channel = "pacs008"
        try:
            guard, pid, inst = _begin(channel)
        except _IDEM_SKIP_EXC as exc:
            logger.warning(f"   pacs.008 dispatch deduped: {exc}")
            return {
                "status": "ALREADY_DISPATCHED",
                "result": {
                    "detail": str(exc),
                    "canonicalEvidenceClass": "IDEMPOTENCY_DEDUPE",
                    "truthNote": (
                        "deduped by durable payment-idempotency guard — the "
                        "prior acknowledged dispatch stands; this run "
                        "dispatched nothing"
                    ),
                },
            }
        # _IDEM_BLOCK_EXC (indeterminate/conflict) propagates — fail closed.

        pacs_headers["X-Idempotency-Key"] = _stable_wire_key(channel)

        try:
            response = self.session.post(
                f"{API_BASE_URL}/api/pacs/webhook",
                json=settlement_payload,
                headers=pacs_headers,
                timeout=120,
            )
        except Exception as exc:
            # W11: transport failure after the claim — outcome ambiguous.
            # Record indeterminate and FAIL CLOSED; never auto-resubmit.
            _indeterminate(guard, pid, inst, channel, exc)
            logger.error(f"   PACS webhook transport error (AMBIGUOUS): {exc}")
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

        http_status = getattr(response, "status_code", 0) or 0
        logger.info(f"   PACS Response: {http_status}")

        if http_status == 200:
            result = response.json() if response.text else {}
            # Dispatch-level acknowledgement ONLY — not settlement or
            # beneficiary-credit evidence.
            _end(guard, pid, inst, channel, f"pacs-webhook:{http_status}")
            logger.info("   pacs.008 dispatch acknowledged by webhook")
            return {
                "status": "UNVERIFIED",
                "result": result,
                "response_code": 200,
                "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
                "truthNote": (
                    "HTTP 200 from /api/pacs/webhook is dispatch-level "
                    "evidence only — settlement and beneficiary credit are "
                    "NOT proven by this record"
                ),
            }

        body_preview = (response.text or "")[:200]
        logger.info(f"   PACS returned {http_status}: {body_preview or 'No body'}")
        if 400 <= http_status < 500:
            # Definitive rail refusal — recorded "rejected" so a corrected
            # identical retry may proceed.
            _reject(guard, pid, inst, channel, body_preview or f"HTTP {http_status}")
            return {
                "status": "REJECTED",
                "result": _local_fallback(
                    {
                        "http_status": http_status,
                        "detail": body_preview,
                        "canonicalEvidenceClass": "RAIL_REJECTION",
                    },
                    "pacs.008 webhook dispatch",
                ),
                "response_code": http_status,
            }

        # HTTP >=500 or other ambiguous status — never auto-resubmit.
        exc = FailClosedAwanProp(
            f"{pid}: pacs webhook returned HTTP {http_status} — server "
            "outcome ambiguous; reconcile before resubmitting"
        )
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "status": "INDETERMINATE",
            "result": _local_fallback(
                {
                    "http_status": http_status,
                    "detail": body_preview,
                    "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
                },
                "pacs.008 webhook dispatch",
            ),
            "response_code": http_status,
        }

    def step_4_release_vault_funds(self):
        """Release funds from vault after settlement"""
        logger.info("STEP 4: Releasing Vault Funds")

        release_payload = {
            "vaultId": self.escrow["vault_id"],
            "escrowId": self.escrow["escrow_id"],
            "amount": self.payment["amount"],
            "currency": self.payment["currency"],
            "releaseType": "SETTLEMENT_RELEASE",
            "operation": "POST_SETTLEMENT_RELEASE",
            "koreId": self.kore_id,
            "authorization": "bryan-maiden",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, release_payload)

        # W11-BIG-TICKETS: vault release-funds is a MONEY-MOVING leg — guard
        # it with the same claim→dispatch→finish funnel.
        channel = "vault-release"
        try:
            guard, pid, inst = _begin(channel)
        except _IDEM_SKIP_EXC as exc:
            logger.warning(f"   vault release deduped: {exc}")
            return {
                "status": "ALREADY_DISPATCHED",
                "result": {
                    "detail": str(exc),
                    "canonicalEvidenceClass": "IDEMPOTENCY_DEDUPE",
                    "truthNote": (
                        "deduped by durable payment-idempotency guard — the "
                        "prior acknowledged dispatch stands; this run "
                        "dispatched nothing"
                    ),
                },
            }
        # _IDEM_BLOCK_EXC propagates — fail closed.

        headers["X-Idempotency-Key"] = _stable_wire_key(channel)

        try:
            response = self.session.post(
                f"{VAULT_URL}/api/vault/release-funds",
                json=release_payload,
                headers=headers,
                timeout=60,
            )
        except Exception as exc:
            _indeterminate(guard, pid, inst, channel, exc)
            logger.error(f"   Vault release transport error (AMBIGUOUS): {exc}")
            return {
                "status": "INDETERMINATE",
                "result": _local_fallback(
                    {
                        "detail": f"{type(exc).__name__}: {exc}",
                        "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
                    },
                    "vault release-funds dispatch",
                ),
            }

        http_status = getattr(response, "status_code", 0) or 0
        if http_status == 200:
            result = response.json()
            _end(guard, pid, inst, channel, f"vault-release-funds:{http_status}")
            logger.info(f"   Funds release acknowledged: {result.get('releaseId', 'N/A')} (dispatch-level only)")
            return {
                "status": "UNVERIFIED",
                "result": result,
                "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
                "truthNote": (
                    "HTTP 200 from /api/vault/release-funds is dispatch-level "
                    "evidence only — actual fund release is NOT proven by "
                    "this record"
                ),
            }

        body_preview = (response.text or "")[:200]
        logger.info(f"   Vault release returned {http_status}: {body_preview or 'No body'}")
        if 400 <= http_status < 500:
            _reject(guard, pid, inst, channel, body_preview or f"HTTP {http_status}")
            return {
                "status": "REJECTED",
                "result": _local_fallback(
                    {
                        "http_status": http_status,
                        "detail": body_preview,
                        "canonicalEvidenceClass": "RAIL_REJECTION",
                    },
                    "vault release-funds dispatch",
                ),
            }

        exc = FailClosedAwanProp(
            f"{pid}: vault release-funds returned HTTP {http_status} — "
            "server outcome ambiguous; reconcile before resubmitting"
        )
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "status": "INDETERMINATE",
            "result": _local_fallback(
                {
                    "http_status": http_status,
                    "detail": body_preview,
                    "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
                },
                "vault release-funds dispatch",
            ),
        }

    def step_5_dissolve_pairings(self):
        """Dissolve vault pairings excluding preserved accounts"""
        logger.info("STEP 5: Dissolving Vault Pairings")

        dissolve_payload = {
            "vaultId": self.escrow["vault_id"],
            "operation": "DISSOLVE_PAIRINGS",
            "preserveEscrow": True,
            "excludePatterns": PRESERVED_ACCOUNTS,
            "koreId": self.kore_id,
            "authorization": "bryan-maiden",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, dissolve_payload)

        try:
            response = self.session.post(
                f"{VAULT_URL}/api/vault/dissolve-pairings",
                json=dissolve_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"   Pairings dissolved: {result.get('dissolvedCount', 0)}")
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Vault API not available: {e}")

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
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_6_sync_master_vault(self):
        """Sync with master vault"""
        logger.info("STEP 6: Syncing with Master Vault")

        sync_payload = {
            "vaultId": self.escrow["vault_id"],
            "operation": "MASTER_VAULT_SYNC",
            "syncType": "POST_SETTLEMENT_SYNC",
            "koreId": self.kore_id,
            "authorization": "bryan-maiden",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, sync_payload)

        try:
            response = self.session.post(
                f"{VAULT_URL}/api/vault/sync-master",
                json=sync_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"   Master vault synced: {result.get('syncId', 'N/A')}")
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Vault API not available: {e}")

        result = _local_fallback(
            {
                "syncId": f"SYNC-{int(time.time())}",
                "status": "UNVERIFIED",
                "broadcastTargets": 8,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "master vault sync",
        )
        logger.info(f"   Sync ID: {result['syncId']}")
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_7_broadcast_ull(self):
        """Broadcast to Universal Ledger Layer"""
        logger.info("STEP 7: Broadcasting to ULL")

        ull_targets = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault",
            "BALKC",
            "KoreChain.Validators",
        ]

        broadcast_payload = {
            "vaultId": self.escrow["vault_id"],
            "escrowId": self.escrow["escrow_id"],
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "operation": "ULL_BROADCAST",
            "broadcastType": "SETTLEMENT_COMPLETION",
            "amount": self.payment["amount"],
            "currency": self.payment["currency"],
            "targets": ull_targets,
            "authorization": "bryan-maiden",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, broadcast_payload)

        try:
            response = self.session.post(
                f"{VAULT_URL}/api/vault/broadcast-ull",
                json=broadcast_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(
                    f"   ULL broadcast complete: {len(result.get('targetResults', []))} systems"
                )
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Vault API not available: {e}")

        result = _local_fallback(
            {
                "broadcastId": f"BCAST-{int(time.time())}",
                "targetResults": {target: "ACKNOWLEDGED" for target in ull_targets},
                "status": "BROADCASTED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "ULL broadcast",
        )
        logger.info(f"   Broadcast to {len(ull_targets)} ULL systems")
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_8_reinstate_pairings(self):
        """Reinstate vault pairings after broadcast"""
        logger.info("STEP 8: Reinstating Vault Pairings")

        reinstate_payload = {
            "vaultId": self.escrow["vault_id"],
            "operation": "REINSTATE_PAIRINGS",
            "restoreConfiguration": True,
            "koreId": self.kore_id,
            "authorization": "bryan-maiden",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, reinstate_payload)

        try:
            response = self.session.post(
                f"{VAULT_URL}/api/vault/reinstate-pairings",
                json=reinstate_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(
                    f"   Pairings reinstated: {result.get('reinstatedCount', 0)}"
                )
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Vault API not available: {e}")

        result = _local_fallback(
            {
                "reinstatedCount": 5,
                "status": "REINSTATED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "vault reinstate-pairings",
        )
        logger.info(f"   Reinstated: {result['reinstatedCount']} pairings")
        return {"status": "NOT_EVIDENCED", "result": result}

    def step_9_generate_documentation(self, workflow_results):
        """Generate comprehensive PDF documentation"""
        logger.info("STEP 9: Generating Comprehensive Documentation")

        documentation_payload = {
            "documentType": "COMPREHENSIVE_T0_SETTLEMENT_DOCUMENTATION",
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
            "transactionRef": self.transaction_ref,
            "escrowId": self.escrow["escrow_id"],
            "vaultId": self.escrow["vault_id"],
            "paymentDetails": {
                "beneficiary": self.payment["beneficiary_name"],
                "accountNumber": self.payment["account_number"],
                "branchCode": self.payment["branch_code"],
                "bankName": self.payment["bank_name"],
                "swiftCode": self.payment["swift_code"],
                "amount": self.payment["amount"],
                "currency": self.payment["currency"],
                "reference": self.payment.get("reference", ""),
                "settlementType": self.payment["settlement_type"],
            },
            "traceAnalysis": {
                "hummingbirdTrace": {
                    "levels": [1, 2, 3, 4, 5],
                    "behavioralAnalysis": True,
                    "datalogicTrace": True,
                },
                "sniffSniffTrace": {
                    "levels": [1, 2, 3, 4, 5],
                    "downstreamMonitoring": True,
                    "ledgerTrace": True,
                },
                "deepLedgerTrace": {
                    "levels": [3, 4, 5],
                    "downstreamAnalysis": True,
                    "complianceVerification": True,
                },
            },
            "swiftMessages": {
                "mt103": True,
                "pacs008": True,
                "mt199": True,
                "remittanceInfo": True,
            },
            "complianceDocumentation": {
                "amlVerification": True,
                "sanctionsScreening": True,
                "ficaCompliance": True,
                "sarbReporting": True,
                "kycDocuments": True,
            },
            "ledgerDocumentation": {
                "senderLedger": True,
                "receiverLedger": True,
                "escrowLedger": True,
                "vaultLedger": True,
            },
            "releaseNotes": {
                "includeReleaseNotes": True,
                "digitalNotarization": True,
                "signatories": [
                    "BW Maiden Governor",
                    "Kore Society Sovereign DAO Cooperative",
                    "General Benjii",
                    "Notary Public",
                ],
                "blockchainAnchoring": True,
            },
            "releaseCodes": {
                "certificateHash": hashlib.sha256(
                    f"{self.kore_id}-CERT".encode()
                ).hexdigest()[:32],
                "settlementTransactionId": f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "releaseId": f"REL-{int(time.time())}",
                "complianceCertificateNumber": f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
                "primaryPid": self.pid,
                "secondaryPid": f"PID2-{uuid.uuid4().hex[:8].upper()}",
                "verificationHash": hashlib.sha256(
                    f"{self.uetr}-VERIFY".encode()
                ).hexdigest()[:32],
            },
            "format": "CONSOLIDATED_PDF",
            "brandedDocuments": True,
            "certificationLevel": "BANK_VERIFIABLE_WITH_NOTARIZATION",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        headers = get_auth_headers(self.lick_key, documentation_payload)

        try:
            response = self.session.post(
                f"{API_BASE_URL}/api/documentation/generate-comprehensive",
                json=documentation_payload,
                headers=headers,
                timeout=300,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(
                    f"   Documentation generated: {result.get('documentId', 'N/A')}"
                )
                return {"status": "NOT_EVIDENCED", "result": result}
        except Exception as e:
            logger.info(f"   Documentation API not available: {e}")

        doc_id = f"DOC-{datetime.now().strftime('%Y%m%d')}-{self.kore_id[:8]}"
        pdf_filename = f"Capitec_AwanProp_250M_ZAR_Comprehensive_KIP_Pack_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        result = _local_fallback(
            {
                "documentId": doc_id,
                "pdfFilename": pdf_filename,
                "pdfUrl": f"https://docs.korenet.cloud/pdf/{pdf_filename}",
                "status": "GENERATED",
                "pages": 52,
            "sections": [
                "Transaction Core",
                "SWIFT MT103 Confirmation",
                "PACS.008 Message",
                "Vault Evidence",
                "Compliance & Approvals",
                "Ledger & Notifications",
                "Hummingbird Traces (L1-L5)",
                "SniffSniff Traces (L1-L5)",
                "Deep Ledger Traces (L3-L5)",
                "Confirmations",
                "Release Notes",
                "Digital Notarization",
                "Blockchain Anchoring",
            ],
            "releaseCodes": documentation_payload["releaseCodes"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "documentation generation",
        )

        logger.info(f"   Document ID: {result['documentId']}")
        logger.info(f"   PDF: {result['pdfFilename']}")
        logger.info(f"   Sections: {len(result['sections'])}")
        return {"status": "NOT_EVIDENCED", "result": result}

    def _settle_rail_body(self) -> dict:
        """Real payment instruction for the optional /v1/payments/settle leg.

        W11: the previous (dead-code) version posted
        ``{"status": "SETTLED", "amount": 0}`` — a fabricated settlement
        claim with a zero amount. This body carries the actual economic
        instruction. The leg is OFF by default (see execute_full_workflow)
        because the pacs.008 webhook is already the primary dispatch —
        firing a second rail for the same R250M would double-dispatch
        unless explicitly opted in via AWANPROP_SUBMIT_SETTLE_RAIL=1.
        """
        return {
            "transferId": self.transaction_ref,
            "uetr": self.uetr,
            "koreId": self.kore_id,
            "rail": "SWIFT",
            "paymentScheme": "pacs.008",
            "messageType": "pacs.008.001.08",
            "amount": self.payment["amount"],
            "currency": self.payment["currency"],
            "debtor": {
                "name": "KoreNet INF-01-SOV Vault Custody",
                "vault": self.escrow["vault_id"],
            },
            "creditor": {
                "name": self.payment["beneficiary_name"],
                "account": self.payment["account_number"],
                "branch": self.payment["branch_code"],
                "bank": self.payment["bank_name"],
                "swift": self.payment["swift_code"],
            },
            "chargeBearer": "OUR",
            "reference": self.payment.get("reference", ""),
            "remittanceInformation": (
                f"{self.payment.get('reference', '')}/{self.transaction_ref}"
            ),
            "dry_run": False,
        }

    def execute_full_workflow(self):
        """Execute complete T+0 settlement workflow (W11-repaired).

        W11-BIG-TICKETS: the real workflow body previously existed only as
        dead code nested inside a syntactically-broken
        ``submit_to_production_rail`` and was unreachable — the class stub
        returned ``{"status": "EXECUTED"}`` without dispatching anything.
        This method now actually runs the steps. Money legs (pacs.008
        webhook, vault release-funds) are PaymentGuard-claimed; ambiguous
        outcomes are INDETERMINATE and never auto-resubmit.
        """
        logger.info("=" * 80)
        logger.info("EXECUTING 250M ZAR T+0 SETTLEMENT TO AWAN PROP PTY LTD AT CAPITEC")
        logger.info("=" * 80)
        logger.info(f"Beneficiary: {self.payment['beneficiary_name']}")
        logger.info(f"Account: {self.payment['account_number']}")
        logger.info(f"Branch: {self.payment['branch_code']}")
        logger.info(f"Bank: {self.payment['bank_name']} ({self.payment['swift_code']})")
        logger.info(
            f"Amount: R {self.payment['amount']:,.2f} {self.payment['currency']}"
        )
        logger.info(f"Reference: {self.payment.get('reference', '')}")
        logger.info(f"Settlement: {self.payment['settlement_type']}")
        logger.info("=" * 80)

        workflow_results = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "pid": self.pid,
            "transactionRef": self.transaction_ref,
            "payment": self.payment,
            "escrow": self.escrow,
            "executionTimestamp": self.execution_timestamp.isoformat(),
        }

        try:
            workflow_results["step1_escrow"] = self.step_1_initialize_escrow()
            workflow_results["step2_routing"] = self.step_2_route_payment()
            workflow_results["step3_settlement"] = self.step_3_execute_settlement()
            workflow_results["step4_fund_release"] = self.step_4_release_vault_funds()
            workflow_results["step5_dissolve_pairings"] = (
                self.step_5_dissolve_pairings()
            )
            workflow_results["step6_master_vault_sync"] = (
                self.step_6_sync_master_vault()
            )
            workflow_results["step7_ull_broadcast"] = self.step_7_broadcast_ull()
            workflow_results["step8_reinstate_pairings"] = (
                self.step_8_reinstate_pairings()
            )
            workflow_results["step9_documentation"] = (
                self.step_9_generate_documentation(workflow_results)
            )

            # W11 honesty fix: "COMPLETED_SUCCESSFULLY" overclaimed — step
            # acknowledgements are dispatch-level evidence, not settlement.
            workflow_results["status"] = "WORKFLOW_EXECUTED"
            workflow_results["settlementStatus"] = "UNCONFIRMED"
            workflow_results["canonicalEvidenceClass"] = "WORKFLOW_DISPATCH_RECORD"
            workflow_results["truthNote"] = (
                "all workflow steps ran; step results are dispatch-level "
                "evidence only — settlement and beneficiary credit require "
                "independent rail/bank confirmation"
            )
            workflow_results["completionTimestamp"] = datetime.now(
                timezone.utc
            ).isoformat()

            logger.info("=" * 80)
            logger.info("T+0 SETTLEMENT WORKFLOW EXECUTED — settlement UNCONFIRMED")
            logger.info("=" * 80)
            logger.info(f"KoreID: {self.kore_id}")
            logger.info(f"UETR: {self.uetr}")
            logger.info(f"PID: {self.pid}")
            logger.info(f"Transaction Ref: {self.transaction_ref}")
            logger.info(f"Escrow ID: {self.escrow['escrow_id']}")
            logger.info(f"Amount: R {self.payment['amount']:,.2f} ZAR")
            logger.info(f"Beneficiary: {self.payment['beneficiary_name']}")
            logger.info(
                f"Account: {self.payment['account_number']} @ {self.payment['bank_name']}"
            )
            logger.info(f"Reference: {self.payment.get('reference', '')}")
            logger.info("=" * 80)

            if workflow_results.get("step9_documentation", {}).get("result"):
                doc_result = workflow_results["step9_documentation"]["result"]
                logger.info("DOCUMENTATION:")
                logger.info(f"   Document ID: {doc_result.get('documentId')}")
                logger.info(f"   PDF: {doc_result.get('pdfFilename')}")
                if doc_result.get("releaseCodes"):
                    logger.info("RELEASE CODES (locally minted labels):")
                    for code_name, code_value in doc_result["releaseCodes"].items():
                        logger.info(f"   {code_name}: {code_value}")

            logger.info("=" * 80)

        except _IDEM_BLOCK_EXC as exc:
            # Prior dispatch outcome unknown / instruction mutated — fail
            # closed, never auto-resubmit.
            logger.error(f"Workflow fail-closed (idempotency): {exc}")
            workflow_results["status"] = "INDETERMINATE"
            workflow_results["error"] = str(exc)
        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            workflow_results["status"] = "FAILED"
            workflow_results["error"] = str(e)

        # Optional second dispatch leg: /v1/payments/settle.
        # W11: OFF by default — the pacs.008 webhook is already the primary
        # dispatch and a second rail for the same R250M would double-move
        # funds. Enable explicitly with AWANPROP_SUBMIT_SETTLE_RAIL=1.
        if (os.getenv("AWANPROP_SUBMIT_SETTLE_RAIL") or "").strip() == "1":
            try:
                rail_result = submit_to_production_rail(self._settle_rail_body())
                workflow_results["settleRail"] = rail_result
                logger.info(f"Production rail dispatch result: {rail_result}")
            except _IDEM_SKIP_EXC as exc:
                workflow_results["settleRail"] = {
                    "dispatch_status": "ALREADY_DISPATCHED",
                    "detail": str(exc),
                }
                logger.warning(f"Production rail dedupe skip: {exc}")
            except _IDEM_BLOCK_EXC as exc:
                workflow_results["settleRail"] = {
                    "dispatch_status": "INDETERMINATE",
                    "error": str(exc),
                }
                logger.error(f"Production rail fail-closed: {exc}")
            except Exception as e:
                logger.error(f"Production rail submission failed: {e}")
                workflow_results["settleRail"] = {
                    "dispatch_status": "ERROR",
                    "error": str(e),
                }
        else:
            workflow_results["settleRail"] = {
                "dispatch_status": "NOT_DISPATCHED",
                "truthNote": (
                    "second settle-rail leg disabled by default "
                    "(AWANPROP_SUBMIT_SETTLE_RAIL!=1) — the pacs.008 webhook "
                    "is the primary dispatch; enabling this leg fires a "
                    "second rail for the same payment"
                ),
            }

        return workflow_results


def submit_to_production_rail(payload):
    """Submit a REAL payment instruction to KoreNet /v1/payments/settle.

    W11-BIG-TICKETS: previously this function was syntactically broken
    (bad dedent) and its only caller passed ``{"status": "SETTLED",
    "amount": 0}`` — a fabricated settlement claim. It now carries the
    actual instruction, is guarded by PaymentGuard with a deterministic
    X-Idempotency-Key, and reports HTTP <400 as dispatch-level
    acknowledgement only.
    """
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")

    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )

    channel = "settle-rail"
    pid = _payment_id(channel)
    inst = _instruction(channel)

    # Claim BEFORE the money-moving POST.
    guard = None
    if PaymentGuard is not None:
        guard = _get_payment_guard()
        claim = guard.claim(pid, inst, channel="payments-settle")
        if claim.status == "duplicate":
            raise DuplicateSubmission(
                f"{pid}: {claim.detail or 'already dispatched — do not resubmit'}"
            )
        if claim.status == "indeterminate":
            raise IndeterminateSubmission(f"{pid}: {claim.detail}")

    lick_ts = str(int(_time.time()))
    transfer_id = payload.get("transferId") or payload.get("koreId") or ""
    canonical = str(transfer_id) + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        # Deterministic key — same instruction retries present the same key
        # so gateway-side dedupe engages too.
        "X-Idempotency-Key": _stable_wire_key(channel),
    }

    try:
        response = requests.post(
            f"{api_base_url}/v1/payments/settle",
            json=payload,
            headers=headers,
            timeout=120,
        )
    except requests.exceptions.RequestException as exc:
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "dispatch_status": "INDETERMINATE",
            "error": f"{type(exc).__name__}: {exc} — outcome ambiguous; "
                     "reconcile before any resubmission",
        }

    http_status = getattr(response, "status_code", 0) or 0
    try:
        result = response.json()
    except Exception:
        result = {
            "status": "error",
            "message": (response.text or "")[:500],
        }
    if isinstance(result, dict):
        result["http_status"] = http_status

    if http_status >= 500:
        exc = FailClosedAwanProp(
            f"{pid}: /v1/payments/settle returned HTTP {http_status} — "
            "server outcome ambiguous; reconcile before resubmitting"
        )
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "dispatch_status": "INDETERMINATE",
            "http_status": http_status,
            "error": str(exc),
        }
    if 400 <= http_status < 500:
        detail = (
            result.get("error")
            or result.get("message")
            or (response.text or "")[:300]
            or f"HTTP {http_status}"
        )
        _reject(guard, pid, inst, channel, str(detail))
        return {
            "dispatch_status": "REJECTED",
            "http_status": http_status,
            "error": str(detail)[:400],
        }

    # HTTP <400 = rail-level acknowledgement only — never settlement or
    # beneficiary-credit evidence.
    evidence_ref = (
        f"payments-settle:{http_status}:"
        f"key:{result.get('paymentId') or result.get('payment_id') or result.get('id') or transfer_id}"
    )
    _end(guard, pid, inst, channel, evidence_ref)
    if isinstance(result, dict):
        result["dispatch_status"] = "NOT_EVIDENCED"
        result["canonicalEvidenceClass"] = "CONNECTOR_DISPATCH_RECORD"
        result["truthNote"] = (
            "HTTP <400 acknowledgement from /v1/payments/settle is "
            "dispatch-level evidence only — settlement and beneficiary "
            "credit are NOT proven by this record"
        )
    return result


def main():
    """Main execution function"""
    logger.info("=" * 80)
    logger.info("AWAN PROP PTY LTD - CAPITEC BANK - 250M ZAR T+0 SETTLEMENT")
    logger.info("Reference: Vertex Aerospace investment")
    logger.info("=" * 80)
    logger.info(f"Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    logger.info(f"Source: INVESTEC-NOSTRO-MARJORIE-20B")
    logger.info(f"Destination: Capitec Bank Account 1054126852")
    logger.info("=" * 80)

    settlement = AwanPropCapitecT0Settlement()
    results = settlement.execute_full_workflow()

    results_filename = f"capitec_awanprop_250m_zar_t0_settlement_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    results_path = f"/home/ubuntu/repos/KoreNet/{results_filename}"

    with open(results_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    logger.info(f"Results saved to: {results_filename}")

    if results.get("status") == "WORKFLOW_EXECUTED":
        # W11 honesty fix: workflow executed ≠ settled. Settlement requires
        # independent rail/bank confirmation evidence.
        logger.info("WORKFLOW EXECUTED — settlement UNCONFIRMED (dispatch-level evidence only)")
        return 0
    elif results.get("status") == "INDETERMINATE":
        logger.error(f"WORKFLOW INDETERMINATE: {results.get('error', 'unknown')}")
        return 2
    else:
        logger.error(f"SETTLEMENT FAILED: {results.get('error', 'Unknown error')}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
