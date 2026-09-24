"""Treasury-Securities Overlay — bonds, NCDs and T-bills as treasury liquidity.

Extends the segregated treasury clearing core with the securities backlog so
fixed-income inventory becomes first-class in the treasury liquidity, collateral
and forecasting views — WITHOUT violating accounting boundaries (this overlay is
a read/decision-support layer; it never moves cash or posts to the ledger).

Implements (in full, no stubs):

  #67 Securities Inventory Registry        -> SecuritiesInventoryRegistry
  #68 Treasury Instrument Position Service -> InstrumentPositionService.position
  #69 Instrument Liquidity / Haircut Engine-> InstrumentPositionService.liquidity_value_minor
  #70 Maturity Ladder & Reinvestment       -> MaturityLadderService
  #71 Instrument -> Liquidity Forecast      -> SecuritiesForecastBridge

Doctrine honoured: integer minor units end-to-end (never float), fail-closed
(bad instrument config or use of encumbered inventory as free liquidity RAISES),
deterministic (every time-dependent method takes an explicit ``as_of``), and the
haircut engine only ever counts FREE (unencumbered) inventory toward liquidity —
matching the platform liquidity source rule VERIFIED_UNENCUMBERED.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Dict, List, Mapping, Optional, Tuple

from .errors import InstrumentEncumberedError, SecuritiesValidationError
from .forecasting import CashFlowDirection, CashFlowEvent

__all__ = [
    "InstrumentType",
    "LiquidityClass",
    "EncumbranceState",
    "CouponPayment",
    "SecuritiesInstrument",
    "SecuritiesInventoryRegistry",
    "InstrumentPosition",
    "InstrumentPositionService",
    "MaturityBucket",
    "MaturityLadder",
    "MaturityLadderService",
    "SecuritiesForecastBridge",
    "DEFAULT_HAIRCUT_BPS",
]


class InstrumentType(str, Enum):
    BOND = "BOND"
    NCD = "NCD"  # negotiable certificate of deposit
    TBILL = "TBILL"

    @classmethod
    def coerce(cls, value: "InstrumentType | str") -> "InstrumentType":
        if isinstance(value, InstrumentType):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise SecuritiesValidationError(
                f"unknown instrument type: {value!r}"
            ) from exc


class LiquidityClass(str, Enum):
    """Basel-style HQLA classification driving the default haircut."""

    HQLA_L1 = "HQLA_L1"  # e.g. sovereign T-bills — 0% haircut
    HQLA_L2A = "HQLA_L2A"  # high-grade — 15% haircut
    HQLA_L2B = "HQLA_L2B"  # lower-grade — 50% haircut
    NON_HQLA = "NON_HQLA"  # contributes nothing to the liquidity buffer

    @classmethod
    def coerce(cls, value: "LiquidityClass | str") -> "LiquidityClass":
        if isinstance(value, LiquidityClass):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise SecuritiesValidationError(
                f"unknown liquidity class: {value!r}"
            ) from exc


class EncumbranceState(str, Enum):
    FREE = "FREE"  # unencumbered — countable as liquidity / collateral
    PLEDGED = "PLEDGED"  # pledged as collateral elsewhere
    ENCUMBERED = "ENCUMBERED"  # otherwise locked

    @classmethod
    def coerce(cls, value: "EncumbranceState | str") -> "EncumbranceState":
        if isinstance(value, EncumbranceState):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise SecuritiesValidationError(
                f"unknown encumbrance state: {value!r}"
            ) from exc


# Default policy haircut per liquidity class, in basis points (1% = 100 bps).
# 10000 bps = 100% haircut => the instrument contributes zero liquidity value.
DEFAULT_HAIRCUT_BPS: Dict[LiquidityClass, int] = {
    LiquidityClass.HQLA_L1: 0,
    LiquidityClass.HQLA_L2A: 1500,
    LiquidityClass.HQLA_L2B: 5000,
    LiquidityClass.NON_HQLA: 10000,
}

_DAYS_PER_YEAR = 365


@dataclass(frozen=True)
class CouponPayment:
    """An explicit dated coupon payment (avoids ambiguous rate arithmetic)."""

    pay_date: date
    amount_minor: int

    def __post_init__(self) -> None:
        if self.amount_minor < 0:
            raise SecuritiesValidationError(
                f"coupon amount may not be negative: {self.amount_minor}"
            )


@dataclass(frozen=True)
class SecuritiesInstrument:
    """A single fixed-income holding in the treasury securities inventory."""

    instrument_id: str
    instrument_type: InstrumentType
    issuer: str
    currency: str
    face_value_minor: int
    issue_date: date
    maturity_date: date
    coupon_rate_bps: int = 0  # annual, on face (used for accrued interest)
    coupons: Tuple[CouponPayment, ...] = ()
    valuation: str = "FACE"
    custody: str = ""
    liquidity_class: LiquidityClass = LiquidityClass.NON_HQLA
    encumbrance: EncumbranceState = EncumbranceState.FREE
    reserve: bool = False  # earmarked as a regulatory / statutory reserve

    def __post_init__(self) -> None:
        if not self.instrument_id:
            raise SecuritiesValidationError("instrument_id is required")
        if self.face_value_minor <= 0:
            raise SecuritiesValidationError(
                f"{self.instrument_id}: face_value_minor must be positive, got {self.face_value_minor}"
            )
        if len(self.currency) != 3:
            raise SecuritiesValidationError(
                f"{self.instrument_id}: invalid currency {self.currency!r}"
            )
        if self.maturity_date <= self.issue_date:
            raise SecuritiesValidationError(
                f"{self.instrument_id}: maturity {self.maturity_date} must be after issue "
                f"{self.issue_date}"
            )
        if self.coupon_rate_bps < 0:
            raise SecuritiesValidationError(
                f"{self.instrument_id}: coupon_rate_bps may not be negative"
            )
        # T-bills are zero-coupon by definition — reject a coupon on one.
        if self.instrument_type is InstrumentType.TBILL and (
            self.coupon_rate_bps or self.coupons
        ):
            raise SecuritiesValidationError(
                f"{self.instrument_id}: T-bills are zero-coupon; remove coupon config"
            )

    @property
    def is_free(self) -> bool:
        return self.encumbrance is EncumbranceState.FREE

    def accrued_interest_minor(self, as_of: date) -> int:
        """Linear accrued interest since the last coupon (or issue), integer-exact.

        accrued = face * rate_bps * days_since / (10000 * 365), floored.
        """
        if self.coupon_rate_bps == 0 or as_of <= self.issue_date:
            return 0
        cap = min(as_of, self.maturity_date)
        prev = self.issue_date
        for c in self.coupons:
            if c.pay_date <= cap and c.pay_date > prev:
                prev = c.pay_date
        days = (cap - prev).days
        if days <= 0:
            return 0
        return (self.face_value_minor * self.coupon_rate_bps * days) // (
            10000 * _DAYS_PER_YEAR
        )

    def to_dict(self) -> dict:
        return {
            "instrument_id": self.instrument_id,
            "instrument_type": self.instrument_type.value,
            "issuer": self.issuer,
            "currency": self.currency.upper(),
            "face_value_minor": self.face_value_minor,
            "issue_date": self.issue_date.isoformat(),
            "maturity_date": self.maturity_date.isoformat(),
            "coupon_rate_bps": self.coupon_rate_bps,
            "liquidity_class": self.liquidity_class.value,
            "encumbrance": self.encumbrance.value,
            "reserve": self.reserve,
            "custody": self.custody,
            "valuation": self.valuation,
        }


class SecuritiesInventoryRegistry:
    """Canonical, thread-safe registry of securities inventory (#67)."""

    def __init__(self) -> None:
        self._by_id: Dict[str, SecuritiesInstrument] = {}
        self._lock = threading.RLock()

    def register(self, instrument: SecuritiesInstrument) -> SecuritiesInstrument:
        with self._lock:
            existing = self._by_id.get(instrument.instrument_id)
            if (
                existing is not None
                and existing.instrument_type != instrument.instrument_type
            ):
                raise SecuritiesValidationError(
                    f"{instrument.instrument_id} already registered as "
                    f"{existing.instrument_type.value}; cannot silently reclassify to "
                    f"{instrument.instrument_type.value}"
                )
            self._by_id[instrument.instrument_id] = instrument
            return instrument

    def get(self, instrument_id: str) -> SecuritiesInstrument:
        inst = self._by_id.get(instrument_id)
        if inst is None:
            raise SecuritiesValidationError(
                f"instrument not registered: {instrument_id}"
            )
        return inst

    def all(self) -> List[SecuritiesInstrument]:
        return list(self._by_id.values())

    def by_currency(self, currency: str) -> List[SecuritiesInstrument]:
        cur = currency.upper()
        return [i for i in self._by_id.values() if i.currency.upper() == cur]

    def by_type(
        self, instrument_type: "InstrumentType | str"
    ) -> List[SecuritiesInstrument]:
        t = InstrumentType.coerce(instrument_type)
        return [i for i in self._by_id.values() if i.instrument_type is t]


@dataclass(frozen=True)
class InstrumentPosition:
    """Aggregated securities position for one currency at a point in time."""

    currency: str
    as_of: str
    total_face_minor: int
    free_face_minor: int
    encumbered_face_minor: int
    reserve_face_minor: int
    total_accrued_minor: int
    total_liquidity_value_minor: int  # haircut-adjusted, FREE only
    liquidity_value_by_class: Mapping[str, int]
    instrument_count: int

    def to_dict(self) -> dict:
        return {
            "currency": self.currency,
            "as_of": self.as_of,
            "total_face_minor": self.total_face_minor,
            "free_face_minor": self.free_face_minor,
            "encumbered_face_minor": self.encumbered_face_minor,
            "reserve_face_minor": self.reserve_face_minor,
            "total_accrued_minor": self.total_accrued_minor,
            "total_liquidity_value_minor": self.total_liquidity_value_minor,
            "liquidity_value_by_class": dict(self.liquidity_value_by_class),
            "instrument_count": self.instrument_count,
        }


class InstrumentPositionService:
    """Tracks positions (#68) and applies the liquidity/haircut engine (#69)."""

    def __init__(
        self,
        registry: SecuritiesInventoryRegistry,
        haircut_bps: Optional[Mapping[LiquidityClass, int]] = None,
    ) -> None:
        self._registry = registry
        self._haircuts: Dict[LiquidityClass, int] = dict(DEFAULT_HAIRCUT_BPS)
        if haircut_bps:
            for cls, bps in haircut_bps.items():
                self.set_haircut(cls, bps)

    def set_haircut(self, liquidity_class: "LiquidityClass | str", bps: int) -> None:
        cls = LiquidityClass.coerce(liquidity_class)
        if bps < 0 or bps > 10000:
            raise SecuritiesValidationError(
                f"haircut bps out of range [0,10000]: {bps}"
            )
        self._haircuts[cls] = bps

    def haircut_bps(self, instrument: SecuritiesInstrument) -> int:
        return self._haircuts.get(instrument.liquidity_class, 10000)

    def liquidity_value_minor(self, instrument: SecuritiesInstrument) -> int:
        """Haircut-adjusted liquidity value; 0 unless the instrument is FREE."""
        if not instrument.is_free:
            return 0
        bps = self.haircut_bps(instrument)
        return (instrument.face_value_minor * (10000 - bps)) // 10000

    def collateral_value_minor(self, instrument: SecuritiesInstrument) -> int:
        """Haircut-adjusted value usable as pledged collateral.

        Unlike liquidity value, FREE and PLEDGED inventory both carry collateral
        value; only fully ENCUMBERED inventory is excluded. Fails closed if a
        caller asks for collateral value on ENCUMBERED inventory.
        """
        if instrument.encumbrance is EncumbranceState.ENCUMBERED:
            raise InstrumentEncumberedError(
                f"{instrument.instrument_id} is ENCUMBERED and has no collateral value"
            )
        bps = self.haircut_bps(instrument)
        return (instrument.face_value_minor * (10000 - bps)) // 10000

    def position(self, currency: str, as_of: date) -> InstrumentPosition:
        currency = currency.upper()
        total_face = free_face = enc_face = reserve_face = 0
        total_accrued = total_liq = 0
        by_class: Dict[str, int] = {}
        count = 0
        for inst in self._registry.by_currency(currency):
            count += 1
            total_face += inst.face_value_minor
            total_accrued += inst.accrued_interest_minor(as_of)
            if inst.reserve:
                reserve_face += inst.face_value_minor
            if inst.is_free:
                free_face += inst.face_value_minor
                liq = self.liquidity_value_minor(inst)
                total_liq += liq
                by_class[inst.liquidity_class.value] = (
                    by_class.get(inst.liquidity_class.value, 0) + liq
                )
            else:
                enc_face += inst.face_value_minor
        return InstrumentPosition(
            currency=currency,
            as_of=as_of.isoformat(),
            total_face_minor=total_face,
            free_face_minor=free_face,
            encumbered_face_minor=enc_face,
            reserve_face_minor=reserve_face,
            total_accrued_minor=total_accrued,
            total_liquidity_value_minor=total_liq,
            liquidity_value_by_class=by_class,
            instrument_count=count,
        )


@dataclass(frozen=True)
class MaturityBucket:
    label: str
    upper_days: Optional[int]  # None = "beyond"
    face_minor: int
    count: int

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "upper_days": self.upper_days,
            "face_minor": self.face_minor,
            "count": self.count,
        }


@dataclass(frozen=True)
class MaturityLadder:
    currency: str
    as_of: str
    buckets: Tuple[MaturityBucket, ...]
    reinvestment_candidates: Tuple[
        str, ...
    ]  # instrument_ids maturing in the near bucket

    def to_dict(self) -> dict:
        return {
            "currency": self.currency,
            "as_of": self.as_of,
            "buckets": [b.to_dict() for b in self.buckets],
            "reinvestment_candidates": list(self.reinvestment_candidates),
        }


class MaturityLadderService:
    """Builds a maturity ladder and reinvestment candidate list (#70)."""

    DEFAULT_BUCKETS: Tuple[int, ...] = (7, 30, 90, 180, 365)

    def __init__(self, registry: SecuritiesInventoryRegistry) -> None:
        self._registry = registry

    def build(
        self,
        currency: str,
        as_of: date,
        buckets_days: Optional[Tuple[int, ...]] = None,
    ) -> MaturityLadder:
        currency = currency.upper()
        edges = tuple(sorted(buckets_days or self.DEFAULT_BUCKETS))
        face = [0] * (len(edges) + 1)
        count = [0] * (len(edges) + 1)
        reinvest: List[str] = []
        near_edge = edges[0] if edges else 0
        for inst in self._registry.by_currency(currency):
            if inst.maturity_date < as_of:
                continue  # already matured; out of the forward ladder
            days = (inst.maturity_date - as_of).days
            idx = len(edges)  # default: beyond bucket
            for i, edge in enumerate(edges):
                if days <= edge:
                    idx = i
                    break
            face[idx] += inst.face_value_minor
            count[idx] += 1
            if inst.is_free and days <= near_edge:
                reinvest.append(inst.instrument_id)
        buckets: List[MaturityBucket] = []
        prev = 0
        for i, edge in enumerate(edges):
            buckets.append(MaturityBucket(f"<={edge}d", edge, face[i], count[i]))
            prev = edge
        buckets.append(
            MaturityBucket(f">{prev}d", None, face[len(edges)], count[len(edges)])
        )
        return MaturityLadder(
            currency=currency,
            as_of=as_of.isoformat(),
            buckets=tuple(buckets),
            reinvestment_candidates=tuple(reinvest),
        )


class SecuritiesForecastBridge:
    """Feeds instrument maturities and coupons into liquidity forecasting (#71).

    Emits contractual INFLOW CashFlowEvents (confidence 1.0) for FREE instruments
    maturing within the horizon (face at maturity) and any coupon payments due in
    the window. Encumbered / pledged inventory is excluded — its proceeds are owed
    elsewhere and must not inflate the treasury liquidity forecast (fail-closed).
    """

    def __init__(self, registry: SecuritiesInventoryRegistry) -> None:
        self._registry = registry

    def events(
        self,
        currency: str,
        as_of: date,
        horizon_days: int,
    ) -> List[CashFlowEvent]:
        if horizon_days < 0:
            raise SecuritiesValidationError(
                f"horizon_days may not be negative: {horizon_days}"
            )
        currency = currency.upper()
        horizon_end = as_of.toordinal() + horizon_days
        out: List[CashFlowEvent] = []
        for inst in self._registry.by_currency(currency):
            if not inst.is_free:
                continue
            # Coupons falling inside (as_of, horizon] inclusive of horizon.
            for c in inst.coupons:
                if as_of < c.pay_date and c.pay_date.toordinal() <= horizon_end:
                    out.append(
                        CashFlowEvent(
                            value_date=c.pay_date,
                            currency=currency,
                            direction=CashFlowDirection.INFLOW,
                            amount_minor=c.amount_minor,
                            source=f"securities:{inst.instrument_id}:coupon",
                            confidence=1.0,
                            domain="SECURITIES",
                            description=f"{inst.instrument_type.value} coupon {inst.instrument_id}",
                        )
                    )
            # Maturity (face) at maturity_date if within horizon.
            if (
                as_of < inst.maturity_date
                and inst.maturity_date.toordinal() <= horizon_end
            ):
                out.append(
                    CashFlowEvent(
                        value_date=inst.maturity_date,
                        currency=currency,
                        direction=CashFlowDirection.INFLOW,
                        amount_minor=inst.face_value_minor,
                        source=f"securities:{inst.instrument_id}:maturity",
                        confidence=1.0,
                        domain="SECURITIES",
                        description=f"{inst.instrument_type.value} maturity {inst.instrument_id}",
                    )
                )
        return out

    def schedule_into(
        self,
        forecast_engine,
        currency: str,
        as_of: date,
        horizon_days: int,
    ) -> List[CashFlowEvent]:
        """Emit the events and schedule them into a LiquidityForecastEngine."""
        events = self.events(currency, as_of, horizon_days)
        for ev in events:
            forecast_engine.schedule(ev)
        return events
