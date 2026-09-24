"""Feature engineering for settlement scoring and prediction.

Transforms raw observability records into deterministic numeric feature
vectors. Features are hand-crafted from settlement-domain knowledge (rail
latency profiles, aging, retry pressure, corridor congestion, SLA headroom)
so the deterministic scorer is always meaningful even without a trained ML
model. When an sklearn model IS present, the same feature vector feeds it.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional

from .models import (
    ObservabilitySnapshot,
    PendingSettlement,
    SlaStatus,
)

# Typical time-to-finality (minutes) by rail. Used as a prior for how much
# aging is "normal" before a settlement should be considered at risk. These
# are domain priors, not fabricated settlement results.
RAIL_LATENCY_PRIOR_MINUTES: Dict[str, float] = {
    "SAMOS_RTGS": 15.0,
    "RTGS": 20.0,
    "FEDWIRE": 10.0,
    "CHAPS": 30.0,
    "TARGET2": 25.0,
    "SEPA_INSTANT": 0.3,
    "SCT_INST": 0.3,
    "SEPA": 360.0,
    "ACH": 1440.0,
    "SAME_DAY_ACH": 360.0,
    "PAYSHAP": 0.2,
    "RTC": 1.0,
    "SWIFT_GPI": 60.0,
    "MT103": 240.0,
    "PACS008": 90.0,
    "CLS": 120.0,
    "UNKNOWN": 120.0,
}

FEATURE_NAMES: List[str] = [
    "age_ratio",  # min(age / rail latency prior, cap)
    "age_norm",  # log1p(age) / log1p(1 day) in 0..1
    "retry_pressure",  # retries normalised
    "amount_scale",  # log1p(amount) / log1p(1e9) in 0..1
    "corridor_congestion",  # share of pending queue in this corridor
    "sla_headroom",  # (target - age) / target, clamped
    "missing_bic",  # 1 if counterparty BIC absent
    "rail_is_instant",  # 1 if instant rail
    "exception_pressure",  # corridor exception count normalised
]

# Guardrails so tiny-prior instant rails and huge notionals do not dominate:
PRIOR_FLOOR_MINUTES = 5.0  # floor the latency prior used for age_ratio
AGE_RATIO_CAP = 5.0  # cap age_ratio so a very stale item saturates
AMOUNT_REF = 1_000_000_000.0  # 1B reference for amount normalisation
AGE_NORM_REF_MINUTES = 1440.0  # 1 day reference for age normalisation


@dataclass
class FeatureContext:
    """Derived aggregates reused across per-item feature extraction."""

    corridor_pending_counts: Dict[str, int]
    corridor_exception_counts: Dict[str, int]
    total_pending: int
    sla_target_minutes: float

    @classmethod
    def from_snapshot(cls, snap: ObservabilitySnapshot) -> "FeatureContext":
        corridor_pending: Dict[str, int] = {}
        total_pending = 0
        if snap.pending:
            for item in snap.pending.items:
                corridor_pending[item.corridor] = (
                    corridor_pending.get(item.corridor, 0) + 1
                )
            total_pending = max(snap.pending.total_pending, len(snap.pending.items))
        corridor_exceptions: Dict[str, int] = {}
        if snap.exceptions:
            for exc in snap.exceptions.exceptions:
                corridor_exceptions[exc.corridor] = (
                    corridor_exceptions.get(exc.corridor, 0) + 1
                )
        target = 0.0
        if snap.sla and snap.sla.target_minutes > 0:
            target = float(snap.sla.target_minutes)
        return cls(
            corridor_pending_counts=corridor_pending,
            corridor_exception_counts=corridor_exceptions,
            total_pending=total_pending,
            sla_target_minutes=target,
        )


def _log1p(x: float) -> float:
    import math

    return math.log1p(max(x, 0.0))


def _rail_prior(rail: str) -> float:
    return RAIL_LATENCY_PRIOR_MINUTES.get(
        (rail or "UNKNOWN").upper(), RAIL_LATENCY_PRIOR_MINUTES["UNKNOWN"]
    )


INSTANT_RAILS = {"SEPA_INSTANT", "SCT_INST", "PAYSHAP", "RTC"}


def extract_features(item: PendingSettlement, ctx: FeatureContext) -> Dict[str, float]:
    rail = (item.rail or "UNKNOWN").upper()
    prior = max(_rail_prior(rail), PRIOR_FLOOR_MINUTES)
    age = float(item.age_minutes)

    age_ratio = min(AGE_RATIO_CAP, age / prior) if prior > 0 else age
    amount = float(item.amount) if item.amount is not None else 0.0
    amount_scale = min(1.0, _log1p(amount) / _log1p(AMOUNT_REF))
    age_norm = min(1.0, _log1p(age) / _log1p(AGE_NORM_REF_MINUTES))

    corridor_count = ctx.corridor_pending_counts.get(item.corridor, 0)
    congestion = corridor_count / ctx.total_pending if ctx.total_pending > 0 else 0.0

    if ctx.sla_target_minutes > 0:
        headroom = (ctx.sla_target_minutes - age) / ctx.sla_target_minutes
        headroom = max(-1.0, min(1.0, headroom))
    else:
        headroom = max(-1.0, min(1.0, 1.0 - age_ratio / AGE_RATIO_CAP))

    exc_count = ctx.corridor_exception_counts.get(item.corridor, 0)
    exc_pressure = min(1.0, exc_count / 10.0)

    return {
        "age_ratio": round(age_ratio, 6),
        "age_norm": round(age_norm, 6),
        "retry_pressure": round(min(1.0, item.retries / 5.0), 6),
        "amount_scale": round(amount_scale, 6),
        "corridor_congestion": round(congestion, 6),
        "sla_headroom": round(headroom, 6),
        "missing_bic": 1.0 if not item.counterparty_bic else 0.0,
        "rail_is_instant": 1.0 if rail in INSTANT_RAILS else 0.0,
        "exception_pressure": round(exc_pressure, 6),
    }


def feature_vector(features: Dict[str, float]) -> List[float]:
    """Return the ordered vector matching FEATURE_NAMES."""
    return [float(features.get(name, 0.0)) for name in FEATURE_NAMES]
