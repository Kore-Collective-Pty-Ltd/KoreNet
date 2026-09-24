"""KoreGL domain — event-sourced double-entry general ledger, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``Account`` — a chart-of-accounts entry with running debit/credit totals.
    Lifecycle OPEN -> ARCHIVED (archive requires a zero balance). ``post_debit`` /
    ``post_credit`` move the running totals as journal lines post; ``balance``
    reports the signed balance on the account's normal side (read-only).

  * ``JournalEntry`` — a balanced double-entry journal. Lifecycle DRAFT ->
    POSTED -> REVERSED. Creation RAISES unless sum(debits) == sum(credits) using
    the real ledger engine. Posting is internal bookkeeping (the app applies the
    lines to the referenced accounts).

  * ``AccountingPeriod`` — a reporting period. Lifecycle OPEN -> CLOSE_PROPOSED
    (gated) -> CLOSED. Period close is NEVER executed here — an open period
    reaches CLOSE_PROPOSED and STOPS; the financial close is a gated runbook.

Money is exact ``Money``; ledger math is exact-decimal and always balanced.
Invalid transitions RAISE (``GlError``). Nothing moves external value; the close
is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from ledger import (
    LedgerError,
    account_balance,
    normal_side,
    validate_balanced,
)
from money import Money

__all__ = [
    "GlError",
    "AccountState",
    "JournalState",
    "PeriodState",
    "DomainEvent",
    "AccountOpened",
    "AccountDebited",
    "AccountCredited",
    "AccountArchived",
    "JournalCreated",
    "JournalPosted",
    "JournalReversed",
    "PeriodOpened",
    "PeriodCloseProposed",
    "PeriodClosed",
    "Account",
    "JournalEntry",
    "AccountingPeriod",
]

SOURCE = "koregl"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GlError(Exception):
    """Raised on any invalid ledger-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class AccountState(str, enum.Enum):
    OPEN = "open"
    ARCHIVED = "archived"


class JournalState(str, enum.Enum):
    DRAFT = "draft"
    POSTED = "posted"
    REVERSED = "reversed"


class PeriodState(str, enum.Enum):
    OPEN = "open"
    CLOSE_PROPOSED = "close_proposed"  # gated
    CLOSED = "closed"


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
        return f"korenet.gl.{snake}.v1"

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


# -- Account events


@dataclass(frozen=True)
class AccountOpened(DomainEvent):
    code: str = ""
    name: str = ""
    account_type: str = ""
    currency: str = ""


@dataclass(frozen=True)
class AccountDebited(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    journal_id: str = ""


@dataclass(frozen=True)
class AccountCredited(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    journal_id: str = ""


@dataclass(frozen=True)
class AccountArchived(DomainEvent):
    reason: str = ""


# -- JournalEntry events


@dataclass(frozen=True)
class JournalCreated(DomainEvent):
    period_id: str = ""
    currency: str = ""
    description: str = ""
    lines: List[Dict[str, Any]] = field(default_factory=list)
    debit_total: Dict[str, Any] = field(default_factory=dict)
    credit_total: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class JournalPosted(DomainEvent):
    pass


@dataclass(frozen=True)
class JournalReversed(DomainEvent):
    reason: str = ""


# -- AccountingPeriod events


@dataclass(frozen=True)
class PeriodOpened(DomainEvent):
    name: str = ""
    currency: str = ""


@dataclass(frozen=True)
class PeriodCloseProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class PeriodClosed(DomainEvent):
    close_reference: str = ""


# --------------------------------------------------------------------------- Account


@dataclass
class Account:
    aggregate_id: str
    state: AccountState = AccountState.OPEN
    code: str = ""
    name: str = ""
    account_type: str = ""
    currency: str = ""
    debit_total: Optional[Money] = None
    credit_total: Optional[Money] = None
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        code: str,
        name: str,
        account_type: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Account, AccountOpened]":
        if not code or not name:
            raise GlError("account code and name are required")
        try:
            normal_side(account_type)
        except LedgerError as exc:
            raise GlError(str(exc)) from exc
        try:
            Money.zero(currency)
        except Exception as exc:
            raise GlError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AccountOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            code=code,
            name=name,
            account_type=account_type.lower(),
            currency=currency.upper(),
        )
        acct = cls(aggregate_id=agg_id)
        acct.apply(evt)
        return acct, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Account":
        acct = cls(aggregate_id=aggregate_id)
        for e in events:
            acct.apply(e)
        return acct

    def post_debit(
        self, *, amount: Money, journal_id: str, correlation_id: str
    ) -> AccountDebited:
        self._require_open_positive(amount)
        evt = AccountDebited(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            journal_id=journal_id,
        )
        self.apply(evt)
        return evt

    def post_credit(
        self, *, amount: Money, journal_id: str, correlation_id: str
    ) -> AccountCredited:
        self._require_open_positive(amount)
        evt = AccountCredited(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            journal_id=journal_id,
        )
        self.apply(evt)
        return evt

    def _require_open_positive(self, amount: Money) -> None:
        if self.state != AccountState.OPEN:
            raise GlError("cannot post to a non-OPEN account")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise GlError("amount currency must match account currency")
        if not amount.is_positive:
            raise GlError("posting amount must be strictly positive")

    def balance(self) -> Money:
        return account_balance(self.account_type, self.debit_total, self.credit_total)  # type: ignore[arg-type]

    def archive(self, *, reason: str = "", correlation_id: str) -> AccountArchived:
        if self.state != AccountState.OPEN:
            raise GlError("only an OPEN account can be archived")
        if not self.balance().is_zero:
            raise GlError("cannot archive an account with a non-zero balance")
        evt = AccountArchived(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise GlError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AccountOpened(self, e: AccountOpened) -> None:
        self.state = AccountState.OPEN
        self.code = e.code
        self.name = e.name
        self.account_type = e.account_type
        self.currency = e.currency
        self.debit_total = Money.zero(e.currency)
        self.credit_total = Money.zero(e.currency)

    def _apply_AccountDebited(self, e: AccountDebited) -> None:
        self.debit_total = self.debit_total.add(Money.from_dict(e.amount))  # type: ignore[union-attr]

    def _apply_AccountCredited(self, e: AccountCredited) -> None:
        self.credit_total = self.credit_total.add(Money.from_dict(e.amount))  # type: ignore[union-attr]

    def _apply_AccountArchived(self, e: AccountArchived) -> None:
        self.state = AccountState.ARCHIVED

    def snapshot(self) -> Dict[str, Any]:
        bal = self.balance() if self.debit_total is not None else None
        return {
            "accountId": self.aggregate_id,
            "state": self.state.value,
            "code": self.code,
            "name": self.name,
            "accountType": self.account_type,
            "normalSide": normal_side(self.account_type) if self.account_type else None,
            "currency": self.currency,
            "debitTotal": self.debit_total.to_dict() if self.debit_total else None,
            "creditTotal": self.credit_total.to_dict() if self.credit_total else None,
            "balance": bal.to_dict() if bal is not None else None,
            "version": self.version,
        }


# --------------------------------------------------------------------------- JournalEntry


@dataclass
class JournalEntry:
    aggregate_id: str
    state: JournalState = JournalState.DRAFT
    period_id: str = ""
    currency: str = ""
    description: str = ""
    lines: List[Dict[str, Any]] = field(default_factory=list)
    debit_total: Optional[Money] = None
    credit_total: Optional[Money] = None
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        period_id: str,
        currency: str,
        description: str,
        lines: List[Dict[str, Any]],
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[JournalEntry, JournalCreated]":
        if not period_id:
            raise GlError("period_id is required")
        if not lines:
            raise GlError("a journal entry requires lines")
        parsed: List[Tuple[str, Money]] = []
        norm_lines: List[Dict[str, Any]] = []
        for ln in lines:
            try:
                side = str(ln["side"]).lower()
                account_id = ln["account_id"]
                amount = Money.from_dict(ln["amount"])
            except (KeyError, Exception) as exc:
                raise GlError(f"invalid journal line: {exc}") from exc
            if not account_id:
                raise GlError("each line requires an account_id")
            parsed.append((side, amount))
            norm_lines.append(
                {"account_id": account_id, "side": side, "amount": amount.to_dict()}
            )
        try:
            debit_total, credit_total = validate_balanced(parsed, currency.upper())
        except LedgerError as exc:
            raise GlError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = JournalCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            period_id=period_id,
            currency=currency.upper(),
            description=description,
            lines=norm_lines,
            debit_total=debit_total.to_dict(),
            credit_total=credit_total.to_dict(),
        )
        je = cls(aggregate_id=agg_id)
        je.apply(evt)
        return je, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "JournalEntry":
        je = cls(aggregate_id=aggregate_id)
        for e in events:
            je.apply(e)
        return je

    def post(self, *, correlation_id: str) -> JournalPosted:
        if self.state != JournalState.DRAFT:
            raise GlError("only a DRAFT journal can be posted")
        evt = JournalPosted(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def reverse(self, *, reason: str, correlation_id: str) -> JournalReversed:
        if self.state != JournalState.POSTED:
            raise GlError("only a POSTED journal can be reversed")
        evt = JournalReversed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise GlError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_JournalCreated(self, e: JournalCreated) -> None:
        self.state = JournalState.DRAFT
        self.period_id = e.period_id
        self.currency = e.currency
        self.description = e.description
        self.lines = list(e.lines)
        self.debit_total = Money.from_dict(e.debit_total)
        self.credit_total = Money.from_dict(e.credit_total)

    def _apply_JournalPosted(self, e: JournalPosted) -> None:
        self.state = JournalState.POSTED

    def _apply_JournalReversed(self, e: JournalReversed) -> None:
        self.state = JournalState.REVERSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "journalId": self.aggregate_id,
            "state": self.state.value,
            "periodId": self.period_id,
            "currency": self.currency,
            "description": self.description,
            "lines": [
                {
                    "accountId": ln["account_id"],
                    "side": ln["side"],
                    "amount": ln["amount"],
                }
                for ln in self.lines
            ],
            "debitTotal": self.debit_total.to_dict() if self.debit_total else None,
            "creditTotal": self.credit_total.to_dict() if self.credit_total else None,
            "version": self.version,
        }


# --------------------------------------------------------------------------- AccountingPeriod


@dataclass
class AccountingPeriod:
    aggregate_id: str
    state: PeriodState = PeriodState.OPEN
    name: str = ""
    currency: str = ""
    close_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[AccountingPeriod, PeriodOpened]":
        if not name:
            raise GlError("period name is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise GlError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PeriodOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
        )
        p = cls(aggregate_id=agg_id)
        p.apply(evt)
        return p, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "AccountingPeriod":
        p = cls(aggregate_id=aggregate_id)
        for e in events:
            p.apply(e)
        return p

    def propose_close(
        self, *, runbook_id: str, correlation_id: str
    ) -> PeriodCloseProposed:
        """Open period -> PROPOSE the financial close. Never closes here."""
        if self.state != PeriodState.OPEN:
            raise GlError("close can only be proposed for an OPEN period")
        evt = PeriodCloseProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_closed(self, *, close_reference: str, correlation_id: str) -> PeriodClosed:
        if self.state != PeriodState.CLOSE_PROPOSED:
            raise GlError("only a close-proposed period can be marked closed")
        if not close_reference:
            raise GlError("close_reference is required")
        evt = PeriodClosed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            close_reference=close_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise GlError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PeriodOpened(self, e: PeriodOpened) -> None:
        self.state = PeriodState.OPEN
        self.name = e.name
        self.currency = e.currency

    def _apply_PeriodCloseProposed(self, e: PeriodCloseProposed) -> None:
        self.state = PeriodState.CLOSE_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_PeriodClosed(self, e: PeriodClosed) -> None:
        self.state = PeriodState.CLOSED
        self.close_reference = e.close_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "periodId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "closeReference": self.close_reference,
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
