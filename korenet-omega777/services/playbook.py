"""Execution Playbook Scheduler — Automated phased deployment of capital.

DAY 1–7:    Phase 1 — Deploy liquidity, activate arbitrage, stabilise price
WEEK 2–4:   Phase 2 — Launch corridors, real trades
WEEK 4–8:   Phase 3 — Expand to Asia, scale volume
MONTH 2–3:  Phase 4 — Onboard sovereign, reserves allocated
MONTH 3–6:  Phase 5 — Reserve pool active, multi-asset backing
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class PhaseStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"


@dataclass
class PlaybookPhase:
    id: int
    name: str
    start_day: int
    end_day: int
    status: PhaseStatus = PhaseStatus.PENDING
    objectives: list[str] = field(default_factory=list)
    completed_objectives: list[str] = field(default_factory=list)

    @property
    def progress_pct(self) -> int:
        if not self.objectives:
            return 0
        return int(len(self.completed_objectives) / len(self.objectives) * 100)


class ExecutionPlaybook:
    """Manages the phased rollout of the Omega777 monetary system."""

    def __init__(self, start_timestamp: float | None = None) -> None:
        self._start = start_timestamp or time.time()
        self._phases: list[PlaybookPhase] = [
            PlaybookPhase(
                id=1, name="Liquidity & Stabilization", start_day=1, end_day=7,
                objectives=[
                    "deploy_liquidity_30m",
                    "activate_arbitrage_engine",
                    "stabilize_kusdv2_price",
                    "connect_4_exchanges",
                ],
            ),
            PlaybookPhase(
                id=2, name="Corridor Launch", start_day=8, end_day=28,
                objectives=[
                    "activate_africa_gulf_corridor",
                    "activate_gulf_asia_corridor",
                    "first_real_corridor_trade",
                    "achieve_1m_daily_volume",
                ],
            ),
            PlaybookPhase(
                id=3, name="Asia Expansion", start_day=29, end_day=56,
                objectives=[
                    "activate_asia_europe_corridor",
                    "scale_to_10m_daily_volume",
                    "onboard_3_asian_partners",
                    "deploy_additional_15m_liquidity",
                ],
            ),
            PlaybookPhase(
                id=4, name="Sovereign Onboarding", start_day=57, end_day=90,
                objectives=[
                    "onboard_first_sovereign",
                    "execute_mspa_contract",
                    "allocate_20m_sovereign_reserves",
                    "achieve_full_nav_backing",
                ],
            ),
            PlaybookPhase(
                id=5, name="Multi-Asset Reserve Pool", start_day=91, end_day=180,
                objectives=[
                    "activate_reserve_pool",
                    "achieve_multi_asset_backing",
                    "launch_bloc_expansion",
                    "achieve_100m_total_reserves",
                    "reach_global_monetary_loop",
                ],
            ),
        ]

    @property
    def current_day(self) -> int:
        return int((time.time() - self._start) / 86400) + 1

    @property
    def current_phase(self) -> PlaybookPhase | None:
        day = self.current_day
        for phase in self._phases:
            if phase.start_day <= day <= phase.end_day:
                return phase
        return self._phases[-1] if day > self._phases[-1].end_day else None

    def complete_objective(self, phase_id: int, objective: str) -> None:
        phase = next((p for p in self._phases if p.id == phase_id), None)
        if not phase:
            raise ValueError(f"unknown phase: {phase_id}")
        if objective not in phase.objectives:
            raise ValueError(f"unknown objective: {objective}")
        if objective not in phase.completed_objectives:
            phase.completed_objectives.append(objective)
            logger.info("objective_completed", phase=phase.name, objective=objective)

        if phase.progress_pct == 100:
            phase.status = PhaseStatus.COMPLETED
            logger.info("phase_completed", phase=phase.name)

    def activate_phase(self, phase_id: int) -> None:
        phase = next((p for p in self._phases if p.id == phase_id), None)
        if phase:
            phase.status = PhaseStatus.ACTIVE
            logger.info("phase_activated", phase=phase.name)

    def get_status(self) -> dict:
        return {
            "current_day": self.current_day,
            "current_phase": self.current_phase.name if self.current_phase else None,
            "phases": [
                {
                    "id": p.id,
                    "name": p.name,
                    "status": p.status,
                    "days": f"{p.start_day}-{p.end_day}",
                    "progress_pct": p.progress_pct,
                    "objectives": p.objectives,
                    "completed": p.completed_objectives,
                }
                for p in self._phases
            ],
        }
