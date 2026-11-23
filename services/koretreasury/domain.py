"""KoreTreasury domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``CashAccount`` — an internal treasury cash ledger for a single currency.
    Lifecycle OPEN <-> FROZEN, terminal CLOSED. Credits and debits move a
    confirmed running balance; a debit that would overdraw RAISES. Balance
    arithmetic is exact ``Money``. Closing requires a zero balance.

  * ``LiquidityProfile`` — the target/minimum liquidity buffers for one currency.
    ``assess`` compares an available balance against the buffers using the real
    liquidity math and returns a structured status. ``propose_rebalance`` NEVER
    moves cash — it stops at REBALANCE_PROPOSED and emits a gated runbook.

  * ``SweepInstruction`` — a proposed cash movement from one account to another.
    Lifecycle DRAFT -> APPROVED -> SETTLEMENT_PROPOSED (gated) -> (SETTLED |
    CANCELLED). Settlement is NEVER executed here; an approved sweep reaches
    SETTLEMENT_PROPOSED and STOPS — the movement is a gated runbook.

Money is exact ``Money``. Invalid transitions RAISE (``TreasuryError``). Nothing
moves value; every value-moving action is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from liquidity import assess_buffer
from money import Money

__all__ = [
    "TreasuryError",
    "AccountState",
    "SweepState",
    "ProfileState",
    "DomainEvent",
    "AccountOpened",
    "AccountCredited",
    "AccountDebited",
    "AccountFrozen",
    "AccountUnfrozen",
    "AccountClosed",
    "ProfileConfigured",
    "BuffersUpdated",
    "RebalanceProposed",
    "SweepCreated",
    "SweepApproved",
    "SweepSettlementProposed",
    "SweepSettled",
    "SweepCancelled",
    "CashAccount",
    "LiquidityProfile",
    "SweepInstruction",
]

SOURCE = "koretreasury"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TreasuryError(Exception):
    """Raised on any invalid treasury transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class AccountState(str, enum.Enum):
    OPEN = "open"
    FROZEN = "frozen"
    CLOSED = "closed"


class ProfileState(str, enum.Enum):
    ACTIVE = "active"
    REBALANCE_PROPOSED = "rebalance_proposed"  # gated


class SweepState(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # gated
    SETTLED = "settled"
    CANCELLED = "cancelled"


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.treasury.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- CashAccount events


@dataclass(frozen=True)
class AccountOpened(DomainEvent):
    name: str = ""
    currency: str = ""
    account_type: str = "operating"
    opening_balance: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AccountCredited(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    reference: str = ""
    balance: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AccountDebited(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    reference: str = ""
    balance: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AccountFrozen(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class AccountUnfrozen(DomainEvent):
    pass


@dataclass(frozen=True)
class AccountClosed(DomainEvent):
    reason: str = ""


# -- LiquidityProfile events


@dataclass(frozen=True)
class ProfileConfigured(DomainEvent):
    currency: str = ""
    target_buffer: Dict[str, Any] = field(default_factory=dict)
    minimum: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BuffersUpdated(DomainEvent):
    target_buffer: Dict[str, Any] = field(default_factory=dict)
    minimum: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RebalanceProposed(DomainEvent):
    runbook_id: str = ""
    status: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


# -- SweepInstruction events


@dataclass(frozen=True)
class SweepCreated(DomainEvent):
    from_account: str = ""
    to_account: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    purpose: str = ""


@dataclass(frozen=True)
class SweepApproved(DomainEvent):
    approver: str = ""


@dataclass(frozen=True)
class SweepSettlementProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class SweepSettled(DomainEvent):
    settlement_reference: str = ""
    # Durable decision anchoring the settled outcome (fail_closed records are
    # refused upstream — only accept_for_purpose lands here).
    decision: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SweepCancelled(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- CashAccount


@dataclass
class CashAccount:
    aggregate_id: str
    state: AccountState = AccountState.OPEN
    name: str = ""
    currency: str = ""
    account_type: str = "operating"
    balance: Optional[Money] = None
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        name: str,
        currency: str,
        account_type: str = "operating",
        opening_balance: Optional[Money] = None,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CashAccount, AccountOpened]":
        if not name:
            raise TreasuryError("account name is required")
        try:
            opening = opening_balance or Money.zero(currency)
        except Exception as exc:  # unsupported currency
            raise TreasuryError(str(exc)) from exc
        if opening.currency != currency.upper():
            raise TreasuryError("opening_balance currency must match account currency")
        if opening.is_negative:
            raise TreasuryError("opening_balance cannot be negative")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AccountOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
            account_type=account_type,
            opening_balance=opening.to_dict(),
        )
        acct = cls(aggregate_id=agg_id)
        acct.apply(evt)
        return acct, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "CashAccount":
        acct = cls(aggregate_id=aggregate_id)
        for e in events:
            acct.apply(e)
        return acct

    def _require_open(self, action: str) -> None:
        if self.state == AccountState.CLOSED:
            raise TreasuryError(f"cannot {action}: account is CLOSED")
        if self.state == AccountState.FROZEN:
            raise TreasuryError(f"cannot {action}: account is FROZEN")

    def credit(
        self, *, amount: Money, reference: str = "", correlation_id: str
    ) -> AccountCredited:
        self._require_open("credit")
        self._check_amount(amount)
        new_balance = self.balance.add(amount)  # type: ignore[union-attr]
        evt = AccountCredited(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            reference=reference,
            balance=new_balance.to_dict(),
        )
        self.apply(evt)
        return evt

    def debit(
        self, *, amount: Money, reference: str = "", correlation_id: str
    ) -> AccountDebited:
        self._require_open("debit")
        self._check_amount(amount)
        if amount > self.balance:  # type: ignore[operator]
            raise TreasuryError(
                f"insufficient funds: balance {self.balance} < debit {amount}"
            )
        new_balance = self.balance.subtract(amount)  # type: ignore[union-attr]
        evt = AccountDebited(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            reference=reference,
            balance=new_balance.to_dict(),
        )
        self.apply(evt)
        return evt

    def _check_amount(self, amount: Money) -> None:
        if not isinstance(amount, Money):
            raise TreasuryError("amount must be Money")
        if amount.currency != self.currency:
            raise TreasuryError(
                f"currency mismatch: account {self.currency} vs {amount.currency}"
            )
        if not amount.is_positive:
            raise TreasuryError("amount must be strictly positive")

    def freeze(self, *, reason: str, correlation_id: str) -> AccountFrozen:
        if self.state != AccountState.OPEN:
            raise TreasuryError("only an OPEN account can be frozen")
        evt = AccountFrozen(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def unfreeze(self, *, correlation_id: str) -> AccountUnfrozen:
        if self.state != AccountState.FROZEN:
            raise TreasuryError("account is not frozen")
        evt = AccountUnfrozen(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str = "", correlation_id: str) -> AccountClosed:
        if self.state == AccountState.CLOSED:
            raise TreasuryError("account is already closed")
        if self.balance is None or not self.balance.is_zero:
            raise TreasuryError("cannot close an account with a non-zero balance")
        evt = AccountClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TreasuryError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AccountOpened(self, e: AccountOpened) -> None:
        self.state = AccountState.OPEN
        self.name = e.name
        self.currency = e.currency
        self.account_type = e.account_type
        self.balance = Money.from_dict(e.opening_balance)

    def _apply_AccountCredited(self, e: AccountCredited) -> None:
        self.balance = Money.from_dict(e.balance)

    def _apply_AccountDebited(self, e: AccountDebited) -> None:
        self.balance = Money.from_dict(e.balance)

    def _apply_AccountFrozen(self, e: AccountFrozen) -> None:
        self.state = AccountState.FROZEN

    def _apply_AccountUnfrozen(self, e: AccountUnfrozen) -> None:
        self.state = AccountState.OPEN

    def _apply_AccountClosed(self, e: AccountClosed) -> None:
        self.state = AccountState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "accountId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "accountType": self.account_type,
            "balance": self.balance.to_dict() if self.balance else None,
            "version": self.version,
        }


# --------------------------------------------------------------------------- LiquidityProfile


@dataclass
class LiquidityProfile:
    aggregate_id: str
    state: ProfileState = ProfileState.ACTIVE
    currency: str = ""
    target_buffer: Optional[Money] = None
    minimum: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def configure(
        cls,
        *,
        currency: str,
        target_buffer: Money,
        minimum: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[LiquidityProfile, ProfileConfigured]":
        cur = currency.upper()
        cls._validate_buffers(cur, target_buffer, minimum)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ProfileConfigured(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            currency=cur,
            target_buffer=target_buffer.to_dict(),
            minimum=minimum.to_dict(),
        )
        prof = cls(aggregate_id=agg_id)
        prof.apply(evt)
        return prof, evt

    @staticmethod
    def _validate_buffers(currency: str, target_buffer: Money, minimum: Money) -> None:
        if not isinstance(target_buffer, Money) or not isinstance(minimum, Money):
            raise TreasuryError("buffers must be Money")
        if target_buffer.currency != currency or minimum.currency != currency:
            raise TreasuryError("buffer currencies must match profile currency")
        if target_buffer.is_negative or minimum.is_negative:
            raise TreasuryError("buffers must be non-negative")
        if minimum > target_buffer:
            raise TreasuryError("minimum cannot exceed target buffer")

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "LiquidityProfile":
        prof = cls(aggregate_id=aggregate_id)
        for e in events:
            prof.apply(e)
        return prof

    def update_buffers(
        self, *, target_buffer: Money, minimum: Money, correlation_id: str
    ) -> BuffersUpdated:
        if self.state != ProfileState.ACTIVE:
            raise TreasuryError("buffers can only be updated on an ACTIVE profile")
        self._validate_buffers(self.currency, target_buffer, minimum)
        evt = BuffersUpdated(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            target_buffer=target_buffer.to_dict(),
            minimum=minimum.to_dict(),
        )
        self.apply(evt)
        return evt

    def assess(self, available: Money) -> Dict[str, Any]:
        """Assess an available balance against this profile's buffers (read-only)."""
        if not isinstance(available, Money):
            raise TreasuryError("available must be Money")
        if available.currency != self.currency:
            raise TreasuryError("available currency must match profile currency")
        result = assess_buffer(available, self.target_buffer, self.minimum)  # type: ignore[arg-type]
        out: Dict[str, Any] = {
            "profileId": self.aggregate_id,
            "currency": self.currency,
            "available": available.to_dict(),
            "targetBuffer": self.target_buffer.to_dict(),  # type: ignore[union-attr]
            "minimum": self.minimum.to_dict(),  # type: ignore[union-attr]
            "status": result["status"],
        }
        for key in ("deficit", "topUp", "sweepable"):
            if key in result and isinstance(result[key], Money):
                out[key] = result[key].to_dict()
        return out

    def propose_rebalance(
        self, available: Money, *, runbook_id: str, correlation_id: str
    ) -> RebalanceProposed:
        """Assess and PROPOSE a rebalance. Never moves cash — gated only."""
        if self.state != ProfileState.ACTIVE:
            raise TreasuryError("rebalance can only be proposed from ACTIVE")
        assessment = self.assess(available)
        status = assessment["status"]
        if status not in ("BREACH", "BELOW_TARGET", "SURPLUS"):
            raise TreasuryError(
                f"no rebalance required (status={status}) — buffer is AT_TARGET"
            )
        if status == "BREACH":
            amount = assessment["deficit"]
        elif status == "BELOW_TARGET":
            amount = assessment["topUp"]
        else:
            amount = assessment["sweepable"]
        evt = RebalanceProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            status=status,
            amount=amount,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TreasuryError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ProfileConfigured(self, e: ProfileConfigured) -> None:
        self.state = ProfileState.ACTIVE
        self.currency = e.currency
        self.target_buffer = Money.from_dict(e.target_buffer)
        self.minimum = Money.from_dict(e.minimum)

    def _apply_BuffersUpdated(self, e: BuffersUpdated) -> None:
        self.target_buffer = Money.from_dict(e.target_buffer)
        self.minimum = Money.from_dict(e.minimum)

    def _apply_RebalanceProposed(self, e: RebalanceProposed) -> None:
        self.state = ProfileState.REBALANCE_PROPOSED
        self.runbook_id = e.runbook_id

    def snapshot(self) -> Dict[str, Any]:
        return {
            "profileId": self.aggregate_id,
            "state": self.state.value,
            "currency": self.currency,
            "targetBuffer": (
                self.target_buffer.to_dict() if self.target_buffer else None
            ),
            "minimum": self.minimum.to_dict() if self.minimum else None,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- SweepInstruction


@dataclass
class SweepInstruction:
    aggregate_id: str
    state: SweepState = SweepState.DRAFT
    from_account: str = ""
    to_account: str = ""
    amount: Optional[Money] = None
    purpose: str = ""
    approver: str = ""
    settlement_reference: str = ""
    settlement_decision: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        from_account: str,
        to_account: str,
        amount: Money,
        purpose: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[SweepInstruction, SweepCreated]":
        if not from_account or not to_account:
            raise TreasuryError("from_account and to_account are required")
        if from_account == to_account:
            raise TreasuryError("from_account and to_account must differ")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise TreasuryError("amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = SweepCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            from_account=from_account,
            to_account=to_account,
            amount=amount.to_dict(),
            purpose=purpose,
        )
        sweep = cls(aggregate_id=agg_id)
        sweep.apply(evt)
        return sweep, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "SweepInstruction":
        sweep = cls(aggregate_id=aggregate_id)
        for e in events:
            sweep.apply(e)
        return sweep

    def approve(self, *, approver: str, correlation_id: str) -> SweepApproved:
        if self.state != SweepState.DRAFT:
            raise TreasuryError("only a DRAFT sweep can be approved")
        if not approver:
            raise TreasuryError("approver is required")
        evt = SweepApproved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approver=approver,
        )
        self.apply(evt)
        return evt

    def propose_settlement(
        self, *, runbook_id: str, correlation_id: str
    ) -> SweepSettlementProposed:
        """Approved sweep -> PROPOSE settlement. Never moves cash here."""
        if self.state != SweepState.APPROVED:
            raise TreasuryError("settlement can only be proposed for an APPROVED sweep")
        evt = SweepSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_settled(
        self,
        *,
        settlement_reference: str,
        decision: Optional[Mapping[str, Any]] = None,
        correlation_id: str,
    ) -> SweepSettled:
        if self.state != SweepState.SETTLEMENT_PROPOSED:
            raise TreasuryError("only a proposed sweep can be marked settled")
        if not decision:
            raise TreasuryError(
                "a durable decision is required to mark a sweep settled — "
                "no settled outcome without fail_closed|accept_for_purpose "
                "authority (fail-closed)"
            )
        evt = SweepSettled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            settlement_reference=settlement_reference,
            decision=dict(decision),
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> SweepCancelled:
        if self.state in (SweepState.SETTLED, SweepState.CANCELLED):
            raise TreasuryError("sweep is already resolved")
        evt = SweepCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TreasuryError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_SweepCreated(self, e: SweepCreated) -> None:
        self.state = SweepState.DRAFT
        self.from_account = e.from_account
        self.to_account = e.to_account
        self.amount = Money.from_dict(e.amount)
        self.purpose = e.purpose

    def _apply_SweepApproved(self, e: SweepApproved) -> None:
        self.state = SweepState.APPROVED
        self.approver = e.approver

    def _apply_SweepSettlementProposed(self, e: SweepSettlementProposed) -> None:
        self.state = SweepState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_SweepSettled(self, e: SweepSettled) -> None:
        self.state = SweepState.SETTLED
        self.settlement_reference = e.settlement_reference
        self.settlement_decision = dict(e.decision or {})

    def _apply_SweepCancelled(self, e: SweepCancelled) -> None:
        self.state = SweepState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "sweepId": self.aggregate_id,
            "state": self.state.value,
            "fromAccount": self.from_account,
            "toAccount": self.to_account,
            "amount": self.amount.to_dict() if self.amount else None,
            "purpose": self.purpose,
            "approver": self.approver,
            "settlementReference": self.settlement_reference,
            "settlementDecision": dict(self.settlement_decision),
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
