"""KoreCollateral domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``CollateralAgreement`` — a CSA-style credit support annex between two
    parties. Lifecycle: DRAFT -> ACTIVE -> TERMINATED. Carries a threshold and
    Minimum Transfer Amount (exact ``Money``) and a per-asset-class haircut
    schedule. Terms may be amended while DRAFT or ACTIVE.

  * ``CollateralPosition`` — the exposure vs. posted-collateral position under an
    agreement. Lifecycle: OPEN -> CLOSED. Pledged assets are valued post-haircut
    (``haircut.apply_haircut``); exposure updates and pledges recompute the net.
    A margin call is PROPOSED (gated) using the real CSA calculation — the actual
    collateral movement is never executed here.

  * ``MarginCall`` — a margin call lifecycle: ISSUED -> AGREED ->
    SETTLEMENT_PROPOSED (gated, terminal here), with DISPUTED / CANCELLED
    reachable before proposal. Settlement of the call is never executed here.

Money is exact ``Money``; haircuts/ratios are exact ``Decimal``. Invalid
transitions RAISE (``CollateralError``). Nothing executes collateral movement.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from haircut import HaircutError, apply_haircut, margin_status, parse_haircut
from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "CollateralError",
    "AgreementState",
    "PositionState",
    "CallState",
    "CallDirection",
    "DomainEvent",
    "AgreementDrafted",
    "AgreementActivated",
    "HaircutSet",
    "AgreementTermsAmended",
    "AgreementTerminated",
    "PositionOpened",
    "AssetPledged",
    "ExposureUpdated",
    "MarginCallProposed",
    "PositionClosed",
    "MarginCallIssued",
    "MarginCallAgreed",
    "MarginCallSettlementProposed",
    "MarginCallDisputed",
    "MarginCallCancelled",
    "CollateralAgreement",
    "CollateralPosition",
    "MarginCall",
]

SOURCE = "korecollateral"

_ASSET_CLASSES = {"cash", "govt_bond", "corp_bond", "equity", "money_market", "gold"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CollateralError(Exception):
    """Raised on any invalid collateral transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class AgreementState(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    TERMINATED = "terminated"


class PositionState(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


class CallState(str, enum.Enum):
    ISSUED = "issued"
    AGREED = "agreed"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # gated, terminal here
    DISPUTED = "disputed"
    CANCELLED = "cancelled"


class CallDirection(str, enum.Enum):
    DELIVER = "deliver"  # taker calls giver to deliver collateral in
    RETURN = "return"  # excess collateral returned to giver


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
        return f"korenet.collateral.{snake}.v1"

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


# -- CollateralAgreement events


@dataclass(frozen=True)
class AgreementDrafted(DomainEvent):
    party_a: str = ""
    party_b: str = ""
    base_currency: str = ""
    threshold: Dict[str, Any] = field(default_factory=dict)
    mta: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgreementActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class HaircutSet(DomainEvent):
    asset_class: str = ""
    haircut: str = "0"


@dataclass(frozen=True)
class AgreementTermsAmended(DomainEvent):
    threshold: Dict[str, Any] = field(default_factory=dict)
    mta: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgreementTerminated(DomainEvent):
    reason: str = ""


# -- CollateralPosition events


@dataclass(frozen=True)
class PositionOpened(DomainEvent):
    agreement_id: str = ""
    base_currency: str = ""
    exposure: Dict[str, Any] = field(default_factory=dict)
    threshold: Dict[str, Any] = field(default_factory=dict)
    mta: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssetPledged(DomainEvent):
    asset_class: str = ""
    market_value: Dict[str, Any] = field(default_factory=dict)
    haircut: str = "0"
    collateral_value: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExposureUpdated(DomainEvent):
    exposure: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MarginCallProposed(DomainEvent):
    runbook_id: str = ""
    call_amount: Dict[str, Any] = field(default_factory=dict)
    shortfall: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PositionClosed(DomainEvent):
    reason: str = ""


# -- MarginCall events


@dataclass(frozen=True)
class MarginCallIssued(DomainEvent):
    agreement_id: str = ""
    position_id: str = ""
    direction: str = ""
    call_amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MarginCallAgreed(DomainEvent):
    pass


@dataclass(frozen=True)
class MarginCallSettlementProposed(DomainEvent):
    runbook_id: str = ""
    call_amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MarginCallDisputed(DomainEvent):
    reason: str = ""
    disputed_amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MarginCallCancelled(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- CollateralAgreement


@dataclass
class CollateralAgreement:
    aggregate_id: str
    state: AgreementState = AgreementState.DRAFT
    party_a: str = ""
    party_b: str = ""
    base_currency: str = ""
    threshold: Optional[Money] = None
    mta: Optional[Money] = None
    haircuts: Dict[str, Decimal] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def draft(
        cls,
        *,
        party_a: str,
        party_b: str,
        base_currency: str,
        threshold: Money,
        mta: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CollateralAgreement, AgreementDrafted]":
        if not party_a or not party_b or party_a == party_b:
            raise CollateralError("two distinct parties are required")
        bc = (base_currency or "").upper()
        if bc not in CURRENCY_MINOR_UNITS:
            raise CollateralError(f"unsupported base currency {base_currency!r}")
        _require_money(threshold, bc, "threshold", allow_zero=True)
        _require_money(mta, bc, "mta", allow_zero=True)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AgreementDrafted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            party_a=party_a,
            party_b=party_b,
            base_currency=bc,
            threshold=threshold.to_dict(),
            mta=mta.to_dict(),
        )
        agr = cls(aggregate_id=agg_id)
        agr.apply(evt)
        return agr, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "CollateralAgreement":
        agr = cls(aggregate_id=aggregate_id)
        for e in events:
            agr.apply(e)
        return agr

    def activate(self, *, correlation_id: str) -> AgreementActivated:
        if self.state != AgreementState.DRAFT:
            raise CollateralError(
                f"can only activate a DRAFT agreement (state={self.state.value})"
            )
        evt = AgreementActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def set_haircut(
        self, *, asset_class: str, haircut: "str | Decimal", correlation_id: str
    ) -> HaircutSet:
        if self.state not in (AgreementState.DRAFT, AgreementState.ACTIVE):
            raise CollateralError("cannot set a haircut on a terminated agreement")
        ac = (asset_class or "").lower()
        if ac not in _ASSET_CLASSES:
            raise CollateralError(
                f"unsupported asset_class {asset_class!r} "
                f"(one of {', '.join(sorted(_ASSET_CLASSES))})"
            )
        try:
            h = parse_haircut(haircut)
        except HaircutError as exc:
            raise CollateralError(str(exc)) from exc
        evt = HaircutSet(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            asset_class=ac,
            haircut=str(h),
        )
        self.apply(evt)
        return evt

    def amend_terms(
        self, *, threshold: Money, mta: Money, correlation_id: str
    ) -> AgreementTermsAmended:
        if self.state != AgreementState.ACTIVE:
            raise CollateralError("terms can only be amended on an ACTIVE agreement")
        _require_money(threshold, self.base_currency, "threshold", allow_zero=True)
        _require_money(mta, self.base_currency, "mta", allow_zero=True)
        evt = AgreementTermsAmended(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            threshold=threshold.to_dict(),
            mta=mta.to_dict(),
        )
        self.apply(evt)
        return evt

    def terminate(self, *, reason: str, correlation_id: str) -> AgreementTerminated:
        if self.state == AgreementState.TERMINATED:
            raise CollateralError("agreement already terminated")
        evt = AgreementTerminated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def haircut_for(self, asset_class: str) -> Decimal:
        ac = (asset_class or "").lower()
        if ac not in self.haircuts:
            raise CollateralError(
                f"no haircut configured for asset_class {asset_class!r}"
            )
        return self.haircuts[ac]

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollateralError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AgreementDrafted(self, e: AgreementDrafted) -> None:
        self.state = AgreementState.DRAFT
        self.party_a = e.party_a
        self.party_b = e.party_b
        self.base_currency = e.base_currency
        self.threshold = Money.from_dict(e.threshold)
        self.mta = Money.from_dict(e.mta)

    def _apply_AgreementActivated(self, e: AgreementActivated) -> None:
        self.state = AgreementState.ACTIVE

    def _apply_HaircutSet(self, e: HaircutSet) -> None:
        self.haircuts[e.asset_class] = Decimal(e.haircut)

    def _apply_AgreementTermsAmended(self, e: AgreementTermsAmended) -> None:
        self.threshold = Money.from_dict(e.threshold)
        self.mta = Money.from_dict(e.mta)

    def _apply_AgreementTerminated(self, e: AgreementTerminated) -> None:
        self.state = AgreementState.TERMINATED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "agreementId": self.aggregate_id,
            "state": self.state.value,
            "partyA": self.party_a,
            "partyB": self.party_b,
            "baseCurrency": self.base_currency,
            "threshold": self.threshold.to_dict() if self.threshold else None,
            "mta": self.mta.to_dict() if self.mta else None,
            "haircuts": {a: str(h) for a, h in self.haircuts.items()},
            "version": self.version,
        }


# --------------------------------------------------------------------------- CollateralPosition


@dataclass
class CollateralPosition:
    aggregate_id: str
    state: PositionState = PositionState.OPEN
    agreement_id: str = ""
    base_currency: str = ""
    exposure: Optional[Money] = None
    threshold: Optional[Money] = None
    mta: Optional[Money] = None
    posted_collateral: Optional[Money] = None
    pledges: Tuple[Dict[str, Any], ...] = ()
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        agreement_id: str,
        base_currency: str,
        exposure: Money,
        threshold: Money,
        mta: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CollateralPosition, PositionOpened]":
        if not agreement_id:
            raise CollateralError("agreement_id is required")
        bc = (base_currency or "").upper()
        if bc not in CURRENCY_MINOR_UNITS:
            raise CollateralError(f"unsupported base currency {base_currency!r}")
        _require_money(exposure, bc, "exposure", allow_zero=True)
        _require_money(threshold, bc, "threshold", allow_zero=True)
        _require_money(mta, bc, "mta", allow_zero=True)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PositionOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            agreement_id=agreement_id,
            base_currency=bc,
            exposure=exposure.to_dict(),
            threshold=threshold.to_dict(),
            mta=mta.to_dict(),
        )
        pos = cls(aggregate_id=agg_id)
        pos.apply(evt)
        return pos, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "CollateralPosition":
        pos = cls(aggregate_id=aggregate_id)
        for e in events:
            pos.apply(e)
        return pos

    def pledge(
        self,
        *,
        asset_class: str,
        market_value: Money,
        haircut: "str | Decimal",
        correlation_id: str,
    ) -> AssetPledged:
        if self.state != PositionState.OPEN:
            raise CollateralError("cannot pledge to a closed position")
        ac = (asset_class or "").lower()
        if ac not in _ASSET_CLASSES:
            raise CollateralError(f"unsupported asset_class {asset_class!r}")
        _require_money(market_value, self.base_currency, "market_value")
        try:
            collateral_value = apply_haircut(market_value, haircut)
            h = parse_haircut(haircut)
        except HaircutError as exc:
            raise CollateralError(str(exc)) from exc
        evt = AssetPledged(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            asset_class=ac,
            market_value=market_value.to_dict(),
            haircut=str(h),
            collateral_value=collateral_value.to_dict(),
        )
        self.apply(evt)
        return evt

    def update_exposure(
        self, *, exposure: Money, correlation_id: str
    ) -> ExposureUpdated:
        if self.state != PositionState.OPEN:
            raise CollateralError("cannot update exposure on a closed position")
        _require_money(exposure, self.base_currency, "exposure", allow_zero=True)
        evt = ExposureUpdated(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            exposure=exposure.to_dict(),
        )
        self.apply(evt)
        return evt

    def margin(self) -> Dict[str, Any]:
        """Live CSA margin status for the current exposure and posted collateral."""
        return margin_status(
            exposure=self.exposure,
            posted_collateral=self.posted_collateral,
            threshold=self.threshold,
            mta=self.mta,
        )

    def propose_margin_call(
        self, *, runbook_id: str, correlation_id: str
    ) -> MarginCallProposed:
        """PROPOSE a margin call when the CSA calc requires one. Never moves collateral."""
        if self.state != PositionState.OPEN:
            raise CollateralError("cannot propose a margin call on a closed position")
        status = self.margin()
        if not status["callRequired"]:
            raise CollateralError(
                "no margin call required (position is covered / below MTA)"
            )
        evt = MarginCallProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            call_amount=status["callAmount"],
            shortfall=status["shortfall"],
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> PositionClosed:
        if self.state != PositionState.OPEN:
            raise CollateralError("position already closed")
        evt = PositionClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollateralError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PositionOpened(self, e: PositionOpened) -> None:
        self.state = PositionState.OPEN
        self.agreement_id = e.agreement_id
        self.base_currency = e.base_currency
        self.exposure = Money.from_dict(e.exposure)
        self.threshold = Money.from_dict(e.threshold)
        self.mta = Money.from_dict(e.mta)
        self.posted_collateral = Money.zero(e.base_currency)

    def _apply_AssetPledged(self, e: AssetPledged) -> None:
        cv = Money.from_dict(e.collateral_value)
        self.posted_collateral = self.posted_collateral + cv
        self.pledges = self.pledges + (
            {
                "assetClass": e.asset_class,
                "marketValue": e.market_value,
                "haircut": e.haircut,
                "collateralValue": e.collateral_value,
            },
        )

    def _apply_ExposureUpdated(self, e: ExposureUpdated) -> None:
        self.exposure = Money.from_dict(e.exposure)

    def _apply_MarginCallProposed(self, e: MarginCallProposed) -> None:
        # Proposal only — collateral is unchanged until a gated runbook settles it.
        self.runbook_id = e.runbook_id

    def _apply_PositionClosed(self, e: PositionClosed) -> None:
        self.state = PositionState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        snap = {
            "positionId": self.aggregate_id,
            "state": self.state.value,
            "agreementId": self.agreement_id,
            "baseCurrency": self.base_currency,
            "exposure": self.exposure.to_dict() if self.exposure else None,
            "threshold": self.threshold.to_dict() if self.threshold else None,
            "mta": self.mta.to_dict() if self.mta else None,
            "postedCollateral": (
                self.posted_collateral.to_dict() if self.posted_collateral else None
            ),
            "pledges": list(self.pledges),
            "version": self.version,
        }
        if self.state == PositionState.OPEN and self.exposure is not None:
            snap["margin"] = self.margin()
        return snap


# --------------------------------------------------------------------------- MarginCall


@dataclass
class MarginCall:
    aggregate_id: str
    state: CallState = CallState.ISSUED
    agreement_id: str = ""
    position_id: str = ""
    direction: CallDirection = CallDirection.DELIVER
    call_amount: Optional[Money] = None
    disputed_amount: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def issue(
        cls,
        *,
        agreement_id: str,
        position_id: str,
        direction: str,
        call_amount: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[MarginCall, MarginCallIssued]":
        if not agreement_id or not position_id:
            raise CollateralError("agreement_id and position_id are required")
        if not isinstance(call_amount, Money) or not call_amount.is_positive:
            raise CollateralError("call_amount must be a positive Money")
        try:
            dir_enum = CallDirection(direction)
        except ValueError as exc:
            raise CollateralError(
                f"invalid direction {direction!r} (deliver|return)"
            ) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = MarginCallIssued(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            agreement_id=agreement_id,
            position_id=position_id,
            direction=dir_enum.value,
            call_amount=call_amount.to_dict(),
        )
        call = cls(aggregate_id=agg_id)
        call.apply(evt)
        return call, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "MarginCall":
        call = cls(aggregate_id=aggregate_id)
        for e in events:
            call.apply(e)
        return call

    def agree(self, *, correlation_id: str) -> MarginCallAgreed:
        if self.state != CallState.ISSUED:
            raise CollateralError(
                f"can only agree an ISSUED call (state={self.state.value})"
            )
        evt = MarginCallAgreed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def propose_settlement(
        self, *, runbook_id: str, correlation_id: str
    ) -> MarginCallSettlementProposed:
        """Agreed call -> PROPOSE settlement. Never moves collateral here."""
        if self.state != CallState.AGREED:
            raise CollateralError("settlement can only be proposed for an AGREED call")
        evt = MarginCallSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            call_amount=self.call_amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def dispute(
        self, *, reason: str, disputed_amount: Money, correlation_id: str
    ) -> MarginCallDisputed:
        if self.state != CallState.ISSUED:
            raise CollateralError("only an ISSUED call can be disputed")
        if (
            not isinstance(disputed_amount, Money)
            or disputed_amount.currency != self.call_amount.currency
        ):
            raise CollateralError("disputed_amount must be Money in the call currency")
        evt = MarginCallDisputed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason=reason,
            disputed_amount=disputed_amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> MarginCallCancelled:
        if self.state in (CallState.SETTLEMENT_PROPOSED, CallState.CANCELLED):
            raise CollateralError("call cannot be cancelled from its current state")
        evt = MarginCallCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollateralError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_MarginCallIssued(self, e: MarginCallIssued) -> None:
        self.state = CallState.ISSUED
        self.agreement_id = e.agreement_id
        self.position_id = e.position_id
        self.direction = CallDirection(e.direction)
        self.call_amount = Money.from_dict(e.call_amount)

    def _apply_MarginCallAgreed(self, e: MarginCallAgreed) -> None:
        self.state = CallState.AGREED

    def _apply_MarginCallSettlementProposed(
        self, e: MarginCallSettlementProposed
    ) -> None:
        self.state = CallState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_MarginCallDisputed(self, e: MarginCallDisputed) -> None:
        self.state = CallState.DISPUTED
        self.disputed_amount = Money.from_dict(e.disputed_amount)

    def _apply_MarginCallCancelled(self, e: MarginCallCancelled) -> None:
        self.state = CallState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "marginCallId": self.aggregate_id,
            "state": self.state.value,
            "agreementId": self.agreement_id,
            "positionId": self.position_id,
            "direction": self.direction.value,
            "callAmount": self.call_amount.to_dict() if self.call_amount else None,
            "disputedAmount": (
                self.disputed_amount.to_dict() if self.disputed_amount else None
            ),
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _require_money(
    m: Money, currency: str, label: str, *, allow_zero: bool = False
) -> None:
    if not isinstance(m, Money):
        raise CollateralError(f"{label} must be Money")
    if m.currency != currency:
        raise CollateralError(f"{label} currency {m.currency} != {currency}")
    if m.is_negative:
        raise CollateralError(f"{label} must be non-negative")
    if not allow_zero and m.is_zero:
        raise CollateralError(f"{label} must be positive")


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
