"""KoreBank core banking domain — event-sourced double-entry ledger + payments.

Two aggregates, both the fold of an immutable event stream:

  * ``Ledger`` — a book of accounts. Enforces the double-entry invariant: every
    journal must balance (Σ debits == Σ credits) in a single currency, atomically.
    Account balances are the projection of posted legs. Overdraft on a debit-normal
    account without an authorised limit is rejected (fail-closed).
  * ``PaymentOrder`` — a customer/interbank payment instruction. It moves through
    DRAFT → VALIDATED → PROPOSED and STOPS. It is **never executed inside this
    service** — execution/settlement is a gated runbook action (PNR preflight +
    confirmation phrase). This service can only *propose*.

Money is ``Money`` (Decimal) everywhere — never float. Invalid transitions RAISE.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from money import Money, MoneyError

from iso20022 import generate_uetr, validate_bic, validate_iban

__all__ = [
    "LedgerError",
    "AccountType",
    "PaymentState",
    "DomainEvent",
    "AccountOpened",
    "JournalPosted",
    "AccountFrozen",
    "PaymentDrafted",
    "PaymentValidated",
    "PaymentProposed",
    "PaymentRejected",
    "Ledger",
    "PaymentOrder",
    "JournalLeg",
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LedgerError(Exception):
    """Raised on any invalid ledger/payment transition (fail-closed)."""


class AccountType(str, enum.Enum):
    ASSET = "asset"  # debit-normal
    LIABILITY = "liability"  # credit-normal
    EQUITY = "equity"  # credit-normal
    REVENUE = "revenue"  # credit-normal
    EXPENSE = "expense"  # debit-normal

    @property
    def debit_normal(self) -> bool:
        return self in (AccountType.ASSET, AccountType.EXPENSE)


class PaymentState(str, enum.Enum):
    DRAFT = "draft"
    VALIDATED = "validated"
    PROPOSED = "proposed"  # awaiting gated execution — terminal in this service
    REJECTED = "rejected"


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
        return f"korenet.banking.{snake}.v1"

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
            "source": "korebank-ledger",
            "payload": _jsonable(payload),
        }


@dataclass(frozen=True)
class JournalLeg:
    account_id: str
    direction: str  # "debit" | "credit"
    amount: Money

    def to_dict(self) -> Dict[str, Any]:
        return {
            "accountId": self.account_id,
            "direction": self.direction,
            "amount": self.amount.to_dict(),
        }


@dataclass(frozen=True)
class AccountOpened(DomainEvent):
    account_id: str = ""
    account_type: str = AccountType.ASSET.value
    currency: str = "USD"
    holder_kore_id: str = ""
    overdraft_limit: str = "0"  # Decimal string in account currency


@dataclass(frozen=True)
class JournalPosted(DomainEvent):
    journal_id: str = ""
    legs: List[Dict[str, Any]] = field(default_factory=list)
    narrative: str = ""


@dataclass(frozen=True)
class AccountFrozen(DomainEvent):
    account_id: str = ""
    reason: str = ""


@dataclass(frozen=True)
class PaymentDrafted(DomainEvent):
    uetr: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    debtor_iban: str = ""
    debtor_agent_bic: str = ""
    creditor_name: str = ""
    creditor_iban: str = ""
    creditor_agent_bic: str = ""
    remittance_info: str = ""


@dataclass(frozen=True)
class PaymentValidated(DomainEvent):
    uetr: str = ""


@dataclass(frozen=True)
class PaymentProposed(DomainEvent):
    uetr: str = ""
    runbook_id: str = ""  # the gated runbook that WOULD execute it
    pacs008: str = ""  # the built (untransmitted) message


@dataclass(frozen=True)
class PaymentRejected(DomainEvent):
    uetr: str = ""
    reason: str = ""


# --------------------------------------------------------------------------- Ledger aggregate


@dataclass
class _Account:
    account_id: str
    account_type: AccountType
    currency: str
    holder_kore_id: str
    overdraft_limit: Money
    balance: Money
    frozen: bool = False


@dataclass
class Ledger:
    aggregate_id: str
    accounts: Dict[str, _Account] = field(default_factory=dict)
    journals: List[str] = field(default_factory=list)
    version: int = 0

    @classmethod
    def create(cls, *, aggregate_id: Optional[str] = None) -> "Ledger":
        return cls(aggregate_id=aggregate_id or str(uuid.uuid4()))

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Ledger":
        led = cls(aggregate_id=aggregate_id)
        for e in events:
            led.apply(e)
        return led

    # -- commands ----------------------------------------------------------------

    def open_account(
        self,
        *,
        account_id: str,
        account_type: str,
        currency: str,
        holder_kore_id: str,
        overdraft_limit: str = "0",
        correlation_id: str,
    ) -> AccountOpened:
        if account_id in self.accounts:
            raise LedgerError(f"account exists: {account_id}")
        try:
            AccountType(account_type)
            Money.of(overdraft_limit, currency)  # validate scale/currency
        except (ValueError, MoneyError) as exc:
            raise LedgerError(str(exc)) from exc
        evt = AccountOpened(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            account_id=account_id,
            account_type=account_type,
            currency=currency,
            holder_kore_id=holder_kore_id,
            overdraft_limit=overdraft_limit,
        )
        self.apply(evt)
        return evt

    def post_journal(
        self,
        *,
        journal_id: str,
        legs: List[JournalLeg],
        narrative: str,
        correlation_id: str,
    ) -> JournalPosted:
        """Post a balanced double-entry journal atomically (fail-closed)."""
        if not legs or len(legs) < 2:
            raise LedgerError("a journal requires at least two legs")
        if journal_id in self.journals:
            raise LedgerError(f"journal already posted: {journal_id}")
        currency = legs[0].amount.currency
        debit_total = Money.zero(currency)
        credit_total = Money.zero(currency)
        for leg in legs:
            acct = self.accounts.get(leg.account_id)
            if acct is None:
                raise LedgerError(f"unknown account: {leg.account_id}")
            if acct.frozen:
                raise LedgerError(f"account frozen: {leg.account_id}")
            if acct.currency != currency:
                raise LedgerError("all legs must share one currency")
            if leg.amount.is_negative or leg.amount.is_zero:
                raise LedgerError("leg amounts must be positive")
            if leg.direction == "debit":
                debit_total = debit_total.add(leg.amount)
            elif leg.direction == "credit":
                credit_total = credit_total.add(leg.amount)
            else:
                raise LedgerError(f"invalid direction: {leg.direction}")
        if debit_total.amount != credit_total.amount:
            raise LedgerError(
                f"journal does not balance: debits {debit_total} != credits {credit_total}"
            )

        # dry-run balance check for overdraft (fail-closed before emitting event)
        self._check_balances(legs)

        evt = JournalPosted(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            journal_id=journal_id,
            legs=[l.to_dict() for l in legs],
            narrative=narrative,
        )
        self.apply(evt)
        return evt

    def freeze_account(
        self, *, account_id: str, reason: str, correlation_id: str
    ) -> AccountFrozen:
        acct = self.accounts.get(account_id)
        if acct is None:
            raise LedgerError(f"unknown account: {account_id}")
        if acct.frozen:
            raise LedgerError(f"already frozen: {account_id}")
        evt = AccountFrozen(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            account_id=account_id,
            reason=reason,
        )
        self.apply(evt)
        return evt

    # -- balance math ------------------------------------------------------------

    def _signed_delta(self, acct: _Account, leg: JournalLeg) -> Money:
        """Signed balance delta for a leg given the account's normal side."""
        increases = (leg.direction == "debit") == acct.debit_normal_flag
        return leg.amount if increases else leg.amount.negate()

    def _check_balances(self, legs: List[JournalLeg]) -> None:
        projected: Dict[str, Money] = {}
        for leg in legs:
            acct = self.accounts[leg.account_id]
            cur = projected.get(leg.account_id, acct.balance)
            projected[leg.account_id] = cur.add(self._signed_delta(acct, leg))
        for account_id, new_bal in projected.items():
            acct = self.accounts[account_id]
            if acct.debit_normal_flag and new_bal.amount < -acct.overdraft_limit.amount:
                raise LedgerError(
                    f"overdraft exceeded on {account_id}: {new_bal} < "
                    f"-{acct.overdraft_limit}"
                )

    # -- event application -------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LedgerError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AccountOpened(self, e: AccountOpened) -> None:
        self.accounts[e.account_id] = _Account(
            account_id=e.account_id,
            account_type=AccountType(e.account_type),
            currency=e.currency,
            holder_kore_id=e.holder_kore_id,
            overdraft_limit=Money.of(e.overdraft_limit, e.currency),
            balance=Money.zero(e.currency),
        )

    def _apply_JournalPosted(self, e: JournalPosted) -> None:
        for leg_d in e.legs:
            acct = self.accounts[leg_d["accountId"]]
            amt = Money.of(leg_d["amount"]["amount"], leg_d["amount"]["currency"])
            leg = JournalLeg(leg_d["accountId"], leg_d["direction"], amt)
            acct.balance = acct.balance.add(self._signed_delta(acct, leg))
        self.journals.append(e.journal_id)

    def _apply_AccountFrozen(self, e: AccountFrozen) -> None:
        self.accounts[e.account_id].frozen = True

    def balance_of(self, account_id: str) -> Money:
        acct = self.accounts.get(account_id)
        if acct is None:
            raise LedgerError(f"unknown account: {account_id}")
        return acct.balance

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id,
            "version": self.version,
            "accounts": {
                aid: {
                    "type": a.account_type.value,
                    "currency": a.currency,
                    "holderKoreId": a.holder_kore_id,
                    "balance": a.balance.to_dict(),
                    "overdraftLimit": a.overdraft_limit.to_dict(),
                    "frozen": a.frozen,
                }
                for aid, a in self.accounts.items()
            },
            "journalCount": len(self.journals),
        }


# attach a convenience flag on _Account without re-declaring dataclass fields
def _dn(self: _Account) -> bool:
    return self.account_type.debit_normal


_Account.debit_normal_flag = property(_dn)  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- PaymentOrder aggregate


@dataclass
class PaymentOrder:
    aggregate_id: str
    uetr: str = ""
    state: PaymentState = PaymentState.DRAFT
    amount: Optional[Money] = None
    debtor_iban: str = ""
    debtor_agent_bic: str = ""
    creditor_name: str = ""
    creditor_iban: str = ""
    creditor_agent_bic: str = ""
    pacs008: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def draft(
        cls,
        *,
        amount: Money,
        debtor_iban: str,
        debtor_agent_bic: str,
        creditor_name: str,
        creditor_iban: str,
        creditor_agent_bic: str,
        remittance_info: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "tuple[PaymentOrder, PaymentDrafted]":
        if amount.is_negative or amount.is_zero:
            raise LedgerError("payment amount must be positive")
        if not validate_iban(debtor_iban) or not validate_iban(creditor_iban):
            raise LedgerError("invalid debtor/creditor IBAN")
        if not validate_bic(debtor_agent_bic) or not validate_bic(creditor_agent_bic):
            raise LedgerError("invalid debtor/creditor BIC")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PaymentDrafted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            uetr=generate_uetr(),
            amount=amount.to_dict(),
            debtor_iban=debtor_iban.upper(),
            debtor_agent_bic=debtor_agent_bic.upper(),
            creditor_name=creditor_name,
            creditor_iban=creditor_iban.upper(),
            creditor_agent_bic=creditor_agent_bic.upper(),
            remittance_info=remittance_info,
        )
        po = cls(aggregate_id=agg_id)
        po.apply(evt)
        return po, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "PaymentOrder":
        po = cls(aggregate_id=aggregate_id)
        for e in events:
            po.apply(e)
        return po

    def validate(self, *, correlation_id: str) -> PaymentValidated:
        if self.state != PaymentState.DRAFT:
            raise LedgerError(f"can only validate a DRAFT (state={self.state.value})")
        evt = PaymentValidated(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            uetr=self.uetr,
        )
        self.apply(evt)
        return evt

    def propose(
        self, *, pacs008: str, runbook_id: str, correlation_id: str
    ) -> PaymentProposed:
        """Propose for gated execution. This is TERMINAL here — no execution occurs."""
        if self.state != PaymentState.VALIDATED:
            raise LedgerError(
                f"can only propose a VALIDATED payment (state={self.state.value})"
            )
        evt = PaymentProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            uetr=self.uetr,
            runbook_id=runbook_id,
            pacs008=pacs008,
        )
        self.apply(evt)
        return evt

    def reject(self, *, reason: str, correlation_id: str) -> PaymentRejected:
        if self.state in (PaymentState.PROPOSED, PaymentState.REJECTED):
            raise LedgerError(f"cannot reject from state {self.state.value}")
        evt = PaymentRejected(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            uetr=self.uetr,
            reason=reason,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LedgerError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PaymentDrafted(self, e: PaymentDrafted) -> None:
        self.uetr = e.uetr
        self.amount = Money.of(e.amount["amount"], e.amount["currency"])
        self.debtor_iban = e.debtor_iban
        self.debtor_agent_bic = e.debtor_agent_bic
        self.creditor_name = e.creditor_name
        self.creditor_iban = e.creditor_iban
        self.creditor_agent_bic = e.creditor_agent_bic
        self.state = PaymentState.DRAFT

    def _apply_PaymentValidated(self, e: PaymentValidated) -> None:
        self.state = PaymentState.VALIDATED

    def _apply_PaymentProposed(self, e: PaymentProposed) -> None:
        self.state = PaymentState.PROPOSED
        self.pacs008 = e.pacs008
        self.runbook_id = e.runbook_id

    def _apply_PaymentRejected(self, e: PaymentRejected) -> None:
        self.state = PaymentState.REJECTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id,
            "uetr": self.uetr,
            "state": self.state.value,
            "amount": self.amount.to_dict() if self.amount else None,
            "debtorIban": self.debtor_iban,
            "creditorIban": self.creditor_iban,
            "creditorName": self.creditor_name,
            "creditorAgentBic": self.creditor_agent_bic,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
