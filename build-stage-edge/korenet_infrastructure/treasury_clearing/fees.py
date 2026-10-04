"""Enhancement #21 — Settlement Cost & Fee Analytics.

Attributes cost to each settled flow and aggregates it by rail, flow type and
corridor. Cost components:

  * rail fee        fixed + bps of amount (from the rail catalog / fee schedule)
  * bank charge     per-transaction correspondent/bank charge
  * fx friction     bps applied only when the corridor implies a currency cross
  * liquidity drag  bps on prefund/settlement funding held to service the flow
  * exception cost  flat cost booked against HELD/REJECTED instructions

All costs are integer minor units in the flow's currency (no float).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingControlOrchestrator, ClearingState
from .money import Money
from .routing import RailDecisionEngine


@dataclass
class FeeSchedule:
    default_fee_bps: int = 2
    default_fixed_fee_minor: int = 100
    bank_charge_minor: int = 50
    fx_friction_bps: int = 15
    liquidity_drag_bps: int = 1
    exception_cost_minor: int = 500

    def to_dict(self) -> dict:
        return {
            "default_fee_bps": self.default_fee_bps,
            "default_fixed_fee_minor": self.default_fixed_fee_minor,
            "bank_charge_minor": self.bank_charge_minor,
            "fx_friction_bps": self.fx_friction_bps,
            "liquidity_drag_bps": self.liquidity_drag_bps,
            "exception_cost_minor": self.exception_cost_minor,
        }


class FeeAnalyticsEngine:
    def __init__(
        self,
        orchestrator: ClearingControlOrchestrator,
        routing: RailDecisionEngine,
        schedule: Optional[FeeSchedule] = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._routing = routing
        self.schedule = schedule or FeeSchedule()

    def _rail_fee_minor(self, rail_name: str, amount: Money) -> int:
        for rail in self._routing.rails():
            if rail.name == rail_name:
                return rail.cost_minor(amount)
        # Fall back to the default schedule for unknown/internal rails.
        return self.schedule.default_fixed_fee_minor + (
            amount.minor * self.schedule.default_fee_bps
        ) // 10000

    def cost_for(self, inst) -> dict:
        amount = inst.amount
        rail_fee = self._rail_fee_minor(inst.rail, amount)
        bank_charge = self.schedule.bank_charge_minor
        # FX friction only when the corridor tag implies a cross (e.g. "ZAR/USD").
        fx_friction = 0
        if inst.corridor and "/" in inst.corridor:
            left, _, right = inst.corridor.partition("/")
            if left.strip().upper() != right.strip().upper():
                fx_friction = (amount.minor * self.schedule.fx_friction_bps) // 10000
        liquidity_drag = (amount.minor * self.schedule.liquidity_drag_bps) // 10000
        exception_cost = (
            self.schedule.exception_cost_minor
            if inst.state in (ClearingState.HELD, ClearingState.REJECTED)
            else 0
        )
        total = rail_fee + bank_charge + fx_friction + liquidity_drag + exception_cost
        return {
            "clearing_id": inst.clearing_id,
            "rail": inst.rail,
            "flow_type": inst.flow_type.value,
            "corridor": inst.corridor or "UNSPECIFIED",
            "currency": amount.currency,
            "amount_minor": amount.minor,
            "rail_fee_minor": rail_fee,
            "bank_charge_minor": bank_charge,
            "fx_friction_minor": fx_friction,
            "liquidity_drag_minor": liquidity_drag,
            "exception_cost_minor": exception_cost,
            "total_cost_minor": total,
        }

    def analytics(self) -> dict:
        instructions = [
            i for i in self._orchestrator.list_instructions()
            if i.state in (ClearingState.POSTED, ClearingState.HELD, ClearingState.REJECTED)
        ]
        rows = [self.cost_for(i) for i in instructions]
        by_rail: Dict[str, int] = {}
        by_flow: Dict[str, int] = {}
        by_corridor: Dict[str, int] = {}
        total = 0
        for r in rows:
            by_rail[r["rail"]] = by_rail.get(r["rail"], 0) + r["total_cost_minor"]
            by_flow[r["flow_type"]] = by_flow.get(r["flow_type"], 0) + r["total_cost_minor"]
            by_corridor[r["corridor"]] = by_corridor.get(r["corridor"], 0) + r["total_cost_minor"]
            total += r["total_cost_minor"]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "schedule": self.schedule.to_dict(),
            "instruction_count": len(rows),
            "total_cost_minor": total,
            "avg_cost_minor": (total // len(rows)) if rows else 0,
            "by_rail": by_rail,
            "by_flow_type": by_flow,
            "by_corridor": by_corridor,
            "rows": rows,
        }
