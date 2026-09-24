"""KoreTradeX counterparty credit-risk scoring — deterministic & explainable.

A genuine, transparent scoring model (not a placeholder). It fuses six
independently-normalised risk factors into a single 0-100 creditworthiness score
(higher = safer), assigns a rating band, and returns a full contribution
breakdown so every score is auditable and reproducible. The model is a fixed,
weighted linear fusion — deterministic for a given feature vector.

Factors and weights:
  * payment history  (on-time rate)          30%
  * country risk     (0-100, higher worse)   20%
  * leverage         (debt/equity)           15%
  * liquidity        (current ratio)         15%
  * trading tenure   (years)                 10%
  * disputes         (count, last 12m)       10%

Fail-closed: any missing or out-of-domain feature RAISES (``RiskError``); scores
are never fabricated from partial data.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Mapping

__all__ = ["RiskError", "RiskScore", "score_counterparty", "WEIGHTS"]

WEIGHTS: Dict[str, float] = {
    "payment": 0.30, "country": 0.20, "leverage": 0.15,
    "liquidity": 0.15, "tenure": 0.10, "disputes": 0.10,
}

_REQUIRED = ("country_risk", "years_trading", "on_time_payment_rate",
             "leverage_ratio", "current_ratio", "disputes_last_12m")


class RiskError(Exception):
    """Raised on missing / out-of-domain risk features (fail-closed)."""


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _require_number(features: Mapping[str, Any], key: str) -> float:
    if key not in features:
        raise RiskError(f"missing required feature: {key}")
    val = features[key]
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise RiskError(f"feature {key} must be a number, got {type(val).__name__}")
    return float(val)


@dataclass(frozen=True)
class RiskScore:
    score: int          # 0-100, higher = safer
    band: str           # AAA .. CCC
    components: Dict[str, Dict[str, float]]
    generated_at: str

    def to_dict(self) -> Dict[str, Any]:
        return {"score": self.score, "band": self.band,
                "components": self.components, "generatedAt": self.generated_at}


def _band(score: int) -> str:
    if score >= 90:
        return "AAA"
    if score >= 80:
        return "AA"
    if score >= 70:
        return "A"
    if score >= 60:
        return "BBB"
    if score >= 45:
        return "BB"
    if score >= 30:
        return "B"
    return "CCC"


def score_counterparty(features: Mapping[str, Any]) -> RiskScore:
    """Compute a deterministic, explainable counterparty risk score."""
    for key in _REQUIRED:
        _require_number(features, key)

    country_risk = _require_number(features, "country_risk")          # 0-100, higher worse
    years = _require_number(features, "years_trading")
    on_time = _require_number(features, "on_time_payment_rate")       # 0-1
    leverage = _require_number(features, "leverage_ratio")            # debt/equity
    current_ratio = _require_number(features, "current_ratio")
    disputes = _require_number(features, "disputes_last_12m")

    if not (0.0 <= country_risk <= 100.0):
        raise RiskError("country_risk must be in [0,100]")
    if not (0.0 <= on_time <= 1.0):
        raise RiskError("on_time_payment_rate must be in [0,1]")
    if years < 0 or leverage < 0 or current_ratio < 0 or disputes < 0:
        raise RiskError("years_trading, leverage_ratio, current_ratio and disputes must be >= 0")

    # Per-factor sub-scores, each normalised to 0-100 (higher = safer).
    sub_payment = _clamp(on_time * 100.0)
    sub_country = _clamp(100.0 - country_risk)
    # leverage: <=1.0 => 100 ; >=4.0 => 0 ; linear between.
    sub_leverage = _clamp(100.0 * (4.0 - leverage) / 3.0)
    # liquidity (current ratio): >=2.0 => 100 ; <=0.5 => 0 ; linear between.
    sub_liquidity = _clamp((current_ratio - 0.5) / 1.5 * 100.0)
    # tenure: 10+ years => 100.
    sub_tenure = _clamp(years * 10.0)
    # disputes: each dispute in the last 12 months costs 20 points.
    sub_disputes = _clamp(100.0 - disputes * 20.0)

    subs = {
        "payment": sub_payment, "country": sub_country, "leverage": sub_leverage,
        "liquidity": sub_liquidity, "tenure": sub_tenure, "disputes": sub_disputes,
    }

    total = 0.0
    components: Dict[str, Dict[str, float]] = {}
    for factor, weight in WEIGHTS.items():
        sub = subs[factor]
        contribution = round(sub * weight, 4)
        total += contribution
        components[factor] = {"subScore": round(sub, 4), "weight": weight,
                              "contribution": contribution}

    score = int(round(_clamp(total)))
    return RiskScore(score=score, band=_band(score), components=components,
                     generated_at=datetime.now(timezone.utc).isoformat())
