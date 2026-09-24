"""Liquidity Intelligence engine — KoreNet Top-50 (#12, #14, #17–#20).

Completes the Liquidity Intelligence cluster on top of the existing intraday
position service (``liquidity_position``) and liquidity-risk controls
(``liquidity_risk`` — forecaster, stress, concentration).  It does **not** move
money — it computes prefunding/allocation decisions, projects cash, analyses
cost, recommends buffers, tracks corridor utilisation and raises early warnings.

Enhancements implemented here:

  * #12 Intraday Funding Control Engine        -> :class:`IntradayFundingController`
  * #14 Cash Prediction Models                  -> :class:`CashPredictor`
  * #17 Liquidity Cost Optimization Service      -> :class:`LiquidityCostOptimizer`
  * #18 Liquidity Buffer Recommendation Engine    -> :class:`BufferRecommender`
  * #19 Corridor Utilization Analytics            -> :class:`CorridorUtilizationAnalytics`
  * #20 Liquidity Early Warning Service            -> :class:`EarlyWarningService`

(#4/#11 intraday position, #13/#15/#16 forecast+stress already live in
``liquidity_position`` / ``liquidity_risk`` and are reused, not duplicated.)

The high-level :class:`LiquidityIntelligenceEngine` wires these together so the
HTTP surface (services/koreliquidity-intel) stays thin.

ACCURACY-FIRST (repo policy): the cash predictor projects ONLY from supplied
historical flows using a transparent, deterministic statistical model
(double-exponential smoothing + optional weekly seasonality).  Every prediction
is explicitly labelled an ESTIMATE with a residual-derived confidence band; the
engine never fabricates data and fails closed on insufficient history.

Money is ``Decimal`` end to end. Pure standard library. No network I/O, no floats.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from liquidity_risk import (
        CashFlowEvent,
        ConcentrationLimitEngine,
        LimitDimension,
        LiquidityForecaster,
        StressEngine,
    )
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .liquidity_risk import (  # type: ignore[no-redef]
        CashFlowEvent,
        ConcentrationLimitEngine,
        LimitDimension,
        LiquidityForecaster,
        StressEngine,
    )

__all__ = [
    "LiquidityIntelError",
    "FundingControlError",
    "PredictionError",
    "AlertSeverity",
    "DomainFundingLine",
    "IntradayFundingPlan",
    "IntradayFundingController",
    "PredictionPoint",
    "CashPrediction",
    "CashPredictor",
    "CostAnalysis",
    "LiquidityCostOptimizer",
    "BufferRecommendation",
    "BufferRecommender",
    "CorridorUtilization",
    "CorridorUtilizationAnalytics",
    "Alert",
    "EarlyWarningService",
    "LiquidityIntelligenceEngine",
]


# --------------------------------------------------------------------------- errors
class LiquidityIntelError(Exception):
    """Base fail-closed liquidity-intelligence error."""


class FundingControlError(LiquidityIntelError):
    """Raised on an intraday funding-control rule violation."""


class PredictionError(LiquidityIntelError):
    """Raised on a cash-prediction input violation."""


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(
    value: Any, *, field_name: str = "amount", allow_negative: bool = False
) -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise LiquidityIntelError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount != amount:  # NaN guard
        raise LiquidityIntelError(f"{field_name} must not be NaN")
    if amount < 0 and not allow_negative:
        raise LiquidityIntelError(f"{field_name} must not be negative: {amount}")
    return amount


def _currency(value: Any) -> str:
    cur = str(value).upper()
    if len(cur) != 3 or not cur.isalpha():
        raise LiquidityIntelError(f"currency must be a 3-letter ISO code: {value!r}")
    return cur


def _bps_rate(value: Any, *, field_name: str) -> Decimal:
    rate = _money(value, field_name=field_name)
    return rate


_CENT = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


# ----------------------------------------------------- #12 intraday funding control
class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class DomainFundingLine:
    """Per-domain prefunding + allocation decision line."""

    domain: str
    available: Decimal
    required: Decimal
    allocated: Decimal
    prefund_needed: Decimal
    shortfall: Decimal
    cap: Optional[Decimal]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "available": str(self.available),
            "required": str(self.required),
            "allocated": str(self.allocated),
            "prefund_needed": str(self.prefund_needed),
            "shortfall": str(self.shortfall),
            "cap": str(self.cap) if self.cap is not None else None,
        }


@dataclass(frozen=True)
class IntradayFundingPlan:
    id: str
    currency: str
    lines: Tuple[DomainFundingLine, ...]
    total_required: Decimal
    total_prefund: Decimal
    total_shortfall: Decimal
    feasible: bool

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "currency": self.currency,
            "lines": [line.as_dict() for line in self.lines],
            "total_required": str(self.total_required),
            "total_prefund": str(self.total_prefund),
            "total_shortfall": str(self.total_shortfall),
            "feasible": self.feasible,
        }


class IntradayFundingController:
    """Real-time prefunding & liquidity-allocation controls (#12).

    Given current available balances per operating domain and the obligations due
    against each, computes how much liquidity each domain must be prefunded with
    (required - available) and how much can be allocated from a shared intraday
    pool, honouring optional per-domain allocation caps.  Fail-closed: an
    allocation exceeding a cap or leaving an unfundable shortfall is reported
    explicitly (never silently ignored).
    """

    def assess(
        self,
        currency: str,
        *,
        balances: Mapping[str, Any],
        obligations: Mapping[str, Any],
        pool: Any = "0",
        caps: Optional[Mapping[str, Any]] = None,
    ) -> IntradayFundingPlan:
        cur = _currency(currency)
        caps = caps or {}
        domains = sorted(set(balances) | set(obligations))
        if not domains:
            raise FundingControlError("no domains supplied for funding assessment")

        # Compute prefunding need per domain first (deterministic order).
        prelim: List[Tuple[str, Decimal, Decimal, Decimal, Optional[Decimal]]] = []
        total_prefund = Decimal(0)
        for d in domains:
            available = _money(balances.get(d, "0"), field_name=f"balance[{d}]")
            required = _money(obligations.get(d, "0"), field_name=f"obligation[{d}]")
            cap = _money(caps[d], field_name=f"cap[{d}]") if d in caps else None
            need = required - available
            need = need if need > 0 else Decimal(0)
            total_prefund += need
            prelim.append((d, available, required, need, cap))

        # Allocate from the shared intraday pool proportionally, capped.
        remaining_pool = _money(pool, field_name="pool")
        lines: List[DomainFundingLine] = []
        total_required = Decimal(0)
        total_shortfall = Decimal(0)
        for d, available, required, need, cap in prelim:
            want = need
            if cap is not None:
                want = min(want, cap)
            allocated = min(want, remaining_pool)
            remaining_pool -= allocated
            shortfall = need - allocated
            shortfall = shortfall if shortfall > 0 else Decimal(0)
            total_required += required
            total_shortfall += shortfall
            lines.append(
                DomainFundingLine(
                    domain=d,
                    available=available,
                    required=required,
                    allocated=allocated,
                    prefund_needed=need,
                    shortfall=shortfall,
                    cap=cap,
                )
            )

        plan_id = koreid.mint(
            "IFC",
            "LIQ",
            {
                "currency": cur,
                "total_required": str(total_required),
                "total_prefund": str(total_prefund),
                "total_shortfall": str(total_shortfall),
            },
        )
        return IntradayFundingPlan(
            id=plan_id,
            currency=cur,
            lines=tuple(lines),
            total_required=total_required,
            total_prefund=total_prefund,
            total_shortfall=total_shortfall,
            feasible=total_shortfall == 0,
        )


# --------------------------------------------------------------- #14 cash prediction
@dataclass(frozen=True)
class PredictionPoint:
    value_date: str
    predicted: Decimal
    lower: Decimal
    upper: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "value_date": self.value_date,
            "predicted": str(self.predicted),
            "lower": str(self.lower),
            "upper": str(self.upper),
        }


@dataclass(frozen=True)
class CashPrediction:
    id: str
    currency: str
    horizon_days: int
    method: str
    basis_points: int  # number of historical observations used
    confidence: str  # e.g. "68%" / "95%"
    classification: str  # ACCURACY-FIRST label
    points: Tuple[PredictionPoint, ...]
    residual_std: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "currency": self.currency,
            "horizon_days": self.horizon_days,
            "method": self.method,
            "basis_points": self.basis_points,
            "confidence": self.confidence,
            "classification": self.classification,
            "residual_std": str(self.residual_std),
            "points": [p.as_dict() for p in self.points],
        }


class CashPredictor:
    """Deterministic short/medium-term cash-flow prediction (#14).

    Transparent statistical model — NOT a black box: double-exponential (Holt)
    smoothing of the supplied historical net-flow series, with optional additive
    weekly seasonality when >= 14 daily observations are supplied.  A residual-std
    confidence band is attached and every output is classified ``ESTIMATE`` per the
    accuracy-first policy.  Fail-closed on insufficient history.
    """

    def __init__(
        self,
        *,
        alpha: str = "0.5",
        beta: str = "0.3",
        z: str = "1.0",  # 1.0≈68% band, 1.96≈95%
    ) -> None:
        self._alpha = Decimal(alpha)
        self._beta = Decimal(beta)
        self._z = Decimal(z)
        for name, v in (("alpha", self._alpha), ("beta", self._beta)):
            if not (Decimal(0) < v < Decimal(1)):
                raise PredictionError(f"{name} must be in (0,1): {v}")
        if self._z <= 0:
            raise PredictionError("z must be positive")

    def predict(
        self,
        currency: str,
        history: Sequence[Mapping[str, Any]],
        *,
        horizon_days: int,
    ) -> CashPrediction:
        cur = _currency(currency)
        if horizon_days <= 0:
            raise PredictionError("horizon_days must be positive")
        pts = sorted(
            (
                (
                    str(h["value_date"]),
                    _money(h["net"], field_name="net", allow_negative=True),
                )
                for h in history
            ),
            key=lambda x: x[0],
        )
        if len(pts) < 2:
            raise PredictionError(
                "at least 2 historical observations are required to predict "
                "(accuracy-first: no fabrication from thin data)"
            )
        dates = [p[0] for p in pts]
        series = [p[1] for p in pts]

        # Optional additive weekly seasonality (needs >= 2 full weeks).
        use_season = len(series) >= 14
        season: List[Decimal] = [Decimal(0)] * 7
        deseason = list(series)
        if use_season:
            # weekday index derived from ISO date.
            sums = [Decimal(0)] * 7
            counts = [0] * 7
            for d, v in zip(dates, series):
                wd = date.fromisoformat(d).weekday()
                sums[wd] += v
                counts[wd] += 1
            overall = sum(series, Decimal(0)) / Decimal(len(series))
            for i in range(7):
                if counts[i]:
                    season[i] = (sums[i] / Decimal(counts[i])) - overall
            deseason = [
                v - season[date.fromisoformat(d).weekday()]
                for d, v in zip(dates, series)
            ]

        # Holt double-exponential smoothing on the deseasonalised series.
        level = deseason[0]
        trend = deseason[1] - deseason[0]
        residuals: List[Decimal] = []
        for i in range(1, len(deseason)):
            forecast = level + trend
            actual = deseason[i]
            residuals.append(actual - forecast)
            new_level = self._alpha * actual + (Decimal(1) - self._alpha) * (
                level + trend
            )
            new_trend = (
                self._beta * (new_level - level) + (Decimal(1) - self._beta) * trend
            )
            level, trend = new_level, trend if False else new_trend

        residual_std = self._std(residuals)
        band = _q2(self._z * residual_std)

        last_date = date.fromisoformat(dates[-1])
        points: List[PredictionPoint] = []
        for step in range(1, horizon_days + 1):
            d = last_date + timedelta(days=step)
            base = level + trend * Decimal(step)
            if use_season:
                base = base + season[d.weekday()]
            predicted = _q2(base)
            points.append(
                PredictionPoint(
                    value_date=d.isoformat(),
                    predicted=predicted,
                    lower=_q2(predicted - band),
                    upper=_q2(predicted + band),
                )
            )

        method = "holt+weekly-seasonality" if use_season else "holt-linear"
        confidence = (
            "68%"
            if self._z <= Decimal("1.0")
            else (
                "95%"
                if abs(self._z - Decimal("1.96")) < Decimal("0.05")
                else f"z={self._z}"
            )
        )
        pid = koreid.mint(
            "CASHFC",
            "LIQ",
            {
                "currency": cur,
                "method": method,
                "horizon": horizon_days,
                "basis": len(series),
                "points": [p.as_dict() for p in points],
            },
        )
        return CashPrediction(
            id=pid,
            currency=cur,
            horizon_days=horizon_days,
            method=method,
            basis_points=len(series),
            confidence=confidence,
            classification="ESTIMATE",
            points=tuple(points),
            residual_std=_q2(residual_std),
        )

    @staticmethod
    def _std(values: Sequence[Decimal]) -> Decimal:
        if len(values) < 2:
            return Decimal(0)
        mean = sum(values, Decimal(0)) / Decimal(len(values))
        var = sum(((v - mean) ** 2 for v in values), Decimal(0)) / Decimal(
            len(values) - 1
        )
        return var.sqrt()


# ------------------------------------------------------- #17 cost optimization
@dataclass(frozen=True)
class CostAnalysis:
    id: str
    currency: str
    days: int
    idle_cash: Decimal
    idle_opportunity_cost: Decimal
    funding_cost: Decimal
    sweep_effectiveness: Decimal  # 0..1
    total_cost: Decimal
    recommendations: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "currency": self.currency,
            "days": self.days,
            "idle_cash": str(self.idle_cash),
            "idle_opportunity_cost": str(self.idle_opportunity_cost),
            "funding_cost": str(self.funding_cost),
            "sweep_effectiveness": str(self.sweep_effectiveness),
            "total_cost": str(self.total_cost),
            "recommendations": list(self.recommendations),
        }


class LiquidityCostOptimizer:
    """Analyse idle cash, funding cost, sweep effectiveness & opportunity cost (#17).

    All rates are annual basis points; costs are prorated over ``days`` on a 365-day
    basis with exact Decimal arithmetic.
    """

    _YEAR = Decimal(365)
    _BPS = Decimal(10000)

    def analyze(
        self,
        currency: str,
        *,
        idle_cash: Any,
        borrowed: Any = "0",
        funding_rate_bps: Any = "0",
        opportunity_rate_bps: Any = "0",
        sweepable: Any = "0",
        swept: Any = "0",
        days: int = 1,
    ) -> CostAnalysis:
        cur = _currency(currency)
        if days <= 0:
            raise LiquidityIntelError("days must be positive")
        idle = _money(idle_cash, field_name="idle_cash")
        borrowed_amt = _money(borrowed, field_name="borrowed")
        fund_rate = _bps_rate(funding_rate_bps, field_name="funding_rate_bps")
        opp_rate = _bps_rate(opportunity_rate_bps, field_name="opportunity_rate_bps")
        sweepable_amt = _money(sweepable, field_name="sweepable")
        swept_amt = _money(swept, field_name="swept")
        if swept_amt > sweepable_amt and sweepable_amt > 0:
            raise LiquidityIntelError("swept cannot exceed sweepable")

        day_frac = Decimal(days) / self._YEAR
        idle_opp = _q2(idle * opp_rate / self._BPS * day_frac)
        funding_cost = _q2(borrowed_amt * fund_rate / self._BPS * day_frac)
        sweep_eff = (
            (swept_amt / sweepable_amt).quantize(Decimal("0.0001"))
            if sweepable_amt > 0
            else Decimal(1)
        )
        total = _q2(idle_opp + funding_cost)

        recs: List[str] = []
        if sweep_eff < Decimal("0.9") and sweepable_amt > 0:
            recs.append(
                f"sweep effectiveness {sweep_eff} below 0.9 — increase concentration sweeps"
            )
        if idle > 0 and opp_rate > 0:
            recs.append(
                f"idle cash {idle} incurs opportunity cost {idle_opp} over {days}d — "
                "deploy or sweep to interest-bearing core"
            )
        if borrowed_amt > 0 and idle > borrowed_amt:
            recs.append(
                "idle cash exceeds borrowing — repay funded balance to cut funding cost"
            )
        if not recs:
            recs.append("liquidity cost within efficient bounds")

        aid = koreid.mint(
            "LCOST",
            "LIQ",
            {
                "currency": cur,
                "idle_opportunity_cost": str(idle_opp),
                "funding_cost": str(funding_cost),
                "sweep_effectiveness": str(sweep_eff),
            },
        )
        return CostAnalysis(
            id=aid,
            currency=cur,
            days=days,
            idle_cash=idle,
            idle_opportunity_cost=idle_opp,
            funding_cost=funding_cost,
            sweep_effectiveness=sweep_eff,
            total_cost=total,
            recommendations=tuple(recs),
        )


# ------------------------------------------------- #18 buffer recommendation
@dataclass(frozen=True)
class BufferRecommendation:
    id: str
    currency: str
    scope: str
    worst_case_shortfall: Decimal
    volatility_component: Decimal
    coverage_factor: Decimal
    recommended_buffer: Decimal
    basis: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "currency": self.currency,
            "scope": self.scope,
            "worst_case_shortfall": str(self.worst_case_shortfall),
            "volatility_component": str(self.volatility_component),
            "coverage_factor": str(self.coverage_factor),
            "recommended_buffer": str(self.recommended_buffer),
            "basis": list(self.basis),
        }


class BufferRecommender:
    """Recommend an optimal liquidity buffer by rail/corridor/currency (#18).

    Combines the worst-case stressed shortfall (from the existing StressEngine over
    supplied cash-flow events) with a volatility component (std of daily net flows)
    scaled by a coverage factor.  Deterministic; reuses the shared stress suite.
    """

    def __init__(self, *, stress_engine: Optional[StressEngine] = None) -> None:
        self._stress = stress_engine or StressEngine()

    def recommend(
        self,
        currency: str,
        *,
        scope: str,
        opening: Any,
        events: Sequence[Mapping[str, Any]],
        floor: Any = "0",
        coverage_factor: str = "1.0",
    ) -> BufferRecommendation:
        cur = _currency(currency)
        cf = Decimal(str(coverage_factor))
        if cf <= 0:
            raise LiquidityIntelError("coverage_factor must be positive")
        cash_events = [CashFlowEvent.from_dict(e) for e in events]
        floor_amt = _money(floor, field_name="floor")
        results = self._stress.run_standard_suite(
            cur, opening, cash_events, floor=floor_amt
        )
        # Worst shortfall below floor across scenarios (0 if none breach).
        worst_shortfall = Decimal(0)
        for r in results:
            gap = floor_amt - r.worst_closing
            if gap > worst_shortfall:
                worst_shortfall = gap

        # Volatility component: std of the daily net flows in the supplied series.
        nets = [e.amount for e in cash_events if e.currency == cur]
        vol = CashPredictor._std(nets) if len(nets) >= 2 else Decimal(0)
        vol_component = _q2(vol * cf)

        recommended = _q2(max(worst_shortfall, Decimal(0)) + vol_component)
        basis = (
            f"worst stressed shortfall below floor = {_q2(worst_shortfall)}",
            f"volatility(std daily net)×coverage = {vol_component}",
            f"scenarios evaluated = {len(results)}",
        )
        rid = koreid.mint(
            "BUFREC",
            "LIQ",
            {
                "currency": cur,
                "scope": scope,
                "recommended_buffer": str(recommended),
            },
        )
        return BufferRecommendation(
            id=rid,
            currency=cur,
            scope=scope,
            worst_case_shortfall=_q2(worst_shortfall),
            volatility_component=vol_component,
            coverage_factor=cf,
            recommended_buffer=recommended,
            basis=basis,
        )


# --------------------------------------------------- #19 corridor utilization
@dataclass(frozen=True)
class CorridorUtilization:
    corridor: str
    currency: str
    consumed: Decimal
    limit: Optional[Decimal]
    headroom: Optional[Decimal]
    utilization_pct: Optional[Decimal]
    count: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "corridor": self.corridor,
            "currency": self.currency,
            "consumed": str(self.consumed),
            "limit": str(self.limit) if self.limit is not None else None,
            "headroom": str(self.headroom) if self.headroom is not None else None,
            "utilization_pct": (
                str(self.utilization_pct) if self.utilization_pct is not None else None
            ),
            "count": self.count,
        }


class CorridorUtilizationAnalytics:
    """Track liquidity consumption across domestic & international corridors (#19)."""

    def __init__(self) -> None:
        self._consumed: Dict[Tuple[str, str], Decimal] = {}
        self._count: Dict[Tuple[str, str], int] = {}
        self._limits: Dict[Tuple[str, str], Decimal] = {}
        self._lock = threading.RLock()

    def set_limit(self, corridor: str, currency: str, limit: Any) -> None:
        with self._lock:
            self._limits[(corridor, _currency(currency))] = _money(
                limit, field_name="limit"
            )

    def record(self, corridor: str, currency: str, amount: Any) -> CorridorUtilization:
        cur = _currency(currency)
        amt = _money(amount)
        with self._lock:
            key = (corridor, cur)
            self._consumed[key] = self._consumed.get(key, Decimal(0)) + amt
            self._count[key] = self._count.get(key, 0) + 1
            return self._build(key)

    def utilization(self, corridor: str, currency: str) -> CorridorUtilization:
        return self._build((corridor, _currency(currency)))

    def _build(self, key: Tuple[str, str]) -> CorridorUtilization:
        corridor, cur = key
        consumed = self._consumed.get(key, Decimal(0))
        limit = self._limits.get(key)
        headroom = None
        pct = None
        if limit is not None:
            headroom = limit - consumed
            pct = (
                (consumed / limit * Decimal(100)).quantize(Decimal("0.01"))
                if limit > 0
                else Decimal(0)
            )
        return CorridorUtilization(
            corridor=corridor,
            currency=cur,
            consumed=consumed,
            limit=limit,
            headroom=headroom,
            utilization_pct=pct,
            count=self._count.get(key, 0),
        )

    def snapshot(self) -> List[Dict[str, Any]]:
        with self._lock:
            keys = set(self._consumed) | set(self._limits)
            return [self._build(k).as_dict() for k in sorted(keys)]


# --------------------------------------------------------- #20 early warning
@dataclass(frozen=True)
class Alert:
    id: str
    kind: str  # PROJECTED_SHORTFALL / FUNDING_RISK / EXPOSURE_BREACH / SWEEP_FAILURE / BUFFER_GAP
    severity: AlertSeverity
    currency: str
    detail: str
    context: Mapping[str, Any]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "severity": self.severity.value,
            "currency": self.currency,
            "detail": self.detail,
            "context": dict(self.context),
        }


class EarlyWarningService:
    """Generate liquidity early-warning alerts (#20).

    Composes projected-shortfall detection (forecaster), funding risk (intraday
    control shortfall), exposure breaches (concentration engine), sweep failures
    and buffer gaps into a single deterministic, severity-ranked alert set.
    """

    def __init__(
        self,
        *,
        forecaster: Optional[LiquidityForecaster] = None,
        concentration: Optional[ConcentrationLimitEngine] = None,
    ) -> None:
        self._forecaster = forecaster or LiquidityForecaster()
        self._concentration = concentration or ConcentrationLimitEngine()

    def _alert(
        self,
        kind: str,
        severity: AlertSeverity,
        currency: str,
        detail: str,
        context: Mapping[str, Any],
    ) -> Alert:
        aid = koreid.mint(
            "ALERT",
            "LIQ",
            {
                "kind": kind,
                "severity": severity.value,
                "currency": currency,
                "detail": detail,
            },
        )
        return Alert(
            id=aid,
            kind=kind,
            severity=severity,
            currency=currency,
            detail=detail,
            context=dict(context),
        )

    def evaluate(
        self,
        currency: str,
        *,
        opening: Optional[Any] = None,
        events: Sequence[Mapping[str, Any]] = (),
        floor: Any = "0",
        funding_plan: Optional[IntradayFundingPlan] = None,
        concentration: Optional[Mapping[str, Any]] = None,
        sweep_failures: Sequence[Mapping[str, Any]] = (),
        buffer_gap: Optional[Mapping[str, Any]] = None,
    ) -> List[Alert]:
        cur = _currency(currency)
        alerts: List[Alert] = []

        # Projected shortfall from the forecast ladder.
        if opening is not None and events:
            cash_events = [CashFlowEvent.from_dict(e) for e in events]
            point = self._forecaster.first_shortfall(
                cur, opening, cash_events, floor=_money(floor, field_name="floor")
            )
            if point is not None:
                alerts.append(
                    self._alert(
                        "PROJECTED_SHORTFALL",
                        AlertSeverity.CRITICAL,
                        cur,
                        f"projected shortfall on {point.value_date}: closing {point.closing}",
                        {"value_date": point.value_date, "closing": str(point.closing)},
                    )
                )

        # Funding risk from an intraday funding plan shortfall.
        if funding_plan is not None and funding_plan.total_shortfall > 0:
            alerts.append(
                self._alert(
                    "FUNDING_RISK",
                    AlertSeverity.CRITICAL,
                    cur,
                    f"intraday funding shortfall {funding_plan.total_shortfall}",
                    {"total_shortfall": str(funding_plan.total_shortfall)},
                )
            )

        # Exposure breaches via the shared concentration engine.
        if concentration:
            breaches = self._concentration.evaluate(
                LimitDimension.CURRENCY, cur, concentration
            )
            for b in breaches:
                alerts.append(
                    self._alert(
                        "EXPOSURE_BREACH",
                        AlertSeverity.WARNING,
                        cur,
                        f"exposure on {b.key} {b.exposure} exceeds limit {b.limit}",
                        {
                            "key": b.key,
                            "exposure": str(b.exposure),
                            "limit": str(b.limit),
                        },
                    )
                )

        # Sweep failures.
        for sf in sweep_failures:
            alerts.append(
                self._alert(
                    "SWEEP_FAILURE",
                    AlertSeverity.WARNING,
                    cur,
                    f"sweep failure: {sf.get('reason', 'unknown')}",
                    dict(sf),
                )
            )

        # Buffer gap (recommended > held).
        if buffer_gap:
            recommended = _money(
                buffer_gap.get("recommended", "0"), field_name="recommended"
            )
            held = _money(buffer_gap.get("held", "0"), field_name="held")
            if recommended > held:
                alerts.append(
                    self._alert(
                        "BUFFER_GAP",
                        AlertSeverity.WARNING,
                        cur,
                        f"buffer held {held} below recommended {recommended}",
                        {"held": str(held), "recommended": str(recommended)},
                    )
                )

        # Deterministic order: severity (CRITICAL first) then kind.
        rank = {
            AlertSeverity.CRITICAL: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.INFO: 2,
        }
        alerts.sort(key=lambda a: (rank[a.severity], a.kind))
        return alerts


# ================================================================= facade engine
class LiquidityIntelligenceEngine:
    """High-level façade wiring the Liquidity Intelligence components together."""

    def __init__(self) -> None:
        self.funding = IntradayFundingController()
        self.predictor = CashPredictor()
        self.cost = LiquidityCostOptimizer()
        self.buffer = BufferRecommender()
        self.corridors = CorridorUtilizationAnalytics()
        self.early_warning = EarlyWarningService()
