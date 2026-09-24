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


def _users_in_plan(tmp_path, monkeypatch, rows):
    roster_path = tmp_path / "roster.json"
    roster_path.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(issue_fleet_koreids, "WORKFORCE_ROSTER_JSON", roster_path)
    monkeypatch.setattr(issue_fleet_koreids, "_load_registry_agents", lambda: [])
    return {p["slug"]: p for p in issue_fleet_koreids._plan() if p["kind"] == "user"}


def test_plan_keeps_lara_on_her_issued_slug_with_her_mailbox_email(
    tmp_path, monkeypatch
):
    users = _users_in_plan(
        tmp_path,
        monkeypatch,
        [
            {
                "employee_id": "EMP-004",
                "full_name": "Lara Lavi",
                "email": "lara.lavi@korenet.cloud",
            }
        ],
    )

    assert users["employee-emp-004"]["email"] == "lara@korenet.cloud"
    assert users["employee-emp-004"]["employeeId"] == "EMP-004"


def test_plan_adds_directory_only_person_without_an_employee_id(tmp_path, monkeypatch):
    users = _users_in_plan(
        tmp_path,
        monkeypatch,
        [
            {
                "employee_id": "EMP-001",
                "full_name": "Bryan Wayne Maiden",
                "email": "bryan@korenet.cloud",
            }
        ],
    )

    luke = users["luke-lee"]
    assert luke["email"] == "luke@korenet.cloud"
    assert luke["entraObjectId"] == "ebc4a742-af77-4bbe-baf4-b52832e5db03"
    assert "employeeId" not in luke


def test_plan_does_not_duplicate_a_directory_only_slug(tmp_path, monkeypatch):
    monkeypatch.setattr(
        issue_fleet_koreids,
        "DIRECTORY_ONLY_PEOPLE",
        [
            {
                "slug": "bryan-maiden",
                "name": "Dup",
                "email": "dup@example.invalid",
                "entra_object_id": "x",
            }
        ],
    )
    roster_path = tmp_path / "roster.json"
    roster_path.write_text(
        json.dumps(
            [
                {
                    "employee_id": "EMP-001",
                    "full_name": "Bryan Wayne Maiden",
                    "email": "bryan@korenet.cloud",
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(issue_fleet_koreids, "WORKFORCE_ROSTER_JSON", roster_path)
    monkeypatch.setattr(issue_fleet_koreids, "_load_registry_agents", lambda: [])

    matches = [p for p in issue_fleet_koreids._plan() if p["slug"] == "bryan-maiden"]
    assert len(matches) == 1
    assert matches[0]["email"] == "bryan@korenet.cloud"
