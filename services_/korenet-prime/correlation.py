"""Cross-metric correlation analysis engine (capability #28) — READ-ONLY.

Given a set of NAMED, time-aligned metric series (equal-length ordered numeric
observations), computes every pairwise correlation using two DETERMINISTIC,
explainable methods:

  * PEARSON (default) — linear correlation of the raw values. Answers "do these
    two metrics move up/down together in a straight-line sense?".
  * SPEARMAN — Pearson correlation of the *ranks* (average ranks for ties).
    Captures a monotonic relationship even when it is non-linear, and is robust
    to outliers.

Each pair is classified NONE / WEAK / MODERATE / STRONG / VERY_STRONG by the
magnitude of its coefficient, with a direction (POSITIVE / NEGATIVE / NONE). The
engine returns the full pairwise list plus a roster of the strongest defined
relationships, so a correlation-aware alerting / root-cause layer can ask "when
metric A spikes, which other metrics reliably move with it?".

This is complementary to — and does NOT duplicate — the single-series analytics:
  * AnomalyDetector: which past points of ONE series are out of pattern?
  * Forecaster: what comes next for ONE series?
  * CorrelationAnalyzer: how do MULTIPLE series relate to each other?

Doctrine (AGENTS.md / shadow-mode-governance):
  * READ-ONLY analytics. It measures relationships only; it NEVER executes,
    approves, or reverses any payment, settlement, or state change.
  * FAIL_CLOSED: malformed input (fewer than two series, unequal lengths,
    non-finite value, bad config) raises ``CorrelationError``
    (NO_SILENT_FAILURES); nothing is silently coerced. A constant series yields
    an *undefined* (not fabricated) coefficient.
  * DETERMINISTIC: identical input -> identical output (stable ordering, fixed
    tie-breaks by series name), so it is fully testable and auditable.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Supported correlation methods.
CORRELATION_METHODS = ("pearson", "spearman")

# Relationship strength vocabulary (ordered least -> most).
CORRELATION_STRENGTHS = ("NONE", "WEAK", "MODERATE", "STRONG", "VERY_STRONG")

# Relationship direction vocabulary.
CORRELATION_DIRECTIONS = ("POSITIVE", "NEGATIVE", "NONE")

# Default |coefficient| thresholds mapping to strengths (evaluated worst-first).
_DEFAULT_WEAK = 0.3
_DEFAULT_MODERATE = 0.5
_DEFAULT_STRONG = 0.7
_DEFAULT_VERY_STRONG = 0.9

# Minimum aligned observations required for a meaningful coefficient; below this
# the analysis is reported with insufficient-data and no pairs (fail-safe, not
# fail-closed — structurally invalid input still raises).
_DEFAULT_MIN_POINTS = 3


class CorrelationError(ValueError):
    """Raised on invalid correlation input. Fail-closed; never coerced."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_float(value: Any, field: str, index: Optional[int] = None) -> float:
    """Coerce to a finite float or fail closed."""
    where = f" at index {index}" if index is not None else ""
    if isinstance(value, bool):  # bool is an int subclass; reject explicitly.
        raise CorrelationError(f"{field}{where} must be a number, not a bool")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise CorrelationError(f"{field}{where} must be a number, got {value!r}")
    if not math.isfinite(out):
        raise CorrelationError(f"{field}{where} must be finite, got {value!r}")
    return out


def _round(value: Optional[float]) -> Optional[float]:
    return None if value is None else round(value, 6)


def _rank(values: Sequence[float]) -> List[float]:
    """Return fractional ranks (1-based, average rank for ties)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    n = len(values)
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        # Positions i..j (inclusive) are tied; assign their average 1-based rank.
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


class CorrelationAnalyzer:
    """Deterministic pairwise correlation analyzer.

    Strength thresholds are validated once at construction; ``analyze`` is a
    pure function of its inputs so the same series always yield the same matrix.
    """

    def __init__(
        self,
        *,
        weak: float = _DEFAULT_WEAK,
        moderate: float = _DEFAULT_MODERATE,
        strong: float = _DEFAULT_STRONG,
        very_strong: float = _DEFAULT_VERY_STRONG,
        min_points: int = _DEFAULT_MIN_POINTS,
    ) -> None:
        thresholds = [
            ("weak", weak),
            ("moderate", moderate),
            ("strong", strong),
            ("very_strong", very_strong),
        ]
        parsed: List[float] = []
        for name, raw in thresholds:
            val = _finite_float(raw, name)
            if not (0.0 < val < 1.0):
                raise CorrelationError(f"{name} must be in (0, 1), got {val}")
            parsed.append(val)
        for (name, _), val, prev in zip(thresholds[1:], parsed[1:], parsed[:-1]):
            if val <= prev:
                raise CorrelationError(
                    f"{name} ({val}) must be greater than the previous threshold ({prev})"
                )
        self._weak, self._moderate, self._strong, self._very_strong = parsed

        if not isinstance(min_points, int) or isinstance(min_points, bool):
            raise CorrelationError("min_points must be an int")
        if min_points < 2:
            raise CorrelationError(f"min_points must be >= 2, got {min_points}")
        self._min_points = min_points

    # -- classification ----------------------------------------------------

    def _strength(self, abs_coeff: float) -> str:
        if abs_coeff >= self._very_strong:
            return "VERY_STRONG"
        if abs_coeff >= self._strong:
            return "STRONG"
        if abs_coeff >= self._moderate:
            return "MODERATE"
        if abs_coeff >= self._weak:
            return "WEAK"
        return "NONE"

    @staticmethod
    def _direction(coeff: float) -> str:
        if coeff > 0:
            return "POSITIVE"
        if coeff < 0:
            return "NEGATIVE"
        return "NONE"

    # -- input normalisation ----------------------------------------------

    def _normalise_series(
        self, series: Dict[str, Any]
    ) -> Tuple[List[str], Dict[str, List[float]]]:
        if not isinstance(series, dict):
            raise CorrelationError("series must be a mapping of name -> points")
        names = list(series.keys())
        for name in names:
            if not isinstance(name, str) or not name.strip():
                raise CorrelationError("every series name must be a non-empty string")
        if len(names) < 2:
            raise CorrelationError("at least two series are required")

        values_by_name: Dict[str, List[float]] = {}
        length: Optional[int] = None
        for name in names:
            points = series[name]
            if not isinstance(points, (list, tuple)):
                raise CorrelationError(f"series '{name}' must be a list")
            if len(points) == 0:
                raise CorrelationError(f"series '{name}' must not be empty")
            if length is None:
                length = len(points)
            elif len(points) != length:
                raise CorrelationError(
                    f"series '{name}' has length {len(points)}, expected {length} "
                    "(all series must be time-aligned)"
                )
            vals: List[float] = []
            for idx, raw in enumerate(points):
                if isinstance(raw, dict):
                    if "value" not in raw:
                        raise CorrelationError(
                            f"series '{name}' point at index {idx} is missing 'value'"
                        )
                    vals.append(_finite_float(raw["value"], f"{name}.value", idx))
                else:
                    vals.append(_finite_float(raw, f"{name}.value", idx))
            values_by_name[name] = vals
        # Deterministic ordering by series name for stable output.
        names.sort()
        return names, values_by_name

    # -- coefficient -------------------------------------------------------

    @staticmethod
    def _pearson(x: Sequence[float], y: Sequence[float]) -> Optional[float]:
        n = len(x)
        mx = sum(x) / n
        my = sum(y) / n
        cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
        sx = math.sqrt(sum((a - mx) ** 2 for a in x))
        sy = math.sqrt(sum((b - my) ** 2 for b in y))
        if sx == 0 or sy == 0:  # a constant series has no defined correlation.
            return None
        r = cov / (sx * sy)
        # Guard against tiny floating drift outside [-1, 1].
        return max(-1.0, min(1.0, r))

    def _coefficient(
        self, x: Sequence[float], y: Sequence[float], method: str
    ) -> Optional[float]:
        if method == "spearman":
            return self._pearson(_rank(x), _rank(y))
        return self._pearson(x, y)

    # -- public API --------------------------------------------------------

    def analyze(
        self, series: Dict[str, Any], *, method: str = "pearson"
    ) -> Dict[str, Any]:
        """Compute the pairwise correlation matrix for ``series``.

        Returns a deterministic report: every pair's coefficient, strength and
        direction, plus a roster of the strongest defined relationships. Raises
        ``CorrelationError`` on any structurally invalid input.
        """
        if method not in CORRELATION_METHODS:
            raise CorrelationError(
                f"method must be one of {CORRELATION_METHODS}, got {method!r}"
            )
        names, values_by_name = self._normalise_series(series)
        point_count = len(values_by_name[names[0]])

        base = {
            "method": method,
            "seriesCount": len(names),
            "pointCount": point_count,
            "minPoints": self._min_points,
            "series": names,
            "thresholds": {
                "weak": self._weak,
                "moderate": self._moderate,
                "strong": self._strong,
                "veryStrong": self._very_strong,
            },
        }

        if point_count < self._min_points:
            base.update(
                {
                    "sufficientData": False,
                    "pairs": [],
                    "roster": [],
                    "strongestPair": None,
                    "maxAbsCoefficient": 0.0,
                    "generatedAt": _now_iso(),
                }
            )
            return base

        pairs: List[Dict[str, Any]] = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = names[i], names[j]
                coeff = self._coefficient(
                    values_by_name[a], values_by_name[b], method
                )
                if coeff is None:
                    pairs.append(
                        {
                            "a": a,
                            "b": b,
                            "coefficient": None,
                            "absCoefficient": None,
                            "strength": "NONE",
                            "direction": "NONE",
                            "defined": False,
                        }
                    )
                    continue
                abs_c = abs(coeff)
                pairs.append(
                    {
                        "a": a,
                        "b": b,
                        "coefficient": _round(coeff),
                        "absCoefficient": _round(abs_c),
                        "strength": self._strength(abs_c),
                        "direction": self._direction(coeff),
                        "defined": True,
                    }
                )

        defined = [p for p in pairs if p["defined"]]
        roster = sorted(
            defined,
            key=lambda p: (-p["absCoefficient"], p["a"], p["b"]),
        )
        strongest = roster[0] if roster else None
        base.update(
            {
                "sufficientData": True,
                "pairs": pairs,
                "roster": roster,
                "strongestPair": (
                    {
                        "a": strongest["a"],
                        "b": strongest["b"],
                        "coefficient": strongest["coefficient"],
                        "strength": strongest["strength"],
                        "direction": strongest["direction"],
                    }
                    if strongest
                    else None
                ),
                "maxAbsCoefficient": _round(
                    strongest["absCoefficient"] if strongest else 0.0
                ),
                "generatedAt": _now_iso(),
            }
        )
        return base
