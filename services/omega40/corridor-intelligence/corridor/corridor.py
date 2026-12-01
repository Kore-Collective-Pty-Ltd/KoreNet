"""Deterministic corridor performance scoring (the domain module).

Pure, side-effect-free functions computing per-corridor success rate, latency
percentiles/conformance, cost efficiency, FX-spread competitiveness and a
tail-latency reliability proxy, combined into an exact ``Decimal`` risk/score
and a HEALTHY / DEGRADED / FAILING status. No I/O, no signing, no events.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    Corridor,
    CorridorLatency,
    CorridorScore,
    CorridorStatus,
    RouteRecommendation,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TWO_DP = Decimal("0.01")
_FOUR_DP = Decimal("0.0001")

# Risk weights (sum to 1.00). Success (reliability) dominates; latency next;
# cost and spread economics; tail-latency variance last.
_W_SUCCESS = Decimal("0.35")
_W_LATENCY = Decimal("0.25")
_W_COST = Decimal("0.15")
_W_SPREAD = Decimal("0.15")
_W_RELIABILITY = Decimal("0.10")

# Status ordering for sorting (FAILING first, then DEGRADED, HEALTHY, IDLE).
_STATUS_ORDER = {
    CorridorStatus.FAILING: 0,
    CorridorStatus.DEGRADED: 1,
    CorridorStatus.HEALTHY: 2,
    CorridorStatus.IDLE: 3,
}


def _clamp(value: Decimal, low: Decimal = _ZERO, high: Decimal = _ONE) -> Decimal:
    if value < low:
        return low
    if value > high:
        return high
    return value


def percentile(samples: List[int], pct: int) -> int:
    """Nearest-rank percentile (deterministic). Empty -> 0."""
    if not samples:
        return 0
    ordered = sorted(int(s) for s in samples)
    if pct <= 0:
        return ordered[0]
    if pct >= 100:
        return ordered[-1]
    n = len(ordered)
    # Nearest-rank: rank = ceil(pct/100 * n), 1-based.
    rank = (pct * n + 99) // 100
    if rank < 1:
        rank = 1
    if rank > n:
        rank = n
    return ordered[rank - 1]


def success_rate(successes: int, total: int) -> Decimal:
    """Exact success ratio quantized to 4dp. total <= 0 -> 0."""
    if total <= 0:
        return _ZERO
    return (Decimal(successes) / Decimal(total)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def _resolve_percentiles(c: Corridor) -> tuple[int, int, int]:
    p50 = c.p50_ms if c.p50_ms is not None else percentile(c.latency_samples_ms, 50)
    p95 = c.p95_ms if c.p95_ms is not None else percentile(c.latency_samples_ms, 95)
    p99 = c.p99_ms if c.p99_ms is not None else percentile(c.latency_samples_ms, 99)
    return int(p50), int(p95), int(p99)


def _tail_ratio(p50: int, p99: int) -> Decimal:
    if p50 <= 0:
        return _ZERO
    return (Decimal(p99) / Decimal(p50)).quantize(_TWO_DP, rounding=ROUND_HALF_UP)


def score_corridor(c: Corridor, settings: Settings) -> CorridorScore:
    """Score one corridor deterministically."""
    total = int(c.total)
    successes = int(c.successes)
    failures = int(c.failures)
    if total <= 0:
        total = successes + failures
    has_observations = total > 0
    sr = success_rate(successes, total)

    p50, p95, p99 = _resolve_percentiles(c)

    min_sr = c.sla_min_success_rate or settings.min_success_rate
    target_p95 = c.sla_max_p95_ms or settings.max_p95_latency_ms
    cost = c.avg_cost_ratio
    spread = c.fx_spread_bps
    tail = _tail_ratio(p50, p99)

    latency_breach = p95 > target_p95
    cost_breach = cost > settings.cost_ceiling_ratio
    spread_breach = spread > settings.max_fx_spread_bps
    headroom = target_p95 - p95

    warn_latency = (
        Decimal(p95) > (settings.latency_warn_ratio * Decimal(target_p95))
        and not latency_breach
    )
    tail_elevated = tail >= settings.max_tail_ratio

    # ---- Per-dimension risk (0..1, higher is worse) ----------------------
    if has_observations and min_sr > _ZERO and sr < min_sr:
        risk_success = _clamp((min_sr - sr) / min_sr)
    else:
        risk_success = _ZERO

    if target_p95 > 0:
        risk_latency = _clamp((Decimal(p95) / Decimal(target_p95)) - _ONE)
    else:
        risk_latency = _ZERO

    if settings.cost_ceiling_ratio > _ZERO:
        risk_cost = _clamp((cost / settings.cost_ceiling_ratio) - _ONE)
    else:
        risk_cost = _ZERO

    if settings.max_fx_spread_bps > _ZERO:
        risk_spread = _clamp((spread / settings.max_fx_spread_bps) - _ONE)
    else:
        risk_spread = _ZERO

    # Reliability variance proxy: tail ratio 1x -> 0 risk, ceiling -> full risk.
    if settings.max_tail_ratio > _ONE:
        risk_reliability = _clamp((tail - _ONE) / (settings.max_tail_ratio - _ONE))
    else:
        risk_reliability = _ZERO

    weighted_risk = (
        _W_SUCCESS * risk_success
        + _W_LATENCY * risk_latency
        + _W_COST * risk_cost
        + _W_SPREAD * risk_spread
        + _W_RELIABILITY * risk_reliability
    )
    score = _clamp(_ONE - weighted_risk).quantize(_TWO_DP, rounding=ROUND_HALF_UP)

    # ---- Status ----------------------------------------------------------
    sla_breach = (has_observations and sr < min_sr) or latency_breach
    if not has_observations:
        status = CorridorStatus.IDLE
    elif sla_breach:
        status = CorridorStatus.FAILING
    elif cost_breach or spread_breach or warn_latency or tail_elevated:
        status = CorridorStatus.DEGRADED
    else:
        status = CorridorStatus.HEALTHY

    rationale = _rationale(
        status=status,
        sr=sr,
        min_sr=min_sr,
        p95=p95,
        target_p95=target_p95,
        latency_breach=latency_breach,
        warn_latency=warn_latency,
        cost_breach=cost_breach,
        spread_breach=spread_breach,
        tail=tail,
        tail_elevated=tail_elevated,
    )
    if status == CorridorStatus.IDLE:
        rationale = (
            "no transactions observed in window; "
            "success-rate SLA not assessable"
        )

    route_key = f"{c.source}->{c.destination}:{c.currency_pair}"

    return CorridorScore(
        corridorId=c.corridor_id,
        source=c.source,
        destination=c.destination,
        currencyPair=c.currency_pair,
        rail=c.rail,
        routeKey=route_key,
        status=status,
        total=total,
        successes=successes,
        failures=failures,
        successRate=sr,
        p50Ms=p50,
        p95Ms=p95,
        p99Ms=p99,
        targetP95Ms=target_p95,
        latencyBreach=latency_breach,
        latencyHeadroomMs=headroom,
        tailRatio=tail,
        costRatio=cost,
        costBreach=cost_breach,
        fxSpreadBps=spread,
        spreadBreach=spread_breach,
        score=score,
        rationale=rationale,
    )


def _rationale(
    *,
    status: CorridorStatus,
    sr: Decimal,
    min_sr: Decimal,
    p95: int,
    target_p95: int,
    latency_breach: bool,
    warn_latency: bool,
    cost_breach: bool,
    spread_breach: bool,
    tail: Decimal,
    tail_elevated: bool,
) -> str:
    parts: List[str] = []
    if sr < min_sr:
        parts.append(f"success rate {sr} below floor {min_sr}")
    if latency_breach:
        parts.append(f"p95 {p95}ms over target {target_p95}ms")
    elif warn_latency:
        parts.append(f"p95 {p95}ms approaching target {target_p95}ms")
    if cost_breach:
        parts.append("cost ratio over ceiling")
    if spread_breach:
        parts.append("FX spread over ceiling")
    if tail_elevated:
        parts.append(f"tail ratio {tail} elevated")
    if not parts:
        return "within all SLA and economic thresholds"
    return "; ".join(parts)


def score_corridors(
    corridors: List[Corridor], settings: Settings
) -> List[CorridorScore]:
    """Score all corridors, worst status first then lowest score."""
    scored = [score_corridor(c, settings) for c in corridors]
    scored.sort(key=lambda s: (_STATUS_ORDER[s.status], s.score, s.corridor_id))
    return scored


def latency_view(scores: List[CorridorScore]) -> List[CorridorLatency]:
    """Project scored corridors into a latency-SLA conformance view."""
    return [
        CorridorLatency(
            corridorId=s.corridor_id,
            routeKey=s.route_key,
            p50Ms=s.p50_ms,
            p95Ms=s.p95_ms,
            p99Ms=s.p99_ms,
            targetP95Ms=s.target_p95_ms,
            breach=s.latency_breach,
            headroomMs=s.latency_headroom_ms,
            tailRatio=s.tail_ratio,
        )
        for s in scores
    ]


def route_recommendations(
    scores: List[CorridorScore],
) -> List[RouteRecommendation]:
    """Group scored corridors by route and rank alternatives.

    For each route (source->destination:currencyPair) the highest-scoring
    corridor is preferred. A reroute is advised when a FAILING corridor exists
    on the route and a strictly-healthier alternative is available, or when
    every corridor on the route is FAILING (no in-network healthy option).
    """
    groups: dict[str, List[CorridorScore]] = {}
    order: List[str] = []
    for s in scores:
        if s.route_key not in groups:
            groups[s.route_key] = []
            order.append(s.route_key)
        groups[s.route_key].append(s)

    recommendations: List[RouteRecommendation] = []
    for route_key in order:
        members = sorted(
            groups[route_key],
            key=lambda s: (-s.score, s.corridor_id),
        )
        preferred = members[0]
        has_failing = any(m.status == CorridorStatus.FAILING for m in members)
        all_failing = all(m.status == CorridorStatus.FAILING for m in members)

        if all_failing:
            reroute = True
            rationale = (
                "every corridor on this route is FAILING; reroute out of network"
            )
        elif has_failing and preferred.status != CorridorStatus.FAILING:
            reroute = True
            rationale = (
                f"shift traffic to {preferred.corridor_id} "
                f"({preferred.rail}); a FAILING alternative is in use"
            )
        else:
            reroute = False
            rationale = (
                f"{preferred.corridor_id} ({preferred.rail}) is the preferred "
                f"corridor on this route"
            )

        recommendations.append(
            RouteRecommendation(
                routeKey=route_key,
                source=preferred.source,
                destination=preferred.destination,
                currencyPair=preferred.currency_pair,
                candidates=[m.corridor_id for m in members],
                preferredCorridorId=preferred.corridor_id,
                preferredRail=preferred.rail,
                preferredStatus=preferred.status,
                preferredScore=preferred.score,
                rerouteAdvised=reroute,
                rationale=rationale,
            )
        )
    return recommendations
