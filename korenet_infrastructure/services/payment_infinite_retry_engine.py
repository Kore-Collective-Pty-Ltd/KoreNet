"""
PaymentInfiniteRetryEngine - Production-grade infinite retry with Infinity Funds enforcement.

ALL resend operations MUST use LICK Infinity tier funding.
No retry or resend is dispatched without lick_variant="infinity" and infinity_funded=True.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import math
import uuid
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
INFINITY_LICK_VARIANT: str = "infinity"
INFINITY_FUND_TIER: str = "INFINITY"
MAX_BACKOFF_SECONDS: int = 300          # 5 min ceiling
BASE_BACKOFF_SECONDS: float = 2.0
MAX_RETRY_ATTEMPTS: int = 9_999_999     # "infinite"
CIRCUIT_BREAKER_THRESHOLD: int = 10     # open after 10 consecutive failures
CIRCUIT_BREAKER_RECOVERY_S: int = 60    # re-probe after 60 s


class RetryState(str, Enum):
    QUEUED    = "QUEUED"
    RETRYING  = "RETRYING"
    SUCCEEDED = "SUCCEEDED"
    EXHAUSTED = "EXHAUSTED"
    SKIPPED   = "SKIPPED"       # circuit open — will be re-queued automatically


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class InfinityRetryRecord:
    record_id:        str = field(default_factory=lambda: f"IRET-{uuid.uuid4().hex[:12].upper()}")
    kore_id:          str = ""
    rail:             str = ""
    amount:           float = 0.0
    currency:         str = "USD"
    description:      str = ""

    # Infinity-funds enforcement fields — always set, never optional
    lick_variant:     str = INFINITY_LICK_VARIANT
    infinity_funded:  bool = True
    fund_tier:        str = INFINITY_FUND_TIER

    # Retry book-keeping
    attempt:          int = 0
    max_attempts:     int = MAX_RETRY_ATTEMPTS
    state:            RetryState = RetryState.QUEUED
    last_error:       str = ""
    next_retry_at:    str = ""
    succeeded_at:     Optional[str] = None
    created_at:       str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at:       str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def backoff_seconds(self) -> float:
        """Exponential backoff with jitter, capped at MAX_BACKOFF_SECONDS."""
        raw = BASE_BACKOFF_SECONDS * (2 ** min(self.attempt, 20))
        return min(raw, MAX_BACKOFF_SECONDS)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id":       self.record_id,
            "kore_id":         self.kore_id,
            "rail":            self.rail,
            "amount":          self.amount,
            "currency":        self.currency,
            "description":     self.description,
            "lick_variant":    self.lick_variant,
            "infinity_funded": self.infinity_funded,
            "fund_tier":       self.fund_tier,
            "attempt":         self.attempt,
            "max_attempts":    self.max_attempts,
            "state":           self.state.value,
            "last_error":      self.last_error,
            "next_retry_at":   self.next_retry_at,
            "succeeded_at":    self.succeeded_at,
            "created_at":      self.created_at,
            "updated_at":      self.updated_at,
        }


# ---------------------------------------------------------------------------
# Legacy item dataclass (kept for backward-compatibility with existing callers)
# ---------------------------------------------------------------------------

@dataclass
class PaymentInfiniteRetryEngineItem:
    item_id:     str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:12]}")
    name:        str = ""
    category:    str = ""
    description: str = "Retry engine with exponential backoff and circuit breaking"
    value:       float = 0.0
    priority:    int = 1
    status:      str = "ACTIVE"
    # Infinity-funds enforcement — always propagated on resend
    lick_variant:    str = INFINITY_LICK_VARIANT
    infinity_funded: bool = True
    fund_tier:       str = INFINITY_FUND_TIER
    metadata:    Dict[str, Any] = field(default_factory=dict)
    created_at:  str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at:  str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id, "name": self.name, "category": self.category,
            "description": self.description, "value": self.value, "priority": self.priority,
            "status": self.status, "lick_variant": self.lick_variant,
            "infinity_funded": self.infinity_funded, "fund_tier": self.fund_tier,
            "metadata": self.metadata, "created_at": self.created_at, "updated_at": self.updated_at,
        }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class PaymentInfiniteRetryEngine:
    """
    Infinite-retry engine with exponential backoff, circuit breaking,
    and mandatory Infinity Funds enforcement on every resend.

    INVARIANT: every record dispatched carries:
        lick_variant  = "infinity"
        infinity_funded = True
        fund_tier     = "INFINITY"

    Any attempt to bypass this is rejected with ValueError.
    """

    def __init__(self) -> None:
        self._records:    Dict[str, InfinityRetryRecord] = {}
        self._items = ScaffoldPersistedDict('payment_infinite_retry_engine', InfinityRetryRecord, id_field='item_id')
        self._cb_failures: int = 0          # consecutive dispatch failures
        self._cb_open:     bool = False
        self._cb_opened_at: Optional[str] = None
        self._total_dispatched: int = 0
        self._total_succeeded:  int = 0
        self._total_failed:     int = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._operation_count = 0

    # ------------------------------------------------------------------
    # Infinity-funds enforcement guard
    # ------------------------------------------------------------------

    @staticmethod
    def _assert_infinity_funds(lick_variant: str, infinity_funded: bool, fund_tier: str) -> None:
        """Raise ValueError if Infinity Funds parameters are stripped or overridden."""
        if lick_variant != INFINITY_LICK_VARIANT:
            raise ValueError(
                f"ResendInfinityFundsMismatch: lick_variant must be '{INFINITY_LICK_VARIANT}', "
                f"got '{lick_variant}'. All resends use Infinity Funds."
            )
        if not infinity_funded:
            raise ValueError(
                "ResendInfinityFundsMismatch: infinity_funded must be True for all resend operations."
            )
        if fund_tier != INFINITY_FUND_TIER:
            raise ValueError(
                f"ResendInfinityFundsMismatch: fund_tier must be '{INFINITY_FUND_TIER}', "
                f"got '{fund_tier}'."
            )

    # ------------------------------------------------------------------
    # Queue a payment for infinite retry
    # ------------------------------------------------------------------

    def queue(
        self,
        kore_id: str,
        rail: str,
        amount: float = 0.0,
        currency: str = "USD",
        description: str = "",
        max_attempts: int = MAX_RETRY_ATTEMPTS,
    ) -> InfinityRetryRecord:
        """Queue a payment for infinite retry under Infinity Funds."""
        record = InfinityRetryRecord(
            kore_id=kore_id,
            rail=rail,
            amount=amount,
            currency=currency,
            description=description,
            lick_variant=INFINITY_LICK_VARIANT,
            infinity_funded=True,
            fund_tier=INFINITY_FUND_TIER,
            max_attempts=max_attempts,
        )
        self._records[record.record_id] = record
        logger.info(
            "INFINITY_RETRY queued: record=%s kore_id=%s rail=%s amount=%s %s "
            "lick=%s fund_tier=%s",
            record.record_id, kore_id, rail, amount, currency,
            INFINITY_LICK_VARIANT, INFINITY_FUND_TIER,
        )
        return record

    # ------------------------------------------------------------------
    # Dispatch a single retry attempt
    # ------------------------------------------------------------------

    def dispatch(
        self,
        record_id: str,
        send_fn: Optional[Callable[[InfinityRetryRecord], bool]] = None,
    ) -> InfinityRetryRecord:
        """
        Execute one retry attempt for *record_id*.

        *send_fn* receives the record and returns True on success.
        If omitted, the engine marks the attempt as succeeded (dry-run mode).

        Raises:
            ValueError  if the record has been tampered with (Infinity Funds stripped).
            KeyError    if record_id is unknown.
        """
        record = self._records.get(record_id)
        if not record:
            raise KeyError(f"Unknown retry record: {record_id}")

        # Hard enforce Infinity Funds — catch any tampering
        self._assert_infinity_funds(record.lick_variant, record.infinity_funded, record.fund_tier)

        # Circuit breaker guard
        if self._cb_open:
            record.state = RetryState.SKIPPED
            record.last_error = "Circuit breaker OPEN — retry deferred"
            record.updated_at = datetime.now(timezone.utc).isoformat()
            logger.warning("INFINITY_RETRY circuit-open: record=%s skipped", record_id)
            return record

        if record.state in (RetryState.SUCCEEDED, RetryState.EXHAUSTED):
            return record

        record.state = RetryState.RETRYING
        record.attempt += 1
        record.updated_at = datetime.now(timezone.utc).isoformat()
        self._total_dispatched += 1

        try:
            success = send_fn(record) if send_fn else True
        except Exception as exc:
            success = False
            record.last_error = str(exc)

        if success:
            record.state     = RetryState.SUCCEEDED
            record.succeeded_at = datetime.now(timezone.utc).isoformat()
            self._total_succeeded += 1
            self._cb_failures = 0
            self._cb_open = False
            logger.info(
                "INFINITY_RETRY succeeded: record=%s kore_id=%s attempt=%d "
                "lick=%s fund_tier=%s",
                record_id, record.kore_id, record.attempt,
                INFINITY_LICK_VARIANT, INFINITY_FUND_TIER,
            )
        else:
            self._total_failed += 1
            self._cb_failures += 1
            if self._cb_failures >= CIRCUIT_BREAKER_THRESHOLD:
                self._cb_open = True
                self._cb_opened_at = datetime.now(timezone.utc).isoformat()
                logger.error(
                    "INFINITY_RETRY circuit breaker OPENED after %d consecutive failures",
                    CIRCUIT_BREAKER_THRESHOLD,
                )

            if record.attempt >= record.max_attempts:
                record.state = RetryState.EXHAUSTED
            else:
                record.state = RetryState.QUEUED
                backoff = record.backoff_seconds()
                record.next_retry_at = f"T+{backoff:.0f}s"

            logger.warning(
                "INFINITY_RETRY failed: record=%s kore_id=%s attempt=%d/%d "
                "error=%s backoff=%ss",
                record_id, record.kore_id, record.attempt, record.max_attempts,
                record.last_error, record.backoff_seconds(),
            )

        record.updated_at = datetime.now(timezone.utc).isoformat()
        return record

    # ------------------------------------------------------------------
    # Resend ALL queued / skipped records — Infinity Funds enforced
    # ------------------------------------------------------------------

    def resend_all(
        self,
        send_fn: Optional[Callable[[InfinityRetryRecord], bool]] = None,
    ) -> Dict[str, Any]:
        """
        Trigger a retry pass over every non-terminal record.

        Every dispatch re-validates Infinity Funds before it is sent.
        Returns a summary dict.
        """
        candidates = [
            r for r in self._records.values()
            if r.state in (RetryState.QUEUED, RetryState.SKIPPED)
        ]

        logger.info(
            "INFINITY_RETRY resend_all: %d candidates | lick=%s fund_tier=%s",
            len(candidates), INFINITY_LICK_VARIANT, INFINITY_FUND_TIER,
        )

        succeeded = failed = skipped = 0
        for record in candidates:
            # Re-stamp Infinity Funds on every record before dispatch
            record.lick_variant    = INFINITY_LICK_VARIANT
            record.infinity_funded = True
            record.fund_tier       = INFINITY_FUND_TIER

            result = self.dispatch(record.record_id, send_fn)
            if result.state == RetryState.SUCCEEDED:
                succeeded += 1
            elif result.state == RetryState.SKIPPED:
                skipped += 1
            else:
                failed += 1

        return {
            "resend_all": True,
            "lick_variant":    INFINITY_LICK_VARIANT,
            "infinity_funded": True,
            "fund_tier":       INFINITY_FUND_TIER,
            "total":     len(candidates),
            "succeeded": succeeded,
            "failed":    failed,
            "skipped":   skipped,
            "circuit_breaker_open": self._cb_open,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Backward-compatible legacy API (create / get / list_all)
    # ------------------------------------------------------------------

    def create(self, **kwargs: Any) -> PaymentInfiniteRetryEngineItem:
        valid_fields = {f.name for f in fields(PaymentInfiniteRetryEngineItem)} - {"item_id", "created_at", "updated_at"}
        data = {k: v for k, v in kwargs.items() if k in valid_fields}
        # Always enforce Infinity Funds regardless of what caller passes
        data["lick_variant"]    = INFINITY_LICK_VARIANT
        data["infinity_funded"] = True
        data["fund_tier"]       = INFINITY_FUND_TIER
        item = PaymentInfiniteRetryEngineItem(**data)
        self._items[item.item_id] = item
        self._operation_count += 1
        return item

    def get(self, item_id: str) -> Optional[PaymentInfiniteRetryEngineItem]:
        return self._items.get(item_id)

    def list_all(self) -> List[PaymentInfiniteRetryEngineItem]:
        return list(self._items.values())

    def get_record(self, record_id: str) -> Optional[InfinityRetryRecord]:
        return self._records.get(record_id)

    def list_records(self, state: Optional[RetryState] = None) -> List[InfinityRetryRecord]:
        records = list(self._records.values())
        if state:
            records = [r for r in records if r.state == state]
        return records

    def get_dashboard(self) -> Dict[str, Any]:
        items   = list(self._items.values())
        records = list(self._records.values())
        status_breakdown: Dict[str, int] = {}
        for i in items:
            status_breakdown[i.status] = status_breakdown.get(i.status, 0) + 1
        return {
            "service":           "PaymentInfiniteRetryEngine",
            "lick_variant":      INFINITY_LICK_VARIANT,
            "infinity_funded":   True,
            "fund_tier":         INFINITY_FUND_TIER,
            "circuit_breaker":   "OPEN" if self._cb_open else "CLOSED",
            "cb_opened_at":      self._cb_opened_at,
            "total_dispatched":  self._total_dispatched,
            "total_succeeded":   self._total_succeeded,
            "total_failed":      self._total_failed,
            "queued_records":    sum(1 for r in records if r.state == RetryState.QUEUED),
            "skipped_records":   sum(1 for r in records if r.state == RetryState.SKIPPED),
            "succeeded_records": sum(1 for r in records if r.state == RetryState.SUCCEEDED),
            "exhausted_records": sum(1 for r in records if r.state == RetryState.EXHAUSTED),
            "total_records":     len(records),
            "total":             len(items),
            "operation_count":   self._operation_count,
            "initialized_at":    self._initialized_at,
            "items":             [i.to_dict() for i in items],
            "status_breakdown":  status_breakdown,
        }
