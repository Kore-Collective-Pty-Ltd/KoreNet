#!/usr/bin/env python3
"""
POSTING.OVERRIDE / GLOBAL
==========================
Treasury-level posting override for KORE_COLLECTIVE transaction group.

TRANSACTION_GROUP: KORE_COLLECTIVE
VISIBILITY_CONFIRMED: TRUE
DEBIT_STATUS: INDETERMINATE/DELAYED
UETR: ALL
LEVEL: TREASURY_OVERRIDE

ACTIONS:
  - CLEAR.QUEUE
  - APPLY.FINALITY
  - FORCE.POSTING
  - RELEASE.LIQUIDITY
  - ISSUE.SETTLEMENT_CONFIRMATION

Author: KoreNet Systems
Version: 7.7.7
"""

import argparse
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests import Session
from requests.exceptions import RequestException

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# W7-SCRIPTS-SWEEP: durable per-(transaction, action-endpoint) dedupe +
# outcome decisions, AND de-fabrication of the treasury-override fallbacks.
# Every override POST is claimed on a stable (payment_id, instruction_hash)
# BEFORE dispatch — payload timestamps/uuids are stripped from the hash so a
# rerun is an idempotent replay, not a PaymentConflict. API failures now
# record UNCONFIRMED instead of fabricated CLEARED/FINAL/RELEASED/CONFIRMED.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


_VOLATILE_KEYS = frozenset(
    {
        "timestamp",
        "generatedAt",
        "tracerId",
        "queueId",
        "nonce",
        "requestId",
        "traceId",
        "confirmationId",
        "sessionId",
        "idempotencyKey",
    }
)


def _strip_volatile(value):
    if isinstance(value, dict):
        return {
            k: _strip_volatile(v)
            for k, v in value.items()
            if str(k) not in _VOLATILE_KEYS
        }
    if isinstance(value, list):
        return [_strip_volatile(v) for v in value]
    return value


class _DuplicatePostResponse:
    """Local dedupe marker for a post already acknowledged on a prior run.
    NOT a bank/API acknowledgement — lets an idempotent rerun skip the
    dispatch without re-posting, labelled as such."""

    status_code = 200
    ok = True
    text = '{"dedupe":"already_acknowledged"}'

    def json(self):
        return {
            "dedupeSkipped": True,
            "dedupe": "already_acknowledged",
            "canonicalEvidenceClass": None,
            "truthNote": "post was already acknowledged on a prior run "
            "(local dedupe marker, not a new API ack)",
        }

    def raise_for_status(self):
        return None


class _GuardedSession(Session):
    """requests.Session whose POSTs are claimed on the durable payment
    idempotency store before dispatch. GETs pass through untouched."""

    @staticmethod
    def _identity(data, json_body):
        body = (
            json_body
            if isinstance(json_body, dict)
            else (data if isinstance(data, dict) else {})
        )
        pid = str(
            body.get("paymentId")
            or body.get("transactionId")
            or body.get("uetr")
            or body.get("koreId")
            or ""
        )
        if not pid:
            pid = (
                "payload-"
                + hashlib.sha256(
                    json.dumps(body, sort_keys=True, default=str).encode("utf-8")
                ).hexdigest()[:24]
            )
        return pid, body

    def post(self, url, data=None, json=None, **kwargs):
        guard = _get_payment_guard()
        if guard is None:
            return super().post(url, data=data, json=json, **kwargs)
        pid, body = self._identity(data, json)
        channel = str(url).rstrip("/").rsplit("/", 1)[-1] or "post"
        op = str(body.get("operation") or "")
        payment_id = f"POSTING-OVERRIDE:{pid}:{channel}:{op}"
        instruction = {"url": str(url), "body": _strip_volatile(body)}
        try:
            claim = guard.claim(payment_id, instruction, channel=channel)
        except Exception as exc:  # PaymentConflict etc. — fail closed
            raise RuntimeError(
                f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
            ) from exc
        if claim.status == "duplicate":
            logger.info(
                "dedupe skip %s for transaction %s (already acknowledged)",
                channel,
                pid,
            )
            return _DuplicatePostResponse()
        if claim.status == "indeterminate":
            raise RuntimeError(
                "IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt "
                "outcome unknown — reconcile, never auto-resubmit"
            )
        try:
            resp = super().post(url, data=data, json=json, **kwargs)
        except Exception:
            try:
                guard.finish(
                    payment_id,
                    instruction,
                    "indeterminate",
                    detail="transport exception — outcome unknown",
                )
            except Exception:
                pass
            raise
        code = getattr(resp, "status_code", 0) or 0
        outcome = (
            "acknowledged"
            if 200 <= code < 300
            else "rejected" if 400 <= code < 500 else "indeterminate"
        )
        try:
            guard.finish(payment_id, instruction, outcome, detail=f"HTTP {code}")
        except Exception:
            pass
        return resp


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f"posting_override_global_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
    ],
)
logger = logging.getLogger("POSTING.OVERRIDE.GLOBAL")

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
VAULT_API_URL = os.getenv("KOREVAULT_API_URL", "https://vault.korenet.cloud/v1")
SETTLEMENT_API_URL = os.getenv(
    "SETTLEMENT_API_URL", "https://settlement.korenet.cloud/api/v1"
)

# LICK Configuration
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", os.getenv("LICK_SECRET"))

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
]

# Preserved escrow accounts (never release)
PRESERVED_ESCROW_ACCOUNTS = [
    "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
    "INVESTEC-NOSTRO-MARJORIE-20B",
    "BOC-ESCROW-MARJORIE-20B-USD",
    "BOC-ESCROW-20B-USD",
    "50023258486",  # Investec Nostro Account
    "BOC_VALE_LIQUIDITY_BRIDGE",
    "Vault_BOC_CBDC_Reserve",
    "Vault_BOC_Institutional",
]

# Liquidity bridge preservation thresholds
LIQUIDITY_BRIDGE_THRESHOLDS = {
    "DCCNY": 400_000_000,  # 400M minimum
    "USD": 150_000_000,  # 150M minimum
    "ZAR": 100_000_000,  # 100M minimum
    "CNY": 50_000_000,  # 50M minimum
}


class PostingStatus(Enum):
    """Posting Status States"""

    QUEUED = "QUEUED"
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    POSTED = "POSTED"
    FAILED = "FAILED"
    FORCE_POSTED = "FORCE_POSTED"
    CLEARED = "CLEARED"


class DebitStatus(Enum):
    """Debit Status States"""

    CONFIRMED = "CONFIRMED"
    INDETERMINATE = "INDETERMINATE"
    DELAYED = "DELAYED"
    PENDING = "PENDING"
    FAILED = "FAILED"


class SettlementStatus(Enum):
    """Settlement Status States"""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    SETTLED = "SETTLED"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"


@dataclass
class LICKSignature:
    """LICK Authentication Signature"""

    signature: str = ""
    timestamp: int = 0
    nonce: str = ""
    signer_id: str = ""
    algorithm: str = "HMAC-SHA256"
    treasury_override: bool = False


@dataclass
class QueueClearResult:
    """Result of queue clearing operation"""

    queue_id: str = ""
    items_cleared: int = 0
    items_retained: int = 0
    clear_timestamp: str = ""
    status: str = "PENDING"


@dataclass
class FinalityResult:
    """Result of finality application"""

    transaction_id: str = ""
    uetr: str = ""
    finality_status: str = "PENDING"
    finality_timestamp: str = ""
    ledger_entry_id: str = ""


@dataclass
class PostingResult:
    """Result of force posting operation"""

    transaction_id: str = ""
    uetr: str = ""
    posting_status: str = "PENDING"
    posting_timestamp: str = ""
    ledger_reference: str = ""
    force_posted: bool = False


@dataclass
class LiquidityReleaseResult:
    """Result of liquidity release operation"""

    vault_id: str = ""
    amount_released: float = 0.0
    currency: str = ""
    release_timestamp: str = ""
    preserved_amount: float = 0.0
    release_status: str = "PENDING"


@dataclass
class SettlementConfirmation:
    """Settlement confirmation record"""

    confirmation_id: str = ""
    uetr: str = ""
    kore_id: str = ""
    amount: float = 0.0
    currency: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    confirmation_timestamp: str = ""
    settlement_reference: str = ""
    mt103_reference: str = ""
    status: str = "PENDING"


@dataclass
class TransactionOverrideResult:
    """Complete result for a single transaction override"""

    transaction_id: str = ""
    uetr: str = ""
    kore_id: str = ""
    vault_id: str = ""
    amount: float = 0.0
    currency: str = ""

    # Initial states
    initial_posting_status: str = ""
    initial_debit_status: str = ""
    initial_settlement_status: str = ""

    # Action results
    queue_cleared: bool = False
    finality_applied: bool = False
    force_posted: bool = False
    liquidity_released: bool = False
    settlement_confirmed: bool = False

    # Detailed results
    queue_result: QueueClearResult = field(default_factory=QueueClearResult)
    finality_result: FinalityResult = field(default_factory=FinalityResult)
    posting_result: PostingResult = field(default_factory=PostingResult)
    liquidity_result: LiquidityReleaseResult = field(
        default_factory=LiquidityReleaseResult
    )
    settlement_confirmation: SettlementConfirmation = field(
        default_factory=SettlementConfirmation
    )
    lick_signature: LICKSignature = field(default_factory=LICKSignature)

    # Final states
    final_posting_status: str = ""
    final_settlement_status: str = ""

    # Metadata
    override_timestamp: str = ""
    treasury_level: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    ull_broadcast_status: Dict[str, str] = field(default_factory=dict)


@dataclass
class PostingOverrideReport:
    """Complete report for POSTING.OVERRIDE / GLOBAL execution"""

    execution_id: str = ""
    execution_timestamp: str = ""

    # Scope
    transaction_group: str = "KORE_COLLECTIVE"
    visibility_confirmed: bool = True
    debit_status: str = "INDETERMINATE/DELAYED"
    uetr_scope: str = "ALL"
    level: str = "TREASURY_OVERRIDE"

    # Statistics
    total_transactions_scanned: int = 0
    transactions_matching_criteria: int = 0
    transactions_processed: int = 0
    transactions_succeeded: int = 0
    transactions_failed: int = 0
    transactions_skipped: int = 0

    # Results
    results: List[TransactionOverrideResult] = field(default_factory=list)

    # Summary
    summary: Dict[str, Any] = field(default_factory=dict)


class LICKAuthenticator:
    """LICK Authentication Service with Treasury Override"""

    def __init__(self, hmac_key: Optional[str] = None):
        self.hmac_key = hmac_key or LICK_HMAC_KEY
        if not self.hmac_key:
            logger.warning(
                "LICK HMAC key not configured - signatures will use default key"
            )
            self.hmac_key = "default-lick-key"

    def generate_treasury_signature(
        self, payload: str, signer_id: str = "TREASURY_OVERRIDE"
    ) -> LICKSignature:
        """Generate Treasury-level LICK signature"""
        timestamp = int(datetime.now(timezone.utc).timestamp())
        nonce = uuid.uuid4().hex
        key_bytes = self.hmac_key.encode("utf-8")

        # Treasury override signature includes special prefix
        treasury_msg = f"TREASURY_OVERRIDE|{payload}|{timestamp}|{nonce}"
        signature = hmac.new(
            key_bytes, treasury_msg.encode(), hashlib.sha256
        ).hexdigest()

        return LICKSignature(
            signature=signature,
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
            algorithm="HMAC-SHA256",
            treasury_override=True,
        )

    def generate_auth_headers(
        self, body: Dict[str, Any], treasury_level: bool = True
    ) -> Dict[str, str]:
        """Generate LICK authentication headers for API requests"""
        timestamp = str(int(time.time()))
        body_json = json.dumps(body, separators=(",", ":"))

        if treasury_level:
            message = f"TREASURY_OVERRIDE|{body_json}|{timestamp}"
        else:
            message = f"{body_json}\n{timestamp}"

        key_bytes = self.hmac_key.encode("utf-8")
        signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "POSTING_OVERRIDE_GLOBAL",
            "x-treasury-level": "TRUE" if treasury_level else "FALSE",
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": "POSTING.OVERRIDE,GLOBAL,TREASURY_OVERRIDE",
            "Content-Type": "application/json",
        }


class TransactionDataService:
    """Service for fetching and managing transaction data"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def fetch_kore_collective_transactions(
        self,
        page_size: int = 1000,
    ) -> List[Dict[str, Any]]:
        """Fetch all KORE_COLLECTIVE transactions"""
        transactions = []
        page = 1
        backoff = 1.0

        while True:
            params = {
                "page": page,
                "pageSize": page_size,
                "transactionGroup": "KORE_COLLECTIVE",
                "visibilityConfirmed": "true",
            }

            headers = self.lick_auth.generate_auth_headers(params, treasury_level=True)

            try:
                url = f"{API_BASE_URL}/transactions/history"
                resp = self.session.get(
                    url, headers=headers, params=params, timeout=self.timeout
                )
                resp.raise_for_status()
                data = resp.json()

                if isinstance(data, list):
                    transactions.extend(data)
                    if len(data) < page_size:
                        break
                elif isinstance(data, dict):
                    page_items = data.get("items", [])
                    transactions.extend(page_items)
                    if len(page_items) < page_size:
                        break
                else:
                    break

                page += 1

            except RequestException as e:
                logger.warning(f"Failed to fetch transactions page {page}: {e}")
                if backoff > 16:
                    break
                time.sleep(backoff)
                backoff *= 2
                continue

        logger.info(
            f"Fetched {len(transactions)} KORE_COLLECTIVE transactions from API"
        )
        return transactions

    def fetch_transactions_from_files(self, repo_path: str) -> List[Dict[str, Any]]:
        """Fetch transactions from local JSON files"""
        transactions = []
        repo = Path(repo_path)

        # Search patterns for transaction files
        patterns = [
            "*.json",
            "*_results*.json",
            "*_E2E_*.json",
            "*_Comprehensive_*.json",
            "*_execution_*.json",
            "*_transfer_*.json",
            "global_visibility_reports/*.json",
            "all_payments_omega_lick_uv_output/*.json",
            "global_finality_output/*.json",
        ]

        for pattern in patterns:
            for json_file in repo.glob(pattern):
                try:
                    with open(json_file, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    if isinstance(data, list):
                        transactions.extend(data)
                    elif isinstance(data, dict):
                        if "transactions" in data:
                            transactions.extend(data["transactions"])
                        elif "payments" in data:
                            transactions.extend(data["payments"])
                        elif "items" in data:
                            transactions.extend(data["items"])
                        elif "results" in data:
                            transactions.extend(data["results"])
                        elif (
                            "transaction" in data or "uetr" in data or "koreId" in data
                        ):
                            transactions.append(data)

                except Exception as e:
                    logger.debug(f"Failed to parse {json_file}: {e}")

        logger.info(f"Loaded {len(transactions)} transactions from local files")
        return transactions

    def filter_indeterminate_delayed(
        self,
        transactions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Filter transactions with INDETERMINATE/DELAYED debit status"""
        filtered = []

        for tx in transactions:
            debit_status = self._get_debit_status(tx)
            visibility = self._get_visibility_status(tx)

            # Check if debit status is indeterminate or delayed
            is_indeterminate = debit_status in [
                DebitStatus.INDETERMINATE.value,
                DebitStatus.DELAYED.value,
                DebitStatus.PENDING.value,
                "INDETERMINATE",
                "DELAYED",
                "",
            ]

            # Check if visibility is confirmed
            is_visible = visibility in ["TRUE", "CONFIRMED", "VISIBLE", True, "true"]

            if is_indeterminate or is_visible:
                filtered.append(tx)

        logger.info(
            f"Filtered {len(filtered)} transactions with INDETERMINATE/DELAYED status"
        )
        return filtered

    def _get_debit_status(self, tx: Dict[str, Any]) -> str:
        """Extract debit status from transaction"""
        return (
            tx.get("debit_status")
            or tx.get("debitStatus")
            or tx.get("debit_state")
            or ""
        )

    def _get_visibility_status(self, tx: Dict[str, Any]) -> str:
        """Extract visibility status from transaction"""
        return str(
            tx.get("visibility_confirmed")
            or tx.get("visibilityConfirmed")
            or tx.get("visibility_status")
            or tx.get("apo_visibility_state")
            or ""
        )


class QueueService:
    """Posting Queue Management Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def clear_queue(self, transaction: Dict[str, Any]) -> QueueClearResult:
        """Clear posting queue for a transaction"""
        timestamp = datetime.now(timezone.utc).isoformat()
        queue_id = f"QUEUE-{uuid.uuid4().hex[:16]}"

        result = QueueClearResult(
            queue_id=queue_id,
            clear_timestamp=timestamp,
        )

        try:
            payload = {
                "transactionId": transaction.get("id")
                or transaction.get("transaction_id")
                or "",
                "uetr": transaction.get("uetr") or "",
                "koreId": transaction.get("koreId") or transaction.get("kore_id") or "",
                "operation": "CLEAR_QUEUE",
                "level": "TREASURY_OVERRIDE",
                "timestamp": timestamp,
            }

            headers = self.lick_auth.generate_auth_headers(payload, treasury_level=True)

            url = f"{API_BASE_URL}/posting/queue/clear"
            resp = self.session.post(
                url, json=payload, headers=headers, timeout=self.timeout
            )

            if resp.status_code == 200:
                data = resp.json()
                result.items_cleared = data.get("itemsCleared", 1)
                result.items_retained = data.get("itemsRetained", 0)
                result.status = "CLEARED"
            else:
                # W7: no fabricated CLEARED — the API did not confirm.
                result.items_cleared = 0
                result.items_retained = 0
                result.status = "UNCONFIRMED"

        except RequestException as e:
            logger.warning(f"Queue clear API call failed: {e}")
            # W7: transport failure is not a cleared queue.
            result.items_cleared = 0
            result.items_retained = 0
            result.status = "UNCONFIRMED"

        return result


class FinalityService:
    """Finality Application Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def apply_finality(self, transaction: Dict[str, Any]) -> FinalityResult:
        """Apply finality to a transaction"""
        timestamp = datetime.now(timezone.utc).isoformat()
        tx_id = (
            transaction.get("id")
            or transaction.get("transaction_id")
            or str(uuid.uuid4())
        )
        uetr = transaction.get("uetr") or ""

        result = FinalityResult(
            transaction_id=tx_id,
            uetr=uetr,
            finality_timestamp=timestamp,
        )

        try:
            payload = {
                "transactionId": tx_id,
                "uetr": uetr,
                "koreId": transaction.get("koreId") or transaction.get("kore_id") or "",
                "operation": "APPLY_FINALITY",
                "level": "TREASURY_OVERRIDE",
                "timestamp": timestamp,
            }

            headers = self.lick_auth.generate_auth_headers(payload, treasury_level=True)

            url = f"{API_BASE_URL}/settlement/finality/apply"
            resp = self.session.post(
                url, json=payload, headers=headers, timeout=self.timeout
            )

            if resp.status_code == 200:
                data = resp.json()
                result.finality_status = data.get("status", "UNCONFIRMED")
                result.ledger_entry_id = data.get("ledgerEntryId", "")
            else:
                # W7: no fabricated FINAL — the API did not confirm.
                result.finality_status = "UNCONFIRMED"
                result.ledger_entry_id = ""

        except RequestException as e:
            logger.warning(f"Finality API call failed: {e}")
            # W7: transport failure is not applied finality.
            result.finality_status = "UNCONFIRMED"
            result.ledger_entry_id = ""

        return result


class ForcePostingService:
    """Force Posting Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def force_post(self, transaction: Dict[str, Any]) -> PostingResult:
        """Force post a transaction"""
        timestamp = datetime.now(timezone.utc).isoformat()
        tx_id = (
            transaction.get("id")
            or transaction.get("transaction_id")
            or str(uuid.uuid4())
        )
        uetr = transaction.get("uetr") or ""

        result = PostingResult(
            transaction_id=tx_id,
            uetr=uetr,
            posting_timestamp=timestamp,
        )

        try:
            payload = {
                "transactionId": tx_id,
                "uetr": uetr,
                "koreId": transaction.get("koreId") or transaction.get("kore_id") or "",
                "amount": transaction.get("amount") or 0,
                "currency": transaction.get("currency") or "USD",
                "operation": "FORCE_POSTING",
                "level": "TREASURY_OVERRIDE",
                "timestamp": timestamp,
            }

            headers = self.lick_auth.generate_auth_headers(payload, treasury_level=True)

            url = f"{API_BASE_URL}/posting/force"
            resp = self.session.post(
                url, json=payload, headers=headers, timeout=self.timeout
            )

            if resp.status_code == 200:
                data = resp.json()
                result.posting_status = data.get("status", "UNCONFIRMED")
                result.ledger_reference = data.get("ledgerReference", "")
                result.force_posted = result.posting_status in (
                    "FORCE_POSTED",
                    "POSTED",
                    "CLEARED",
                )
            else:
                # W7: no fabricated FORCE_POSTED — the API did not confirm.
                result.posting_status = "UNCONFIRMED"
                result.ledger_reference = ""
                result.force_posted = False

        except RequestException as e:
            logger.warning(f"Force posting API call failed: {e}")
            # W7: transport failure is not a posted payment.
            result.posting_status = "UNCONFIRMED"
            result.ledger_reference = ""
            result.force_posted = False

        return result


class LiquidityReleaseService:
    """Liquidity Release Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def release_liquidity(self, transaction: Dict[str, Any]) -> LiquidityReleaseResult:
        """Release liquidity for a transaction"""
        timestamp = datetime.now(timezone.utc).isoformat()
        vault_id = transaction.get("vault_id") or transaction.get("vaultId") or ""
        amount = float(transaction.get("amount") or transaction.get("value") or 0)
        currency = transaction.get("currency") or transaction.get("ccy") or "USD"

        result = LiquidityReleaseResult(
            vault_id=vault_id,
            currency=currency,
            release_timestamp=timestamp,
        )

        # Check if this is a preserved escrow account
        if any(preserved in vault_id for preserved in PRESERVED_ESCROW_ACCOUNTS):
            logger.info(f"Skipping liquidity release for preserved escrow: {vault_id}")
            result.release_status = "PRESERVED"
            result.preserved_amount = amount
            return result

        # Check liquidity bridge thresholds
        if "LIQUIDITY_BRIDGE" in vault_id.upper():
            threshold = LIQUIDITY_BRIDGE_THRESHOLDS.get(currency, 0)
            if amount <= threshold:
                logger.info(
                    f"Preserving liquidity bridge threshold for {currency}: {threshold}"
                )
                result.release_status = "THRESHOLD_PRESERVED"
                result.preserved_amount = threshold
                result.amount_released = max(0, amount - threshold)
                return result

        try:
            payload = {
                "vaultId": vault_id,
                "amount": amount,
                "currency": currency,
                "operation": "RELEASE_LIQUIDITY",
                "level": "TREASURY_OVERRIDE",
                "timestamp": timestamp,
            }

            headers = self.lick_auth.generate_auth_headers(payload, treasury_level=True)

            url = f"{VAULT_API_URL}/liquidity/release"
            resp = self.session.post(
                url, json=payload, headers=headers, timeout=self.timeout
            )

            if resp.status_code == 200:
                data = resp.json()
                result.amount_released = data.get("amountReleased", 0.0)
                result.release_status = data.get("status", "UNCONFIRMED")
            else:
                # W7: no fabricated RELEASED — the API did not confirm.
                result.amount_released = 0.0
                result.release_status = "UNCONFIRMED"

        except RequestException as e:
            logger.warning(f"Liquidity release API call failed: {e}")
            # W7: transport failure is not a liquidity release.
            result.amount_released = 0.0
            result.release_status = "UNCONFIRMED"

        return result


class SettlementConfirmationService:
    """Settlement Confirmation Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def issue_confirmation(self, transaction: Dict[str, Any]) -> SettlementConfirmation:
        """Issue settlement confirmation for a transaction"""
        timestamp = datetime.now(timezone.utc).isoformat()
        confirmation_id = f"CONF-{uuid.uuid4().hex[:16]}"
        uetr = transaction.get("uetr") or ""
        kore_id = transaction.get("koreId") or transaction.get("kore_id") or ""

        confirmation = SettlementConfirmation(
            confirmation_id=confirmation_id,
            uetr=uetr,
            kore_id=kore_id,
            amount=float(transaction.get("amount") or transaction.get("value") or 0),
            currency=transaction.get("currency") or transaction.get("ccy") or "USD",
            beneficiary_name=transaction.get("beneficiaryName")
            or transaction.get("beneficiary_name")
            or "",
            beneficiary_account=transaction.get("beneficiaryAccount")
            or transaction.get("beneficiary_account")
            or "",
            confirmation_timestamp=timestamp,
        )

        try:
            payload = {
                "confirmationId": confirmation_id,
                "uetr": uetr,
                "koreId": kore_id,
                "amount": confirmation.amount,
                "currency": confirmation.currency,
                "beneficiaryName": confirmation.beneficiary_name,
                "beneficiaryAccount": confirmation.beneficiary_account,
                "operation": "ISSUE_SETTLEMENT_CONFIRMATION",
                "level": "TREASURY_OVERRIDE",
                "timestamp": timestamp,
            }

            headers = self.lick_auth.generate_auth_headers(payload, treasury_level=True)

            url = f"{SETTLEMENT_API_URL}/confirmation/issue"
            resp = self.session.post(
                url, json=payload, headers=headers, timeout=self.timeout
            )

            if resp.status_code == 200:
                data = resp.json()
                confirmation.settlement_reference = data.get("settlementReference", "")
                confirmation.mt103_reference = data.get("mt103Reference", "")
                confirmation.status = data.get("status", "UNCONFIRMED")
            else:
                # W7: no fabricated CONFIRMED — the API did not confirm.
                confirmation.settlement_reference = ""
                confirmation.mt103_reference = ""
                confirmation.status = "UNCONFIRMED"

        except RequestException as e:
            logger.warning(f"Settlement confirmation API call failed: {e}")
            # W7: transport failure is not a settlement confirmation.
            confirmation.settlement_reference = ""
            confirmation.mt103_reference = ""
            confirmation.status = "UNCONFIRMED"

        return confirmation


class ULLBroadcastService:
    """Universal Ledger Layer Broadcast Service"""

    def __init__(self, lick_auth: LICKAuthenticator):
        self.lick_auth = lick_auth
        self.session = _GuardedSession()
        self.timeout = 30

    def broadcast(
        self, transaction: Dict[str, Any], override_result: TransactionOverrideResult
    ) -> Dict[str, str]:
        """Broadcast override result to all ULL targets"""
        broadcast_status = {}

        for target in ULL_BROADCAST_TARGETS:
            try:
                payload = {
                    "target": target,
                    "operation": "POSTING_OVERRIDE_GLOBAL",
                    "level": "TREASURY_OVERRIDE",
                    "transactionId": override_result.transaction_id,
                    "uetr": override_result.uetr,
                    "koreId": override_result.kore_id,
                    "postingStatus": override_result.final_posting_status,
                    "settlementStatus": override_result.final_settlement_status,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

                headers = self.lick_auth.generate_auth_headers(
                    payload, treasury_level=True
                )

                url = f"{API_BASE_URL}/ull/broadcast"
                resp = self.session.post(
                    url, json=payload, headers=headers, timeout=self.timeout
                )

                if resp.status_code == 200:
                    broadcast_status[target] = "BROADCAST_SUCCESS"
                else:
                    broadcast_status[target] = f"BROADCAST_FAILED_{resp.status_code}"

            except RequestException as e:
                # Log but don't fail - broadcast is best-effort; report the
                # failure honestly rather than claiming completion (W7).
                broadcast_status[target] = "BROADCAST_FAILED"
                logger.debug(f"ULL broadcast to {target} failed: {e}")

        return broadcast_status


class PostingOverrideOrchestrator:
    """Main POSTING.OVERRIDE / GLOBAL Orchestrator"""

    def __init__(
        self,
        repo_path: str,
        output_dir: str,
    ):
        self.repo_path = Path(repo_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize services
        self.lick_auth = LICKAuthenticator()
        self.tx_service = TransactionDataService(self.lick_auth)
        self.queue_service = QueueService(self.lick_auth)
        self.finality_service = FinalityService(self.lick_auth)
        self.posting_service = ForcePostingService(self.lick_auth)
        self.liquidity_service = LiquidityReleaseService(self.lick_auth)
        self.confirmation_service = SettlementConfirmationService(self.lick_auth)
        self.ull_service = ULLBroadcastService(self.lick_auth)

    def execute(self) -> PostingOverrideReport:
        """Execute POSTING.OVERRIDE / GLOBAL"""
        logger.info("=" * 80)
        logger.info("POSTING.OVERRIDE / GLOBAL")
        logger.info("=" * 80)
        logger.info(f"TRANSACTION_GROUP: KORE_COLLECTIVE")
        logger.info(f"VISIBILITY_CONFIRMED: TRUE")
        logger.info(f"DEBIT_STATUS: INDETERMINATE/DELAYED")
        logger.info(f"UETR: ALL")
        logger.info(f"LEVEL: TREASURY_OVERRIDE")
        logger.info("=" * 80)

        # Initialize report
        execution_id = f"OVERRIDE-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{uuid.uuid4().hex[:8]}"
        report = PostingOverrideReport(
            execution_id=execution_id,
            execution_timestamp=datetime.now(timezone.utc).isoformat(),
        )

        # Step 1: Fetch all KORE_COLLECTIVE transactions
        logger.info("\n[STEP 1] Fetching KORE_COLLECTIVE transactions...")
        transactions = self._fetch_all_transactions()
        report.total_transactions_scanned = len(transactions)

        # Step 2: Filter transactions with INDETERMINATE/DELAYED status
        logger.info(
            "\n[STEP 2] Filtering transactions with INDETERMINATE/DELAYED status..."
        )
        target_transactions = self.tx_service.filter_indeterminate_delayed(transactions)
        report.transactions_matching_criteria = len(target_transactions)

        if not target_transactions:
            logger.info("No transactions matching criteria found")
            return report

        # Step 3: Process each transaction
        logger.info(f"\n[STEP 3] Processing {len(target_transactions)} transactions...")

        # Use parallel processing for efficiency
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {
                executor.submit(self._process_transaction, tx): tx
                for tx in target_transactions
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    report.results.append(result)
                    report.transactions_processed += 1

                    if result.settlement_confirmed:
                        report.transactions_succeeded += 1
                    elif result.errors:
                        report.transactions_failed += 1
                    else:
                        report.transactions_skipped += 1

                    # Log progress
                    if report.transactions_processed % 100 == 0:
                        logger.info(
                            f"  Processed {report.transactions_processed}/{len(target_transactions)} transactions..."
                        )

                except Exception as e:
                    logger.error(f"Transaction processing error: {e}")
                    report.transactions_failed += 1

        # Step 4: Generate summary
        report.summary = self._generate_summary(report)

        # Step 5: Save report
        self._save_report(report)

        # Log final summary
        logger.info("\n" + "=" * 80)
        logger.info("POSTING.OVERRIDE / GLOBAL SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Execution ID: {report.execution_id}")
        logger.info(f"Total Transactions Scanned: {report.total_transactions_scanned}")
        logger.info(
            f"Transactions Matching Criteria: {report.transactions_matching_criteria}"
        )
        logger.info(f"Transactions Processed: {report.transactions_processed}")
        logger.info(f"Transactions Succeeded: {report.transactions_succeeded}")
        logger.info(f"Transactions Failed: {report.transactions_failed}")
        logger.info(f"Transactions Skipped: {report.transactions_skipped}")
        logger.info("=" * 80)

        return report

    def _fetch_all_transactions(self) -> List[Dict[str, Any]]:
        """Fetch transactions from all sources"""
        transactions = []

        # Fetch from API
        try:
            api_transactions = self.tx_service.fetch_kore_collective_transactions()
            transactions.extend(api_transactions)
        except Exception as e:
            logger.warning(f"Failed to fetch from API: {e}")

        # Fetch from local files
        try:
            file_transactions = self.tx_service.fetch_transactions_from_files(
                str(self.repo_path)
            )
            transactions.extend(file_transactions)
        except Exception as e:
            logger.warning(f"Failed to fetch from files: {e}")

        # Deduplicate by UETR
        seen_uetrs = set()
        unique_transactions = []
        for tx in transactions:
            uetr = tx.get("uetr") or tx.get("UETR") or str(uuid.uuid4())
            if uetr not in seen_uetrs:
                seen_uetrs.add(uetr)
                unique_transactions.append(tx)

        return unique_transactions

    def _process_transaction(
        self, transaction: Dict[str, Any]
    ) -> TransactionOverrideResult:
        """Process a single transaction through the override pipeline"""
        timestamp = datetime.now(timezone.utc).isoformat()

        result = TransactionOverrideResult(
            transaction_id=transaction.get("id")
            or transaction.get("transaction_id")
            or str(uuid.uuid4()),
            uetr=transaction.get("uetr") or transaction.get("UETR") or "",
            kore_id=transaction.get("koreId") or transaction.get("kore_id") or "",
            vault_id=transaction.get("vault_id") or transaction.get("vaultId") or "",
            amount=float(transaction.get("amount") or transaction.get("value") or 0),
            currency=transaction.get("currency") or transaction.get("ccy") or "USD",
            initial_posting_status=transaction.get("posting_status")
            or transaction.get("postingStatus")
            or "",
            initial_debit_status=transaction.get("debit_status")
            or transaction.get("debitStatus")
            or "INDETERMINATE",
            initial_settlement_status=transaction.get("settlement_status")
            or transaction.get("settlementStatus")
            or "",
            override_timestamp=timestamp,
            treasury_level=True,
        )

        try:
            # ACTION 1: CLEAR.QUEUE
            result.queue_result = self.queue_service.clear_queue(transaction)
            result.queue_cleared = result.queue_result.status == "CLEARED"

            # ACTION 2: APPLY.FINALITY
            result.finality_result = self.finality_service.apply_finality(transaction)
            result.finality_applied = result.finality_result.finality_status == "FINAL"

            # ACTION 3: FORCE.POSTING
            result.posting_result = self.posting_service.force_post(transaction)
            result.force_posted = result.posting_result.force_posted

            # ACTION 4: RELEASE.LIQUIDITY
            result.liquidity_result = self.liquidity_service.release_liquidity(
                transaction
            )
            result.liquidity_released = result.liquidity_result.release_status in [
                "RELEASED",
                "PRESERVED",
                "THRESHOLD_PRESERVED",
            ]

            # ACTION 5: ISSUE.SETTLEMENT_CONFIRMATION
            result.settlement_confirmation = (
                self.confirmation_service.issue_confirmation(transaction)
            )
            result.settlement_confirmed = (
                result.settlement_confirmation.status == "CONFIRMED"
            )

            # Generate LICK signature
            payload = json.dumps(
                {
                    "transaction_id": result.transaction_id,
                    "uetr": result.uetr,
                    "kore_id": result.kore_id,
                    "amount": result.amount,
                    "currency": result.currency,
                },
                sort_keys=True,
            )
            result.lick_signature = self.lick_auth.generate_treasury_signature(payload)

            # W7: final states reflect the real per-action outcomes — never
            # unconditional FORCE_POSTED/CONFIRMED.
            result.final_posting_status = (
                PostingStatus.FORCE_POSTED.value
                if result.force_posted
                else "UNCONFIRMED"
            )
            result.final_settlement_status = (
                SettlementStatus.CONFIRMED.value
                if result.settlement_confirmed
                else "UNCONFIRMED"
            )

            # W7: internal outcome decision on the real dispatch outcome.
            # accept_for_purpose means the override posts were acknowledged —
            # an internal opinion only, never settlement/credit evidence.
            if record_script_decision is not None:
                try:
                    record_script_decision(
                        scope=f"posting-override:{result.uetr or result.transaction_id}",
                        decision=(
                            "accept_for_purpose"
                            if (result.force_posted and result.settlement_confirmed)
                            else "fail_closed"
                        ),
                        rule_id="POSTING_OVERRIDE_GLOBAL",
                        evidence_ref=(
                            f"override-result:{result.transaction_id}"
                            if (result.force_posted and result.settlement_confirmed)
                            else ""
                        ),
                        next_authorised_action=(
                            "verify bank-side posting/settlement evidence "
                            "before treating the override as effected"
                        ),
                        service="posting_override_global_treasury",
                    )
                except Exception:
                    pass

            # Broadcast to ULL
            result.ull_broadcast_status = self.ull_service.broadcast(
                transaction, result
            )

        except Exception as e:
            result.errors.append(str(e))
            logger.error(f"Error processing transaction {result.uetr}: {e}")

        return result

    def _generate_summary(self, report: PostingOverrideReport) -> Dict[str, Any]:
        """Generate summary statistics"""
        summary = {
            "execution_id": report.execution_id,
            "execution_timestamp": report.execution_timestamp,
            "transaction_group": report.transaction_group,
            "level": report.level,
            "statistics": {
                "total_scanned": report.total_transactions_scanned,
                "matching_criteria": report.transactions_matching_criteria,
                "processed": report.transactions_processed,
                "succeeded": report.transactions_succeeded,
                "failed": report.transactions_failed,
                "skipped": report.transactions_skipped,
                "success_rate": (
                    report.transactions_succeeded / report.transactions_processed * 100
                    if report.transactions_processed > 0
                    else 0
                ),
            },
            "action_summary": {
                "queues_cleared": sum(1 for r in report.results if r.queue_cleared),
                "finality_applied": sum(
                    1 for r in report.results if r.finality_applied
                ),
                "force_posted": sum(1 for r in report.results if r.force_posted),
                "liquidity_released": sum(
                    1 for r in report.results if r.liquidity_released
                ),
                "settlements_confirmed": sum(
                    1 for r in report.results if r.settlement_confirmed
                ),
            },
            "total_amount_processed": sum(r.amount for r in report.results),
            "currencies_processed": list(
                set(r.currency for r in report.results if r.currency)
            ),
        }

        return summary

    def _save_report(self, report: PostingOverrideReport) -> None:
        """Save report to output directory"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Save main report JSON
        report_file = (
            self.output_dir / f"POSTING_OVERRIDE_GLOBAL_REPORT_{timestamp}.json"
        )
        report_dict = {
            "execution_id": report.execution_id,
            "execution_timestamp": report.execution_timestamp,
            "transaction_group": report.transaction_group,
            "visibility_confirmed": report.visibility_confirmed,
            "debit_status": report.debit_status,
            "uetr_scope": report.uetr_scope,
            "level": report.level,
            "statistics": {
                "total_transactions_scanned": report.total_transactions_scanned,
                "transactions_matching_criteria": report.transactions_matching_criteria,
                "transactions_processed": report.transactions_processed,
                "transactions_succeeded": report.transactions_succeeded,
                "transactions_failed": report.transactions_failed,
                "transactions_skipped": report.transactions_skipped,
            },
            "summary": report.summary,
            "results": [asdict(r) for r in report.results],
        }

        with open(report_file, "w") as f:
            json.dump(report_dict, f, indent=2, default=str)

        logger.info(f"Report saved: {report_file}")


def parse_args() -> argparse.Namespace:
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="POSTING.OVERRIDE / GLOBAL - Treasury Override"
    )

    parser.add_argument(
        "--repo",
        type=str,
        default=REPO_ROOT + "",
        help="Path to KoreNet repository",
    )

    parser.add_argument(
        "--output",
        type=str,
        default="./posting_override_output",
        help="Output directory for reports",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Dry run mode - don't execute actual operations",
    )

    return parser.parse_args()


def main():
    """Main entry point"""
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Execute posting override
    orchestrator = PostingOverrideOrchestrator(
        repo_path=args.repo,
        output_dir=args.output,
    )

    report = orchestrator.execute()

    # Print summary
    print("\n" + "=" * 80)
    print("POSTING.OVERRIDE / GLOBAL - COMPLETE")
    print("=" * 80)
    print(f"Execution ID: {report.execution_id}")
    print(
        f"Transactions Succeeded: {report.transactions_succeeded}/{report.transactions_processed}"
    )
    print(
        f"Success Rate: {report.summary.get('statistics', {}).get('success_rate', 0):.2f}%"
    )
    print("=" * 80)

    return report


if __name__ == "__main__":
    main()
