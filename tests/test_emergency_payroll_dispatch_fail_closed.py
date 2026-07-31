from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "Scripts" / "execute_emergency_payroll_dispatch.py"
RUNBOOK_ID = "RB-EMERGENCY-PAYROLL-NEW-RUN-T0"
FINAL_RUNBOOK_ID = "RB-EMERGENCY-PAYRUN-FINAL-001"


def test_dispatch_fails_closed_without_real_settlement_adapter() -> None:
    env = os.environ.copy()
    env.update(
        {
            "REPO_ROOT": str(REPO),
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "bd31f95e-f88a-41af-a8bf-01a917623790",
            "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {"employeeId": "EMP-001", "period": "2026-07"}
            ),
        }
    )

    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "No downstream payroll settlement adapter is bound" in result.stderr
    assert "ACCEPTED_DISPATCHED" not in result.stdout
    assert "SUBMITTED" not in result.stdout


def _trial_roster(tmp_path: Path, *, canonical_koreid: str = "") -> Path:
    path = tmp_path / "crm-roster.json"
    path.write_text(
        json.dumps(
            {
                "all_employees": [
                    {
                        "beneficiaryId": "EMP-001",
                        "employeeNumber": "EMP-001",
                        "canonicalKoreId": canonical_koreid,
                        "amount": 1000,
                        "currency": "ZAR",
                        "email": "employee@example.invalid",
                        "destinationAccountNumber": "REDACTED",
                        "bic": "SBZAZAJJ",
                    },
                    {"beneficiaryId": "EMP-002", "amount": 2000, "currency": "ZAR"},
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


def _ready_trial_roster(tmp_path: Path) -> Path:
    path = tmp_path / "ready-crm-roster.json"
    registrations = {
        "eternal-gateway": "REGISTERED",
        "sovereign-gateway": "REGISTERED",
        "fastpass": "REGISTERED",
    }
    path.write_text(
        json.dumps(
            {
                "all_employees": [
                    {
                        "beneficiaryId": "EMP-001",
                        "employeeNumber": "EMP-001",
                        "canonicalKoreId": "30072608/01140001-3486-abcd-1234-0123456789ab",
                        "amount": 1000,
                        "currency": "ZAR",
                        "email": "employee@example.invalid",
                        "passport": True,
                        "biometrics": True,
                        "esim": True,
                        "treatyRegistrations": registrations,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


def test_final_trial_emp001_emits_no_instructions(tmp_path: Path) -> None:
    roster = _trial_roster(tmp_path)
    env = os.environ.copy()
    env.update(
        {
            "REPO_ROOT": str(REPO),
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp_path / "evidence"),
            "KORENET_RUNBOOK_ID": FINAL_RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "fd201168-bbd3-4c52-88b0-e2004d2c21cc",
            "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FINAL_RUNBOOK_ID}",
            "PAYROLL_TRIAL_ROSTER_FILE": str(roster),
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {"trialRun": True, "execute": False, "employeeIds": ["EMP-001"]}
            ),
        }
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "TRIAL_BLOCKED"
    assert payload["executionStatus"] == "NOT_EXECUTED"
    assert payload["instructionStatus"] == "NOT_SUBMITTED"
    assert payload["bankInstructionSent"] is False
    assert payload["paymentOrSettlementTriggered"] is False
    assert payload["crmRoster"]["total"] == 2
    assert payload["trialEmployeeIds"] == ["EMP-001"]
    assert "EMP-001 canonical KoreID missing or invalid" in payload["blockers"]
    assert payload["messageNormalization"]["supported"] == "pacs.008.001.08"


def test_final_trial_rejects_non_emp001_batch(tmp_path: Path) -> None:
    roster = _trial_roster(tmp_path)
    env = os.environ.copy()
    env.update(
        {
            "REPO_ROOT": str(REPO),
            "KORENET_RUNBOOK_ID": FINAL_RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "9becf8be-dc58-48b6-a875-6a6be1923226",
            "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FINAL_RUNBOOK_ID}",
            "PAYROLL_TRIAL_ROSTER_FILE": str(roster),
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {"trialRun": True, "execute": False, "employeeIds": ["EMP-002"]}
            ),
        }
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "restricted to EMP-001" in result.stderr


def test_final_trial_rejects_execute_true(tmp_path: Path) -> None:
    roster = _trial_roster(tmp_path)
    env = os.environ.copy()
    env.update(
        {
            "REPO_ROOT": str(REPO),
            "KORENET_RUNBOOK_ID": FINAL_RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "6f77bfea-f140-431c-8dda-193163fbd4ca",
            "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FINAL_RUNBOOK_ID}",
            "PAYROLL_TRIAL_ROSTER_FILE": str(roster),
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {"trialRun": True, "execute": True, "employeeIds": ["EMP-001"]}
            ),
        }
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "refusing execute=true" in result.stderr


def test_final_trial_ready_still_exits_nonzero_and_reports_not_executed(
    tmp_path: Path,
) -> None:
    roster = _ready_trial_roster(tmp_path)
    template = tmp_path / "Payslip_Template.docx"
    template.write_bytes(b"trial-template")
    env = os.environ.copy()
    env.update(
        {
            "REPO_ROOT": str(REPO),
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp_path / "evidence"),
            "KORENET_RUNBOOK_ID": FINAL_RUNBOOK_ID,
            "KORENET_CORRELATION_ID": "006fc9e0-da99-40df-a80a-509935d5d00e",
            "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FINAL_RUNBOOK_ID}",
            "PAYROLL_TRIAL_ROSTER_FILE": str(roster),
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(
                {
                    "trialRun": True,
                    "execute": False,
                    "employeeIds": ["EMP-001"],
                    "paymentRoute": "KOREID",
                    "payrollTemplatePath": str(template),
                    "topologyHydrationEvidence": "TOPOLOGY-RECEIPT-001",
                    "pathwaysClear": True,
                    "cardsVault": {"vault_id": "VLT-CARD-001"},
                    "vaultMasterSynced": True,
                    "vaultPairingsResolved": True,
                    "bopCode": "SALARY",
                    "purposeCode": "PAYROLL",
                    "emp201Prn": "EMP201-001",
                    "employmentContractRegistrationEvidence": "LABOUR-RECEIPT-001",
                }
            ),
        }
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "TRIAL_READY"
    assert payload["executionStatus"] == "NOT_EXECUTED"
    assert payload["instructionStatus"] == "NOT_SUBMITTED"
    assert payload["bankInstructionSent"] is False
