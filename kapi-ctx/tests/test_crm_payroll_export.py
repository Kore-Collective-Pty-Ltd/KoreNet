from pathlib import Path

import pytest

from Scripts.crm_payroll_export import bic_for, branch_for, export_roster, hold_reasons


def employee(**changes):
    row = {"employee_id":"EMP-1","full_name":"Valid Employee","salary_usd":"100","currency":"ZAR","account_number":"123","bank_name":"Standard Bank","branch_code":"051001","swift_bic":"","iban":"","kore_id":"KORE-1"}
    row.update(changes)
    return row


def test_identity_gap_does_not_block_bank_export() -> None:
    assert hold_reasons(employee(kore_id="")) == []
    assert hold_reasons(employee(full_name="Daniel Sukuru")) == ["OPERATOR_EXCLUDED"]


def test_export_reconciles_candidates_and_holds(tmp_path: Path) -> None:
    summary = export_roster(
        [employee(), employee(employee_id="EMP-2", kore_id=""), employee(employee_id="EMP-3", full_name="Daniel Sukuru")],
        tmp_path, 3, 2,
    )
    assert summary == {
        "active": 3,
        "payable": 2,
        "excluded": 1,
        "candidates": 2,
        "held": 1,
        "identityWarnings": {"missingKoreId": 1},
    }


def test_export_fails_on_stale_roster(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="expected 312, found 1"):
        export_roster([employee()], tmp_path, 312, 311)


def test_known_bank_aliases_resolve_to_universal_branch_codes() -> None:
    assert branch_for(employee(bank_name="Bank (FNBP)", branch_code="")) == "250655"
    assert branch_for(employee(bank_name="Standard Bank", branch_code="51001")) == "051001"


def test_user_supplied_zaib_bic_override_is_valid() -> None:
    assert bic_for(employee(employee_id="EMP-810945", swift_bic="TRWIGB2LXX")) == "TRWIGB2LXXX"