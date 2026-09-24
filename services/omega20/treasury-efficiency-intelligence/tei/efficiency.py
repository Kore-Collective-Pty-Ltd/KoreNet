"""Deterministic treasury-efficiency analysis (exact Decimal arithmetic).

Idle liquidity: idle = max(0, balance - committed - min_operating). A material
idle balance that has not moved for >= the idle-days threshold is IDLE; a
material idle balance yielding below the minimum benchmark is UNDERYIELDING.

Corridor cost: excess = cost_bps - benchmark_bps. A corridor whose excess is
above the tolerance is INEFFICIENT; estimated monthly overspend =
monthly_volume * excess_bps / 10000 (exact Decimal).

SHADOW-MODE: nothing is moved; findings feed PROPOSE-ONLY runbooks only.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    Account,
    AccountEfficiency,
    AccountStatus,
    Corridor,
    CorridorEfficiency,
    CorridorStatus,
)

_CENTS = Decimal("0.01")
_ZERO = Decimal("0")


def assess_account(a: Account, settings: Settings) -> AccountEfficiency:
    idle = a.balance - a.committed - a.min_operating
    if idle < _ZERO:
        idle = _ZERO
    idle = idle.quantize(_CENTS, rounding=ROUND_HALF_UP)

    material = idle >= settings.idle_materiality
    opportunity_bps = max(0, settings.min_yield_bps - a.yield_bps)

    if material and a.idle_days >= settings.idle_days_threshold:
        status = AccountStatus.IDLE
        rationale = (
            f"{idle} {a.currency} idle for {a.idle_days}d "
            f"(>= {settings.idle_days_threshold}d); no productive deployment."
        )
    elif material and a.yield_bps < settings.min_yield_bps:
        status = AccountStatus.UNDERYIELDING
        rationale = (
            f"{idle} {a.currency} idle yielding {a.yield_bps}bps "
            f"(< {settings.min_yield_bps}bps benchmark); {opportunity_bps}bps gap."
        )
    else:
        status = AccountStatus.OPTIMAL
        rationale = f"Deployable idle {idle} {a.currency} within efficient bounds."

    return AccountEfficiency(
        name=a.name,
        currency=a.currency,
        status=status,
        balance=a.balance,
        idleAmount=idle,
        idleDays=a.idle_days,
        yieldBps=a.yield_bps,
        opportunityBps=opportunity_bps,
        rationale=rationale,
    )


def assess_corridor(c: Corridor, settings: Settings) -> CorridorEfficiency:
    excess = c.cost_bps - c.benchmark_bps
    overspend = _ZERO
    if excess > 0:
        overspend = (c.monthly_volume * Decimal(excess) / Decimal(10000)).quantize(
            _CENTS, rounding=ROUND_HALF_UP
        )

    if excess > settings.corridor_tolerance_bps:
        status = CorridorStatus.INEFFICIENT
        rationale = (
            f"{c.pair} costs {c.cost_bps}bps vs {c.benchmark_bps}bps benchmark "
            f"(+{excess}bps > {settings.corridor_tolerance_bps}bps tolerance); "
            f"~{overspend} monthly overspend."
        )
    else:
        status = CorridorStatus.EFFICIENT
        rationale = (
            f"{c.pair} costs {c.cost_bps}bps, within {settings.corridor_tolerance_bps}"
            f"bps of the {c.benchmark_bps}bps benchmark."
        )

    return CorridorEfficiency(
        name=c.name,
        pair=c.pair,
        status=status,
        costBps=c.cost_bps,
        benchmarkBps=c.benchmark_bps,
        excessBps=excess,
        monthlyOverspend=overspend,
        rationale=rationale,
    )


def assess_accounts(
    accounts: List[Account], settings: Settings
) -> List[AccountEfficiency]:
    out = [assess_account(a, settings) for a in accounts]
    out.sort(key=lambda e: e.idle_amount, reverse=True)
    return out


def assess_corridors(
    corridors: List[Corridor], settings: Settings
) -> List[CorridorEfficiency]:
    out = [assess_corridor(c, settings) for c in corridors]
    out.sort(key=lambda e: e.monthly_overspend, reverse=True)
    return out
