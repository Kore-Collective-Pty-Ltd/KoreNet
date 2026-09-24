# -*- coding: utf-8 -*-
"""Tests for pending payroll salary import helpers."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (
    detect_new_payroll_employees,
    imported_beneficiary_ids_from_registry,
    load_pending_secondary_employees,
)


def test_imported_beneficiary_ids_from_registry_nested_employees():
    registry = {
        "imports": [
            {
                "batchId": "IMP-1",
                "employees": [
                    {"beneficiaryId": "EMP-111111"},
                    {"beneficiaryId": "EMP-222222"},
                ],
            },
            {
                "batchId": "IMP-2",
                "employees": [{"beneficiaryId": "EMP-333333"}],
            },
        ]
    }
    assert imported_beneficiary_ids_from_registry(registry) == {
        "EMP-111111",
        "EMP-222222",
        "EMP-333333",
    }


def test_detect_new_payroll_employees_includes_secondary_config(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "e2e.yaml"
    last_run = tmp_path / "last-run.json"
    last_run.write_text(
        json.dumps(
            {
                "6_runbook_id": "EPR-TEST",
                "4_employee_payment_summary": [
                    {"beneficiary_id": "EMP-001", "status": "SETTLED", "amount": 1, "currency": "ZAR"}
                ],
            }
        ),
        encoding="utf-8",
    )
    cfg.write_text(
        yaml.safe_dump(
            {
                "defaults": {
                    "priorPayrollRunbook": "EPR-TEST",
                    "lastRunArtifact": str(last_run),
                },
                "payrollHeadcount": {
                    "expectedFleetTotal": 4,
                    "expectedNewEmployees": 3,
                },
                "pendingSecondaryImport": {
                    "expectedCount": 2,
                    "employees": [
                        {
                            "beneficiaryId": "EMP-SECOND-1",
                            "name": "Early Arrival One",
                            "amount": 1000,
                            "currency": "ZAR",
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "korenet_infrastructure.sovereign.emergency_payroll_new_employees.load_crm_roster_beneficiary_ids",
        lambda env=None: [
            {"beneficiaryId": "EMP-001", "name": "Settled", "amount": 1, "currency": "ZAR"},
            {"beneficiaryId": "EMP-CRM-NEW", "name": "CRM New", "amount": 2000, "currency": "ZAR"},
        ],
    )

    report = detect_new_payroll_employees(config_path=cfg, last_run_path=last_run, prior_runbook="EPR-TEST")
    ids = {row["beneficiaryId"] for row in report["newEmployees"]}
    assert ids == {"EMP-CRM-NEW", "EMP-SECOND-1"}
    assert report["headcountGap"]["newEmployeeShortfall"] == 1
    assert report["headcountGap"]["fleetTotalShortfall"] == 1
    assert load_pending_secondary_employees(cfg)[0]["beneficiaryId"] == "EMP-SECOND-1"
