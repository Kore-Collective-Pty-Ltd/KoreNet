# -*- coding: utf-8 -*-
"""Fleet-250 statutory remittance roster loading and aggregation."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from execute_payroll_statutory_remittance_sars_labour_v1 import (  # noqa: E402
    _load_fleet_250_roster,
    aggregate_statutory_remittance,
    execute_statutory_remittance,
)


def test_load_fleet_250_roster_has_250_with_amounts():
    employees, meta = _load_fleet_250_roster()
    assert meta["rosterCount"] == 250
    assert meta["loadedCount"] == 250
    assert meta["missingAmountCount"] == 0


def test_fleet_250_aggregate_zar_statutory_totals():
    employees, _ = _load_fleet_250_roster()
    agg = aggregate_statutory_remittance(
        employees,
        period="2026-06",
        run_id="TEST-FLEET-250",
        correlation_id="test-fleet-250",
        emp201_prn="PRN-202606-20260618",
    )
    assert agg["ok"] is True
    assert agg["employeeCount"] == 162
    assert Decimal(agg["sarsTotal"]) == Decimal("39025924.04")
    assert Decimal(agg["labourTotal"]) == Decimal("57386.88")
    assert agg["emp201Prn"] == "PRN-202606-20260618"


def test_dry_run_fleet_250_no_confirmation_required():
    report = execute_statutory_remittance(
        correlation_id="dry-run-fleet250",
        confirmation_phrase="",
        period="2026-06",
        fleet_250=True,
        dry_run=True,
    )
    assert report["ok"] is True
    assert report["status"] == "DRY_RUN"
    assert report["aggregate"]["employeeCount"] == 162
