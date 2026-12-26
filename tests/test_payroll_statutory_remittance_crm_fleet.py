# -*- coding: utf-8 -*-
"""CRM fleet statutory remittance roster loading and aggregation.

The CRM is the authoritative source of the payroll roster. These tests run the
statutory aggregation against a curated, PII-stripped snapshot of the live CRM
ACTIVE payroll roster (tests/fixtures/payroll/crm_payroll_roster_snapshot.json,
329 rows at capture) rather than the retired fleet-250 evidence packs. The
pinned totals are recomputed deterministically from that snapshot; when the
roster materially changes, regenerate the snapshot and recompute the pins.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from execute_payroll_statutory_remittance_sars_labour_v1 import (  # noqa: E402
    _load_crm_snapshot_roster,
    aggregate_statutory_remittance,
    execute_statutory_remittance,
)

SNAPSHOT = REPO / "tests" / "fixtures" / "payroll" / "crm_payroll_roster_snapshot.json"


def test_crm_snapshot_roster_loads_fully_with_amounts():
    employees, meta = _load_crm_snapshot_roster(SNAPSHOT)
    assert meta["rosterCount"] == 329
    assert meta["loadedCount"] == 329
    assert meta["missingAmountCount"] == 0
    assert len(employees) == 329


def test_crm_fleet_aggregate_zar_statutory_totals():
    employees, _ = _load_crm_snapshot_roster(SNAPSHOT)
    agg = aggregate_statutory_remittance(
        employees,
        period="2026-12",
        run_id="TEST-CRM-FLEET",
        correlation_id="test-crm-fleet",
        emp201_prn="PRN-TEST-CRM-FLEET",
    )
    assert agg["ok"] is True
    assert agg["employeeCount"] == 240
    assert Decimal(agg["sarsTotal"]) == Decimal("55374876.00")
    assert Decimal(agg["labourTotal"]) == Decimal("85017.60")
    assert agg["emp201Prn"] == "PRN-TEST-CRM-FLEET"


def test_dry_run_crm_snapshot_no_confirmation_required():
    report = execute_statutory_remittance(
        correlation_id="dry-run-crm-fleet",
        confirmation_phrase="",
        period="2026-12",
        dry_run=True,
        crm_snapshot_path=SNAPSHOT,
    )
    assert report["ok"] is True
    assert report["status"] == "DRY_RUN"
    assert report["rosterMeta"]["rosterSource"] == "crm_snapshot"
    assert report["aggregate"]["employeeCount"] == 240


def test_snapshot_fixture_is_pii_stripped():
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert data["meta"]["rowCount"] == len(data["employees"])
    forbidden = {
        "email",
        "destinationAccountNumber",
        "account_number",
        "destinationAccountHolder",
    }
    for row in data["employees"]:
        assert not forbidden.intersection(row), f"PII field leaked into snapshot: {row}"
        assert set(row) == {"beneficiaryId", "amount", "currency"}
