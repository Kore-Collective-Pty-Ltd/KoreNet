"""Deterministic counterparty & credit-risk analysis (exact Decimal arithmetic).

Per counterparty the engine scores four deterministic credit-risk signals:

  * limit-breach     — utilisation (exposure/limit) at/above the breach ceiling.
  * near-limit       — utilisation at/above the warning band (below breach).
  * rating-downgrade — current rating is >= N notches worse than the prior rating.
  * single-name      — this counterparty's share of total exposure at/above the
                       single-name concentration ceiling.
  * watch            — the counterparty is flagged on the credit watch list.

Portfolio-level it computes concentration: total exposure, the Herfindahl-
Hirschman Index (sum of squared exposure shares), single-name share, and the
top-N aggregate share, with breach flags. SHADOW-MODE: nothing is reduced,
re-rated, or closed — findings feed PROPOSE-ONLY runbooks. Score is capped 0..100.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    ConcentrationMetric,
    Counterparty,
    CounterpartyRisk,
    CounterpartyStatus,
    RiskSignal,
)

_ZERO = Decimal("0")
_R6 = Decimal("0.000001")
_R4 = Decimal("0.0001")

# Signal weights (sum can exceed 100; the per-counterparty score is capped).
W_BREACH = 45
W_NEAR_LIMIT = 20
W_DOWNGRADE = 30
W_SINGLE_NAME = 20
W_WATCH = 15

# Canonical rating ladder, best -> worst. Notch distance drives downgrade scoring.
# Unknown / not-rated ("NR") sits at the worst end for conservatism.
_RATING_LADDER = [
    "AAA",
    "AA+",
    "AA",
    "AA-",
    "A+",
    "A",
    "A-",
    "BBB+",
    "BBB",
    "BBB-",
    "BB+",
    "BB",
    "BB-",
    "B+",
    "B",
    "B-",
    "CCC+",
    "CCC",
    "CCC-",
    "CC",
    "C",
    "D",
]
_RATING_INDEX = {r: i for i, r in enumerate(_RATING_LADDER)}


def _rank(rating: str) -> int:
    """Ladder index (0 = best). Unknown ratings rank at the worst end."""
    return _RATING_INDEX.get((rating or "").strip().upper(), len(_RATING_LADDER))


def notches_downgraded(prior: str, current: str) -> int:
    """Positive if `current` is worse than `prior` (moved down the ladder)."""
    if not prior or not current:
        return 0
    return _rank(current) - _rank(prior)


def _ratio(num: Decimal, den: Decimal) -> Decimal:
    if den <= _ZERO:
        return _ZERO
    return (num / den).quantize(_R6, rounding=ROUND_HALF_UP)


def assess_counterparty(
    cp: Counterparty, total_exposure: Decimal, settings: Settings
) -> CounterpartyRisk:
    signals: List[RiskSignal] = []
    utilisation = _ratio(cp.exposure, cp.limit)
    share = _ratio(cp.exposure, total_exposure)

    breach = Decimal(str(settings.utilisation_breach))
    warn = Decimal(str(settings.utilisation_warn))
    if cp.limit > _ZERO and utilisation >= breach:
        signals.append(
            RiskSignal(
                signal="limit-breach",
                weight=W_BREACH,
                detail=(
                    f"Utilisation {utilisation:.2f} at/above the breach ceiling "
                    f"{breach} (exposure {cp.exposure} vs limit {cp.limit})."
                ),
            )
        )
    elif cp.limit > _ZERO and utilisation >= warn:
        signals.append(
            RiskSignal(
                signal="near-limit",
                weight=W_NEAR_LIMIT,
                detail=(
                    f"Utilisation {utilisation:.2f} in the warning band "
                    f"[{warn}, {breach})."
                ),
            )
        )
    elif cp.limit <= _ZERO and cp.exposure > _ZERO:
        signals.append(
            RiskSignal(
                signal="limit-breach",
                weight=W_BREACH,
                detail=(
                    f"Exposure {cp.exposure} against no approved limit "
                    "(uncommitted / unlimited line)."
                ),
            )
        )

    down = notches_downgraded(cp.prior_rating or "", cp.rating)
    if cp.prior_rating and down >= settings.downgrade_notches:
        weight = (
            W_DOWNGRADE if down >= settings.downgrade_alert_notches else W_NEAR_LIMIT
        )
        signals.append(
            RiskSignal(
                signal="rating-downgrade",
                weight=weight,
                detail=(
                    f"Rating {cp.prior_rating} -> {cp.rating} "
                    f"({down} notch(es) worse)."
                ),
            )
        )

    if total_exposure > _ZERO and share >= Decimal(str(settings.single_name_ceiling)):
        signals.append(
            RiskSignal(
                signal="single-name",
                weight=W_SINGLE_NAME,
                detail=(
                    f"Single-name concentration {share:.2%} at/above the ceiling "
                    f"{settings.single_name_ceiling:.0%} of total exposure."
                ),
            )
        )

    if cp.on_watch:
        signals.append(
            RiskSignal(
                signal="watch",
                weight=W_WATCH,
                detail="Counterparty is on the credit watch list.",
            )
        )

    score = min(100, sum(s.weight for s in signals))
    if score >= settings.alert_score:
        status = CounterpartyStatus.ALERT
    elif score >= settings.monitor_score:
        status = CounterpartyStatus.MONITOR
    else:
        status = CounterpartyStatus.CLEAR

    if signals:
        rationale = f"Score {score}: " + ", ".join(s.signal for s in signals) + "."
    else:
        rationale = "No credit-risk signal matched; line within appetite."

    return CounterpartyRisk(
        name=cp.name,
        status=status,
        score=score,
        signals=signals,
        exposure=cp.exposure,
        limit=cp.limit,
        utilisation=utilisation,
        rating=cp.rating,
        priorRating=cp.prior_rating,
        exposureShare=share,
        rationale=rationale,
    )


def analyze_concentration(
    counterparties: List[Counterparty], settings: Settings
) -> ConcentrationMetric:
    total = sum((c.exposure for c in counterparties), _ZERO)
    if total <= _ZERO:
        return ConcentrationMetric(
            totalExposure=_ZERO,
            hhi=_ZERO,
            singleNameShare=_ZERO,
            singleNameCounterparty="",
            topN=settings.top_n,
            topNShare=_ZERO,
            hhiBreach=False,
            singleNameBreach=False,
            topNBreach=False,
            rationale="No exposure in the portfolio.",
        )

    shares = [(c.name, _ratio(c.exposure, total)) for c in counterparties]
    hhi = sum((s * s for _, s in shares), _ZERO).quantize(_R6, rounding=ROUND_HALF_UP)
    top_name, single_share = max(shares, key=lambda x: x[1])
    ranked = sorted((s for _, s in shares), reverse=True)
    top_n_share = sum(ranked[: settings.top_n], _ZERO).quantize(
        _R4, rounding=ROUND_HALF_UP
    )

    hhi_breach = hhi >= Decimal(str(settings.hhi_ceiling))
    single_breach = single_share >= Decimal(str(settings.single_name_ceiling))
    top_breach = top_n_share >= Decimal(str(settings.top_n_share_ceiling))

    parts = []
    if hhi_breach:
        parts.append(f"HHI {hhi} >= {settings.hhi_ceiling}")
    if single_breach:
        parts.append(
            f"single-name {single_share:.2%} ({top_name}) >= "
            f"{settings.single_name_ceiling:.0%}"
        )
    if top_breach:
        parts.append(
            f"top-{settings.top_n} {top_n_share:.2%} >= "
            f"{settings.top_n_share_ceiling:.0%}"
        )
    rationale = (
        "Concentration breach: " + "; ".join(parts) + "."
        if parts
        else "Portfolio concentration within limits."
    )

    return ConcentrationMetric(
        totalExposure=total,
        hhi=hhi,
        singleNameShare=single_share,
        singleNameCounterparty=top_name,
        topN=settings.top_n,
        topNShare=top_n_share,
        hhiBreach=hhi_breach,
        singleNameBreach=single_breach,
        topNBreach=top_breach,
        rationale=rationale,
    )


_STATUS_ORDER = {
    CounterpartyStatus.ALERT: 0,
    CounterpartyStatus.MONITOR: 1,
    CounterpartyStatus.CLEAR: 2,
}


def assess_portfolio(
    counterparties: List[Counterparty], settings: Settings
) -> Tuple[List[CounterpartyRisk], ConcentrationMetric]:
    total = sum((c.exposure for c in counterparties), _ZERO)
    risks = [assess_counterparty(c, total, settings) for c in counterparties]
    risks.sort(key=lambda r: (_STATUS_ORDER[r.status], -r.score, r.name))
    concentration = analyze_concentration(counterparties, settings)
    return risks, concentration
