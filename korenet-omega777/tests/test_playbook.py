"""Tests for Execution Playbook."""

import time
from decimal import Decimal

from services.playbook import ExecutionPlaybook, PhaseStatus


def test_playbook_initialization():
    playbook = ExecutionPlaybook()
    status = playbook.get_status()

    assert len(status["phases"]) == 5
    assert status["phases"][0]["name"] == "Liquidity & Stabilization"
    assert status["phases"][4]["name"] == "Multi-Asset Reserve Pool"


def test_current_day_calculation():
    # Start 3 days ago
    playbook = ExecutionPlaybook(start_timestamp=time.time() - (3 * 86400))
    assert playbook.current_day == 4  # Day 1 is start day


def test_phase_progress():
    playbook = ExecutionPlaybook()
    playbook.activate_phase(1)

    # Complete 2 of 4 objectives
    playbook.complete_objective(1, "deploy_liquidity_30m")
    playbook.complete_objective(1, "activate_arbitrage_engine")

    status = playbook.get_status()
    phase1 = status["phases"][0]
    assert phase1["progress_pct"] == 50
    assert phase1["status"] == PhaseStatus.ACTIVE


def test_phase_completion():
    playbook = ExecutionPlaybook()
    playbook.activate_phase(1)

    # Complete all objectives
    for obj in ["deploy_liquidity_30m", "activate_arbitrage_engine", "stabilize_kusdv2_price", "connect_4_exchanges"]:
        playbook.complete_objective(1, obj)

    status = playbook.get_status()
    phase1 = status["phases"][0]
    assert phase1["progress_pct"] == 100
    assert phase1["status"] == PhaseStatus.COMPLETED


def test_current_phase_at_day_1():
    playbook = ExecutionPlaybook(start_timestamp=time.time())
    assert playbook.current_phase is not None
    assert playbook.current_phase.name == "Liquidity & Stabilization"


def test_current_phase_at_week_3():
    # 15 days in
    playbook = ExecutionPlaybook(start_timestamp=time.time() - (14 * 86400))
    assert playbook.current_phase.name == "Corridor Launch"
