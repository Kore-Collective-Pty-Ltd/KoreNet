import json
from pathlib import Path

from Scripts.generate_crm_roster_payslips import generate


def test_generates_draft_payslips_and_blocks_emp201(tmp_path: Path) -> None:
    roster = tmp_path / "roster.json"
    roster.write_text(json.dumps({"total":1,"employees":[{"employee_id":"EMP-1","full_name":"Test Employee","currency":"ZAR","salary_usd":"100.00"}]}), encoding="utf-8")
    result = generate(roster, tmp_path / "out", "NOT_CONFIRMED")
    assert result["employeeCount"] == 1
    assert result["status"] == "DRAFT_NOT_EXECUTED"
    blocker = json.loads((tmp_path / "out" / "00_STATUTORY" / "EMP201_NOT_READY.json").read_text())
    assert blocker["filingCreated"] is False
    assert "PAYE_VALUES_NOT_SUPPLIED" in blocker["reasons"]
    assert "TAXABLE_GROSS_VALUES_NOT_SUPPLIED" in blocker["reasons"]