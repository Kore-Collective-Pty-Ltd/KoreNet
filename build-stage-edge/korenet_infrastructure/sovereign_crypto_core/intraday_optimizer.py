"""Enhancement #26 — intraday liquidity optimizer.

Given an opening balance, a sequence of *committed* cashflow buckets (net
projected inflow/outflow per time slot) and a hard floor the projected balance
must never breach, schedule a set of *discretionary* outflows into feasible
slots so that the projected running balance stays ``>= floor`` at every slot.

Deterministic greedy: discretionary outflows are processed in a stable order
and each is placed in the earliest slot within its ``[earliest_slot,
latest_slot]`` window where the whole tail of the projected balance curve keeps
``>= floor`` after the placement.

Fail-closed:
  * the *committed* curve already breaches the floor (opening or any slot) →
    raises (the optimizer only adds outflows; it can never lift a breach);
  * any discretionary outflow cannot be placed anywhere in its window without
    breaching the floor → raises (no partial / best-effort scheduling).

Pure-stdlib, integer minor units only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping

from .errors import SovereignCoreError


class IntradayOptimizerError(SovereignCoreError):
    code = "INTRADAY_OPTIMIZER_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class CashflowBucket:
    slot: int
    net_flow_minor: int  # may be negative (net outflow) or positive (net inflow)

    def __post_init__(self) -> None:
        if self.slot < 0:
            raise IntradayOptimizerError("slot must be >= 0")


@dataclass(frozen=True)
class DiscretionaryOutflow:
    outflow_id: str
    amount_minor: int
    earliest_slot: int
    latest_slot: int

    def __post_init__(self) -> None:
        if not self.outflow_id:
            raise IntradayOptimizerError("outflow_id is required")
        if self.amount_minor <= 0:
            raise IntradayOptimizerError("amount_minor must be positive")
        if self.earliest_slot < 0:
            raise IntradayOptimizerError("earliest_slot must be >= 0")
        if self.latest_slot < self.earliest_slot:
            raise IntradayOptimizerError("latest_slot must be >= earliest_slot")


@dataclass(frozen=True)
class IntradaySchedule:
    placements: Mapping[str, int]  # outflow_id -> slot
    projected_close_minor: int
    min_projected_minor: int

    def to_dict(self) -> dict:
        return {
            "placements": dict(self.placements),
            "projected_close_minor": self.projected_close_minor,
            "min_projected_minor": self.min_projected_minor,
        }


class IntradayLiquidityOptimizer:
    def __init__(self, opening_balance_minor: int, floor_minor: int) -> None:
        if floor_minor < 0:
            raise IntradayOptimizerError("floor_minor must be >= 0")
        self._opening = int(opening_balance_minor)
        self._floor = int(floor_minor)

    def optimize(
        self,
        buckets: List[CashflowBucket],
        outflows: List[DiscretionaryOutflow],
    ) -> IntradaySchedule:
        net_by_slot: Dict[int, int] = {}
        for b in buckets:
            if b.slot in net_by_slot:
                raise IntradayOptimizerError(f"duplicate bucket for slot {b.slot}")
            net_by_slot[b.slot] = b.net_flow_minor

        max_slot = -1
        for s in net_by_slot:
            max_slot = max(max_slot, s)
        for o in outflows:
            max_slot = max(max_slot, o.latest_slot)
        if max_slot < 0:
            raise IntradayOptimizerError(
                "nothing to optimize: no buckets and no outflows"
            )

        # Opening balance is the balance *before* slot 0 and must not breach.
        if self._opening < self._floor:
            raise IntradayOptimizerError("opening balance already below floor")

        # Committed projected balance at the end of each slot.
        bal: List[int] = []
        running = self._opening
        for s in range(max_slot + 1):
            running += net_by_slot.get(s, 0)
            bal.append(running)
        for s, v in enumerate(bal):
            if v < self._floor:
                raise IntradayOptimizerError(
                    f"committed curve breaches floor at slot {s} "
                    f"({v} < {self._floor})"
                )

        # Deterministic processing order: tightest window first, then id.
        ordered = sorted(
            outflows,
            key=lambda o: (o.latest_slot, o.earliest_slot, o.outflow_id),
        )

        placements: Dict[str, int] = {}
        for o in ordered:
            if o.latest_slot > max_slot:
                # Defensive: max_slot already accounts for latest_slot.
                raise IntradayOptimizerError(
                    f"outflow {o.outflow_id} window exceeds horizon"
                )
            placed_slot = None
            for s in range(o.earliest_slot, o.latest_slot + 1):
                tail_min = min(bal[s:])
                if tail_min - o.amount_minor >= self._floor:
                    for t in range(s, max_slot + 1):
                        bal[t] -= o.amount_minor
                    placed_slot = s
                    break
            if placed_slot is None:
                raise IntradayOptimizerError(
                    f"cannot place outflow {o.outflow_id} "
                    f"({o.amount_minor}) without breaching floor"
                )
            placements[o.outflow_id] = placed_slot

        return IntradaySchedule(
            placements=dict(placements),
            projected_close_minor=bal[max_slot],
            min_projected_minor=min(bal),
        )
