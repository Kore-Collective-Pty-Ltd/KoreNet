"""Enhancement #11 — High-Throughput Payout Pipeline.

Executes large payout sets at scale with batching, bounded concurrency and
idempotent de-duplication, while every individual payout still flows through the
governed clearing pipeline (so audit, policy, funding and no-bypass all hold).
Per-item outcomes are preserved; a single failing payout never aborts the batch.

Concurrency is bounded by ``max_concurrency`` and the underlying clearing
sub-ledger is thread-safe, so parallel booking stays correct. De-duplication is
by client ``reference`` (idempotency key) across the pipeline's lifetime.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingState
from .money import Money
from .routing import Urgency


@dataclass
class PayoutRequest:
    reference: str                 # client idempotency key
    settlement_id: str             # SETTLEMENT_OUT / CORPORATE_OPS account id
    external_ref: str              # beneficiary (external)
    amount: Money
    corridor: str = ""
    rail: Optional[str] = None
    urgency: Urgency = Urgency.NORMAL


@dataclass
class PayoutResult:
    reference: str
    ok: bool
    clearing_id: str = ""
    state: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "reference": self.reference,
            "ok": self.ok,
            "clearing_id": self.clearing_id,
            "state": self.state,
            "error": self.error,
        }


@dataclass
class BatchResult:
    total: int
    succeeded: int
    failed: int
    skipped_duplicates: int
    batches: int
    results: List[PayoutResult] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "skipped_duplicates": self.skipped_duplicates,
            "batches": self.batches,
            "generated_at": self.generated_at,
            "results": [r.to_dict() for r in self.results],
        }


class BatchPayoutPipeline:
    def __init__(self, service, *, batch_size: int = 50, max_concurrency: int = 8) -> None:
        self._service = service
        self._batch_size = max(1, batch_size)
        self._max_concurrency = max(1, max_concurrency)
        self._lock = threading.RLock()
        self._seen: set[str] = set()

    def _execute_one(self, req: PayoutRequest, correlation_id: Optional[str]) -> PayoutResult:
        try:
            inst = self._service.outbound(
                settlement_id=req.settlement_id,
                external_ref=req.external_ref,
                amount=req.amount,
                correlation_id=correlation_id,
                corridor=req.corridor,
                rail=req.rail or "",
            )
            ok = inst.state is ClearingState.POSTED
            return PayoutResult(
                reference=req.reference, ok=ok,
                clearing_id=inst.clearing_id, state=inst.state.value,
                error="" if ok else f"not posted (state={inst.state.value})",
            )
        except Exception as exc:  # per-item isolation — never aborts the batch
            return PayoutResult(reference=req.reference, ok=False,
                                error=f"{type(exc).__name__}: {exc}")

    def submit_batch(
        self,
        requests: List[PayoutRequest],
        *,
        correlation_id: Optional[str] = None,
    ) -> BatchResult:
        # Idempotent de-dup by reference (across pipeline lifetime + within batch).
        deduped: List[PayoutRequest] = []
        skipped = 0
        seen_in_call: set[str] = set()
        with self._lock:
            for req in requests:
                if req.reference in self._seen or req.reference in seen_in_call:
                    skipped += 1
                    continue
                seen_in_call.add(req.reference)
                deduped.append(req)
            self._seen |= seen_in_call

        results: List[PayoutResult] = []
        batches = 0
        for start in range(0, len(deduped), self._batch_size):
            chunk = deduped[start : start + self._batch_size]
            batches += 1
            workers = min(self._max_concurrency, len(chunk))
            if workers <= 1:
                results.extend(self._execute_one(r, correlation_id) for r in chunk)
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    results.extend(
                        pool.map(lambda r: self._execute_one(r, correlation_id), chunk)
                    )

        results.sort(key=lambda r: r.reference)
        succeeded = sum(1 for r in results if r.ok)
        return BatchResult(
            total=len(requests),
            succeeded=succeeded,
            failed=len(results) - succeeded,
            skipped_duplicates=skipped,
            batches=batches,
            results=results,
        )

    def clear_idempotency(self) -> None:
        with self._lock:
            self._seen.clear()
