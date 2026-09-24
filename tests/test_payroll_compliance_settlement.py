# -*- coding: utf-8 -*-
"""Compliance-grade payroll settlement tests (jurisdiction-by-paying-account)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
    Emp201Reference,
    EmployeePayrollLine,
    PayrollComplianceError,
    PayingAccount,
    build_payroll_settlement,
    resolve_paying_account,
)


def _za_paying_account() -> PayingAccount:
    return PayingAccount(
        account_id="FNB-ZAR-PAYROLL",
        employer_of_record="KORE COLLECTIVE (PTY) LTD",
        jurisdiction="ZA",
        currency="ZAR",
        account_number="62792142095",
    )


def test_za_single_employee_paye_net_and_sars_remittance():
    paying = _za_paying_account()
    settlement = build_payroll_settlement(
        [
            EmployeePayrollLine(
                employee_id="EMP-001",
                full_name="Test Employee",
                gross_earnings=Decimal("1000"),
                currency="ZAR",
                destination_account="1234567890",
                tax_overrides={"PAYE": Decimal("200")},
            )
        ],
        paying,
        period="2026-05",
        emp201=Emp201Reference(prn="PRN-202605-1234567890", period="2026-05"),
    )

    emp = settlement.employees[0]
    assert emp.gross_earnings == Decimal("1000.00")
    assert emp.net_pay == Decimal("800.00")
    assert emp.total_deductions == Decimal("200.00")

    employee_payments = [
        p for p in settlement.payment_instructions if p.instruction_kind == "EMPLOYEE_NET"
    ]
    authority_payments = [
        p
        for p in settlement.payment_instructions
        if p.instruction_kind == "AUTHORITY_REMITTANCE"
    ]
    assert len(employee_payments) == 1
    assert employee_payments[0].amount == Decimal("800.00")
    assert len(authority_payments) == 1
    assert authority_payments[0].payee_name == "SARS"
    assert authority_payments[0].amount == Decimal("200.00")
    assert authority_payments[0].reference == "PRN-202605-1234567890"

    assert settlement.run_totals.employee_net_total == Decimal("800.00")
    assert settlement.run_totals.statutory_remittance_total == Decimal("200.00")
    assert settlement.run_totals.total_funding_required == Decimal("1000.00")

    assert len(settlement.remittances) == 1
    rem = settlement.remittances[0]
    assert rem.reference_kind == "EMP201_PRN"
    assert rem.reference_value == "PRN-202605-1234567890"
    assert rem.tax_types_included == ["PAYE"]


def test_za_multi_employee_single_sars_remittance_sums_statutory():
    paying = _za_paying_account()
    settlement = build_payroll_settlement(
        [
            EmployeePayrollLine(
                employee_id="EMP-001",
                full_name="A",
                gross_earnings=Decimal("1000"),
                currency="ZAR",
                tax_overrides={
                    "PAYE": Decimal("200"),
                    "UIF_EE": Decimal("10"),
                    "SDL": Decimal("10"),
                },
            ),
            EmployeePayrollLine(
                employee_id="EMP-002",
                full_name="B",
                gross_earnings=Decimal("2000"),
                currency="ZAR",
                tax_overrides={
                    "PAYE": Decimal("400"),
                    "UIF_EE": Decimal("20"),
                    "SDL": Decimal("20"),
                },
            ),
        ],
        paying,
        period="2026-05",
        emp201=Emp201Reference(prn="PRN-MULTI-001", period="2026-05"),
    )

    assert len(settlement.remittances) == 1
    rem = settlement.remittances[0]
    assert rem.authority_name == "SARS"
    assert rem.amount == Decimal("660.00")  # 200+10+10 + 400+20+20
    assert set(rem.tax_types_included) == {"PAYE", "UIF_EE", "SDL"}

    authority = [
        p
        for p in settlement.payment_instructions
        if p.instruction_kind == "AUTHORITY_REMITTANCE"
    ]
    assert len(authority) == 1
    assert authority[0].amount == Decimal("660.00")

    net_sum = sum(e.net_pay for e in settlement.employees)
    assert net_sum == Decimal("2370.00")  # (1000-210) + (2000-420); SDL is employer-only
    assert settlement.run_totals.total_funding_required == net_sum + rem.amount


def test_za_missing_prn_fails_settlement():
    paying = _za_paying_account()
    with pytest.raises(PayrollComplianceError) as exc_info:
        build_payroll_settlement(
            [
                EmployeePayrollLine(
                    employee_id="EMP-001",
                    full_name="Test",
                    gross_earnings=Decimal("1000"),
                    currency="ZAR",
                    tax_overrides={"PAYE": Decimal("200")},
                )
            ],
            paying,
            period="2026-05",
            emp201=None,
        )
    assert exc_info.value.code == "COMPLIANCE_REFERENCE_MISSING"
    assert "EMP201_PRN" in exc_info.value.message


def test_non_za_jurisdiction_uses_authority_registry_and_tax_period_ref():
    paying = PayingAccount(
        account_id="US-PAYROLL",
        employer_of_record="Kore US LLC",
        jurisdiction="US",
        currency="USD",
    )
    settlement = build_payroll_settlement(
        [
            EmployeePayrollLine(
                employee_id="EMP-US-1",
                full_name="US Employee",
                gross_earnings=Decimal("5000"),
                currency="USD",
                tax_overrides={"FED_WITHHOLDING": Decimal("1100")},
            )
        ],
        paying,
        period="2026-Q2",
        authority_reference="2026-Q2-FED-941",
    )

    rem = settlement.remittances[0]
    assert rem.jurisdiction == "US"
    assert rem.authority_name == "IRS"
    assert rem.reference_kind == "TAX_PERIOD_REF"
    assert rem.reference_value == "2026-Q2-FED-941"

    authority = [
        p
        for p in settlement.payment_instructions
        if p.instruction_kind == "AUTHORITY_REMITTANCE"
    ]
    assert authority[0].payee_name == "IRS"
    assert authority[0].amount == Decimal("1100.00")

    employee = [
        p for p in settlement.payment_instructions if p.instruction_kind == "EMPLOYEE_NET"
    ]
    assert employee[0].amount == Decimal("3900.00")


def test_jurisdiction_unresolved_fails_run():
    with pytest.raises(PayrollComplianceError) as exc_info:
        resolve_paying_account({"vault_id": "VLT-1", "currency": "ZAR"})
    assert exc_info.value.code == "JURISDICTION_UNRESOLVED"


def test_employee_residence_does_not_change_jurisdiction():
    """Employee country must not override paying account jurisdiction."""
    paying = PayingAccount(
        account_id="ZA-PAY",
        employer_of_record="KORE COLLECTIVE (PTY) LTD",
        jurisdiction="ZA",
        currency="ZAR",
    )
    settlement = build_payroll_settlement(
        [
            {
                "employee_id": "EMP-UG",
                "full_name": "Uganda Resident",
                "gross_earnings": 1000,
                "currency": "USD",
                "country": "UG",
                "nationality": "UG",
                "tax_overrides": {"PAYE": 150},
            }
        ],
        paying,
        period="2026-05",
        emp201={"prn": "PRN-UG-TEST"},
    )
    assert settlement.paying_account.jurisdiction == "ZA"
    assert settlement.remittances[0].authority_name == "SARS"
