"""Settlement Finality Tracker — Monitors cross-chain and exchange settlement.

Tracks the final settlement state of every executed trade/bridge transfer:
- Exchange settlement (T+0 to T+2)
- Blockchain confirmation (block depth)
- Bridge finality (source + destination chains confirmed)
- LICK anchoring (immutable proof)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class FinalityState(str, Enum):
    PENDING = "pending"
    CONFIRMING = "confirming"
    ANCHORED = "anchored"
    FINAL = "final"
    FAILED = "failed"
    DISPUTED = "disputed"


@dataclass
class SettlementRecord:
    settlement_id: str
    transfer_id: str
    chain: str | None
    exchange: str | None
    amount_usd: Decimal
    state: FinalityState = FinalityState.PENDING
    confirmations: int = 0
    required_confirmations: int = 1
    lick_signature: str | None = None
    anchor_hash: str | None = None
    created_at: float = field(default_factory=time.time)
    finalized_at: float | None = None
    error: str | None = None

    @property
    def is_final(self) -> bool:
        return self.state == FinalityState.FINAL

    @property
    def confirmation_pct(self) -> int:
        if self.required_confirmations == 0:
            return 100
        return min(100, int(self.confirmations / self.required_confirmations * 100))

    @property
    def age_s(self) -> float:
        return time.time() - self.created_at


class SettlementFinalityTracker:
    """Monitors and enforces settlement finality across all execution venues."""

    def __init__(self, max_settlement_time_s: int = 3600) -> None:
        self._max_time_s = max_settlement_time_s
        self._records: dict[str, SettlementRecord] = {}
        self._finalized_count: int = 0
        self._failed_count: int = 0

    def create(
        self,
        transfer_id: str,
        amount_usd: Decimal,
        chain: str | None = None,
        exchange: str | None = None,
        required_confirmations: int = 1,
    ) -> SettlementRecord:
        """Create a new settlement tracking record."""
        sid = f"SET-{len(self._records) + 1:06d}"
        record = SettlementRecord(
            settlement_id=sid,
            transfer_id=transfer_id,
            chain=chain,
            exchange=exchange,
            amount_usd=amount_usd,
            required_confirmations=required_confirmations,
        )
        self._records[sid] = record
        logger.info("settlement_tracking", sid=sid, transfer_id=transfer_id)
        return record

    def add_confirmation(self, settlement_id: str, count: int = 1) -> None:
        """Add blockchain/exchange confirmations."""
        record = self._get(settlement_id)
        record.confirmations += count
        record.state = FinalityState.CONFIRMING

        if record.confirmations >= record.required_confirmations:
            record.state = FinalityState.ANCHORED
            logger.info("settlement_anchored", sid=settlement_id)

    def finalize(
        self,
        settlement_id: str,
        lick_signature: str | None = None,
        anchor_hash: str | None = None,
    ) -> None:
        """Mark settlement FINAL - FAIL-CLOSED.

        Finality is REFUSED (raises ValueError) unless ALL hold:
          - the settlement is ANCHORED (its required on-chain/exchange
            confirmations have been met via add_confirmation), and
          - a non-empty LICK signature proof is supplied, and
          - a non-empty anchor hash is supplied.
        There is no fabricated finality and no silent success: a settlement
        without confirmed anchoring and proof is never marked FINAL.
        """
        record = self._get(settlement_id)
        if record.state != FinalityState.ANCHORED:
            raise ValueError(
                f"cannot finalize {settlement_id}: state is {record.state.value}, "
                "not ANCHORED (required confirmations not met)"
            )
        if not lick_signature or not str(lick_signature).strip():
            raise ValueError(
                f"cannot finalize {settlement_id}: missing LICK signature proof"
            )
        if not anchor_hash or not str(anchor_hash).strip():
            raise ValueError(f"cannot finalize {settlement_id}: missing anchor hash")
        record.state = FinalityState.FINAL
        record.lick_signature = lick_signature
        record.anchor_hash = anchor_hash
        record.finalized_at = time.time()
        self._finalized_count += 1
        logger.info("settlement_finalized", sid=settlement_id, anchor=anchor_hash)

    def fail(self, settlement_id: str, error: str) -> None:
        record = self._get(settlement_id)
        record.state = FinalityState.FAILED
        record.error = error
        self._failed_count += 1
        logger.error("settlement_failed", sid=settlement_id, error=error)

    def check_timeouts(self) -> list[str]:
        """Check for settlements that have exceeded max time."""
        timed_out: list[str] = []
        for record in self._records.values():
            if not record.is_final and record.state != FinalityState.FAILED:
                if record.age_s > self._max_time_s:
                    record.state = FinalityState.FAILED
                    record.error = "settlement timeout"
                    self._failed_count += 1
                    timed_out.append(record.settlement_id)
        return timed_out

    def get_pending(self) -> list[SettlementRecord]:
        return [
            r
            for r in self._records.values()
            if not r.is_final and r.state != FinalityState.FAILED
        ]

    def get_stats(self) -> dict:
        pending = self.get_pending()
        return {
            "total_settlements": len(self._records),
            "pending": len(pending),
            "finalized": self._finalized_count,
            "failed": self._failed_count,
            "pending_volume_usd": str(sum(r.amount_usd for r in pending)),
            "finalized_volume_usd": str(
                sum(r.amount_usd for r in self._records.values() if r.is_final)
            ),
            "avg_finality_time_s": self._avg_finality_time(),
        }

    def _avg_finality_time(self) -> float:
        finalized = [r for r in self._records.values() if r.finalized_at]
        if not finalized:
            return 0
        return sum(r.finalized_at - r.created_at for r in finalized) / len(finalized)

    def _get(self, sid: str) -> SettlementRecord:
        record = self._records.get(sid)
        if not record:
            raise ValueError(f"settlement {sid} not found")
        return record
