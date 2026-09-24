"""Time-series anomaly detection engine (capability #26) — READ-ONLY.

Scores a single metric *series* (an ordered list of numeric observations, each
optionally timestamped/labelled) and flags anomalous points using two
DETERMINISTIC, robust, explainable methods:

  * ROBUST Z-SCORE (default) — deviation from the series MEDIAN measured in
    units of the *scaled median absolute deviation* (MAD × 1.4826). Robust to
    outliers and non-normal data, unlike the classic mean/std z-score, so a
    single large spike does not mask the rest of the series.
  * EWMA RESIDUAL — one-step-ahead exponentially-weighted forecast error,
    normalised by the robust dispersion. Surfaces *level shifts* and drift that
    a static baseline would miss.

Each point is classified NONE / LOW / MEDIUM / HIGH / CRITICAL by the magnitude
of its score, with a direction (UP / DOWN / FLAT). The engine returns per-point
findings plus a series summary (baseline stats, anomaly roster sorted by
severity, worst point, worst severity).

This is complementary to — and does NOT duplicate — ``AgentDiagnostics``:
  * AgentDiagnostics rolls up *many telemetry samples per agent* into a health
    posture (latency percentiles, error/quality/throughput).
  * AnomalyDetector answers a different question against *one ordered series*:
    "which individual observations are statistically out of pattern, and how
    severely?" — the primitive an alerting / self-healing layer consumes.

Doctrine (AGENTS.md / shadow-mode-governance):
  * READ-ONLY analytics. It scores series only; it NEVER executes, approves, or
    reverses any payment, settlement, or state change.
  * FAIL_CLOSED: malformed input (empty series, non-finite value, bad config)
    raises ``AnomalyError`` (NO_SILENT_FAILURES); nothing is silently coerced.
  * DETERMINISTIC: identical input -> identical output (stable ordering,
    fixed tie-breaks by point index), so it is fully testable and auditable.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Anomaly severity vocabulary (ordered least -> most severe).
ANOMALY_SEVERITIES = ("NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL")
_SEVERITY_RANK = {name: idx for idx, name in enumerate(ANOMALY_SEVERITIES)}

# Supported scoring methods.
ANOMALY_METHODS = ("robust_z", "ewma")

# Consistency factor that makes MAD a consistent estimator of the standard
# deviation for normally-distributed data (1 / Phi^-1(0.75)).
_MAD_SCALE = 1.4826

# Default |score| thresholds mapping to severities (evaluated worst-first).
_DEFAULT_Z_LOW = 2.0
_DEFAULT_Z_MEDIUM = 3.0
_DEFAULT_Z_HIGH = 4.0
_DEFAULT_Z_CRITICAL = 6.0

# Default EWMA smoothing factor (0 < alpha <= 1); higher = more reactive.
_DEFAULT_EWMA_ALPHA = 0.3

# Minimum points required before dispersion is meaningful; below this the
# series is reported with insufficient-data and no anomalies (fail-safe, not
# fail-closed — an empty/invalid series still raises).
_DEFAULT_MIN_POINTS = 3


class AnomalyError(ValueError):
    """Raised on invalid anomaly-detection input. Fail-closed; never coerced."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_float(value: Any, field: str, index: Optional[int] = None) -> float:
    """Coerce to a finite float or fail closed."""
    where = f" at index {index}" if index is not None else ""
    if isinstance(value, bool):  # bool is an int subclass; reject explicitly.
        raise AnomalyError(f"{field}{where} must be a number, not a bool")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise AnomalyError(f"{field}{where} must be a number, got {value!r}")
    if not math.isfinite(out):
        raise AnomalyError(f"{field}{where} must be finite, got {value!r}")
    return out


def _median(sorted_values: Sequence[float]) -> float:
    """Median of an already-sorted, non-empty sequence."""
    n = len(sorted_values)
    mid = n // 2
    if n % 2 == 1:
        return sorted_values[mid]
    return (sorted_values[mid - 1] + sorted_values[mid]) / 2.0


class AnomalyDetector:
    """Deterministic, robust single-series anomaly detector.

    Thresholds and EWMA alpha are validated once at construction; ``detect`` is
    a pure function of its inputs so the same series always yields the same
    findings.
    """

    def __init__(
        self,
        *,
        z_low: float = _DEFAULT_Z_LOW,
        z_medium: float = _DEFAULT_Z_MEDIUM,
        z_high: float = _DEFAULT_Z_HIGH,
        z_critical: float = _DEFAULT_Z_CRITICAL,
        ewma_alpha: float = _DEFAULT_EWMA_ALPHA,
        min_points: int = _DEFAULT_MIN_POINTS,
    ) -> None:
        thresholds = [
            ("z_low", z_low),
            ("z_medium", z_medium),
            ("z_high", z_high),
            ("z_critical", z_critical),
        ]
        parsed: List[float] = []
        for name, raw in thresholds:
            val = _finite_float(raw, name)
            if val <= 0:
                raise AnomalyError(f"{name} must be > 0, got {val}")
            parsed.append(val)
        # Thresholds must be strictly increasing so severity is unambiguous.
        for (name, _), val, prev in zip(thresholds[1:], parsed[1:], parsed[:-1]):
            if val <= prev:
                raise AnomalyError(
                    f"{name} ({val}) must be greater than the previous threshold ({prev})"
                )
        self._z_low, self._z_medium, self._z_high, self._z_critical = parsed

        alpha = _finite_float(ewma_alpha, "ewma_alpha")
        if not (0.0 < alpha <= 1.0):
            raise AnomalyError(f"ewma_alpha must be in (0, 1], got {alpha}")
        self._ewma_alpha = alpha

        if not isinstance(min_points, int) or isinstance(min_points, bool):
            raise AnomalyError("min_points must be an int")
        if min_points < 2:
            raise AnomalyError(f"min_points must be >= 2, got {min_points}")
        self._min_points = min_points

    # -- severity mapping -------------------------------------------------

    def _severity(self, abs_score: float) -> str:
        if abs_score >= self._z_critical:
            return "CRITICAL"
        if abs_score >= self._z_high:
            return "HIGH"
        if abs_score >= self._z_medium:
            return "MEDIUM"
        if abs_score >= self._z_low:
            return "LOW"
        return "NONE"

    @staticmethod
    def _direction(value: float, center: float) -> str:
        if value > center:
            return "UP"
        if value < center:
            return "DOWN"
        return "FLAT"

    # -- input normalisation ----------------------------------------------

    def _normalise_points(
        self, points: Sequence[Any]
    ) -> List[Tuple[float, Optional[str], Optional[str]]]:
        """Return an ordered list of (value, timestamp, label) tuples.

        Accepts either bare numbers or mappings carrying ``value`` plus optional
        ``timestamp`` / ``label``. Order is preserved verbatim (the series is
        assumed already time-ordered by the caller).
        """
        if not isinstance(points, (list, tuple)):
            raise AnomalyError("points must be a list")
        if len(points) == 0:
            raise AnomalyError("points must not be empty")

        out: List[Tuple[float, Optional[str], Optional[str]]] = []
        for idx, raw in enumerate(points):
            if isinstance(raw, dict):
                if "value" not in raw:
                    raise AnomalyError(f"point at index {idx} is missing 'value'")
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

    # -- scoring ----------------------------------------------------------

    def _robust_baseline(self, values: Sequence[float]) -> Tuple[float, float, float]:
        """Return (median, scaled_mad, dispersion) for robust z-scoring.

        ``dispersion`` is the scaled MAD, falling back to the mean absolute
        deviation, then to 0.0 for a constant series (which yields no anomalies).
        """
        ordered = sorted(values)
        med = _median(ordered)
        abs_dev = sorted(abs(v - med) for v in values)
        mad = _median(abs_dev)
        scaled_mad = mad * _MAD_SCALE
        if scaled_mad > 0:
            return med, scaled_mad, scaled_mad
        # Degenerate MAD (majority of points identical): fall back to mean abs dev.
        mean_abs_dev = sum(abs_dev) / len(abs_dev)
        return med, scaled_mad, mean_abs_dev

    def _score_robust_z(
        self, values: Sequence[float]
    ) -> Tuple[List[float], float, float]:
        med, scaled_mad, dispersion = self._robust_baseline(values)
        if dispersion <= 0:
            return [0.0 for _ in values], med, scaled_mad
        scores = [(v - med) / dispersion for v in values]
        return scores, med, scaled_mad

    def _score_ewma(
        self, values: Sequence[float]
    ) -> Tuple[List[float], float, float]:
        # Dispersion for normalising residuals uses the same robust estimate.
        med, scaled_mad, dispersion = self._robust_baseline(values)
        alpha = self._ewma_alpha
        scores: List[float] = []
        ewma = values[0]
        for i, v in enumerate(values):
            if i == 0:
                # No prior forecast for the first point; residual is zero.
                scores.append(0.0)
            else:
                residual = v - ewma  # one-step-ahead forecast error
                scores.append(residual / dispersion if dispersion > 0 else 0.0)
            ewma = alpha * v + (1.0 - alpha) * ewma
        return scores, med, scaled_mad

    def detect(
        self,
        metric: Any,
        points: Sequence[Any],
        *,
        method: str = "robust_z",
    ) -> Dict[str, Any]:
        """Score ``points`` for ``metric`` and return findings + summary.

        Fail-closed on empty/invalid input. For series shorter than
        ``min_points`` the result is returned with ``sufficientData=False`` and
        no anomalies (dispersion is not yet meaningful).
        """
        if not isinstance(metric, str) or not metric.strip():
            raise AnomalyError("metric must be a non-empty string")
        metric = metric.strip()

        if not isinstance(method, str) or method not in ANOMALY_METHODS:
            raise AnomalyError(
                f"method must be one of {ANOMALY_METHODS}, got {method!r}"
            )

        normalised = self._normalise_points(points)
        values = [v for (v, _ts, _lbl) in normalised]
        n = len(values)

        sufficient = n >= self._min_points
        if not sufficient:
            median = _median(sorted(values))
            point_rows = [
                {
                    "index": i,
                    "value": v,
                    "timestamp": ts,
                    "label": lbl,
                    "score": 0.0,
                    "absScore": 0.0,
                    "severity": "NONE",
                    "direction": "FLAT",
                    "isAnomaly": False,
                }
                for i, (v, ts, lbl) in enumerate(normalised)
            ]
            return {
                "metric": metric,
                "method": method,
                "pointCount": n,
                "sufficientData": False,
                "minPoints": self._min_points,
                "baseline": {
                    "median": median,
                    "scaledMad": 0.0,
                    "mean": sum(values) / n,
                },
                "points": point_rows,
                "anomalies": [],
                "anomalyCount": 0,
                "maxAbsScore": 0.0,
                "worstSeverity": "NONE",
                "generatedAt": _now_iso(),
            }

        if method == "ewma":
            scores, median, scaled_mad = self._score_ewma(values)
        else:
            scores, median, scaled_mad = self._score_robust_z(values)

        mean_val = sum(values) / n

        point_rows: List[Dict[str, Any]] = []
        anomalies: List[Dict[str, Any]] = []
        max_abs = 0.0
        worst_rank = 0
        for i, (v, ts, lbl) in enumerate(normalised):
            score = scores[i]
            abs_score = abs(score)
            severity = self._severity(abs_score)
            is_anom = severity != "NONE"
            row = {
                "index": i,
                "value": v,
                "timestamp": ts,
                "label": lbl,
                "score": round(score, 6),
                "absScore": round(abs_score, 6),
                "severity": severity,
                "direction": self._direction(v, median),
                "isAnomaly": is_anom,
            }
            point_rows.append(row)
            if abs_score > max_abs:
                max_abs = abs_score
            rank = _SEVERITY_RANK[severity]
            if rank > worst_rank:
                worst_rank = rank
            if is_anom:
                anomalies.append(row)

        # Anomaly roster: most severe first, then largest deviation, then index.
        anomalies.sort(
            key=lambda r: (-_SEVERITY_RANK[r["severity"]], -r["absScore"], r["index"])
        )

        return {
            "metric": metric,
            "method": method,
            "pointCount": n,
            "sufficientData": True,
            "minPoints": self._min_points,
            "baseline": {
                "median": round(median, 6),
                "scaledMad": round(scaled_mad, 6),
                "mean": round(mean_val, 6),
            },
            "thresholds": {
                "low": self._z_low,
                "medium": self._z_medium,
                "high": self._z_high,
                "critical": self._z_critical,
            },
            "points": point_rows,
            "anomalies": anomalies,
            "anomalyCount": len(anomalies),
            "maxAbsScore": round(max_abs, 6),
            "worstSeverity": ANOMALY_SEVERITIES[worst_rank],
            "generatedAt": _now_iso(),
        }
