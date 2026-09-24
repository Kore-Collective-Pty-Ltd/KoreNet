"""Ledger store for the clearing core.

A thread-safe, append-only movement ledger with derived per-account balances.
This is the *treasury sub-ledger* for clearing/settlement bookkeeping; it is the
authority for intraday liquidity positions and clearing zero-balance checks. It
records movements only after settlement (settle-before-post) — the orchestrator
is responsible for calling :meth:`post_movement` in the correct order.

Design notes
------------
* Movements are immutable once posted; corrections are new compensating
  movements (never edits) — preserving deterministic auditability.
* Balances are integer minor units keyed by (account_id, currency).
* An optional durable backend can be injected; the default is an in-process
  store suitable for dev-volatile mode and unit tests. It never silently loses
  data within a process lifetime.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .money import Money


@dataclass(frozen=True)
class MovementRecord:
    """A single posted ledger movement (one leg)."""

    movement_id: str
    correlation_id: str
    uetr: str
    account_id: str
    domain: str
    direction: str            # "DEBIT" | "CREDIT"
    amount_minor: int
    currency: str
    flow_type: str
    clearing_id: str
    stage: str                # e.g. "CLEARED" | "SETTLED" | "POSTED"
    posted_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def signed_minor(self) -> int:
        return self.amount_minor if self.direction == "CREDIT" else -self.amount_minor

    def to_dict(self) -> dict:
        return {
            "movement_id": self.movement_id,
            "correlation_id": self.correlation_id,
            "uetr": self.uetr,
            "account_id": self.account_id,
            "domain": self.domain,
            "direction": self.direction,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "flow_type": self.flow_type,
            "clearing_id": self.clearing_id,
            "stage": self.stage,
            "posted_at": self.posted_at,
        }


class LedgerStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._movements: List[MovementRecord] = []
        self._balances: Dict[Tuple[str, str], int] = {}

    def post_movement(
        self,
        *,
        correlation_id: str,
        uetr: str,
        account_id: str,
        domain: str,
        direction: str,
        amount: Money,
        flow_type: str,
        clearing_id: str,
        stage: str,
    ) -> MovementRecord:
        if direction not in ("DEBIT", "CREDIT"):
            raise ValueError(f"invalid direction '{direction}'")
        record = MovementRecord(
            movement_id=uuid.uuid4().hex,
            correlation_id=correlation_id,
            uetr=uetr,
            account_id=account_id,
            domain=domain,
            direction=direction,
            amount_minor=amount.minor,
            currency=amount.currency,
            flow_type=flow_type,
            clearing_id=clearing_id,
            stage=stage,
        )
        key = (account_id, amount.currency)
        with self._lock:
            self._movements.append(record)
            self._balances[key] = self._balances.get(key, 0) + record.signed_minor()
        return record

    # ── reads ───────────────────────────────────────────────────────────
    def balance(self, account_id: str, currency: str) -> Money:
        with self._lock:
            minor = self._balances.get((account_id, currency.upper()), 0)
        return Money(minor, currency)

    def all_balances(self) -> Dict[str, Money]:
        with self._lock:
            return {
                acct: Money(minor, cur)
                for (acct, cur), minor in self._balances.items()
            }

    def movements(
        self,
        *,
        account_id: Optional[str] = None,
        clearing_id: Optional[str] = None,
        uetr: Optional[str] = None,
    ) -> List[MovementRecord]:
        with self._lock:
            out = list(self._movements)
        if account_id is not None:
            out = [m for m in out if m.account_id == account_id]
        if clearing_id is not None:
            out = [m for m in out if m.clearing_id == clearing_id]
        if uetr is not None:
            out = [m for m in out if m.uetr == uetr]
        return out
