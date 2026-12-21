"""Deterministic customer-journey / CX scoring (the domain module).

Pure, side-effect-free functions computing per-funnel activation rate,
end-to-end conversion, worst-stage drop-off, cumulative time-to-value, friction
density and a per-stage friction/drop-off breakdown, combined into an exact
``Decimal`` risk/score and a HEALTHY / DEGRADED / FAILING status. No I/O, no
signing, no events.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    FrictionView,
    Funnel,
    FunnelScore,
    FunnelView,
    JourneyStatus,
    Stage,
    StageDropoff,
    StageFriction,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TWO_DP = Decimal("0.01")
_FOUR_DP = Decimal("0.0001")

# Risk weights (sum to 1.00). Activation (first-value) dominates; drop-off next;
# friction and time-to-value experience; end-to-end conversion last.
_W_ACTIVATION = Decimal("0.35")
_W_DROPOFF = Decimal("0.25")
_W_FRICTION = Decimal("0.15")
_W_TTV = Decimal("0.15")
_W_CONVERSION = Decimal("0.10")

# Status ordering for sorting (FAILING first, then DEGRADED, then HEALTHY).
_STATUS_ORDER = {
    JourneyStatus.FAILING: 0,
    JourneyStatus.DEGRADED: 1,
    JourneyStatus.HEALTHY: 2,
}


def _clamp(value: Decimal, low: Decimal = _ZERO, high: Decimal = _ONE) -> Decimal:
    if value < low:
        return low
    if value > high:
        return high
    return value


def rate(numerator: int, denominator: int) -> Decimal:
    """Exact ratio quantized to 4dp. denominator <= 0 -> 0."""
    if denominator <= 0:
        return _ZERO
    return (Decimal(numerator) / Decimal(denominator)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def dropoff_rate(entered: int, completed: int) -> Decimal:
    """Fraction of entrants who did NOT complete a stage. entered <= 0 -> 0."""
    if entered <= 0:
        return _ZERO
    missed = entered - completed
    if missed < 0:
        missed = 0
    return (Decimal(missed) / Decimal(entered)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def _ordered(funnel: Funnel) -> List[Stage]:
    return sorted(funnel.stages, key=lambda s: (int(s.order), s.stage_id))


def _activation_stage(stages: List[Stage], activation_stage_id: str) -> Stage:
    if activation_stage_id:
        for s in stages:
            if s.stage_id == activation_stage_id:
                return s
    return stages[-1]


def _worst_dropoff(stages: List[Stage]) -> Tuple[str, Decimal]:
    worst_id = ""
    worst = _ZERO
    for s in stages:
        d = dropoff_rate(int(s.entered), int(s.completed))
        if d > worst or worst_id == "":
            worst = d
            worst_id = s.stage_id
    return worst_id, worst


def score_funnel(funnel: Funnel, settings: Settings) -> FunnelScore:
    """Score one funnel deterministically."""
    stages = _ordered(funnel)
    journey_key = f"{funnel.segment}:{funnel.channel}:{funnel.cohort}"
    min_act = funnel.sla_min_activation_rate or settings.min_activation_rate
    max_drop = funnel.sla_max_dropoff_rate or settings.max_dropoff_rate

    if not stages:
        return FunnelScore(
            funnelId=funnel.funnel_id,
            segment=funnel.segment,
            channel=funnel.channel,
            cohort=funnel.cohort,
            journeyKey=journey_key,
            status=JourneyStatus.HEALTHY,
            stageCount=0,
            entrants=0,
            conversionRate=_ZERO,
            minConversionRate=settings.min_conversion_rate,
            conversionWeak=False,
            activationStageId=funnel.activation_stage_id,
            activationRate=_ZERO,
            minActivationRate=min_act,
            activationBreach=False,
            worstDropoffStageId="",
            worstDropoffRate=_ZERO,
            maxDropoffRate=max_drop,
            dropoffBreach=False,
            dropoffWarn=False,
            timeToValueHours=_ZERO,
            maxTimeToValueHours=settings.max_time_to_value_hours,
            ttvBreach=False,
            frictionDensity=_ZERO,
            frictionCeiling=settings.friction_ceiling,
            frictionBreach=False,
            totalFrictionEvents=0,
            score=_ONE.quantize(_TWO_DP),
            rationale="no journey stages observed",
        )

    entrants = int(stages[0].entered)
    activation = _activation_stage(stages, funnel.activation_stage_id)
    conversion = rate(int(stages[-1].completed), entrants)
    activation_rate = rate(int(activation.completed), entrants)
    worst_stage_id, worst_drop = _worst_dropoff(stages)

    # Cumulative time-to-value: sum median time-in-stage up to & including the
    # activation stage (in funnel order).
    ttv = _ZERO
    for s in stages:
        ttv += s.median_time_in_stage_hours
        if s.stage_id == activation.stage_id:
            break

    total_friction = sum(int(s.friction_events) for s in stages)
    friction_density = (
        (Decimal(total_friction) / Decimal(entrants)).quantize(
            _FOUR_DP, rounding=ROUND_HALF_UP
        )
        if entrants > 0
        else _ZERO
    )

    if entrants <= 0:
        return FunnelScore(
            funnelId=funnel.funnel_id,
            segment=funnel.segment,
            channel=funnel.channel,
            cohort=funnel.cohort,
            journeyKey=journey_key,
            status=JourneyStatus.HEALTHY,
            stageCount=len(stages),
            entrants=0,
            conversionRate=_ZERO,
            minConversionRate=settings.min_conversion_rate,
            conversionWeak=False,
            activationStageId=activation.stage_id,
            activationRate=_ZERO,
            minActivationRate=min_act,
            activationBreach=False,
            worstDropoffStageId=worst_stage_id,
            worstDropoffRate=_ZERO,
            maxDropoffRate=max_drop,
            dropoffBreach=False,
            dropoffWarn=False,
            timeToValueHours=ttv,
            maxTimeToValueHours=settings.max_time_to_value_hours,
            ttvBreach=False,
            frictionDensity=_ZERO,
            frictionCeiling=settings.friction_ceiling,
            frictionBreach=False,
            totalFrictionEvents=total_friction,
            score=_ONE.quantize(_TWO_DP),
            rationale="no journey entrants observed",
        )

    activation_breach = activation_rate < min_act
    dropoff_breach = worst_drop > max_drop
    friction_breach = friction_density > settings.friction_ceiling
    ttv_breach = ttv > settings.max_time_to_value_hours
    conversion_weak = conversion < settings.min_conversion_rate
    dropoff_warn = (
        worst_drop > (settings.dropoff_warn_ratio * max_drop) and not dropoff_breach
    )

    # ---- Per-dimension risk (0..1, higher is worse) ----------------------
    if min_act > _ZERO and activation_rate < min_act:
        risk_activation = _clamp((min_act - activation_rate) / min_act)
    else:
        risk_activation = _ZERO

    if max_drop > _ZERO:
        risk_dropoff = _clamp((worst_drop / max_drop) - _ONE)
    else:
        risk_dropoff = _ZERO

    if settings.friction_ceiling > _ZERO:
        risk_friction = _clamp((friction_density / settings.friction_ceiling) - _ONE)
    else:
        risk_friction = _ZERO

    if settings.max_time_to_value_hours > _ZERO:
        risk_ttv = _clamp((ttv / settings.max_time_to_value_hours) - _ONE)
    else:
        risk_ttv = _ZERO

    if (
        settings.min_conversion_rate > _ZERO
        and conversion < settings.min_conversion_rate
    ):
        risk_conversion = _clamp(
            (settings.min_conversion_rate - conversion) / settings.min_conversion_rate
        )
    else:
        risk_conversion = _ZERO

    weighted_risk = (
        _W_ACTIVATION * risk_activation
        + _W_DROPOFF * risk_dropoff
        + _W_FRICTION * risk_friction
        + _W_TTV * risk_ttv
        + _W_CONVERSION * risk_conversion
    )
    score = _clamp(_ONE - weighted_risk).quantize(_TWO_DP, rounding=ROUND_HALF_UP)

    # ---- Status ----------------------------------------------------------
    sla_breach = activation_breach or dropoff_breach
    if sla_breach:
        status = JourneyStatus.FAILING
    elif friction_breach or ttv_breach or dropoff_warn or conversion_weak:
        status = JourneyStatus.DEGRADED
    else:
        status = JourneyStatus.HEALTHY

    rationale = _rationale(
        status=status,
        activation_rate=activation_rate,
        min_act=min_act,
        activation_breach=activation_breach,
        worst_drop=worst_drop,
        max_drop=max_drop,
        dropoff_breach=dropoff_breach,
        dropoff_warn=dropoff_warn,
        friction_breach=friction_breach,
        ttv=ttv,
        ttv_breach=ttv_breach,
        conversion=conversion,
        conversion_weak=conversion_weak,
    )

    return FunnelScore(
        funnelId=funnel.funnel_id,
        segment=funnel.segment,
        channel=funnel.channel,
        cohort=funnel.cohort,
        journeyKey=journey_key,
        status=status,
        stageCount=len(stages),
        entrants=entrants,
        conversionRate=conversion,
        minConversionRate=settings.min_conversion_rate,
        conversionWeak=conversion_weak,
        activationStageId=activation.stage_id,
        activationRate=activation_rate,
        minActivationRate=min_act,
        activationBreach=activation_breach,
        worstDropoffStageId=worst_stage_id,
        worstDropoffRate=worst_drop,
        maxDropoffRate=max_drop,
        dropoffBreach=dropoff_breach,
        dropoffWarn=dropoff_warn,
        timeToValueHours=ttv,
        maxTimeToValueHours=settings.max_time_to_value_hours,
        ttvBreach=ttv_breach,
        frictionDensity=friction_density,
        frictionCeiling=settings.friction_ceiling,
        frictionBreach=friction_breach,
        totalFrictionEvents=total_friction,
        score=score,
        rationale=rationale,
    )


def _rationale(
    *,
    status: JourneyStatus,
    activation_rate: Decimal,
    min_act: Decimal,
    activation_breach: bool,
    worst_drop: Decimal,
    max_drop: Decimal,
    dropoff_breach: bool,
    dropoff_warn: bool,
    friction_breach: bool,
    ttv: Decimal,
    ttv_breach: bool,
    conversion: Decimal,
    conversion_weak: bool,
) -> str:
    parts: List[str] = []
    if activation_breach:
        parts.append(f"activation rate {activation_rate} below floor {min_act}")
    if dropoff_breach:
        parts.append(f"worst-stage drop-off {worst_drop} over ceiling {max_drop}")
    elif dropoff_warn:
        parts.append(
            f"worst-stage drop-off {worst_drop} approaching ceiling {max_drop}"
        )
    if friction_breach:
        parts.append("friction density over ceiling")
    if ttv_breach:
        parts.append(f"time-to-value {ttv}h over target")
    if conversion_weak:
        parts.append(f"end-to-end conversion {conversion} below floor")
    if not parts:
        return "within all activation, drop-off and experience thresholds"
    return "; ".join(parts)


def score_funnels(funnels: List[Funnel], settings: Settings) -> List[FunnelScore]:
    """Score all funnels, worst status first then lowest score."""
    scored = [score_funnel(f, settings) for f in funnels]
    scored.sort(key=lambda s: (_STATUS_ORDER[s.status], s.score, s.funnel_id))
    return scored


def dropoff_views(funnels: List[Funnel], settings: Settings) -> List[FunnelView]:
    """Per-stage drop-off breakdown per funnel."""
    views: List[FunnelView] = []
    for funnel in funnels:
        stages = _ordered(funnel)
        scored = score_funnel(funnel, settings)
        stage_rows = [
            StageDropoff(
                stageId=s.stage_id,
                name=s.name,
                order=int(s.order),
                entered=int(s.entered),
                completed=int(s.completed),
                dropoffRate=dropoff_rate(int(s.entered), int(s.completed)),
            )
            for s in stages
        ]
        views.append(
            FunnelView(
                funnelId=funnel.funnel_id,
                journeyKey=scored.journey_key,
                stageCount=scored.stage_count,
                conversionRate=scored.conversion_rate,
                activationRate=scored.activation_rate,
                timeToValueHours=scored.time_to_value_hours,
                worstDropoffStageId=scored.worst_dropoff_stage_id,
                worstDropoffRate=scored.worst_dropoff_rate,
                dropoffBreach=scored.dropoff_breach,
                stages=stage_rows,
            )
        )
    return views


def friction_views(funnels: List[Funnel], settings: Settings) -> List[FrictionView]:
    """Per-stage friction breakdown per funnel."""
    views: List[FrictionView] = []
    for funnel in funnels:
        stages = _ordered(funnel)
        scored = score_funnel(funnel, settings)
        entrants = int(stages[0].entered) if stages else 0
        top_id = ""
        top_events = 0
        stage_rows: List[StageFriction] = []
        for s in stages:
            events = int(s.friction_events)
            stage_rows.append(
                StageFriction(
                    stageId=s.stage_id,
                    name=s.name,
                    order=int(s.order),
                    entered=int(s.entered),
                    frictionEvents=events,
                    frictionRate=rate(events, int(s.entered)),
                )
            )
            if events > top_events or top_id == "":
                top_events = events
                top_id = s.stage_id
        views.append(
            FrictionView(
                funnelId=funnel.funnel_id,
                journeyKey=scored.journey_key,
                frictionDensity=scored.friction_density,
                frictionCeiling=scored.friction_ceiling,
                frictionBreach=scored.friction_breach,
                totalFrictionEvents=scored.total_friction_events,
                entrants=entrants,
                topFrictionStageId=top_id,
                topFrictionStageEvents=top_events,
                stages=stage_rows,
            )
        )
    return views
