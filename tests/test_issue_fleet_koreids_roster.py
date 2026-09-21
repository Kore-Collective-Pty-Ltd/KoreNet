from __future__ import annotations

import json

import pytest

from Scripts import issue_fleet_koreids


def test_load_workforce_roster_includes_every_unique_employee(tmp_path, monkeypatch):
    roster_path = tmp_path / "roster.json"
    roster_path.write_text(
        json.dumps(
            [
                {
                    "employee_id": "EMP-001",
                    "full_name": "Bryan Wayne Maiden",
                    "email": "BRYAN@KORENET.CLOUD",
                },
                {
                    "employee_id": "EMP-005",
                    "full_name": "Guy R Vandal",
                    "email": "guy@korenet.cloud",
                },
                {
                    "employee_id": "EMP-TEST-999",
                    "full_name": "Synthetic Test Employee",
                    "email": "TEST@EXAMPLE.INVALID",
                },
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(issue_fleet_koreids, "WORKFORCE_ROSTER_JSON", roster_path)

    users = issue_fleet_koreids._load_workforce_roster()

    assert users == [
        {
            "slug": "bryan-maiden",
            "name": "Bryan Wayne Maiden",
            "employee_id": "EMP-001",
            "email": "bryan@korenet.cloud",
        },
        {
            "slug": "guy-vandal",
            "name": "Guy R Vandal",
            "employee_id": "EMP-005",
            "email": "guy@korenet.cloud",
        },
        {
            "slug": "employee-emp-test-999",
            "name": "Synthetic Test Employee",
            "employee_id": "EMP-TEST-999",
            "email": "test@example.invalid",
        },
    ]


def test_load_workforce_roster_rejects_duplicate_employee_ids(tmp_path, monkeypatch):
    roster_path = tmp_path / "roster.json"
    roster_path.write_text(
        json.dumps(
            [
                {"employee_id": "EMP-001", "full_name": "One", "email": "one@example.com"},
                {"employee_id": "emp-001", "full_name": "Two", "email": "two@example.com"},
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(issue_fleet_koreids, "WORKFORCE_ROSTER_JSON", roster_path)

    with pytest.raises(ValueError, match="Duplicate workforce employee_id: EMP-001"):
        issue_fleet_koreids._load_workforce_roster()