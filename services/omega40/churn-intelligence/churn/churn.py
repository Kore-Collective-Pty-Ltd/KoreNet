"""Deterministic churn & retention scoring (the domain module).

Pure, side-effect-free functions computing per-customer recency (dormancy),
frequency decline, monetary decline, engagement depression and a tenure-loyalty
variance proxy, combined into an exact ``Decimal`` churn-risk / retention score
and a HEALTHY / DEGRADED / FAILING status, plus per-cohort retention drift. No
I/O, no signing, no events.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ChurnStatus,
    Cohort,
    CohortDrift,
    Customer,
    CustomerChurnRisk,
    DormancySignal,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TWO = Decimal("2")
_TWO_DP = Decimal("0.01")
_FOUR_DP = Decimal("0.0001")

# Risk weights (sum to 1.00). Recency (dormancy) dominates; frequency next;
# monetary and engagement economics; tenure-loyalty variance last.
_W_RECENCY = Decimal("0.35")
_W_FREQUENCY = Decimal("0.25")
_W_MONETARY = Decimal("0.15")
_W_ENGAGEMENT = Decimal("0.15")
_W_TENURE = Decimal("0.10")

# Status ordering for sorting (FAILING first, then DEGRADED, then HEALTHY).
_STATUS_ORDER = {
    ChurnStatus.FAILING: 0,
    ChurnStatus.DEGRADED: 1,
    ChurnStatus.HEALTHY: 2,
}


def _clamp(value: Decimal, low: Decimal = _ZERO, high: Decimal = _ONE) -> Decimal:
    if value < low:
        return low
    if value > high:
        return high
    return value


def retention_rate(retained: int, total: int) -> Decimal:
    """Exact retention ratio quantized to 4dp. total <= 0 -> 0."""
    if total <= 0:
        return _ZERO
    return (Decimal(retained) / Decimal(total)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def decline_ratio(prior: Decimal, recent: Decimal) -> Decimal:
    """Fraction of decline from prior to recent, quantized to 4dp.

    Zero when there is no prior baseline or no decline (recent >= prior).
    """
    if prior <= _ZERO:
        return _ZERO
    if recent >= prior:
        return _ZERO
    return _clamp((prior - recent) / prior).quantize(_FOUR_DP, rounding=ROUND_HALF_UP)


def _recency_ratio(days_inactive: int, threshold: int) -> Decimal:
    if threshold <= 0:
        return _ZERO
    return (Decimal(days_inactive) / Decimal(threshold)).quantize(
        _TWO_DP, rounding=ROUND_HALF_UP
    )


def score_customer(c: Customer, settings: Settings) -> CustomerChurnRisk:
    """Score one customer's churn risk deterministically."""
    tenure = int(c.tenure_days)
    days_inactive = int(c.days_since_last_activity)
    threshold = c.sla_dormancy_days or settings.dormancy_days
    risk_ceiling = c.sla_risk_ceiling or settings.risk_ceiling

    freq_decline = decline_ratio(
        Decimal(int(c.prior_frequency)), Decimal(int(c.recent_frequency))
    )
    mon_decline = decline_ratio(c.prior_monetary, c.recent_monetary)
    engagement = _clamp(c.engagement_score)
    monetary_value = c.monetary_value

    is_vip = monetary_value >= settings.vip_value_floor

    dormancy_breach = days_inactive > threshold
    headroom = threshold - days_inactive
    recency_ratio = _recency_ratio(days_inactive, threshold)
    warn_recency = (
        Decimal(days_inactive) > (settings.recency_warn_ratio * Decimal(threshold))
        and not dormancy_breach
    )
    freq_breach = freq_decline > settings.max_frequency_decline
    mon_breach = mon_decline > settings.max_monetary_decline
    engagement_low = engagement < settings.min_engagement

    # ---- Per-dimension risk (0..1, higher is worse) ----------------------
    if threshold > 0:
        risk_recency = _clamp(Decimal(days_inactive) / Decimal(threshold))
    else:
        risk_recency = _ZERO

    risk_frequency = _clamp(freq_decline)
    risk_monetary = _clamp(mon_decline)
    risk_engagement = _clamp(_ONE - engagement)

    baseline = settings.tenure_baseline_days
    if baseline > 0 and tenure < baseline:
        risk_tenure = _clamp((Decimal(baseline) - Decimal(tenure)) / Decimal(baseline))
    else:
        risk_tenure = _ZERO

    weighted_risk = (
        _W_RECENCY * risk_recency
        + _W_FREQUENCY * risk_frequency
        + _W_MONETARY * risk_monetary
        + _W_ENGAGEMENT * risk_engagement
        + _W_TENURE * risk_tenure
    )
    churn_risk = _clamp(weighted_risk).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
    score = _clamp(_ONE - weighted_risk).quantize(_TWO_DP, rounding=ROUND_HALF_UP)

    # ---- Status ----------------------------------------------------------
    churn_high = churn_risk >= risk_ceiling
    active_dormancy_vip = dormancy_breach and is_vip
    if churn_high or active_dormancy_vip:
        status = ChurnStatus.FAILING
    elif dormancy_breach or warn_recency or freq_breach or mon_breach or engagement_low:
        status = ChurnStatus.DEGRADED
    else:
        status = ChurnStatus.HEALTHY

    rationale = _rationale(
        status=status,
        days_inactive=days_inactive,
        threshold=threshold,
        dormancy_breach=dormancy_breach,
        warn_recency=warn_recency,
        freq_decline=freq_decline,
        freq_breach=freq_breach,
        mon_decline=mon_decline,
        mon_breach=mon_breach,
        engagement_low=engagement_low,
        churn_risk=churn_risk,
        risk_ceiling=risk_ceiling,
        is_vip=is_vip,
    )

    return CustomerChurnRisk(
        customerId=c.customer_id,
        segment=c.segment,
        status=status,
        tenureDays=tenure,
        monetaryValue=monetary_value,
        isVip=is_vip,
        daysSinceLastActivity=days_inactive,
        dormancyThresholdDays=threshold,
        dormancyBreach=dormancy_breach,
        dormancyHeadroomDays=headroom,
        recencyRatio=recency_ratio,
        priorFrequency=int(c.prior_frequency),
        recentFrequency=int(c.recent_frequency),
        frequencyDecline=freq_decline,
        frequencyBreach=freq_breach,
        monetaryDecline=mon_decline,
        monetaryBreach=mon_breach,
        engagementScore=engagement,
        engagementLow=engagement_low,
        churnRisk=churn_risk,
        score=score,
        rationale=rationale,
    )


def _rationale(
    *,
    status: ChurnStatus,
    days_inactive: int,
    threshold: int,
    dormancy_breach: bool,
    warn_recency: bool,
    freq_decline: Decimal,
    freq_breach: bool,
    mon_decline: Decimal,
    mon_breach: bool,
    engagement_low: bool,
    churn_risk: Decimal,
    risk_ceiling: Decimal,
    is_vip: bool,
) -> str:
    parts: List[str] = []
    if churn_risk >= risk_ceiling:
        parts.append(f"churn risk {churn_risk} at/over ceiling {risk_ceiling}")
    if dormancy_breach:
        label = "VIP " if is_vip else ""
        parts.append(f"{label}dormant {days_inactive}d over baseline {threshold}d")
    elif warn_recency:
        parts.append(f"inactivity {days_inactive}d approaching baseline {threshold}d")
    if freq_breach:
        parts.append(f"activity down {freq_decline}")
    if mon_breach:
        parts.append(f"spend down {mon_decline}")
    if engagement_low:
        parts.append("engagement depressed")
    if not parts:
        return "within all retention and engagement thresholds"
    return "; ".join(parts)


def score_customers(
    customers: List[Customer], settings: Settings
) -> List[CustomerChurnRisk]:
    """Score all customers, worst status first then lowest score."""
    scored = [score_customer(c, settings) for c in customers]
    scored.sort(key=lambda s: (_STATUS_ORDER[s.status], s.score, s.customer_id))
    return scored


def dormancy_view(scores: List[CustomerChurnRisk]) -> List[DormancySignal]:
    """Project scored customers into a dormancy-signal view."""
    return [
        DormancySignal(
            customerId=s.customer_id,
            segment=s.segment,
            daysSinceLastActivity=s.days_since_last_activity,
            dormancyThresholdDays=s.dormancy_threshold_days,
            dormant=s.dormancy_breach,
            headroomDays=s.dormancy_headroom_days,
            recencyRatio=s.recency_ratio,
            isVip=s.is_vip,
        )
        for s in scores
    ]


def cohort_drift(cohorts: List[Cohort], settings: Settings) -> List[CohortDrift]:
    """Compute per-cohort retention drift (prior vs recent period).

    Drift is prior retention minus recent retention (positive = retention
    decayed). A drift over the ceiling is flagged for review; a drift at/over
    twice the ceiling is a FAILING cohort collapse.
    """
    severe = settings.retention_drift_ceiling * _TWO
    drifts: List[CohortDrift] = []
    for c in cohorts:
        prior = retention_rate(int(c.prior_retained), int(c.prior_total))
        recent = retention_rate(int(c.recent_retained), int(c.recent_total))
        drift = (prior - recent).quantize(_FOUR_DP, rounding=ROUND_HALF_UP)
        drift_breach = drift > settings.retention_drift_ceiling

        if drift >= severe:
            status = ChurnStatus.FAILING
        elif drift_breach:
            status = ChurnStatus.DEGRADED
        else:
            status = ChurnStatus.HEALTHY

        if drift_breach:
            rationale = (
                f"retention drift {drift} over ceiling "
                f"{settings.retention_drift_ceiling} ({prior} -> {recent})"
            )
        else:
            rationale = f"retention stable ({prior} -> {recent}, drift {drift})"

        drifts.append(
            CohortDrift(
                cohortId=c.cohort_id,
                label=c.label,
                priorRetention=prior,
                recentRetention=recent,
                retentionDrift=drift,
                driftBreach=drift_breach,
                status=status,
                reviewAdvised=drift_breach,
                rationale=rationale,
            )
        )
    return drifts
