"""KoreCustody domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``AssetInstrument`` — a custody-eligible security. Lifecycle:
    REGISTERED -> VERIFIED -> (SUSPENDED <-> VERIFIED). The ISIN is validated
    with the real ISO 6166 check digit at registration.

  * ``CustodyAccount`` — a safekeeping account holding per-ISIN positions.
    Lifecycle: OPENED -> ACTIVE -> (SUSPENDED <-> ACTIVE) -> CLOSED. Crediting a
    holding records a settled inbound receipt (safe). Delivering assets OUT is
    NEVER executed here — a debit is PROPOSED (gated) after a sufficiency check
    and does not reduce the position until a gated runbook settles it.

  * ``SettlementInstruction`` — a DvP/FoP settlement instruction. Lifecycle:
    CREATED -> MATCHED -> SETTLEMENT_PROPOSED (gated, terminal here), with
    CANCELLED / REJECTED reachable before proposal. The settlement date is the
    T+2 convention. DvP proposals require a cash leg (exact ``Money``). Settlement
    is never executed here.

Quantities are exact ``Decimal``; cash is exact ``Money``. Invalid transitions
RAISE (``CustodyError``). No float touches money or quantities; nothing executes
asset or value movement.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from isin import IsinError, parse_quantity, validate_isin
from money import Money

__all__ = [
    "CustodyError",
    "AssetState",
    "AccountState",
    "InstructionState",
    "Direction",
    "SettlementType",
    "DomainEvent",
    "AssetRegistered",
    "AssetVerified",
    "AssetSuspended",
    "AssetReactivated",
    "AccountOpened",
    "AccountActivated",
    "HoldingCredited",
    "HoldingDebitProposed",
    "AccountSuspended",
    "AccountReactivated",
    "AccountClosed",
    "InstructionCreated",
    "InstructionMatched",
    "InstructionSettlementProposed",
    "InstructionCancelled",
    "InstructionRejected",
    "AssetInstrument",
    "CustodyAccount",
    "SettlementInstruction",
    "settlement_date",
]

SOURCE = "korecustody"

_ASSET_CLASSES = {"equity", "bond", "fund", "etf", "money_market", "warrant"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def settlement_date(trade_date: date, offset_days: int = 2) -> date:
    """Standard T+n settlement date (business days, weekend roll, no holidays)."""
    d = trade_date
    added = 0
    while added < offset_days:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d


class CustodyError(Exception):
    """Raised on any invalid custody transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class AssetState(str, enum.Enum):
    REGISTERED = "registered"
    VERIFIED = "verified"
    SUSPENDED = "suspended"


class AccountState(str, enum.Enum):
    OPENED = "opened"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class InstructionState(str, enum.Enum):
    CREATED = "created"
    MATCHED = "matched"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # gated, terminal here
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class Direction(str, enum.Enum):
    RECEIVE = "receive"  # receive securities in
    DELIVER = "deliver"  # deliver securities out


class SettlementType(str, enum.Enum):
    DVP = "dvp"  # delivery versus payment
    FOP = "fop"  # free of payment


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
        return f"korenet.custody.{snake}.v1"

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


# -- AssetInstrument events


@dataclass(frozen=True)
class AssetRegistered(DomainEvent):
    isin: str = ""
    name: str = ""
    asset_class: str = ""
    currency: str = ""
    country: str = ""


@dataclass(frozen=True)
class AssetVerified(DomainEvent):
    pass


@dataclass(frozen=True)
class AssetSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class AssetReactivated(DomainEvent):
    pass


# -- CustodyAccount events


@dataclass(frozen=True)
class AccountOpened(DomainEvent):
    owner: str = ""
    custodian_bic: str = ""
    base_currency: str = ""


@dataclass(frozen=True)
class AccountActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class HoldingCredited(DomainEvent):
    isin: str = ""
    quantity: str = "0"
    settlement_reference: str = ""


@dataclass(frozen=True)
class HoldingDebitProposed(DomainEvent):
    isin: str = ""
    quantity: str = "0"
    runbook_id: str = ""


@dataclass(frozen=True)
class AccountSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class AccountReactivated(DomainEvent):
    pass


@dataclass(frozen=True)
class AccountClosed(DomainEvent):
    reason: str = ""


# -- SettlementInstruction events


@dataclass(frozen=True)
class InstructionCreated(DomainEvent):
    account_id: str = ""
    isin: str = ""
    quantity: str = "0"
    direction: str = ""
    settlement_type: str = ""
    cash_amount: Optional[Dict[str, Any]] = None
    counterparty: str = ""
    trade_date: str = ""
    settlement_date: str = ""


@dataclass(frozen=True)
class InstructionMatched(DomainEvent):
    external_reference: str = ""


@dataclass(frozen=True)
class InstructionSettlementProposed(DomainEvent):
    runbook_id: str = ""
    isin: str = ""
    quantity: str = "0"
    cash_amount: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class InstructionCancelled(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class InstructionRejected(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- AssetInstrument


@dataclass
class AssetInstrument:
    aggregate_id: str
    state: AssetState = AssetState.REGISTERED
    isin: str = ""
    name: str = ""
    asset_class: str = ""
    currency: str = ""
    country: str = ""
    version: int = 0

    @classmethod
    def register(
        cls,
        *,
        isin: str,
        name: str,
        asset_class: str,
        currency: str,
        country: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[AssetInstrument, AssetRegistered]":
        try:
            norm_isin = validate_isin(isin)
        except IsinError as exc:
            raise CustodyError(str(exc)) from exc
        if not name:
            raise CustodyError("asset name is required")
        ac = (asset_class or "").lower()
        if ac not in _ASSET_CLASSES:
            raise CustodyError(
                f"unsupported asset_class {asset_class!r} "
                f"(one of {', '.join(sorted(_ASSET_CLASSES))})"
            )
        from money import CURRENCY_MINOR_UNITS

        cur = (currency or "").upper()
        if cur not in CURRENCY_MINOR_UNITS:
            raise CustodyError(f"unsupported currency {currency!r}")
        ctry = (country or norm_isin[:2]).upper()
        agg_id = aggregate_id or norm_isin
        evt = AssetRegistered(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            isin=norm_isin,
            name=name,
            asset_class=ac,
            currency=cur,
            country=ctry,
        )
        asset = cls(aggregate_id=agg_id)
        asset.apply(evt)
        return asset, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "AssetInstrument":
        asset = cls(aggregate_id=aggregate_id)
        for e in events:
            asset.apply(e)
        return asset

    def verify(self, *, correlation_id: str) -> AssetVerified:
        if self.state != AssetState.REGISTERED:
            raise CustodyError(
                f"can only verify a REGISTERED asset (state={self.state.value})"
            )
        evt = AssetVerified(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> AssetSuspended:
        if self.state not in (AssetState.REGISTERED, AssetState.VERIFIED):
            raise CustodyError("asset cannot be suspended from its current state")
        evt = AssetSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> AssetReactivated:
        if self.state != AssetState.SUSPENDED:
            raise CustodyError("asset is not suspended")
        evt = AssetReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CustodyError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AssetRegistered(self, e: AssetRegistered) -> None:
        self.state = AssetState.REGISTERED
        self.isin = e.isin
        self.name = e.name
        self.asset_class = e.asset_class
        self.currency = e.currency
        self.country = e.country

    def _apply_AssetVerified(self, e: AssetVerified) -> None:
        self.state = AssetState.VERIFIED

    def _apply_AssetSuspended(self, e: AssetSuspended) -> None:
        self.state = AssetState.SUSPENDED

    def _apply_AssetReactivated(self, e: AssetReactivated) -> None:
        self.state = AssetState.VERIFIED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "assetId": self.aggregate_id,
            "state": self.state.value,
            "isin": self.isin,
            "name": self.name,
            "assetClass": self.asset_class,
            "currency": self.currency,
            "country": self.country,
            "version": self.version,
        }


# --------------------------------------------------------------------------- CustodyAccount


@dataclass
class CustodyAccount:
    aggregate_id: str
    state: AccountState = AccountState.OPENED
    owner: str = ""
    custodian_bic: str = ""
    base_currency: str = ""
    holdings: Dict[str, Decimal] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        owner: str,
        custodian_bic: str,
        base_currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CustodyAccount, AccountOpened]":
        if not owner:
            raise CustodyError("account owner is required")
        bic = (custodian_bic or "").upper()
        if len(bic) not in (8, 11) or not bic.isalnum():
            raise CustodyError("custodian_bic must be a valid 8 or 11 character BIC")
        from money import CURRENCY_MINOR_UNITS

        bc = (base_currency or "").upper()
        if bc not in CURRENCY_MINOR_UNITS:
            raise CustodyError(f"unsupported base currency {base_currency!r}")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AccountOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            owner=owner,
            custodian_bic=bic,
            base_currency=bc,
        )
        acct = cls(aggregate_id=agg_id)
        acct.apply(evt)
        return acct, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "CustodyAccount":
        acct = cls(aggregate_id=aggregate_id)
        for e in events:
            acct.apply(e)
        return acct

    def activate(self, *, correlation_id: str) -> AccountActivated:
        if self.state != AccountState.OPENED:
            raise CustodyError(
                f"can only activate an OPENED account (state={self.state.value})"
            )
        evt = AccountActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def credit_holding(
        self,
        *,
        isin: str,
        quantity: "str | Decimal",
        settlement_reference: str = "",
        correlation_id: str,
    ) -> HoldingCredited:
        """Record a settled inbound receipt (safe — increases the position)."""
        if self.state != AccountState.ACTIVE:
            raise CustodyError("can only credit holdings on an ACTIVE account")
        try:
            norm_isin = validate_isin(isin)
            qty = parse_quantity(quantity)
        except IsinError as exc:
            raise CustodyError(str(exc)) from exc
        evt = HoldingCredited(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            isin=norm_isin,
            quantity=str(qty),
            settlement_reference=settlement_reference,
        )
        self.apply(evt)
        return evt

    def propose_debit(
        self,
        *,
        isin: str,
        quantity: "str | Decimal",
        runbook_id: str,
        correlation_id: str,
    ) -> HoldingDebitProposed:
        """PROPOSE delivering assets OUT. Never reduces the position here."""
        if self.state != AccountState.ACTIVE:
            raise CustodyError("can only propose a debit on an ACTIVE account")
        try:
            norm_isin = validate_isin(isin)
            qty = parse_quantity(quantity)
        except IsinError as exc:
            raise CustodyError(str(exc)) from exc
        held = self.holdings.get(norm_isin, Decimal(0))
        if qty > held:
            raise CustodyError(
                f"insufficient position for {norm_isin}: holding {held}, requested {qty}"
            )
        evt = HoldingDebitProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            isin=norm_isin,
            quantity=str(qty),
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> AccountSuspended:
        if self.state != AccountState.ACTIVE:
            raise CustodyError("account is not active")
        evt = AccountSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> AccountReactivated:
        if self.state != AccountState.SUSPENDED:
            raise CustodyError("account is not suspended")
        evt = AccountReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> AccountClosed:
        if self.state in (AccountState.CLOSED,):
            raise CustodyError("account already closed")
        if any(q != 0 for q in self.holdings.values()):
            raise CustodyError("cannot close an account that still holds positions")
        evt = AccountClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CustodyError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AccountOpened(self, e: AccountOpened) -> None:
        self.state = AccountState.OPENED
        self.owner = e.owner
        self.custodian_bic = e.custodian_bic
        self.base_currency = e.base_currency

    def _apply_AccountActivated(self, e: AccountActivated) -> None:
        self.state = AccountState.ACTIVE

    def _apply_HoldingCredited(self, e: HoldingCredited) -> None:
        self.holdings[e.isin] = self.holdings.get(e.isin, Decimal(0)) + Decimal(
            e.quantity
        )

    def _apply_HoldingDebitProposed(self, e: HoldingDebitProposed) -> None:
        # Proposal only — the position is unchanged until a gated runbook settles it.
        pass

    def _apply_AccountSuspended(self, e: AccountSuspended) -> None:
        self.state = AccountState.SUSPENDED

    def _apply_AccountReactivated(self, e: AccountReactivated) -> None:
        self.state = AccountState.ACTIVE

    def _apply_AccountClosed(self, e: AccountClosed) -> None:
        self.state = AccountState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "accountId": self.aggregate_id,
            "state": self.state.value,
            "owner": self.owner,
            "custodianBic": self.custodian_bic,
            "baseCurrency": self.base_currency,
            "holdings": {i: str(q) for i, q in self.holdings.items()},
            "version": self.version,
        }


# --------------------------------------------------------------------------- SettlementInstruction


@dataclass
class SettlementInstruction:
    aggregate_id: str
    state: InstructionState = InstructionState.CREATED
    account_id: str = ""
    isin: str = ""
    quantity: Optional[Decimal] = None
    direction: Direction = Direction.RECEIVE
    settlement_type: SettlementType = SettlementType.FOP
    cash_amount: Optional[Money] = None
    counterparty: str = ""
    trade_date: Optional[date] = None
    settlement_date: Optional[date] = None
    external_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        account_id: str,
        isin: str,
        quantity: "str | Decimal",
        direction: str,
        settlement_type: str,
        trade_date: date,
        cash_amount: Optional[Money] = None,
        counterparty: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[SettlementInstruction, InstructionCreated]":
        if not account_id:
            raise CustodyError("account_id is required")
        try:
            norm_isin = validate_isin(isin)
            qty = parse_quantity(quantity)
        except IsinError as exc:
            raise CustodyError(str(exc)) from exc
        try:
            dir_enum = Direction(direction)
            st_enum = SettlementType(settlement_type)
        except ValueError as exc:
            raise CustodyError(str(exc)) from exc
        if st_enum == SettlementType.DVP:
            if not isinstance(cash_amount, Money) or not cash_amount.is_positive:
                raise CustodyError("DvP settlement requires a positive cash amount")
        elif cash_amount is not None:
            raise CustodyError("FoP settlement must not carry a cash amount")
        agg_id = aggregate_id or str(uuid.uuid4())
        sd = settlement_date(trade_date)
        evt = InstructionCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            account_id=account_id,
            isin=norm_isin,
            quantity=str(qty),
            direction=dir_enum.value,
            settlement_type=st_enum.value,
            cash_amount=cash_amount.to_dict() if cash_amount else None,
            counterparty=counterparty,
            trade_date=trade_date.isoformat(),
            settlement_date=sd.isoformat(),
        )
        inst = cls(aggregate_id=agg_id)
        inst.apply(evt)
        return inst, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "SettlementInstruction":
        inst = cls(aggregate_id=aggregate_id)
        for e in events:
            inst.apply(e)
        return inst

    def match(
        self, *, external_reference: str = "", correlation_id: str
    ) -> InstructionMatched:
        if self.state != InstructionState.CREATED:
            raise CustodyError(
                f"can only match a CREATED instruction (state={self.state.value})"
            )
        evt = InstructionMatched(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            external_reference=external_reference,
        )
        self.apply(evt)
        return evt

    def propose_settlement(
        self, *, runbook_id: str, correlation_id: str
    ) -> InstructionSettlementProposed:
        """Matched instruction -> PROPOSE settlement. Never settles here."""
        if self.state != InstructionState.MATCHED:
            raise CustodyError(
                "settlement can only be proposed for a MATCHED instruction"
            )
        evt = InstructionSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            isin=self.isin,
            quantity=str(self.quantity),
            cash_amount=self.cash_amount.to_dict() if self.cash_amount else None,
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> InstructionCancelled:
        if self.state not in (InstructionState.CREATED, InstructionState.MATCHED):
            raise CustodyError("can only cancel before settlement is proposed")
        evt = InstructionCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reject(self, *, reason: str, correlation_id: str) -> InstructionRejected:
        if self.state not in (InstructionState.CREATED, InstructionState.MATCHED):
            raise CustodyError("can only reject before settlement is proposed")
        evt = InstructionRejected(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CustodyError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_InstructionCreated(self, e: InstructionCreated) -> None:
        self.state = InstructionState.CREATED
        self.account_id = e.account_id
        self.isin = e.isin
        self.quantity = Decimal(e.quantity)
        self.direction = Direction(e.direction)
        self.settlement_type = SettlementType(e.settlement_type)
        self.cash_amount = Money.from_dict(e.cash_amount) if e.cash_amount else None
        self.counterparty = e.counterparty
        self.trade_date = date.fromisoformat(e.trade_date)
        self.settlement_date = date.fromisoformat(e.settlement_date)

    def _apply_InstructionMatched(self, e: InstructionMatched) -> None:
        self.state = InstructionState.MATCHED
        self.external_reference = e.external_reference

    def _apply_InstructionSettlementProposed(
        self, e: InstructionSettlementProposed
    ) -> None:
        self.state = InstructionState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_InstructionCancelled(self, e: InstructionCancelled) -> None:
        self.state = InstructionState.CANCELLED

    def _apply_InstructionRejected(self, e: InstructionRejected) -> None:
        self.state = InstructionState.REJECTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "instructionId": self.aggregate_id,
            "state": self.state.value,
            "accountId": self.account_id,
            "isin": self.isin,
            "quantity": str(self.quantity) if self.quantity is not None else None,
            "direction": self.direction.value,
            "settlementType": self.settlement_type.value,
            "cashAmount": self.cash_amount.to_dict() if self.cash_amount else None,
            "counterparty": self.counterparty,
            "tradeDate": self.trade_date.isoformat() if self.trade_date else None,
            "settlementDate": (
                self.settlement_date.isoformat() if self.settlement_date else None
            ),
            "externalReference": self.external_reference,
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
