from collections import Counter

import pytest

from Scripts.build_standard_bank_payroll_packs import (
    validate_roster_coverage,
    row_reasons,
)


def _domestic_row(**overrides: str) -> dict[str, str]:
    row = {
        "BeneficiaryName": "Test Beneficiary",
        "AccountNumber": "1234567890",
        "BranchCode": "051001",
        "BankName": "Standard Bank",
        "Amount": "100.00",
        "Currency": "ZAR",
        "Reference": "SALARY EMP-TEST",
        "EmployeeId": "EMP-TEST",
    }
    row.update(overrides)
    return row


def _international_row(**overrides: str) -> dict[str, str]:
    row = {
        "BeneficiaryName": "Test Beneficiary",
        "AccountNumber": "1234567890",
        "IBAN": "",
        "SWIFT_BIC": "CHASUS33XXX",
        "BankName": "Test Bank",
        "Amount": "100.00",
        "Currency": "USD",
        "Reference": "SALARY EMP-TEST",
        "EmployeeId": "EMP-TEST",
    }
    row.update(overrides)
    return row


def _reasons(row: dict[str, str], account_count: int = 1) -> list[str]:
    account = row["AccountNumber"]
    return row_reasons(
        row,
        row["Currency"],
        Counter({account: account_count}),
        Counter({(account, "testbeneficiary"): 1}),
        Counter({row["EmployeeId"]: 1}),
    )


def test_domestic_row_with_malformed_account_and_branch_is_held() -> None:
    reasons = _reasons(
        _domestic_row(AccountNumber="1693633017Capitec", BranchCode="5559")
    )

    assert reasons == ["ACCOUNT_NOT_NUMERIC", "BRANCH_CODE_NOT_6_DIGITS"]


def test_international_row_with_ten_character_bic_is_held() -> None:
    assert _reasons(_international_row(SWIFT_BIC="CHASUS33XX")) == [
        "BIC_NOT_8_OR_11_ALNUM"
    ]


def test_unconfirmed_international_shared_account_is_held() -> None:
    assert _reasons(_international_row(), account_count=2) == [
        "SHARED_ACCOUNT_NOT_CONFIRMED"
    ]


def test_explicitly_confirmed_domestic_shared_accounts_are_candidates() -> None:
    for account in ("10073707196", "1889976286"):
        assert _reasons(_domestic_row(AccountNumber=account), account_count=2) == []


def test_operator_excluded_employee_is_never_a_candidate() -> None:
    assert _reasons(_domestic_row(BeneficiaryName="Daniel Sukuru")) == [
        "OPERATOR_EXCLUDED"
    ]


def test_roster_coverage_excludes_operator_removed_employee() -> None:
    rows = {
        "ZAR": [
            _domestic_row(EmployeeId="EMP-1", BeneficiaryName="Included Employee"),
            _domestic_row(EmployeeId="EMP-2", BeneficiaryName="Daniel Sukuru"),
        ]
    }

    validate_roster_coverage(rows, 1)


def test_roster_coverage_fails_closed_on_missing_employees() -> None:
    rows = {"ZAR": [_domestic_row(EmployeeId="EMP-1")]}

    with pytest.raises(ValueError, match="expected 2 payable employees, found 1"):
        validate_roster_coverage(rows, 2)


def test_roster_coverage_includes_explicitly_held_rows() -> None:
    rows = {"ZAR": [_domestic_row(EmployeeId="EMP-1")]}
    held = [_domestic_row(EmployeeId="EMP-2", BranchCode="")]

    validate_roster_coverage(rows, 2, held)