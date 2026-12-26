"""Liquidity Risk — Concentration limits, forecasting, stress. KoreNet Wave 1.

Composes over the Intraday Liquidity Position Service (liquidity_position.py) to
close out the treasury liquidity control plane:

  * ConcentrationLimitEngine (Top-75 #9): configurable exposure limits per
    dimension (account / domain / bank / counterparty / currency). Evaluating a
    position returns explicit breaches — fail-closed, never a silent pass.

  * LiquidityForecaster (Top-75 #10): projects a short/mid-term balance ladder
    from an opening position plus dated cash-flow events (settlements, inflows,
    outflows, coupon/maturity releases). Surfaces projected shortfall days.

  * StressEngine (Top-75 #11): applies named scenarios (settlement spike,
    delayed inflow, rail outage, batch timing distortion, corridor outage,
    payroll concentration day) to the forecast and reports the worst-case
    shortfall so buffers (#12) can be sized against it.

Doctrine: Decimal money end-to-end (never float / implicit rounding), fail-closed
(NO_SILENT_FAILURES — bad input RAISES, breaches are returned explicitly),
additive and non-executing (pure measurement over positions the caller supplies).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "LiquidityRiskError",
    "ConcentrationLimit",
    "ConcentrationBreach",
    "ConcentrationLimitEngine",
    "CashFlowEvent",
    "ForecastPoint",
    "LiquidityForecaster",
    "StressScenario",
    "StressResult",
    "StressEngine",
]


class LiquidityRiskError(Exception):
    """Raised on a fail-closed liquidity-risk violation (bad config / input)."""


def _amount(value: "Decimal | str | int") -> Decimal:
    try:
        return Decimal(str(value))
    except Exception as exc:  # noqa: BLE001
        raise LiquidityRiskError(f"invalid amount: {value!r}") from exc


# --------------------------------------------------------------- concentration
class LimitDimension(str, Enum):
    ACCOUNT = "ACCOUNT"
    DOMAIN = "DOMAIN"
    BANK = "BANK"
    COUNTERPARTY = "COUNTERPARTY"
    CURRENCY = "CURRENCY"

    @classmethod
    def coerce(cls, value: "LimitDimension | str") -> "LimitDimension":
        if isinstance(value, LimitDimension):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise LiquidityRiskError(f"unknown limit dimension: {value!r}") from exc


@dataclass(frozen=True)
class ConcentrationLimit:
    """A maximum exposure allowed for one key within a dimension."""

    dimension: LimitDimension
    key: str
    currency: str
    max_exposure: Decimal

    def __post_init__(self) -> None:
        if self.max_exposure < 0:
            raise LiquidityRiskError(
                f"limit max_exposure may not be negative: {self.max_exposure}"
            )
        if len(self.currency) != 3:
            raise LiquidityRiskError(f"invalid currency: {self.currency!r}")


@dataclass(frozen=True)
class ConcentrationBreach:
    dimension: LimitDimension
    key: str
    currency: str
    exposure: Decimal
    limit: Decimal

    @property
    def excess(self) -> Decimal:
        return self.exposure - self.limit


class ConcentrationLimitEngine:
    """Evaluates per-dimension exposures against configured limits."""

    def __init__(
        self,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._limits: Dict[Tuple[LimitDimension, str, str], Decimal] = {}
        self._emit = event_sink or (lambda _t, _p: None)

    def set_limit(
        self,
        dimension: "LimitDimension | str",
        key: str,
        currency: str,
        max_exposure: "Decimal | str | int",
    ) -> ConcentrationLimit:
        dim = LimitDimension.coerce(dimension)
        lim = ConcentrationLimit(dim, key, currency.upper(), _amount(max_exposure))
        self._limits[(dim, key, currency.upper())] = lim.max_exposure
        return lim

    def evaluate(
        self,
        dimension: "LimitDimension | str",
        currency: str,
        exposures: Mapping[str, "Decimal | str | int"],
    ) -> List[ConcentrationBreach]:
        """Return breaches for the given dimension/currency exposure map."""
        dim = LimitDimension.coerce(dimension)
        currency = currency.upper()
        breaches: List[ConcentrationBreach] = []
        for key, raw in exposures.items():
            exposure = _amount(raw)
            limit = self._limits.get((dim, key, currency))
            if limit is None:
                continue
            if exposure > limit:
                breach = ConcentrationBreach(dim, key, currency, exposure, limit)
                breaches.append(breach)
                self._emit(
                    "liquidity.concentration.breach",
                    {
                        "dimension": dim.value,
                        "key": key,
                        "currency": currency,
                        "exposure": str(exposure),
                        "limit": str(limit),
                        "excess": str(breach.excess),
                    },
                )
        return breaches


# ------------------------------------------------------------------- forecast
@dataclass(frozen=True)
class CashFlowEvent:
    """A dated expected movement. Positive=inflow, negative=outflow."""

    value_date: str  # ISO date (YYYY-MM-DD); sorted lexically
    currency: str
    amount: Decimal  # signed
    kind: str = "GENERIC"  # SETTLEMENT, INFLOW, OUTFLOW, COUPON, MATURITY, PAYROLL
    reference: str = ""

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "CashFlowEvent":
        return cls(
            value_date=str(d["value_date"]),
            currency=str(d.get("currency", "")).upper(),
            amount=_amount(d["amount"]),
            kind=str(d.get("kind", "GENERIC")).upper(),
            reference=str(d.get("reference", "")),
        )


@dataclass(frozen=True)
class ForecastPoint:
    value_date: str
    opening: Decimal
    net_flow: Decimal
    closing: Decimal
    shortfall: bool


class LiquidityForecaster:
    """Projects a dated balance ladder from an opening position + cash flows."""

    def project(
        self,
        currency: str,
        opening: "Decimal | str | int",
        events: Sequence[CashFlowEvent],
        *,
        floor: "Decimal | str | int" = 0,
    ) -> List[ForecastPoint]:
        currency = currency.upper()
        floor_amt = _amount(floor)
        balance = _amount(opening)
        # Group signed flows by value date, chronological.
        by_date: Dict[str, Decimal] = {}
        for ev in events:
            if ev.currency != currency:
                continue
            by_date[ev.value_date] = (
                by_date.get(ev.value_date, Decimal("0")) + ev.amount
            )
        ladder: List[ForecastPoint] = []
        for value_date in sorted(by_date):
            net = by_date[value_date]
            opening_bal = balance
            balance = opening_bal + net
            ladder.append(
                ForecastPoint(
                    value_date=value_date,
                    opening=opening_bal,
                    net_flow=net,
                    closing=balance,
                    shortfall=balance < floor_amt,
                )
            )
        return ladder

    def first_shortfall(
        self,
        currency: str,
        opening: "Decimal | str | int",
        events: Sequence[CashFlowEvent],
        *,
        floor: "Decimal | str | int" = 0,
    ) -> Optional[ForecastPoint]:
        for point in self.project(currency, opening, events, floor=floor):
            if point.shortfall:
                return point
        return None


# --------------------------------------------------------------------- stress
@dataclass(frozen=True)
class StressScenario:
    """A named distortion applied to the forecast before projection."""

    name: str
    inflow_haircut: Decimal = Decimal("0")  # fraction of inflows that fail to arrive
    outflow_uplift: Decimal = Decimal("0")  # fraction added to outflows
    delay_inflows_to: Optional[str] = None  # push all inflows to/after this date

    def __post_init__(self) -> None:
        for f in (self.inflow_haircut, self.outflow_uplift):
            if f < 0 or f > 1:
                raise LiquidityRiskError(f"scenario factor out of range [0,1]: {f}")


@dataclass(frozen=True)
class StressResult:
    scenario: str
    worst_closing: Decimal
    worst_date: Optional[str]
    breached_floor: bool
    ladder: Tuple[ForecastPoint, ...]


# Library of standard scenarios required by Top-75 #11.
STANDARD_SCENARIOS: Dict[str, StressScenario] = {
    "settlement_spike": StressScenario(
        "settlement_spike", outflow_uplift=Decimal("0.25")
    ),
    "delayed_inflow": StressScenario("delayed_inflow", inflow_haircut=Decimal("0.50")),
    "rail_outage": StressScenario("rail_outage", inflow_haircut=Decimal("1.00")),
    "batch_timing": StressScenario("batch_timing", outflow_uplift=Decimal("0.10")),
    "corridor_outage": StressScenario(
        "corridor_outage",
        inflow_haircut=Decimal("0.75"),
        outflow_uplift=Decimal("0.10"),
    ),
    "payroll_concentration": StressScenario(
        "payroll_concentration", outflow_uplift=Decimal("0.40")
    ),
}


class StressEngine:
    """Applies stress scenarios to a forecast and reports worst-case shortfall."""

    def __init__(self, forecaster: Optional[LiquidityForecaster] = None) -> None:
        self._forecaster = forecaster or LiquidityForecaster()

    def _distort(
        self, events: Sequence[CashFlowEvent], scenario: StressScenario
    ) -> List[CashFlowEvent]:
        out: List[CashFlowEvent] = []
        for ev in events:
            amount = ev.amount
            if amount > 0:  # inflow
                amount = amount * (Decimal("1") - scenario.inflow_haircut)
            elif amount < 0:  # outflow
                amount = amount * (Decimal("1") + scenario.outflow_uplift)
            value_date = ev.value_date
            if (
                scenario.delay_inflows_to
                and ev.amount > 0
                and value_date < scenario.delay_inflows_to
            ):
                value_date = scenario.delay_inflows_to
            out.append(
                CashFlowEvent(
                    value_date=value_date,
                    currency=ev.currency,
                    amount=amount,
                    kind=ev.kind,
                    reference=ev.reference,
                )
            )
        return out

    def run(
        self,
        currency: str,
        opening: "Decimal | str | int",
        events: Sequence[CashFlowEvent],
        scenario: StressScenario,
        *,
        floor: "Decimal | str | int" = 0,
    ) -> StressResult:
        distorted = self._distort(events, scenario)
        ladder = self._forecaster.project(currency, opening, distorted, floor=floor)
        worst_closing = _amount(opening)
        worst_date: Optional[str] = None
        for point in ladder:
            if point.closing < worst_closing:
                worst_closing = point.closing
                worst_date = point.value_date
        floor_amt = _amount(floor)
        return StressResult(
            scenario=scenario.name,
            worst_closing=worst_closing,
            worst_date=worst_date,
            breached_floor=worst_closing < floor_amt,
            ladder=tuple(ladder),
        )

    def run_standard_suite(
        self,
        currency: str,
        opening: "Decimal | str | int",
        events: Sequence[CashFlowEvent],
        *,
        floor: "Decimal | str | int" = 0,
    ) -> List[StressResult]:
        return [
            self.run(currency, opening, events, scenario, floor=floor)
            for scenario in STANDARD_SCENARIOS.values()
        ]
