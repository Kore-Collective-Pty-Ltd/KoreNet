"""Enhancement #44 — forward-only compensating settlement.

Financial ledgers must never mutate, delete or "reverse" a posted entry. When a
posted settlement turns out to differ from its intended net effect, the only
correct remedy is a NEW, forward-only *compensating* entry that moves the
account the rest of the way to the target.

This engine tracks the current net effect of an anchor entry (the original plus
any compensations already issued) and, given the intended target net effect,
emits the next compensating entry. Repeated calls converge deterministically
and never touch prior entries.

Fail-closed:
  * compensating an unknown anchor → raise;
  * when the current net already equals the target, no entry is fabricated
    (``required=False``, ``entry=None``) — callers must not post a zero entry.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional

from .errors import SovereignCoreError


class CompensatingSettlementError(SovereignCoreError):
    code = "COMPENSATING_SETTLEMENT_ERROR"
    category = "settlement"


class Direction(str, Enum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


@dataclass(frozen=True)
class SettlementEntry:
    entry_id: str
    account: str
    amount_minor: int
    direction: Direction

    def __post_init__(self) -> None:
        if not self.entry_id or not self.account:
            raise CompensatingSettlementError("entry_id and account are required")
        if self.amount_minor <= 0:
            raise CompensatingSettlementError("amount_minor must be positive")
        if not isinstance(self.direction, Direction):
            raise CompensatingSettlementError("direction must be a Direction")

    def signed_minor(self) -> int:
        return (
            self.amount_minor
            if self.direction is Direction.CREDIT
            else -self.amount_minor
        )


@dataclass(frozen=True)
class CompensatingEntry:
    entry_id: str
    anchor_id: str
    account: str
    amount_minor: int
    direction: Direction
    reason: str
    created_at_epoch: int

    def signed_minor(self) -> int:
        return (
            self.amount_minor
            if self.direction is Direction.CREDIT
            else -self.amount_minor
        )

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "anchor_id": self.anchor_id,
            "account": self.account,
            "amount_minor": self.amount_minor,
            "direction": self.direction.value,
            "reason": self.reason,
            "created_at_epoch": self.created_at_epoch,
        }


@dataclass(frozen=True)
class CompensationResult:
    required: bool
    entry: Optional[CompensatingEntry]
    net_before_minor: int
    net_after_minor: int


class CompensationEngine:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._anchors: Dict[str, SettlementEntry] = {}
        self._net: Dict[str, int] = {}
        self._seq: Dict[str, int] = {}

    def register(self, entry: SettlementEntry) -> None:
        with self._lock:
            if entry.entry_id in self._anchors:
                raise CompensatingSettlementError(
                    f"anchor '{entry.entry_id}' already registered"
                )
            self._anchors[entry.entry_id] = entry
            self._net[entry.entry_id] = entry.signed_minor()
            self._seq[entry.entry_id] = 0

    def net_effect(self, anchor_id: str) -> int:
        with self._lock:
            if anchor_id not in self._net:
                raise CompensatingSettlementError(f"unknown anchor '{anchor_id}'")
            return self._net[anchor_id]

    def compensate(
        self,
        anchor_id: str,
        target_signed_minor: int,
        now_epoch: int,
        reason: str,
    ) -> CompensationResult:
        with self._lock:
            if anchor_id not in self._anchors:
                raise CompensatingSettlementError(f"unknown anchor '{anchor_id}'")
            anchor = self._anchors[anchor_id]
            net_before = self._net[anchor_id]
            delta = target_signed_minor - net_before
            if delta == 0:
                return CompensationResult(
                    required=False,
                    entry=None,
                    net_before_minor=net_before,
                    net_after_minor=net_before,
                )
            self._seq[anchor_id] += 1
            seq = self._seq[anchor_id]
            direction = Direction.CREDIT if delta > 0 else Direction.DEBIT
            entry = CompensatingEntry(
                entry_id=f"COMP-{anchor_id}-{seq}",
                anchor_id=anchor_id,
                account=anchor.account,
                amount_minor=abs(delta),
                direction=direction,
                reason=reason,
                created_at_epoch=int(now_epoch),
            )
            self._net[anchor_id] = net_before + entry.signed_minor()
            return CompensationResult(
                required=True,
                entry=entry,
                net_before_minor=net_before,
                net_after_minor=self._net[anchor_id],
            )
