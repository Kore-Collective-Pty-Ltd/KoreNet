"""Time-series forecasting engine (capability #27) — READ-ONLY.

Projects a single metric *series* (an ordered list of numeric observations,
each optionally timestamped/labelled) forward by a caller-chosen HORIZON using
two DETERMINISTIC, explainable methods:

  * LINEAR TREND (default) — ordinary least-squares fit of value against its
    position index. Captures a steady drift and extrapolates it. The in-sample
    residual dispersion is reused to draw a constant-width prediction band.
  * HOLT LINEAR — double exponential smoothing (level + trend). Adapts to a
    changing slope that a single global line would miss, via the smoothing
    factors ``alpha`` (level) and ``beta`` (trend).

The engine returns the fitted model, the in-sample fit (fitted value + residual
per historical point), the residual error summary (RMSE / MAE), the projected
points with lower/upper prediction bounds, and the trend direction
(UP / DOWN / FLAT).

This is complementary to — and does NOT duplicate — ``AnomalyDetector``:
  * AnomalyDetector answers "which past observations are out of pattern?".
  * Forecaster answers a forward-looking question against the same series shape:
    "given the trend so far, what comes next and with how much spread?" — the
    primitive a capacity-planning / early-warning layer consumes.

Doctrine (AGENTS.md / shadow-mode-governance):
  * READ-ONLY analytics. It projects series only; it NEVER executes, approves,
    or reverses any payment, settlement, or state change.
  * FAIL_CLOSED: malformed input (empty series, non-finite value, bad config,
    non-positive horizon) raises ``ForecastError`` (NO_SILENT_FAILURES); nothing
    is silently coerced.
  * DETERMINISTIC: identical input -> identical output (fixed arithmetic, stable
    ordering), so it is fully testable and auditable.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Supported forecasting methods.
FORECAST_METHODS = ("linear", "holt")

# Trend classification vocabulary.
FORECAST_TRENDS = ("UP", "DOWN", "FLAT")

# Default Holt smoothing factors (0 < f <= 1); higher = more reactive.
_DEFAULT_ALPHA = 0.5
_DEFAULT_BETA = 0.3

# Default z-multiplier for the prediction band (~95% for normal residuals).
_DEFAULT_INTERVAL_Z = 1.96

# Default forecast horizon (steps ahead) when the caller does not specify one.
_DEFAULT_HORIZON = 5

# Hard cap on horizon to keep output bounded and deterministic.
_MAX_HORIZON = 1000

# Minimum points required to fit a trend; below this the series is reported with
# insufficient-data and an empty forecast (fail-safe, not fail-closed — an
# empty/invalid series still raises).
_DEFAULT_MIN_POINTS = 3

# Slope magnitudes at or below this (relative to series scale) read as FLAT.
_FLAT_EPS = 1e-9


class ForecastError(ValueError):
    """Raised on invalid forecasting input. Fail-closed; never coerced."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_float(value: Any, field: str, index: Optional[int] = None) -> float:
    """Coerce to a finite float or fail closed."""
    where = f" at index {index}" if index is not None else ""
    if isinstance(value, bool):  # bool is an int subclass; reject explicitly.
        raise ForecastError(f"{field}{where} must be a number, not a bool")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ForecastError(f"{field}{where} must be a number, got {value!r}")
    if not math.isfinite(out):
        raise ForecastError(f"{field}{where} must be finite, got {value!r}")
    return out


def _round(value: float) -> float:
    return round(value, 6)


class Forecaster:
    """Deterministic single-series forecaster.

    Smoothing factors, band multiplier and horizon bounds are validated once at
    construction; ``forecast`` is a pure function of its inputs so the same
    series always yields the same projection.
    """

    def __init__(
        self,
        *,
        alpha: float = _DEFAULT_ALPHA,
        beta: float = _DEFAULT_BETA,
        interval_z: float = _DEFAULT_INTERVAL_Z,
        default_horizon: int = _DEFAULT_HORIZON,
        min_points: int = _DEFAULT_MIN_POINTS,
    ) -> None:
        a = _finite_float(alpha, "alpha")
        if not (0.0 < a <= 1.0):
            raise ForecastError(f"alpha must be in (0, 1], got {a}")
        self._alpha = a

        b = _finite_float(beta, "beta")
        if not (0.0 < b <= 1.0):
            raise ForecastError(f"beta must be in (0, 1], got {b}")
        self._beta = b

        z = _finite_float(interval_z, "interval_z")
        if z <= 0:
            raise ForecastError(f"interval_z must be > 0, got {z}")
        self._interval_z = z

        self._default_horizon = self._check_horizon(default_horizon, "default_horizon")

        if not isinstance(min_points, int) or isinstance(min_points, bool):
            raise ForecastError("min_points must be an int")
        if min_points < 2:
            raise ForecastError(f"min_points must be >= 2, got {min_points}")
        self._min_points = min_points

    # -- validation helpers ------------------------------------------------

    @staticmethod
    def _check_horizon(horizon: Any, field: str) -> int:
        if not isinstance(horizon, int) or isinstance(horizon, bool):
            raise ForecastError(f"{field} must be an int, got {horizon!r}")
        if horizon < 1:
            raise ForecastError(f"{field} must be >= 1, got {horizon}")
        if horizon > _MAX_HORIZON:
            raise ForecastError(f"{field} must be <= {_MAX_HORIZON}, got {horizon}")
        return horizon

    def _normalise_points(
        self, points: Sequence[Any]
    ) -> List[Tuple[float, Optional[str], Optional[str]]]:
        """Return an ordered list of (value, timestamp, label) tuples.

        Accepts either bare numbers or mappings carrying ``value`` plus optional
        ``timestamp`` / ``label``. Order is preserved verbatim (the series is
        assumed already time-ordered by the caller).
        """
        if not isinstance(points, (list, tuple)):
            raise ForecastError("points must be a list")
        if len(points) == 0:
            raise ForecastError("points must not be empty")

        out: List[Tuple[float, Optional[str], Optional[str]]] = []
        for idx, raw in enumerate(points):
            if isinstance(raw, dict):
                if "value" not in raw:
                    raise ForecastError(f"point at index {idx} is missing 'value'")
                value = _finite_float(raw["value"], "value", idx)
                ts = raw.get("timestamp")
                timestamp = str(ts) if ts is not None else None
                lbl = raw.get("label")
                label = str(lbl) if lbl is not None else None
            else:
                value = _finite_float(raw, "value", idx)
                timestamp = None
                label = None
            out.append((value, timestamp, label))
        return out

    # -- residual + trend helpers -----------------------------------------

    @staticmethod
    def _residual_summary(residuals: Sequence[float]) -> Tuple[float, float]:
        """Return (rmse, mae) over the in-sample one-step residuals."""
        if not residuals:
            return 0.0, 0.0
        n = len(residuals)
        rmse = math.sqrt(sum(r * r for r in residuals) / n)
        mae = sum(abs(r) for r in residuals) / n
        return rmse, mae

    @staticmethod
    def _trend(slope: float, scale: float) -> str:
        threshold = _FLAT_EPS * max(1.0, abs(scale))
        if slope > threshold:
            return "UP"
        if slope < -threshold:
            return "DOWN"
        return "FLAT"

    # -- model fits --------------------------------------------------------

    def _fit_linear(
        self, values: Sequence[float]
    ) -> Tuple[Dict[str, float], List[float], List[float]]:
        """OLS fit of value against index. Returns (params, fitted, residuals)."""
        n = len(values)
        xs = list(range(n))
        x_bar = sum(xs) / n
        y_bar = sum(values) / n
        sxx = sum((x - x_bar) ** 2 for x in xs)
        if sxx <= 0:  # degenerate (single distinct x); flat line at the mean.
            slope = 0.0
        else:
            sxy = sum((x - x_bar) * (v - y_bar) for x, v in zip(xs, values))
            slope = sxy / sxx
        intercept = y_bar - slope * x_bar
        fitted = [intercept + slope * x for x in xs]
        residuals = [v - f for v, f in zip(values, fitted)]
        params = {"slope": slope, "intercept": intercept}
        return params, fitted, residuals

    def _project_linear(
        self, params: Dict[str, float], n: int, horizon: int
    ) -> List[float]:
        slope = params["slope"]
        intercept = params["intercept"]
        # Future index positions continue past the last observation (n-1).
        return [intercept + slope * (n - 1 + step) for step in range(1, horizon + 1)]

    def _fit_holt(
        self, values: Sequence[float]
    ) -> Tuple[Dict[str, float], List[float], List[float]]:
        """Holt linear smoothing. Returns (params, fitted, residuals).

        ``fitted``/``residuals`` are one-step-ahead (defined for points 1..n-1);
        the first point has no prior forecast and is excluded from residuals.
        """
        alpha, beta = self._alpha, self._beta
        level = values[0]
        trend = values[1] - values[0]  # n >= min_points >= 2 guaranteed here.
        fitted: List[float] = [values[0]]
        residuals: List[float] = []
        for i in range(1, len(values)):
            forecast_one = level + trend
            fitted.append(forecast_one)
            residuals.append(values[i] - forecast_one)
            prev_level = level
            level = alpha * values[i] + (1.0 - alpha) * (level + trend)
            trend = beta * (level - prev_level) + (1.0 - beta) * trend
        params = {
            "level": level,
            "trend": trend,
            "alpha": alpha,
            "beta": beta,
        }
        return params, fitted, residuals

    def _project_holt(
        self, params: Dict[str, float], horizon: int
    ) -> List[float]:
        level = params["level"]
        trend = params["trend"]
        return [level + step * trend for step in range(1, horizon + 1)]

    # -- public API --------------------------------------------------------

    def forecast(
        self,
        metric: str,
        points: Sequence[Any],
        *,
        horizon: Optional[int] = None,
        method: str = "linear",
    ) -> Dict[str, Any]:
        """Project ``points`` for ``metric`` ``horizon`` steps ahead.

        Returns a deterministic report: the fitted model, in-sample fit,
        residual summary, projected points with prediction bounds, and the
        trend direction. Raises ``ForecastError`` on any invalid input.
        """
        if not isinstance(metric, str) or not metric.strip():
            raise ForecastError("metric must be a non-empty string")
        if method not in FORECAST_METHODS:
            raise ForecastError(
                f"method must be one of {FORECAST_METHODS}, got {method!r}"
            )
        h = self._default_horizon if horizon is None else self._check_horizon(
            horizon, "horizon"
        )

        normalised = self._normalise_points(points)
        values = [v for v, _, _ in normalised]
        n = len(values)

        history = [
            {
                "index": idx,
                "value": _round(v),
                "timestamp": ts,
                "label": lbl,
            }
            for idx, (v, ts, lbl) in enumerate(normalised)
        ]

        # Fail-safe (not fail-closed): too little data to trust a trend.
        if n < self._min_points:
            return {
                "metric": metric,
                "method": method,
                "horizon": h,
                "pointCount": n,
                "sufficientData": False,
                "minPoints": self._min_points,
                "model": None,
                "residual": None,
                "trendDirection": "FLAT",
                "history": history,
                "forecast": [],
                "generatedAt": _now_iso(),
            }

        if method == "linear":
            params, fitted, residuals = self._fit_linear(values)
            projected = self._project_linear(params, n, h)
            slope = params["slope"]
            model = {"slope": _round(params["slope"]), "intercept": _round(params["intercept"])}
        else:  # holt
            params, fitted, residuals = self._fit_holt(values)
            projected = self._project_holt(params, h)
            slope = params["trend"]
            model = {
                "level": _round(params["level"]),
                "trend": _round(params["trend"]),
                "alpha": _round(params["alpha"]),
                "beta": _round(params["beta"]),
            }

        rmse, mae = self._residual_summary(residuals)
        band = self._interval_z * rmse

        for idx, item in enumerate(history):
            item["fitted"] = _round(fitted[idx])
            item["residual"] = _round(values[idx] - fitted[idx])

        forecast_points = []
        for step, val in enumerate(projected, start=1):
            forecast_points.append(
                {
                    "step": step,
                    "value": _round(val),
                    "lower": _round(val - band),
                    "upper": _round(val + band),
                }
            )

        scale = sum(abs(v) for v in values) / n
        return {
            "metric": metric,
            "method": method,
            "horizon": h,
            "pointCount": n,
            "sufficientData": True,
            "minPoints": self._min_points,
            "model": model,
            "residual": {
                "rmse": _round(rmse),
                "mae": _round(mae),
                "intervalZ": _round(self._interval_z),
                "band": _round(band),
            },
            "trendDirection": self._trend(slope, scale),
            "history": history,
            "forecast": forecast_points,
            "generatedAt": _now_iso(),
        }
