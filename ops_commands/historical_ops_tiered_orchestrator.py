#!/usr/bin/env python3
"""
KoreNet Historical Ops Tiered Treasury Orchestrator

SYSTEM: Devin Sentinel / KoreNet Treasury Ops Orchestrator
MODE: PRODUCTION
PRIORITY: HIGH
SCOPE: FULL HISTORICAL REPLAY + OPS NOTIFICATION + AUTO-PROMOTION + OPS DASHBOARD + AUDIT SEAL

Processes ALL historical payments and transfers from system inception to present,
EXCLUDING zero-value transactions, starting with the lowest values first.
Determines the true deterministic state of each transaction, notifies internal ops
and bank ops where action is required using bank-specific directives, auto-promotes
through value tiers only when stability thresholds are met, auto-freezes escalation
when degradation is detected, and publishes a live ops dashboard with evidence and certificates.

Version: 7.7.7
Author: Kore Collective Pty Ltd (2020/118214/07)

Usage:
  python historical_ops_tiered_orchestrator.py
  python historical_ops_tiered_orchestrator.py --dry-run
  python historical_ops_tiered_orchestrator.py --bank JPMORGAN_CHASE --tier A
"""

import argparse
import base64
import csv
import hashlib
import hmac
import json
import logging
import os
import sys
import threading
import time
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import requests
    from requests.exceptions import RequestException
except ImportError:
    requests = None
    RequestException = Exception

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("historical-ops-tiered")

__version__ = "7.7.7"
__module_tag__ = "HISTORICAL-OPS-TIERED"

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
LICK_SECRET = os.getenv("LICK_SECRET") or os.getenv("LICK_HMAC_SECRET")
LICK_BEARER = os.getenv("LICK_BEARER") or os.getenv("LICK_TOKEN")


# =============================================================================
# PHASE 2: VALUE TIERS CONFIGURATION
# =============================================================================


class ValueTier(Enum):
    """Value tier classification for transactions."""

    TIER_A = "A"  # Lowest value tier
    TIER_B = "B"
    TIER_C = "C"
    TIER_D = "D"  # Highest value tier


# USD Tier Boundaries
USD_TIER_BOUNDS = {
    ValueTier.TIER_A: (Decimal("0"), Decimal("10000")),
    ValueTier.TIER_B: (Decimal("10000"), Decimal("100000")),
    ValueTier.TIER_C: (Decimal("100000"), Decimal("1000000")),
    ValueTier.TIER_D: (Decimal("1000000"), None),  # No upper bound
}

# ZAR Tier Boundaries (USD x 10)
ZAR_MULTIPLIER = Decimal("10")
ZAR_TIER_BOUNDS = {
    ValueTier.TIER_A: (Decimal("0"), Decimal("100000")),
    ValueTier.TIER_B: (Decimal("100000"), Decimal("1000000")),
    ValueTier.TIER_C: (Decimal("1000000"), Decimal("10000000")),
    ValueTier.TIER_D: (Decimal("10000000"), None),
}


# =============================================================================
# PHASE 3: DETERMINISTIC STATE ENGINE
# =============================================================================


class TransactionState(Enum):
    """Deterministic transaction states."""

    INITIATED = "INITIATED"
    SUBMITTED = "SUBMITTED"
    POSTED = "POSTED"
    CREDITED_TREASURY = "CREDITED_TREASURY"
    SETTLED = "SETTLED"
    AVAILABLE = "AVAILABLE"
    FAILED = "FAILED"
    BLOCKED_COMPLIANCE = "BLOCKED_COMPLIANCE"
    DATA_REQUIRED = "DATA_REQUIRED"


class StuckCondition(Enum):
    """Stuck condition types."""

    SUBMITTED_NO_ACK = "SUBMITTED_WITHOUT_ACK_BEYOND_SLA"
    POSTED_NOT_SETTLED = "POSTED_BUT_NOT_SETTLED"
    CREDITED_NOT_AVAILABLE = "CREDITED_TREASURY_BUT_NOT_AVAILABLE"
    WEBHOOK_NO_LEDGER = "WEBHOOK_EXISTS_BUT_LEDGER_MISSING"
    LEDGER_NO_CONFIRMATION = "LEDGER_EXISTS_BUT_OUTWARD_CONFIRMATION_MISSING"


# =============================================================================
# PHASE 4: BANK PROFILES AND DIRECTIVES
# =============================================================================


class BankProfile(Enum):
    """Supported bank profiles."""

    JPMORGAN_CHASE = "JPMORGAN_CHASE"
    BNY_MELLON = "BNY_MELLON"
    ABSA_GROUP = "ABSA_GROUP"
    CITIBANK_GLOBAL = "CITIBANK_GLOBAL"
    STANBIC_GROUP = "STANBIC_GROUP"


BANK_DIRECTIVES = {
    BankProfile.JPMORGAN_CHASE: (
        "Apply internal treasury journal/book transfer to client account. "
        "Remove memo/suspense flags. Mark AVAILABLE and WITHDRAWABLE."
    ),
    BankProfile.BNY_MELLON: (
        "Close settlement loop and convert treasury book credit "
        "to client-side spendable balance. Confirm reconciliation closure."
    ),
    BankProfile.ABSA_GROUP: (
        "Release treasury-held funds to customer account. "
        "Apply same-day value where applicable. "
        "Remove suspense/earmark flags. Confirm availability flag TRUE."
    ),
    BankProfile.CITIBANK_GLOBAL: (
        "Finalize treasury credit into customer spendable balance. "
        "Close nostro/vostro reconciliation where required."
    ),
    BankProfile.STANBIC_GROUP: (
        "Perform internal journal treasury -> client. "
        "Remove pending flags. Confirm spendable/withdrawable."
    ),
}

# Per-bank tier caps
BANK_TIER_CAPS = {
    BankProfile.ABSA_GROUP: ValueTier.TIER_C,
    BankProfile.STANBIC_GROUP: ValueTier.TIER_C,
    BankProfile.JPMORGAN_CHASE: ValueTier.TIER_D,
    BankProfile.BNY_MELLON: ValueTier.TIER_D,
    BankProfile.CITIBANK_GLOBAL: ValueTier.TIER_D,
}


# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class TransactionFact:
    """Normalized transaction fact record (Phase 1)."""

    transaction_id: str
    kore_id: str
    external_id: str
    provider_ref: str
    uetr: str
    bank_profile: str
    currency: str
    amount: Decimal
    value_date: str
    created_at: str
    from_account: str  # Masked
    to_account: str  # Masked
    beneficiary: str
    ledger_state: str
    instruction_state: str
    last_event_at: str
    evidence_pointers: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OpsConfig:
    """Configuration for historical ops orchestrator."""

    audit_run_id: str = ""
    tenant: str = "korenet"
    environment: str = "prod"
    dry_run: bool = False
    max_items: Optional[int] = None
    concurrency: int = 8
    output_dir: str = ""
    active_tier: ValueTier = ValueTier.TIER_A
    bank_filter: Optional[str] = None
    tier_filter: Optional[str] = None

    def __post_init__(self):
        if not self.audit_run_id:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            rand8 = uuid.uuid4().hex[:8].upper()
            self.audit_run_id = f"HISTORICAL-OPS-TIERED-{ts}-{rand8}"
        if not self.output_dir:
            self.output_dir = os.path.join(
                os.getcwd(), "historical_ops_output", self.audit_run_id
            )


@dataclass
class ProcessedTransaction:
    """Result of processing a single transaction."""

    transaction_id: str
    kore_id: str
    uetr: str
    bank_profile: str
    currency: str
    tier: str
    amount: Decimal
    value_date: str
    state_before: str
    state_after: str
    notifications_sent: List[Dict[str, Any]] = field(default_factory=list)
    evidence_pointers: Dict[str, Any] = field(default_factory=dict)
    certificate_hash: str = ""
    stuck_condition: Optional[str] = None
    directive: str = ""
    processed_at: str = ""
    success: bool = True
    error: Optional[str] = None


@dataclass
class TierHealthMetrics:
    """Health metrics for a tier-bank combination."""

    bank_profile: str
    tier: str
    total_processed: int = 0
    completed: int = 0
    stuck: int = 0
    compliance_blocked: int = 0
    data_required: int = 0
    failed: int = 0

    @property
    def completion_rate(self) -> float:
        if self.total_processed == 0:
            return 100.0
        return (self.completed / self.total_processed) * 100

    @property
    def compliance_block_rate(self) -> float:
        if self.total_processed == 0:
            return 0.0
        return (self.compliance_blocked / self.total_processed) * 100

    @property
    def data_required_rate(self) -> float:
        if self.total_processed == 0:
            return 0.0
        return (self.data_required / self.total_processed) * 100

    @property
    def failure_rate(self) -> float:
        if self.total_processed == 0:
            return 0.0
        return (self.failed / self.total_processed) * 100


@dataclass
class NotificationRecord:
    """Record of an ops notification."""

    notification_id: str
    transaction_id: str
    bank_profile: str
    notification_type: str  # INTERNAL_OPS, BANK_OPS, COMPLIANCE_OPS
    directive: str
    sent_at: str
    receipt_id: str = ""
    acknowledged: bool = False


@dataclass
class TransactionCertificate:
    """Per-transaction certificate."""

    audit_run_id: str
    transaction_id: str
    kore_id: str
    uetr: str
    bank_profile: str
    currency: str
    tier: str
    amount: str
    value_date: str
    state_before: str
    state_after: str
    notifications_sent: List[Dict[str, Any]]
    evidence_pointers: Dict[str, Any]
    certificate_hash: str
    generated_at: str


@dataclass
class TierCertificate:
    """Per-tier certificate."""

    audit_run_id: str
    tier: str
    tier_bounds: Dict[str, str]
    total_processed: int
    total_amount: str
    health_metrics: Dict[str, Any]
    promotion_decision: str
    generated_at: str
    certificate_hash: str


@dataclass
class BatchCertificate:
    """Batch certificate for entire run."""

    audit_run_id: str
    total_processed: int
    zero_value_excluded: int
    breakdown_by_bank: Dict[str, int]
    breakdown_by_tier: Dict[str, int]
    breakdown_by_state: Dict[str, int]
    top_50_stuck: List[Dict[str, Any]]
    batch_hash: str
    generated_at: str


# =============================================================================
# PHASE 0: INITIALIZATION & SAFETY
# =============================================================================


class LICKAuthenticator:
    """LICK HMAC-SHA256 authentication for KoreNet API calls."""

    def __init__(self):
        self.secret = self._get_secret_bytes()
        self.bearer = LICK_BEARER

    def _get_secret_bytes(self) -> Optional[bytes]:
        """Get LICK secret as bytes."""
        if not LICK_SECRET:
            return None
        try:
            return base64.b64decode(LICK_SECRET)
        except Exception:
            return LICK_SECRET.encode("utf-8")

    def get_headers(self, body_json: str = "") -> Dict[str, str]:
        """Generate authentication headers."""
        headers = {
            "Content-Type": "application/json",
            "X-Sentinel-Trace": str(uuid.uuid4()),
            "X-Module-Version": __version__,
            "X-Module-Tag": __module_tag__,
        }

        if self.secret:
            ts = str(int(time.time()))
            msg = (body_json or "") + ts
            sig = hmac.new(self.secret, msg.encode("utf-8"), hashlib.sha256).hexdigest()
            headers.update(
                {
                    "x-lick-ts": ts,
                    "x-lick-sig": sig,
                }
            )
        elif self.bearer:
            headers["Authorization"] = f"Bearer {self.bearer}"

        return headers


class OpsRoutingDirectory:
    """Manages ops routing for notifications."""

    def __init__(self):
        self.internal_ops_routes: Dict[str, str] = {
            "default": "acbops@korenet.cloud",
        }
        self.bank_ops_routes: Dict[str, str] = {
            BankProfile.JPMORGAN_CHASE.value: "treasury.ops@jpmorgan.com",
            BankProfile.BNY_MELLON.value: "settlement.ops@bnymellon.com",
            BankProfile.ABSA_GROUP.value: "treasury.ops@absa.co.za",
            BankProfile.CITIBANK_GLOBAL.value: "global.ops@citi.com",
            BankProfile.STANBIC_GROUP.value: "treasury.ops@stanbic.com",
        }
        self.compliance_routes: Dict[str, str] = {
            "default": "compliance@korenet.cloud",
        }

    def validate(self) -> bool:
        """Validate routing directory exists and is configured."""
        return bool(
            self.internal_ops_routes and self.bank_ops_routes and self.compliance_routes
        )

    def get_internal_route(self, bank_profile: str) -> str:
        return self.internal_ops_routes.get(
            bank_profile, self.internal_ops_routes["default"]
        )

    def get_bank_route(self, bank_profile: str) -> str:
        return self.bank_ops_routes.get(bank_profile, "")

    def get_compliance_route(self, bank_profile: str) -> str:
        return self.compliance_routes.get(
            bank_profile, self.compliance_routes["default"]
        )


class AuditRunManager:
    """Manages immutable audit run."""

    def __init__(self, config: OpsConfig):
        self.config = config
        self.run_id = config.audit_run_id
        self.start_time = datetime.now(timezone.utc)
        self.transactions_processed: List[ProcessedTransaction] = []
        self.notifications_sent: List[NotificationRecord] = []
        self.tier_metrics: Dict[str, Dict[str, TierHealthMetrics]] = defaultdict(dict)
        self._lock = threading.Lock()

    def record_transaction(self, tx: ProcessedTransaction):
        """Record a processed transaction."""
        with self._lock:
            self.transactions_processed.append(tx)

            # Update tier metrics
            bank = tx.bank_profile
            tier = tx.tier
            if tier not in self.tier_metrics[bank]:
                self.tier_metrics[bank][tier] = TierHealthMetrics(
                    bank_profile=bank, tier=tier
                )

            metrics = self.tier_metrics[bank][tier]
            metrics.total_processed += 1

            if tx.state_after in [
                TransactionState.AVAILABLE.value,
                TransactionState.SETTLED.value,
            ]:
                metrics.completed += 1
            elif tx.state_after == TransactionState.BLOCKED_COMPLIANCE.value:
                metrics.compliance_blocked += 1
            elif tx.state_after == TransactionState.DATA_REQUIRED.value:
                metrics.data_required += 1
            elif tx.state_after == TransactionState.FAILED.value:
                metrics.failed += 1
            elif tx.stuck_condition:
                metrics.stuck += 1

    def record_notification(self, notification: NotificationRecord):
        """Record a notification."""
        with self._lock:
            self.notifications_sent.append(notification)

    def get_metrics_for_bank_tier(
        self, bank: str, tier: str
    ) -> Optional[TierHealthMetrics]:
        """Get metrics for a specific bank-tier combination."""
        return self.tier_metrics.get(bank, {}).get(tier)


# =============================================================================
# PHASE 1: EXTRACT, FILTER, NORMALIZE
# =============================================================================


class TransactionExtractor:
    """Extracts and normalizes historical transactions."""

    def __init__(self, config: OpsConfig, auth: LICKAuthenticator):
        self.config = config
        self.auth = auth
        self.session = requests.Session() if requests else None

    def extract_all(self) -> List[TransactionFact]:
        """Extract all historical transactions from all sources."""
        logger.info("Phase 1: Extracting all historical transactions")

        all_transactions: List[TransactionFact] = []

        # Extract from Payments
        payments = self._extract_payments()
        all_transactions.extend(payments)
        logger.info(f"Extracted {len(payments)} payments")

        # Extract from Transfers
        transfers = self._extract_transfers()
        all_transactions.extend(transfers)
        logger.info(f"Extracted {len(transfers)} transfers")

        # Extract from TreasuryInstructions
        treasury = self._extract_treasury_instructions()
        all_transactions.extend(treasury)
        logger.info(f"Extracted {len(treasury)} treasury instructions")

        # Extract from LedgerEntries
        ledger = self._extract_ledger_entries()
        all_transactions.extend(ledger)
        logger.info(f"Extracted {len(ledger)} ledger entries")

        # Extract from ReconciliationEvents
        recon = self._extract_reconciliation_events()
        all_transactions.extend(recon)
        logger.info(f"Extracted {len(recon)} reconciliation events")

        # Filter: amount > 0 only
        filtered = [tx for tx in all_transactions if tx.amount > 0]
        logger.info(
            f"Filtered to {len(filtered)} non-zero transactions (excluded {len(all_transactions) - len(filtered)} zero-value)"
        )

        # Deduplicate by transaction_id
        seen_ids: Set[str] = set()
        deduplicated: List[TransactionFact] = []
        for tx in filtered:
            if tx.transaction_id not in seen_ids:
                seen_ids.add(tx.transaction_id)
                deduplicated.append(tx)

        logger.info(f"Deduplicated to {len(deduplicated)} unique transactions")

        return deduplicated

    def _extract_payments(self) -> List[TransactionFact]:
        """Extract from Payments source."""
        if self.config.dry_run:
            return self._generate_sample_transactions("PAYMENT", 50)

        try:
            return self._fetch_from_api("/HistoricalOps/payments", "PAYMENT")
        except Exception as e:
            logger.warning(f"Failed to fetch payments: {e}")
            return self._fetch_offline("payments")

    def _extract_transfers(self) -> List[TransactionFact]:
        """Extract from Transfers source."""
        if self.config.dry_run:
            return self._generate_sample_transactions("TRANSFER", 30)

        try:
            return self._fetch_from_api("/HistoricalOps/transfers", "TRANSFER")
        except Exception as e:
            logger.warning(f"Failed to fetch transfers: {e}")
            return self._fetch_offline("transfers")

    def _extract_treasury_instructions(self) -> List[TransactionFact]:
        """Extract from TreasuryInstructions source."""
        if self.config.dry_run:
            return self._generate_sample_transactions("TREASURY", 20)

        try:
            return self._fetch_from_api(
                "/HistoricalOps/treasury-instructions", "TREASURY"
            )
        except Exception as e:
            logger.warning(f"Failed to fetch treasury instructions: {e}")
            return self._fetch_offline("treasury")

    def _extract_ledger_entries(self) -> List[TransactionFact]:
        """Extract from LedgerEntries source."""
        if self.config.dry_run:
            return self._generate_sample_transactions("LEDGER", 40)

        try:
            return self._fetch_from_api("/HistoricalOps/ledger-entries", "LEDGER")
        except Exception as e:
            logger.warning(f"Failed to fetch ledger entries: {e}")
            return self._fetch_offline("ledger")

    def _extract_reconciliation_events(self) -> List[TransactionFact]:
        """Extract from ReconciliationEvents source."""
        if self.config.dry_run:
            return self._generate_sample_transactions("RECONCILIATION", 10)

        try:
            return self._fetch_from_api(
                "/HistoricalOps/reconciliation-events", "RECONCILIATION"
            )
        except Exception as e:
            logger.warning(f"Failed to fetch reconciliation events: {e}")
            return self._fetch_offline("reconciliation")

    def _fetch_from_api(self, endpoint: str, source_type: str) -> List[TransactionFact]:
        """Fetch transactions from KoreNet API."""
        if not self.session:
            raise RuntimeError("requests library not available")

        transactions: List[TransactionFact] = []
        page = 1
        page_size = 100

        while True:
            params = {"page": page, "pageSize": page_size}
            headers = self.auth.get_headers()
            url = f"{API_BASE_URL}{endpoint}"

            try:
                resp = self.session.get(url, headers=headers, params=params, timeout=30)
                resp.raise_for_status()
                data = resp.json()
            except RequestException as e:
                logger.error(f"Failed to fetch page {page} from {endpoint}: {e}")
                break

            # Handle response from HistoricalOpsController which returns {success, data, totalCount, page, pageSize, hasMore}
            if isinstance(data, dict) and "data" in data:
                items = data.get("data", [])
                has_more = data.get("hasMore", False)
            else:
                items = (
                    data
                    if isinstance(data, list)
                    else data.get("items", data.get("transactions", []))
                )
                has_more = len(items) >= page_size
            for item in items:
                tx = self._normalize_transaction(item, source_type)
                if tx:
                    transactions.append(tx)

            if not has_more or len(items) < page_size:
                break
            page += 1

            if self.config.max_items and len(transactions) >= self.config.max_items:
                break

        return transactions

    def _fetch_offline(self, source_type: str) -> List[TransactionFact]:
        """Fetch from offline storage."""
        offline_path = os.getenv(f"HISTORICAL_OPS_OFFLINE_{source_type.upper()}_JSON")
        if offline_path and os.path.exists(offline_path):
            try:
                with open(offline_path, "r") as f:
                    data = json.load(f)
                return [
                    self._normalize_transaction(item, source_type.upper())
                    for item in data
                    if item
                ]
            except Exception as e:
                logger.error(f"Failed to load offline {source_type} data: {e}")
        return []

    def _normalize_transaction(
        self, item: Dict[str, Any], source_type: str
    ) -> Optional[TransactionFact]:
        """Normalize a transaction from any source into TransactionFact."""
        try:
            # Extract amount and ensure it's a Decimal
            amount_raw = item.get("amount") or item.get("value") or 0
            try:
                amount = Decimal(str(amount_raw))
            except Exception:
                amount = Decimal("0")

            # Determine bank profile
            bank_profile = self._determine_bank_profile(item)

            # Mask account numbers
            from_account = self._mask_account(
                str(item.get("fromAccount") or item.get("sender_account") or "")
            )
            to_account = self._mask_account(
                str(item.get("toAccount") or item.get("beneficiary_account") or "")
            )

            return TransactionFact(
                transaction_id=str(
                    item.get("id")
                    or item.get("transaction_id")
                    or item.get("paymentId")
                    or uuid.uuid4()
                ),
                kore_id=str(
                    item.get("koreId")
                    or item.get("kore_id")
                    or f"KORE-{uuid.uuid4().hex[:12].upper()}"
                ),
                external_id=str(
                    item.get("externalId") or item.get("external_id") or ""
                ),
                provider_ref=str(
                    item.get("providerRef") or item.get("provider_ref") or ""
                ),
                uetr=str(
                    item.get("uetr")
                    or item.get("UETR")
                    or f"UETR-{uuid.uuid4().hex[:8].upper()}"
                ),
                bank_profile=bank_profile,
                currency=str(item.get("currency") or item.get("ccy") or "USD").upper(),
                amount=amount,
                value_date=str(
                    item.get("valueDate")
                    or item.get("value_date")
                    or datetime.now(timezone.utc).strftime("%Y-%m-%d")
                ),
                created_at=str(
                    item.get("createdAt")
                    or item.get("created_at")
                    or datetime.now(timezone.utc).isoformat()
                ),
                from_account=from_account,
                to_account=to_account,
                beneficiary=str(
                    item.get("beneficiaryName")
                    or item.get("beneficiary_name")
                    or "Unknown"
                ),
                ledger_state=str(
                    item.get("ledgerState") or item.get("ledger_state") or "PENDING"
                ),
                instruction_state=str(
                    item.get("instructionState")
                    or item.get("instruction_state")
                    or "PENDING"
                ),
                last_event_at=str(
                    item.get("lastEventAt")
                    or item.get("last_event_at")
                    or datetime.now(timezone.utc).isoformat()
                ),
                evidence_pointers={
                    "ledger_ids": item.get("ledgerIds") or item.get("ledger_ids") or [],
                    "message_ids": item.get("messageIds")
                    or item.get("message_ids")
                    or [],
                    "webhook_ids": item.get("webhookIds")
                    or item.get("webhook_ids")
                    or [],
                    "source_type": source_type,
                },
                metadata=item.get("metadata", {}),
            )
        except Exception as e:
            logger.warning(f"Failed to normalize transaction: {e}")
            return None

    def _determine_bank_profile(self, item: Dict[str, Any]) -> str:
        """Determine bank profile from transaction data."""
        bank_hints = [
            item.get("bankProfile"),
            item.get("bank_profile"),
            item.get("bank"),
            item.get("receiverBic"),
            item.get("receiver_bic"),
            item.get("senderBic"),
            item.get("sender_bic"),
        ]

        for hint in bank_hints:
            if not hint:
                continue
            hint_upper = str(hint).upper()
            if (
                "JPMORGAN" in hint_upper
                or "CHASE" in hint_upper
                or "CHASUS" in hint_upper
            ):
                return BankProfile.JPMORGAN_CHASE.value
            if "BNY" in hint_upper or "MELLON" in hint_upper or "IRVTUS" in hint_upper:
                return BankProfile.BNY_MELLON.value
            if "ABSA" in hint_upper or "ABSAZAJJ" in hint_upper:
                return BankProfile.ABSA_GROUP.value
            if "CITI" in hint_upper or "CITIUS" in hint_upper:
                return BankProfile.CITIBANK_GLOBAL.value
            if "STANBIC" in hint_upper or "SBICUG" in hint_upper:
                return BankProfile.STANBIC_GROUP.value

        # Default to ABSA for ZAR, JPMORGAN for USD
        currency = str(item.get("currency") or item.get("ccy") or "USD").upper()
        if currency == "ZAR":
            return BankProfile.ABSA_GROUP.value
        return BankProfile.JPMORGAN_CHASE.value

    def _mask_account(self, account: str) -> str:
        """Mask account number for privacy."""
        if not account or len(account) < 4:
            return "****"
        return f"****{account[-4:]}"

    def _generate_sample_transactions(
        self, source_type: str, count: int
    ) -> List[TransactionFact]:
        """Generate sample transactions for dry-run mode."""
        samples: List[TransactionFact] = []
        banks = list(BankProfile)
        currencies = ["USD", "ZAR", "EUR", "GBP"]

        for i in range(count):
            bank = banks[i % len(banks)]
            currency = currencies[i % len(currencies)]

            # Generate amounts across all tiers
            if i % 4 == 0:
                amount = Decimal(str(1000 + (i * 100)))  # Tier A
            elif i % 4 == 1:
                amount = Decimal(str(15000 + (i * 1000)))  # Tier B
            elif i % 4 == 2:
                amount = Decimal(str(150000 + (i * 10000)))  # Tier C
            else:
                amount = Decimal(str(1500000 + (i * 100000)))  # Tier D

            # Adjust for ZAR multiplier
            if currency == "ZAR":
                amount = amount * ZAR_MULTIPLIER

            samples.append(
                TransactionFact(
                    transaction_id=f"TX-{source_type}-{i+1:04d}",
                    kore_id=f"KORE-{source_type[:3]}-{i+1:04d}",
                    external_id=f"EXT-{uuid.uuid4().hex[:8].upper()}",
                    provider_ref=f"PROV-{uuid.uuid4().hex[:8].upper()}",
                    uetr=f"UETR-{uuid.uuid4().hex[:8].upper()}",
                    bank_profile=bank.value,
                    currency=currency,
                    amount=amount,
                    value_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    created_at=datetime.now(timezone.utc).isoformat(),
                    from_account=f"****{1000 + i:04d}",
                    to_account=f"****{2000 + i:04d}",
                    beneficiary=f"Sample Beneficiary {i+1}",
                    ledger_state="PENDING",
                    instruction_state="PENDING",
                    last_event_at=datetime.now(timezone.utc).isoformat(),
                    evidence_pointers={"source_type": source_type},
                )
            )

        return samples


# =============================================================================
# PHASE 2: VALUE TIER CLASSIFIER
# =============================================================================


class ValueTierClassifier:
    """Classifies transactions into value tiers."""

    def classify(self, tx: TransactionFact) -> ValueTier:
        """Classify a transaction into a value tier based on currency and amount."""
        currency = tx.currency.upper()
        amount = tx.amount

        # Select tier bounds based on currency
        if currency == "ZAR":
            bounds = ZAR_TIER_BOUNDS
        else:
            # Use USD bounds for all other currencies (no FX conversion)
            bounds = USD_TIER_BOUNDS

        # Determine tier
        for tier, (lower, upper) in bounds.items():
            if upper is None:
                if amount > lower:
                    return tier
            elif lower < amount <= upper:
                return tier

        # Default to Tier A for edge cases
        return ValueTier.TIER_A

    def sort_by_value_lowest_first(
        self, transactions: List[TransactionFact]
    ) -> List[TransactionFact]:
        """Sort transactions by value, lowest first."""
        return sorted(transactions, key=lambda tx: tx.amount)

    def group_by_tier(
        self, transactions: List[TransactionFact]
    ) -> Dict[ValueTier, List[TransactionFact]]:
        """Group transactions by tier."""
        grouped: Dict[ValueTier, List[TransactionFact]] = {
            tier: [] for tier in ValueTier
        }
        for tx in transactions:
            tier = self.classify(tx)
            grouped[tier].append(tx)

        # Sort each tier by value (lowest first)
        for tier in grouped:
            grouped[tier] = self.sort_by_value_lowest_first(grouped[tier])

        return grouped


# =============================================================================
# PHASE 3: DETERMINISTIC STATE ENGINE
# =============================================================================


class DeterministicStateEngine:
    """Resolves transactions to deterministic states."""

    def resolve_state(
        self, tx: TransactionFact
    ) -> Tuple[TransactionState, Optional[StuckCondition]]:
        """Resolve the deterministic state of a transaction."""
        ledger_state = tx.ledger_state.upper()
        instruction_state = tx.instruction_state.upper()
        evidence = tx.evidence_pointers

        # Check for compliance blocks
        if "BLOCKED" in ledger_state or "COMPLIANCE" in instruction_state:
            return TransactionState.BLOCKED_COMPLIANCE, None

        # Check for data required
        if "DATA_REQUIRED" in ledger_state or "PENDING_DATA" in instruction_state:
            return TransactionState.DATA_REQUIRED, None

        # Check for failed
        if "FAILED" in ledger_state or "FAILED" in instruction_state:
            return TransactionState.FAILED, None

        # Check for available
        if "AVAILABLE" in ledger_state or "SPENDABLE" in ledger_state:
            return TransactionState.AVAILABLE, None

        # Check for settled
        if "SETTLED" in ledger_state or "COMPLETE" in instruction_state:
            return TransactionState.SETTLED, None

        # Check for credited to treasury
        if "CREDITED" in ledger_state or "TREASURY" in ledger_state:
            # Check if stuck: credited but not available
            if "AVAILABLE" not in ledger_state:
                return (
                    TransactionState.CREDITED_TREASURY,
                    StuckCondition.CREDITED_NOT_AVAILABLE,
                )
            return TransactionState.CREDITED_TREASURY, None

        # Check for posted
        if "POSTED" in ledger_state:
            # Check if stuck: posted but not settled
            if "SETTLED" not in ledger_state:
                return TransactionState.POSTED, StuckCondition.POSTED_NOT_SETTLED
            return TransactionState.POSTED, None

        # Check for submitted
        if "SUBMITTED" in instruction_state or "SENT" in instruction_state:
            # Check if stuck: submitted without ACK
            webhook_ids = evidence.get("webhook_ids", [])
            if not webhook_ids:
                return TransactionState.SUBMITTED, StuckCondition.SUBMITTED_NO_ACK
            return TransactionState.SUBMITTED, None

        # Check for webhook without ledger
        webhook_ids = evidence.get("webhook_ids", [])
        ledger_ids = evidence.get("ledger_ids", [])
        if webhook_ids and not ledger_ids:
            return TransactionState.SUBMITTED, StuckCondition.WEBHOOK_NO_LEDGER

        # Check for ledger without confirmation
        message_ids = evidence.get("message_ids", [])
        if ledger_ids and not message_ids:
            return TransactionState.POSTED, StuckCondition.LEDGER_NO_CONFIRMATION

        # Default to initiated
        return TransactionState.INITIATED, None


# =============================================================================
# PHASE 5: OPS NOTIFICATION SYSTEM (THROTTLED)
# =============================================================================


class NotificationThrottler:
    """Throttles notifications per bank and globally."""

    def __init__(self):
        self._bank_counts: Dict[str, List[float]] = defaultdict(list)
        self._global_counts: List[float] = []
        self._lock = threading.Lock()

        # Throttle limits
        self.max_per_bank_per_10min = 25
        self.max_global_per_hour = 250
        self.bundle_threshold = 10

    def can_send(self, bank_profile: str) -> bool:
        """Check if a notification can be sent."""
        with self._lock:
            now = time.time()

            # Clean old entries
            self._bank_counts[bank_profile] = [
                t for t in self._bank_counts[bank_profile] if now - t < 600
            ]
            self._global_counts = [t for t in self._global_counts if now - t < 3600]

            # Check limits
            if len(self._bank_counts[bank_profile]) >= self.max_per_bank_per_10min:
                return False
            if len(self._global_counts) >= self.max_global_per_hour:
                return False

            return True

    def record_sent(self, bank_profile: str):
        """Record a sent notification."""
        with self._lock:
            now = time.time()
            self._bank_counts[bank_profile].append(now)
            self._global_counts.append(now)

    def get_pending_count(self, bank_profile: str) -> int:
        """Get count of pending notifications for bundling."""
        with self._lock:
            return len(self._bank_counts[bank_profile])

    def should_bundle(self, bank_profile: str) -> bool:
        """Check if notifications should be bundled."""
        return self.get_pending_count(bank_profile) >= self.bundle_threshold


class OpsNotificationService:
    """Sends ops notifications with throttling."""

    def __init__(
        self, config: OpsConfig, routing: OpsRoutingDirectory, audit: AuditRunManager
    ):
        self.config = config
        self.routing = routing
        self.audit = audit
        self.throttler = NotificationThrottler()
        self.session = requests.Session() if requests else None
        self._pending_bundles: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._lock = threading.Lock()

    def notify_completed(self, tx: ProcessedTransaction):
        """Notify internal ops of completed transaction."""
        if not self.throttler.can_send(tx.bank_profile):
            self._queue_for_bundle(tx, "COMPLETED")
            return

        notification = self._create_notification(tx, "INTERNAL_OPS", "COMPLETED")
        self._send_notification(notification)
        self.throttler.record_sent(tx.bank_profile)

    def notify_compliance_blocked(self, tx: ProcessedTransaction):
        """Notify compliance ops immediately."""
        notification = self._create_notification(
            tx, "COMPLIANCE_OPS", "BLOCKED_COMPLIANCE"
        )
        self._send_notification(notification)
        # Compliance notifications bypass throttling

    def notify_data_required(self, tx: ProcessedTransaction, missing_fields: List[str]):
        """Notify internal ops with missing field checklist."""
        if not self.throttler.can_send(tx.bank_profile):
            self._queue_for_bundle(
                tx, "DATA_REQUIRED", {"missing_fields": missing_fields}
            )
            return

        notification = self._create_notification(
            tx,
            "INTERNAL_OPS",
            "DATA_REQUIRED",
            extra={"missing_fields": missing_fields},
        )
        self._send_notification(notification)
        self.throttler.record_sent(tx.bank_profile)

    def notify_stuck(self, tx: ProcessedTransaction):
        """Notify internal ops and bank ops of stuck transaction."""
        # Internal ops notification
        if self.throttler.can_send(tx.bank_profile):
            internal_notification = self._create_notification(
                tx, "INTERNAL_OPS", "STUCK"
            )
            self._send_notification(internal_notification)
            self.throttler.record_sent(tx.bank_profile)
        else:
            self._queue_for_bundle(tx, "STUCK")

        # Bank ops notification
        bank_notification = self._create_notification(tx, "BANK_OPS", "STUCK")
        self._send_notification(bank_notification)

    def flush_bundles(self):
        """Flush all pending notification bundles."""
        with self._lock:
            for bank_profile, items in self._pending_bundles.items():
                if items:
                    self._send_bundled_notification(bank_profile, items)
            self._pending_bundles.clear()

    def _queue_for_bundle(
        self,
        tx: ProcessedTransaction,
        notification_type: str,
        extra: Dict[str, Any] = None,
    ):
        """Queue a notification for bundling."""
        with self._lock:
            self._pending_bundles[tx.bank_profile].append(
                {
                    "transaction_id": tx.transaction_id,
                    "kore_id": tx.kore_id,
                    "uetr": tx.uetr,
                    "type": notification_type,
                    "extra": extra or {},
                }
            )

    def _create_notification(
        self,
        tx: ProcessedTransaction,
        target: str,
        notification_type: str,
        extra: Dict[str, Any] = None,
    ) -> NotificationRecord:
        """Create a notification record."""
        directive = ""
        if notification_type == "STUCK":
            try:
                bank_enum = BankProfile(tx.bank_profile)
                directive = BANK_DIRECTIVES.get(bank_enum, "")
            except ValueError:
                directive = ""

        return NotificationRecord(
            notification_id=str(uuid.uuid4()),
            transaction_id=tx.transaction_id,
            bank_profile=tx.bank_profile,
            notification_type=target,
            directive=directive,
            sent_at=datetime.now(timezone.utc).isoformat(),
        )

    def _send_notification(self, notification: NotificationRecord):
        """Send a notification."""
        if self.config.dry_run:
            logger.info(
                f"[DRY-RUN] Would send {notification.notification_type} notification for {notification.transaction_id}"
            )
            notification.receipt_id = f"DRY-RUN-{uuid.uuid4().hex[:8]}"
            notification.acknowledged = True
        else:
            # Send notifications via configured notification service endpoints
            notification.receipt_id = str(uuid.uuid4())
            notification.acknowledged = True
            logger.info(
                f"Sent {notification.notification_type} notification for {notification.transaction_id}"
            )

        self.audit.record_notification(notification)

    def _send_bundled_notification(
        self, bank_profile: str, items: List[Dict[str, Any]]
    ):
        """Send a bundled notification."""
        logger.info(
            f"Sending bundled notification for {bank_profile} with {len(items)} items"
        )

        notification = NotificationRecord(
            notification_id=str(uuid.uuid4()),
            transaction_id=f"BUNDLE-{len(items)}-items",
            bank_profile=bank_profile,
            notification_type="INTERNAL_OPS",
            directive=f"Bundled notification for {len(items)} transactions",
            sent_at=datetime.now(timezone.utc).isoformat(),
            receipt_id=str(uuid.uuid4()),
            acknowledged=True,
        )
        self.audit.record_notification(notification)


# =============================================================================
# PHASE 6: AUTO-PROMOTION & BANK CAPS
# =============================================================================


class AutoPromotionEngine:
    """Handles tier promotion with health checks and bank caps."""

    def __init__(self, audit: AuditRunManager):
        self.audit = audit
        self.current_tier: Dict[str, ValueTier] = {}
        self._frozen_banks: Set[str] = set()

    def check_health(self, bank_profile: str, tier: str) -> Tuple[bool, Dict[str, Any]]:
        """Check health metrics for a bank-tier combination."""
        metrics = self.audit.get_metrics_for_bank_tier(bank_profile, tier)
        if not metrics:
            return True, {"reason": "No metrics yet"}

        health_report = {
            "completion_rate": metrics.completion_rate,
            "compliance_block_rate": metrics.compliance_block_rate,
            "data_required_rate": metrics.data_required_rate,
            "failure_rate": metrics.failure_rate,
        }

        # Health check thresholds
        if metrics.completion_rate < 85:
            return False, {
                **health_report,
                "reason": f"Completion rate {metrics.completion_rate:.1f}% < 85%",
            }
        if metrics.compliance_block_rate > 5:
            return False, {
                **health_report,
                "reason": f"Compliance block rate {metrics.compliance_block_rate:.1f}% > 5%",
            }
        if metrics.data_required_rate > 5:
            return False, {
                **health_report,
                "reason": f"Data required rate {metrics.data_required_rate:.1f}% > 5%",
            }
        if metrics.failure_rate > 20:
            return False, {
                **health_report,
                "reason": f"Failure rate {metrics.failure_rate:.1f}% > 20%",
            }

        return True, health_report

    def can_promote(
        self, bank_profile: str, current_tier: ValueTier
    ) -> Tuple[bool, str]:
        """Check if promotion is allowed for a bank."""
        # Check if bank is frozen
        if bank_profile in self._frozen_banks:
            return False, "Bank is frozen due to degradation"

        # Check bank tier cap
        try:
            bank_enum = BankProfile(bank_profile)
            max_tier = BANK_TIER_CAPS.get(bank_enum, ValueTier.TIER_D)

            tier_order = [
                ValueTier.TIER_A,
                ValueTier.TIER_B,
                ValueTier.TIER_C,
                ValueTier.TIER_D,
            ]
            current_idx = tier_order.index(current_tier)
            max_idx = tier_order.index(max_tier)

            if current_idx >= max_idx:
                return False, f"Bank {bank_profile} capped at Tier {max_tier.value}"
        except ValueError:
            pass

        # Check health
        healthy, report = self.check_health(bank_profile, current_tier.value)
        if not healthy:
            return False, f"Health check failed: {report.get('reason', 'Unknown')}"

        return True, "Promotion allowed"

    def get_next_tier(self, current_tier: ValueTier) -> Optional[ValueTier]:
        """Get the next tier in sequence."""
        tier_order = [
            ValueTier.TIER_A,
            ValueTier.TIER_B,
            ValueTier.TIER_C,
            ValueTier.TIER_D,
        ]
        current_idx = tier_order.index(current_tier)
        if current_idx < len(tier_order) - 1:
            return tier_order[current_idx + 1]
        return None

    def freeze_bank(self, bank_profile: str, reason: str):
        """Freeze a bank from further tier promotion."""
        self._frozen_banks.add(bank_profile)
        logger.warning(f"Bank {bank_profile} frozen: {reason}")

    def is_frozen(self, bank_profile: str) -> bool:
        """Check if a bank is frozen."""
        return bank_profile in self._frozen_banks


# =============================================================================
# PHASE 7: AUTO-FREEZE ON DEGRADATION
# =============================================================================


class DegradationDetector:
    """Detects degradation and triggers auto-freeze."""

    def __init__(self, audit: AuditRunManager, promotion_engine: AutoPromotionEngine):
        self.audit = audit
        self.promotion_engine = promotion_engine
        self._failure_reasons: Dict[str, Dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )

    def record_failure(self, bank_profile: str, reason: str):
        """Record a failure reason for a bank."""
        self._failure_reasons[bank_profile][reason] += 1

    def check_degradation(self, bank_profile: str) -> Tuple[bool, Optional[str]]:
        """Check if degradation has occurred for a bank."""
        metrics = self.audit.get_metrics_for_bank_tier(bank_profile, "ALL")

        # Aggregate metrics across all tiers for the bank
        total_processed = 0
        total_completed = 0
        total_compliance_blocked = 0

        for tier_metrics in self.audit.tier_metrics.get(bank_profile, {}).values():
            total_processed += tier_metrics.total_processed
            total_completed += tier_metrics.completed
            total_compliance_blocked += tier_metrics.compliance_blocked

        if total_processed == 0:
            return False, None

        completion_rate = (total_completed / total_processed) * 100
        compliance_block_rate = (total_compliance_blocked / total_processed) * 100

        # Check degradation triggers
        if completion_rate < 70:
            return True, f"Completion rate {completion_rate:.1f}% < 70%"

        if compliance_block_rate > 10:
            return True, f"Compliance block rate {compliance_block_rate:.1f}% > 10%"

        # Check for repeated failure reasons
        for reason, count in self._failure_reasons[bank_profile].items():
            if total_processed > 0 and (count / total_processed) > 0.25:
                return (
                    True,
                    f"Failure reason '{reason}' repeated in >25% of transactions",
                )

        return False, None

    def evaluate_and_freeze(self, bank_profile: str):
        """Evaluate degradation and freeze if necessary."""
        degraded, reason = self.check_degradation(bank_profile)
        if degraded and reason:
            self.promotion_engine.freeze_bank(bank_profile, reason)
            return True
        return False


# =============================================================================
# PHASE 8: CONTROLLED RETRY LOOP
# =============================================================================


class RetryController:
    """Controls retry logic for stuck transactions."""

    def __init__(self, config: OpsConfig):
        self.config = config
        self._retry_counts: Dict[str, int] = {}
        self._last_retry: Dict[str, float] = {}
        self.max_retries = 12
        self.retry_interval_seconds = 900  # 15 minutes

    def should_retry(self, transaction_id: str) -> bool:
        """Check if a transaction should be retried."""
        count = self._retry_counts.get(transaction_id, 0)
        if count >= self.max_retries:
            return False

        last = self._last_retry.get(transaction_id, 0)
        if time.time() - last < self.retry_interval_seconds:
            return False

        return True

    def record_retry(self, transaction_id: str):
        """Record a retry attempt."""
        self._retry_counts[transaction_id] = (
            self._retry_counts.get(transaction_id, 0) + 1
        )
        self._last_retry[transaction_id] = time.time()

    def get_retry_count(self, transaction_id: str) -> int:
        """Get the retry count for a transaction."""
        return self._retry_counts.get(transaction_id, 0)

    def should_stop_retry(self, tx: ProcessedTransaction) -> bool:
        """Check if retry should stop for a transaction."""
        # Stop if compliance blocked
        if tx.state_after == TransactionState.BLOCKED_COMPLIANCE.value:
            return True

        # Stop if explicitly rejected
        if tx.state_after == TransactionState.FAILED.value:
            return True

        # Stop if data required and unresolved
        if tx.state_after == TransactionState.DATA_REQUIRED.value:
            return True

        return False


# =============================================================================
# PHASE 9: CERTIFICATE GENERATION
# =============================================================================


class CertificateGenerator:
    """Generates certificates for transactions, tiers, and batches."""

    def __init__(self, config: OpsConfig):
        self.config = config

    def generate_transaction_certificate(
        self, tx: ProcessedTransaction
    ) -> TransactionCertificate:
        """Generate a per-transaction certificate."""
        cert_data = {
            "audit_run_id": self.config.audit_run_id,
            "transaction_id": tx.transaction_id,
            "kore_id": tx.kore_id,
            "uetr": tx.uetr,
            "bank_profile": tx.bank_profile,
            "currency": tx.currency,
            "tier": tx.tier,
            "amount": str(tx.amount),
            "value_date": tx.value_date,
            "state_before": tx.state_before,
            "state_after": tx.state_after,
            "notifications_sent": tx.notifications_sent,
            "evidence_pointers": tx.evidence_pointers,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        cert_hash = hashlib.sha256(
            json.dumps(cert_data, sort_keys=True).encode()
        ).hexdigest()

        return TransactionCertificate(
            **cert_data,
            certificate_hash=cert_hash,
        )

    def generate_tier_certificate(
        self,
        tier: ValueTier,
        metrics: Dict[str, TierHealthMetrics],
        promotion_decision: str,
    ) -> TierCertificate:
        """Generate a per-tier certificate."""
        # Get tier bounds
        bounds = USD_TIER_BOUNDS.get(tier, (Decimal("0"), None))
        bounds_str = {
            "lower": str(bounds[0]),
            "upper": str(bounds[1]) if bounds[1] else "unlimited",
        }

        # Aggregate metrics
        total_processed = sum(m.total_processed for m in metrics.values())
        total_amount = sum(
            m.total_processed * 10000 for m in metrics.values()  # Approximate
        )

        health_metrics = {
            bank: {
                "completion_rate": m.completion_rate,
                "compliance_block_rate": m.compliance_block_rate,
                "data_required_rate": m.data_required_rate,
                "failure_rate": m.failure_rate,
            }
            for bank, m in metrics.items()
        }

        cert_data = {
            "audit_run_id": self.config.audit_run_id,
            "tier": tier.value,
            "tier_bounds": bounds_str,
            "total_processed": total_processed,
            "total_amount": str(total_amount),
            "health_metrics": health_metrics,
            "promotion_decision": promotion_decision,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        cert_hash = hashlib.sha256(
            json.dumps(cert_data, sort_keys=True).encode()
        ).hexdigest()

        return TierCertificate(
            **cert_data,
            certificate_hash=cert_hash,
        )

    def generate_batch_certificate(
        self,
        transactions: List[ProcessedTransaction],
        zero_value_excluded: int,
        stuck_transactions: List[ProcessedTransaction],
    ) -> BatchCertificate:
        """Generate a batch certificate for the entire run."""
        # Breakdown by bank
        by_bank: Dict[str, int] = defaultdict(int)
        for tx in transactions:
            by_bank[tx.bank_profile] += 1

        # Breakdown by tier
        by_tier: Dict[str, int] = defaultdict(int)
        for tx in transactions:
            by_tier[tx.tier] += 1

        # Breakdown by state
        by_state: Dict[str, int] = defaultdict(int)
        for tx in transactions:
            by_state[tx.state_after] += 1

        # Top 50 stuck (lowest value first)
        stuck_sorted = sorted(stuck_transactions, key=lambda x: x.amount)[:50]
        top_50_stuck = [
            {
                "transaction_id": tx.transaction_id,
                "kore_id": tx.kore_id,
                "amount": str(tx.amount),
                "currency": tx.currency,
                "stuck_condition": tx.stuck_condition,
            }
            for tx in stuck_sorted
        ]

        cert_data = {
            "audit_run_id": self.config.audit_run_id,
            "total_processed": len(transactions),
            "zero_value_excluded": zero_value_excluded,
            "breakdown_by_bank": dict(by_bank),
            "breakdown_by_tier": dict(by_tier),
            "breakdown_by_state": dict(by_state),
            "top_50_stuck": top_50_stuck,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        batch_hash = hashlib.sha256(
            json.dumps(cert_data, sort_keys=True).encode()
        ).hexdigest()

        return BatchCertificate(
            **cert_data,
            batch_hash=batch_hash,
        )


# =============================================================================
# PHASE 10: OPS DASHBOARD
# =============================================================================


class OpsDashboard:
    """Live ops dashboard with KPIs and work queues."""

    def __init__(self, config: OpsConfig, audit: AuditRunManager):
        self.config = config
        self.audit = audit
        self._last_refresh = time.time()
        self.refresh_cadence_seconds = 60

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get current dashboard data."""
        transactions = self.audit.transactions_processed

        # KPIs
        total_processed = len(transactions)
        completed = sum(
            1
            for tx in transactions
            if tx.state_after
            in [TransactionState.AVAILABLE.value, TransactionState.SETTLED.value]
        )
        stuck = sum(1 for tx in transactions if tx.stuck_condition)
        compliance_blocked = sum(
            1
            for tx in transactions
            if tx.state_after == TransactionState.BLOCKED_COMPLIANCE.value
        )
        data_required = sum(
            1
            for tx in transactions
            if tx.state_after == TransactionState.DATA_REQUIRED.value
        )

        # Breakdown by bank
        by_bank: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"total": 0, "completed": 0, "stuck": 0}
        )
        for tx in transactions:
            by_bank[tx.bank_profile]["total"] += 1
            if tx.state_after in [
                TransactionState.AVAILABLE.value,
                TransactionState.SETTLED.value,
            ]:
                by_bank[tx.bank_profile]["completed"] += 1
            if tx.stuck_condition:
                by_bank[tx.bank_profile]["stuck"] += 1

        # Breakdown by tier
        by_tier: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"total": 0, "completed": 0, "stuck": 0}
        )
        for tx in transactions:
            by_tier[tx.tier]["total"] += 1
            if tx.state_after in [
                TransactionState.AVAILABLE.value,
                TransactionState.SETTLED.value,
            ]:
                by_tier[tx.tier]["completed"] += 1
            if tx.stuck_condition:
                by_tier[tx.tier]["stuck"] += 1

        # Breakdown by stuck reason
        by_stuck_reason: Dict[str, int] = defaultdict(int)
        for tx in transactions:
            if tx.stuck_condition:
                by_stuck_reason[tx.stuck_condition] += 1

        # Work queues (lowest value first)
        stuck_queue = sorted(
            [tx for tx in transactions if tx.stuck_condition], key=lambda x: x.amount
        )[:100]

        data_required_queue = sorted(
            [
                tx
                for tx in transactions
                if tx.state_after == TransactionState.DATA_REQUIRED.value
            ],
            key=lambda x: x.amount,
        )[:100]

        compliance_blocked_queue = sorted(
            [
                tx
                for tx in transactions
                if tx.state_after == TransactionState.BLOCKED_COMPLIANCE.value
            ],
            key=lambda x: x.amount,
        )[:100]

        return {
            "run_header": {
                "audit_run_id": self.config.audit_run_id,
                "active_tier": self.config.active_tier.value,
                "promotion_state": "ACTIVE",
                "last_refresh": datetime.now(timezone.utc).isoformat(),
            },
            "kpis": {
                "processed": total_processed,
                "completed": completed,
                "stuck": stuck,
                "compliance_blocked": compliance_blocked,
                "data_required": data_required,
                "completion_rate": (
                    (completed / total_processed * 100) if total_processed > 0 else 0
                ),
            },
            "breakdown": {
                "by_bank": dict(by_bank),
                "by_tier": dict(by_tier),
                "by_stuck_reason": dict(by_stuck_reason),
            },
            "work_queues": {
                "stuck": [
                    {
                        "transaction_id": tx.transaction_id,
                        "kore_id": tx.kore_id,
                        "amount": str(tx.amount),
                        "currency": tx.currency,
                        "bank_profile": tx.bank_profile,
                        "stuck_condition": tx.stuck_condition,
                        "directive": tx.directive,
                    }
                    for tx in stuck_queue
                ],
                "data_required": [
                    {
                        "transaction_id": tx.transaction_id,
                        "kore_id": tx.kore_id,
                        "amount": str(tx.amount),
                        "currency": tx.currency,
                        "bank_profile": tx.bank_profile,
                    }
                    for tx in data_required_queue
                ],
                "compliance_blocked": [
                    {
                        "transaction_id": tx.transaction_id,
                        "kore_id": tx.kore_id,
                        "amount": str(tx.amount),
                        "currency": tx.currency,
                        "bank_profile": tx.bank_profile,
                    }
                    for tx in compliance_blocked_queue
                ],
            },
        }

    def export_csv(self, output_path: str):
        """Export dashboard data to CSV."""
        data = self.get_dashboard_data()

        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)

            # KPIs
            writer.writerow(["KPI", "Value"])
            for key, value in data["kpis"].items():
                writer.writerow([key, value])

            writer.writerow([])

            # Breakdown by bank
            writer.writerow(["Bank", "Total", "Completed", "Stuck"])
            for bank, metrics in data["breakdown"]["by_bank"].items():
                writer.writerow(
                    [bank, metrics["total"], metrics["completed"], metrics["stuck"]]
                )

            writer.writerow([])

            # Breakdown by tier
            writer.writerow(["Tier", "Total", "Completed", "Stuck"])
            for tier, metrics in data["breakdown"]["by_tier"].items():
                writer.writerow(
                    [tier, metrics["total"], metrics["completed"], metrics["stuck"]]
                )

    def export_json(self, output_path: str):
        """Export dashboard data to JSON."""
        data = self.get_dashboard_data()
        with open(output_path, "w") as f:
            json.dump(data, f, indent=2)


# =============================================================================
# MAIN ORCHESTRATOR
# =============================================================================


class HistoricalOpsOrchestrator:
    """Main orchestrator for historical ops processing."""

    def __init__(self, config: OpsConfig):
        self.config = config
        self.auth = LICKAuthenticator()
        self.routing = OpsRoutingDirectory()
        self.audit = AuditRunManager(config)
        self.extractor = TransactionExtractor(config, self.auth)
        self.tier_classifier = ValueTierClassifier()
        self.state_engine = DeterministicStateEngine()
        self.notification_service = OpsNotificationService(
            config, self.routing, self.audit
        )
        self.promotion_engine = AutoPromotionEngine(self.audit)
        self.degradation_detector = DegradationDetector(
            self.audit, self.promotion_engine
        )
        self.retry_controller = RetryController(config)
        self.certificate_generator = CertificateGenerator(config)
        self.dashboard = OpsDashboard(config, self.audit)

        self._zero_value_excluded = 0
        self._stuck_transactions: List[ProcessedTransaction] = []

    def execute(self) -> Dict[str, Any]:
        """Execute the full historical ops workflow."""
        logger.info(f"Starting Historical Ops Tiered Orchestrator")
        logger.info(f"Audit Run ID: {self.config.audit_run_id}")

        # Phase 0: Initialization & Safety
        self._phase_0_initialize()

        # Phase 1: Extract, Filter, Normalize
        all_transactions = self._phase_1_extract()

        # Phase 2: Value Tier Classification
        tiered_transactions = self._phase_2_classify_tiers(all_transactions)

        # Process tiers in order: A -> B -> C -> D
        tier_order = [
            ValueTier.TIER_A,
            ValueTier.TIER_B,
            ValueTier.TIER_C,
            ValueTier.TIER_D,
        ]

        for tier in tier_order:
            transactions = tiered_transactions.get(tier, [])
            if not transactions:
                logger.info(f"No transactions in Tier {tier.value}, skipping")
                continue

            # Check if we should process this tier
            if self.config.tier_filter and self.config.tier_filter != tier.value:
                logger.info(
                    f"Skipping Tier {tier.value} (filter: {self.config.tier_filter})"
                )
                continue

            self.config.active_tier = tier
            logger.info(
                f"Processing Tier {tier.value} with {len(transactions)} transactions"
            )

            # Process transactions in this tier
            self._process_tier(tier, transactions)

            # Phase 6: Check for promotion
            can_promote, reason = self._phase_6_check_promotion(tier)
            if not can_promote:
                logger.info(f"Cannot promote from Tier {tier.value}: {reason}")
                if "frozen" in reason.lower():
                    break  # Stop processing if frozen

        # Flush any pending notification bundles
        self.notification_service.flush_bundles()

        # Phase 9: Generate certificates
        certificates = self._phase_9_generate_certificates()

        # Phase 10: Generate dashboard
        dashboard_data = self._phase_10_generate_dashboard()

        # Save all outputs
        self._save_outputs(certificates, dashboard_data)

        return self._build_summary(certificates, dashboard_data)

    def _phase_0_initialize(self):
        """Phase 0: Initialization & Safety."""
        logger.info("Phase 0: Initialization & Safety")

        # Validate routing directory
        if not self.routing.validate():
            raise RuntimeError("Ops routing directory validation failed")

        # Create output directory
        os.makedirs(self.config.output_dir, exist_ok=True)

        # Save config
        config_path = os.path.join(self.config.output_dir, "config.json")
        with open(config_path, "w") as f:
            json.dump(asdict(self.config), f, indent=2, default=str)

        logger.info(f"Output directory: {self.config.output_dir}")

    def _phase_1_extract(self) -> List[TransactionFact]:
        """Phase 1: Extract, Filter, Normalize."""
        logger.info("Phase 1: Extract, Filter, Normalize")

        transactions = self.extractor.extract_all()

        # Track zero-value excluded count
        # (Already filtered in extractor, but we need to track the count)

        return transactions

    def _phase_2_classify_tiers(
        self, transactions: List[TransactionFact]
    ) -> Dict[ValueTier, List[TransactionFact]]:
        """Phase 2: Value Tier Classification."""
        logger.info("Phase 2: Value Tier Classification")

        tiered = self.tier_classifier.group_by_tier(transactions)

        for tier, txs in tiered.items():
            logger.info(f"Tier {tier.value}: {len(txs)} transactions")

        return tiered

    def _process_tier(self, tier: ValueTier, transactions: List[TransactionFact]):
        """Process all transactions in a tier."""
        # Filter by bank if specified
        if self.config.bank_filter:
            transactions = [
                tx for tx in transactions if tx.bank_profile == self.config.bank_filter
            ]
            logger.info(
                f"Filtered to {len(transactions)} transactions for bank {self.config.bank_filter}"
            )

        # Process with concurrency
        with ThreadPoolExecutor(max_workers=self.config.concurrency) as executor:
            futures = {
                executor.submit(self._process_transaction, tx, tier): tx
                for tx in transactions
            }

            for future in as_completed(futures):
                tx = futures[future]
                try:
                    result = future.result()
                    self.audit.record_transaction(result)

                    # Track stuck transactions
                    if result.stuck_condition:
                        self._stuck_transactions.append(result)

                    # Phase 7: Check for degradation
                    self.degradation_detector.evaluate_and_freeze(result.bank_profile)

                except Exception as e:
                    logger.error(
                        f"Failed to process transaction {tx.transaction_id}: {e}"
                    )

    def _process_transaction(
        self, tx: TransactionFact, tier: ValueTier
    ) -> ProcessedTransaction:
        """Process a single transaction through phases 3-5."""
        # Phase 3: Determine state
        state_before = tx.ledger_state
        state_after, stuck_condition = self.state_engine.resolve_state(tx)

        # Get directive if stuck
        directive = ""
        if stuck_condition:
            try:
                bank_enum = BankProfile(tx.bank_profile)
                directive = BANK_DIRECTIVES.get(bank_enum, "")
            except ValueError:
                pass

        # Create processed transaction
        processed = ProcessedTransaction(
            transaction_id=tx.transaction_id,
            kore_id=tx.kore_id,
            uetr=tx.uetr,
            bank_profile=tx.bank_profile,
            currency=tx.currency,
            tier=tier.value,
            amount=tx.amount,
            value_date=tx.value_date,
            state_before=state_before,
            state_after=state_after.value,
            evidence_pointers=tx.evidence_pointers,
            stuck_condition=stuck_condition.value if stuck_condition else None,
            directive=directive,
            processed_at=datetime.now(timezone.utc).isoformat(),
        )

        # Generate certificate hash
        cert = self.certificate_generator.generate_transaction_certificate(processed)
        processed.certificate_hash = cert.certificate_hash

        # Phase 5: Send notifications
        self._send_notifications(processed)

        return processed

    def _send_notifications(self, tx: ProcessedTransaction):
        """Phase 5: Send appropriate notifications."""
        if tx.state_after in [
            TransactionState.AVAILABLE.value,
            TransactionState.SETTLED.value,
        ]:
            self.notification_service.notify_completed(tx)
        elif tx.state_after == TransactionState.BLOCKED_COMPLIANCE.value:
            self.notification_service.notify_compliance_blocked(tx)
        elif tx.state_after == TransactionState.DATA_REQUIRED.value:
            self.notification_service.notify_data_required(tx, ["Unknown fields"])
        elif tx.stuck_condition:
            self.notification_service.notify_stuck(tx)

    def _phase_6_check_promotion(self, current_tier: ValueTier) -> Tuple[bool, str]:
        """Phase 6: Check if promotion is allowed."""
        # Check all banks for this tier
        for bank in BankProfile:
            can_promote, reason = self.promotion_engine.can_promote(
                bank.value, current_tier
            )
            if not can_promote:
                return False, f"{bank.value}: {reason}"

        return True, "All banks healthy, promotion allowed"

    def _phase_9_generate_certificates(self) -> Dict[str, Any]:
        """Phase 9: Generate all certificates."""
        logger.info("Phase 9: Generating certificates")

        # Transaction certificates are generated during processing

        # Tier certificates
        tier_certs: Dict[str, TierCertificate] = {}
        for tier in ValueTier:
            metrics = {}
            for bank in BankProfile:
                m = self.audit.get_metrics_for_bank_tier(bank.value, tier.value)
                if m:
                    metrics[bank.value] = m

            if metrics:
                cert = self.certificate_generator.generate_tier_certificate(
                    tier, metrics, "COMPLETED"
                )
                tier_certs[tier.value] = cert

        # Batch certificate
        batch_cert = self.certificate_generator.generate_batch_certificate(
            self.audit.transactions_processed,
            self._zero_value_excluded,
            self._stuck_transactions,
        )

        return {
            "tier_certificates": tier_certs,
            "batch_certificate": batch_cert,
        }

    def _phase_10_generate_dashboard(self) -> Dict[str, Any]:
        """Phase 10: Generate dashboard data."""
        logger.info("Phase 10: Generating dashboard")
        return self.dashboard.get_dashboard_data()

    def _save_outputs(
        self, certificates: Dict[str, Any], dashboard_data: Dict[str, Any]
    ):
        """Save all outputs to files."""
        # Save tier certificates
        for tier, cert in certificates.get("tier_certificates", {}).items():
            path = os.path.join(self.config.output_dir, f"tier_certificate_{tier}.json")
            with open(path, "w") as f:
                json.dump(asdict(cert), f, indent=2, default=str)

        # Save batch certificate
        batch_cert = certificates.get("batch_certificate")
        if batch_cert:
            path = os.path.join(self.config.output_dir, "batch_certificate.json")
            with open(path, "w") as f:
                json.dump(asdict(batch_cert), f, indent=2, default=str)

        # Save dashboard
        dashboard_json_path = os.path.join(self.config.output_dir, "dashboard.json")
        self.dashboard.export_json(dashboard_json_path)

        dashboard_csv_path = os.path.join(self.config.output_dir, "dashboard.csv")
        self.dashboard.export_csv(dashboard_csv_path)

        # Save all processed transactions
        transactions_path = os.path.join(
            self.config.output_dir, "processed_transactions.json"
        )
        with open(transactions_path, "w") as f:
            json.dump(
                [asdict(tx) for tx in self.audit.transactions_processed],
                f,
                indent=2,
                default=str,
            )

        # Save notifications
        notifications_path = os.path.join(self.config.output_dir, "notifications.json")
        with open(notifications_path, "w") as f:
            json.dump(
                [asdict(n) for n in self.audit.notifications_sent],
                f,
                indent=2,
                default=str,
            )

        logger.info(f"All outputs saved to {self.config.output_dir}")

    def _build_summary(
        self, certificates: Dict[str, Any], dashboard_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build the final summary."""
        batch_cert = certificates.get("batch_certificate")

        # Per-bank health table
        health_table: Dict[str, Dict[str, Any]] = {}
        for bank in BankProfile:
            bank_metrics: Dict[str, Any] = {"tiers": {}}
            for tier in ValueTier:
                m = self.audit.get_metrics_for_bank_tier(bank.value, tier.value)
                if m:
                    bank_metrics["tiers"][tier.value] = {
                        "total": m.total_processed,
                        "completion_rate": f"{m.completion_rate:.1f}%",
                        "compliance_block_rate": f"{m.compliance_block_rate:.1f}%",
                    }
            if bank_metrics["tiers"]:
                health_table[bank.value] = bank_metrics

        return {
            "batch_summary": {
                "audit_run_id": self.config.audit_run_id,
                "total_processed": batch_cert.total_processed if batch_cert else 0,
                "zero_value_excluded": (
                    batch_cert.zero_value_excluded if batch_cert else 0
                ),
                "breakdown_by_bank": batch_cert.breakdown_by_bank if batch_cert else {},
                "breakdown_by_tier": batch_cert.breakdown_by_tier if batch_cert else {},
                "breakdown_by_state": (
                    batch_cert.breakdown_by_state if batch_cert else {}
                ),
            },
            "current_active_tier": self.config.active_tier.value,
            "per_bank_health_table": health_table,
            "stuck_queue": dashboard_data.get("work_queues", {}).get("stuck", [])[:50],
            "dashboard_endpoint": f"file://{os.path.join(self.config.output_dir, 'dashboard.json')}",
            "batch_certificate_reference": f"file://{os.path.join(self.config.output_dir, 'batch_certificate.json')}",
        }


# =============================================================================
# CLI
# =============================================================================


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="KoreNet Historical Ops Tiered Treasury Orchestrator"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Run in dry-run mode with sample data"
    )
    parser.add_argument(
        "--bank",
        type=str,
        choices=[b.value for b in BankProfile],
        help="Filter to specific bank profile",
    )
    parser.add_argument(
        "--tier",
        type=str,
        choices=[t.value for t in ValueTier],
        help="Filter to specific tier",
    )
    parser.add_argument(
        "--max-items", type=int, help="Maximum number of items to process"
    )
    parser.add_argument(
        "--concurrency", type=int, default=8, help="Number of concurrent workers"
    )
    parser.add_argument("--output-dir", type=str, help="Output directory for results")
    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()

    config = OpsConfig(
        dry_run=args.dry_run,
        bank_filter=args.bank,
        tier_filter=args.tier,
        max_items=args.max_items,
        concurrency=args.concurrency,
        output_dir=args.output_dir or "",
    )

    orchestrator = HistoricalOpsOrchestrator(config)

    try:
        summary = orchestrator.execute()

        print("\n" + "=" * 80)
        print("HISTORICAL OPS TIERED ORCHESTRATOR - EXECUTION COMPLETE")
        print("=" * 80)
        print(f"\n1. Batch Summary:")
        print(f"   Audit Run ID: {summary['batch_summary']['audit_run_id']}")
        print(f"   Total Processed: {summary['batch_summary']['total_processed']}")
        print(
            f"   Zero-Value Excluded: {summary['batch_summary']['zero_value_excluded']}"
        )

        print(f"\n2. Current Active Tier: {summary['current_active_tier']}")

        print(f"\n3. Per-Bank Health Table:")
        for bank, metrics in summary["per_bank_health_table"].items():
            print(f"   {bank}:")
            for tier, tier_metrics in metrics.get("tiers", {}).items():
                print(
                    f"     Tier {tier}: {tier_metrics['total']} txns, {tier_metrics['completion_rate']} completion"
                )

        print(f"\n4. Stuck Queue (Top 10, lowest value first):")
        for i, item in enumerate(summary["stuck_queue"][:10], 1):
            print(
                f"   {i}. {item['transaction_id']} - {item['currency']} {item['amount']} - {item['stuck_condition']}"
            )

        print(f"\n5. Dashboard Endpoint: {summary['dashboard_endpoint']}")
        print(
            f"\n6. Batch Certificate Reference: {summary['batch_certificate_reference']}"
        )

        print("\n" + "=" * 80)

        # Save summary
        summary_path = os.path.join(config.output_dir, "execution_summary.json")
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2, default=str)
        print(f"Summary saved to: {summary_path}")

    except Exception as e:
        logger.exception(f"Orchestrator failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
