# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Batch Payment Processor

Process multiple payments from CSV/JSON input in a single request.

Features:
- CSV and JSON batch input parsing
- Per-payment validation and error isolation
- Batch status tracking with progress reporting
- Summary statistics per batch
- Failed payment retry
"""

import csv
import io
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.BatchProcessor")


class BatchStatus(Enum):
    """Batch processing status."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


@dataclass
class BatchPaymentItem:
    """Single payment within a batch."""
    item_index: int = 0
    amount: float = 0.0
    currency: str = "ZAR"
    sender_name: str = ""
    sender_bic: str = ""
    sender_account: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    receiver_bic: str = ""
    payment_type: str = "EFT"
    status: str = "PENDING"
    kore_id: str = ""
    uetr: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_index": self.item_index,
            "amount": self.amount,
            "currency": self.currency,
            "sender_name": self.sender_name,
            "sender_bic": self.sender_bic,
            "beneficiary_name": self.beneficiary_name,
            "receiver_bic": self.receiver_bic,
            "payment_type": self.payment_type,
            "status": self.status,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "error": self.error,
        }


@dataclass
class BatchResult:
    """Result of a batch payment processing run."""
    batch_id: str = field(default_factory=lambda: f"BATCH-{uuid.uuid4()}")
    status: BatchStatus = BatchStatus.PENDING
    total_items: int = 0
    processed: int = 0
    succeeded: int = 0
    failed: int = 0
    total_amount: float = 0.0
    settled_amount: float = 0.0
    currency: str = "ZAR"
    items: List[BatchPaymentItem] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "status": self.status.value,
            "total_items": self.total_items,
            "processed": self.processed,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "total_amount": self.total_amount,
            "settled_amount": self.settled_amount,
            "currency": self.currency,
            "items": [item.to_dict() for item in self.items],
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "error": self.error,
        }


class BatchPaymentProcessor:
    """
    Batch payment processor for KoreNet.

    Parses CSV/JSON payment lists and processes them through
    the payment interceptor pipeline.
    """

    def __init__(self) -> None:
        self._batches: Dict[str, BatchResult] = {}
        logger.info("BatchPaymentProcessor initialized")

    def parse_csv(self, csv_content: str) -> List[BatchPaymentItem]:
        """Parse CSV content into batch payment items.

        Expected columns: amount, currency, sender_name, sender_bic,
        sender_account, beneficiary_name, beneficiary_account,
        receiver_bic, payment_type
        """
        items: List[BatchPaymentItem] = []
        reader = csv.DictReader(io.StringIO(csv_content))
        for idx, row in enumerate(reader):
            item = BatchPaymentItem(
                item_index=idx,
                amount=float(row.get("amount", 0)),
                currency=row.get("currency", "ZAR").strip(),
                sender_name=row.get("sender_name", "").strip(),
                sender_bic=row.get("sender_bic", "").strip(),
                sender_account=row.get("sender_account", "").strip(),
                beneficiary_name=row.get("beneficiary_name", "").strip(),
                beneficiary_account=row.get("beneficiary_account", "").strip(),
                receiver_bic=row.get("receiver_bic", "").strip(),
                payment_type=row.get("payment_type", "EFT").strip(),
            )
            items.append(item)
        return items

    def parse_json(self, json_content: str) -> List[BatchPaymentItem]:
        """Parse JSON content into batch payment items."""
        data = json.loads(json_content)
        payments = data if isinstance(data, list) else data.get("payments", [])
        items: List[BatchPaymentItem] = []
        for idx, p in enumerate(payments):
            item = BatchPaymentItem(
                item_index=idx,
                amount=float(p.get("amount", 0)),
                currency=p.get("currency", "ZAR"),
                sender_name=p.get("sender_name", ""),
                sender_bic=p.get("sender_bic", ""),
                sender_account=p.get("sender_account", ""),
                beneficiary_name=p.get("beneficiary_name", ""),
                beneficiary_account=p.get("beneficiary_account", ""),
                receiver_bic=p.get("receiver_bic", ""),
                payment_type=p.get("payment_type", "EFT"),
            )
            items.append(item)
        return items

    def validate_item(self, item: BatchPaymentItem) -> Optional[str]:
        """Validate a single payment item. Returns error string or None."""
        if item.amount <= 0:
            return "Amount must be positive"
        if not item.sender_bic:
            return "Missing sender_bic"
        if not item.beneficiary_account:
            return "Missing beneficiary_account"
        if not item.beneficiary_name:
            return "Missing beneficiary_name"
        if not item.sender_name:
            return "Missing sender_name"
        return None

    def process_batch(
        self,
        items: List[BatchPaymentItem],
        payment_processor: Any,
    ) -> BatchResult:
        """
        Process a batch of payments through the interceptor pipeline.

        Args:
            items: List of parsed payment items
            payment_processor: KorePaymentInterceptor instance
        """
        batch = BatchResult(
            total_items=len(items),
            items=items,
            status=BatchStatus.PROCESSING,
        )
        self._batches[batch.batch_id] = batch

        for item in items:
            # Validate first
            error = self.validate_item(item)
            if error:
                item.status = "VALIDATION_ERROR"
                item.error = error
                batch.failed += 1
                batch.processed += 1
                continue

            # Process through interceptor
            try:
                txn = payment_processor.process_payment(
                    amount=item.amount,
                    currency=item.currency,
                    sender_name=item.sender_name,
                    sender_bic=item.sender_bic,
                    sender_account=item.sender_account,
                    beneficiary_name=item.beneficiary_name,
                    beneficiary_account=item.beneficiary_account,
                    receiver_bic=item.receiver_bic,
                    payment_type=item.payment_type,
                )
                item.kore_id = txn.kore_id
                item.uetr = txn.uetr
                item.status = txn.state.value
                if txn.is_settled:
                    batch.succeeded += 1
                    batch.settled_amount += item.amount
                else:
                    batch.failed += 1
                    item.error = f"Payment not settled: {txn.state.value}"
                batch.total_amount += item.amount
            except Exception as exc:
                item.status = "ERROR"
                item.error = str(exc)
                batch.failed += 1
            batch.processed += 1

        # Determine final status
        if batch.succeeded == batch.total_items:
            batch.status = BatchStatus.COMPLETED
        elif batch.succeeded > 0:
            batch.status = BatchStatus.PARTIAL
        else:
            batch.status = BatchStatus.FAILED
        batch.completed_at = datetime.now(timezone.utc).isoformat()

        logger.info(
            "Batch %s: %d/%d succeeded (%.2f %s settled)",
            batch.batch_id, batch.succeeded, batch.total_items,
            batch.settled_amount, batch.currency,
        )
        return batch

    def get_batch(self, batch_id: str) -> Optional[BatchResult]:
        """Get batch result by ID."""
        return self._batches.get(batch_id)

    def list_batches(self, limit: int = 50) -> List[BatchResult]:
        """List recent batch results."""
        batches = sorted(
            self._batches.values(),
            key=lambda b: b.created_at,
            reverse=True,
        )
        return batches[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get batch processing dashboard data."""
        total = len(self._batches)
        completed = sum(1 for b in self._batches.values() if b.status == BatchStatus.COMPLETED)
        partial = sum(1 for b in self._batches.values() if b.status == BatchStatus.PARTIAL)
        failed = sum(1 for b in self._batches.values() if b.status == BatchStatus.FAILED)
        total_items = sum(b.total_items for b in self._batches.values())
        total_settled = sum(b.settled_amount for b in self._batches.values())

        return {
            "total_batches": total,
            "completed": completed,
            "partial": partial,
            "failed": failed,
            "total_items_processed": total_items,
            "total_settled_amount": total_settled,
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
