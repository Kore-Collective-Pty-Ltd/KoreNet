# -*- coding: utf-8 -*-
"""Exact-decimal payroll money (payslip, sovereign payroll policy, emergency CRM).

The float arithmetic in kore_collective_payslip.py, payroll_sovereign_policy.py
and emergency_payroll_crm.py was replaced by exact Decimal. Golden payslip
strings below were captured from the legacy float implementation (base
419ef462d2) and must be unchanged. The only output differences are exact
half-cent PCT_SALARY ties, where the binary float mis-rounded; those are
asserted explicitly with the legacy value documented.
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CRM = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM))

import payroll_sovereign_policy as pol  # noqa: E402
from kore_collective_payslip import build_payslip_context  # noqa: E402

from korenet_infrastructure.sovereign import emergency_payroll_crm as epc  # noqa: E402

NBSP = "\u00a0"
FUNDING = {"jurisdiction": "ZA", "employer_of_record": "KORE COLLECTIVE (PTY) LTD"}
MIXED = [
    {"name": "Full medical", "value_type": "FIXED_MONTHLY", "effective_value_usd": 500},
    {"name": "Travel", "value_type": "FIXED_MONTHLY", "effective_value_usd": 200.1},
    {"name": "Fuel card", "value_type": "FIXED_MONTHLY", "effective_value_usd": 300},
    {"name": "Training", "value_type": "ANNUAL_LUMP", "effective_value_usd": 2000},
    {"name": "Pension", "value_type": "PCT_SALARY", "pct_salary": 5},
    {"name": "Medical service", "value_type": "SERVICE"},
    {"name": "KORE", "value_type": "TOKEN_GRANT", "token_amount": 1000},
]
MODES = {
    "net": {"KORENET_PAYROLL_PAYSLIP_WITHHOLD_AT_SOURCE": "false"},
    "withhold": {"KORENET_PAYROLL_PAYSLIP_WITHHOLD_AT_SOURCE": "true"},
    "tax_on_net": {
        "KORENET_PAYROLL_PAYSLIP_WITHHOLD_AT_SOURCE": "false",
        "KORENET_PAYROLL_TAX_ON_NET_RATE": "1.00",
    },
}


def _ctx(monkeypatch, salary, benefits, ccy, mode):
    monkeypatch.delenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", raising=False)
    monkeypatch.delenv("KORENET_PAYROLL_TAX_ON_NET_RATE", raising=False)
    for k, v in MODES[mode].items():
        monkeypatch.setenv(k, v)
    profile = {
        "employee": {
            "employee_id": "EMP-T",
            "full_name": "T",
            "salary_usd": salary,
            "currency": ccy,
            "account_number": "1234567890",
        },
        "benefits": benefits,
    }
    funding = {**FUNDING, "currency": ccy}
    rows, summary = pol.compute_payslip_statutory_deductions(
        profile, funding_vault=funding
    )
    ctx = build_payslip_context(
        profile,
        funding={"exists": True, **funding},
        pay_run={
            "statutory_deductions": rows,
            "compliance_summary": summary,
            "period_label": "P",
        },
        statutory_deductions=rows,
    )
    return ctx, rows, summary


def _legacy_pct(salary, pct):
    return round(float(salary) * float(pct or 0) / 100, 2)


# --- golden values captured from the legacy float implementation -------------
GOLDEN = [
    (
        1000.05,
        MIXED,
        "USD",
        "net",
        ("$1,000.05 USD", "$6,500.25 USD", "$1,000.05 USD", "$0.00 USD"),
        "Pension: $50.00 USD / month",
    ),
    (
        1000.05,
        MIXED,
        "USD",
        "withhold",
        ("$1,000.05 USD", "$4,050.15 USD", "$3,159.12 USD", "$891.03 USD"),
        "Pension: $50.00 USD / month",
    ),
    (
        52300.0,
        [{"name": "Pension", "value_type": "PCT_SALARY", "pct_salary": 10}],
        "ZAR",
        "net",
        (
            f"R{NBSP}52,300.00 ZAR",
            f"R{NBSP}62,760.00 ZAR",
            f"R{NBSP}52,300.00 ZAR",
            f"R{NBSP}0.00 ZAR",
        ),
        "Pension: $5,230.00 USD / month",
    ),
    (
        12345.67,
        [{"name": "Odd", "value_type": "PCT_SALARY", "pct_salary": 3.33}],
        "USD",
        "withhold",
        ("$12,345.67 USD", "$12,756.78 USD", "$9,950.29 USD", "$2,806.49 USD"),
        "Odd: $411.11 USD / month",
    ),
    (
        12345.67,
        [{"name": "Med", "value_type": "PCT_SALARY", "pct_salary": 7.5}],
        "ZAR",
        "tax_on_net",
        (
            f"R{NBSP}12,345.67 ZAR",
            f"R{NBSP}14,197.53 ZAR",
            f"R{NBSP}12,345.67 ZAR",
            f"R{NBSP}0.00 ZAR",
        ),
        "Med: $925.93 USD / month",
    ),
    (
        333.33,
        [{"name": "Tie", "value_type": "PCT_SALARY", "pct_salary": 1}],
        "ZAR",
        "withhold",
        (
            f"R{NBSP}333.33 ZAR",
            f"R{NBSP}336.66 ZAR",
            f"R{NBSP}185.16 ZAR",
            f"R{NBSP}151.50 ZAR",
        ),
        "Tie: $3.33 USD / month",
    ),
]


@pytest.mark.parametrize("salary,benefits,ccy,mode,expected,benefit_line", GOLDEN)
def test_payslip_money_strings_unchanged_vs_legacy(
    monkeypatch, salary, benefits, ccy, mode, expected, benefit_line
):
    ctx, _rows, _summary = _ctx(monkeypatch, salary, benefits, ccy, mode)
    assert (
        ctx["base_salary"],
        ctx["gross_total"],
        ctx["net_pay"],
        ctx["total_deductions"],
    ) == expected
    assert benefit_line in ctx["benefits_summary"]


def test_exact_half_cent_tie_267_50_at_1pct_now_rounds_half_even(monkeypatch):
    # 267.50 * 1% = 2.675 exactly. Legacy float: 2.67 (binary 2.67499..) and gross
    # $272.84; exact half-even: 2.68 and gross $272.86 (= 267.50 + 2 * 2.68).
    benefits = [{"name": "Tie", "value_type": "PCT_SALARY", "pct_salary": 1}]
    assert _legacy_pct(267.5, 1) == 2.67
    ctx, _rows, summary = _ctx(monkeypatch, 267.5, benefits, "USD", "net")
    assert "Tie: $2.68 USD / month" in ctx["benefits_summary"]
    assert ctx["gross_total"] == "$272.86 USD"
    assert ctx["net_pay"] == "$267.50 USD"
    assert Decimal(summary["gross_local"]) == Decimal("272.86")


def test_exact_half_cent_tie_0_10_at_5pct_now_rounds_half_even(monkeypatch):
    # 0.10 * 5% = 0.005 exactly. Legacy float: 0.005000000000000001 -> 0.01;
    # exact half-even: 0.00 (withhold-mode gross 3000.21 -> 3000.20).
    assert _legacy_pct(0.1, 5) == 0.01
    ctx, rows, summary = _ctx(monkeypatch, 0.1, MIXED, "USD", "withhold")
    assert "Pension: $0.00 USD / month" in ctx["benefits_summary"]
    assert Decimal(summary["gross_local"]) == Decimal("3000.20")


def test_pct_salary_matches_legacy_round_except_float_mis_rounded_ties():
    differing = []
    for cents in list(range(0, 200_001, 37)) + [26750, 10, 100005, 33333, 1234567]:
        salary = Decimal(cents).scaleb(-2)
        for pct in ("1", "2.5", "3.33", "5", "7.5", "10", "12.75", "15", "33.3333"):
            new = pol.pct_salary_benefit_amount(salary, pct)
            old = Decimal(str(_legacy_pct(salary, pct)))
            exact = salary * Decimal(pct) / 100
            assert new == exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
            if new != old:
                differing.append((salary, pct))
                # only exact half-cent ties may differ, and only by one cent
                assert (exact * 1000) % 10 == 5 and exact == exact.quantize(
                    Decimal("0.001")
                )
                assert abs(new - old) == Decimal("0.01")
    assert (Decimal("267.50"), "1") in differing
    # every non-tie input matched the legacy result exactly (asserted above);
    # ties differ only where binary float landed on the wrong side of .xx5


def test_pct_salary_behaviour_unchanged_david_ford_scale(monkeypatch):
    # owner decision (unchanged): PCT_SALARY applies to CRM salary_usd and
    # disbursement-mode gross = net + 2 * non-card cash benefits.
    benefits = [{"name": "Pension", "value_type": "PCT_SALARY", "pct_salary": 10}]
    ctx, _rows, summary = _ctx(monkeypatch, 5_350_770.0, benefits, "ZAR", "tax_on_net")
    assert ctx["gross_total"] == f"R{NBSP}6,420,924.00 ZAR"
    assert summary["benefits_ex_card_local"] == "535077.00"


def test_summary_money_is_exact_decimal_strings_and_json_safe(monkeypatch):
    _ctx_, rows, summary = _ctx(monkeypatch, 1000.05, MIXED, "USD", "withhold")
    for key in (
        "gross_local",
        "disbursement_local",
        "net_local",
        "total_withheld_local",
        "total_tax_added_local",
        "benefits_ex_card_local",
    ):
        assert isinstance(summary[key], str), key
        Decimal(summary[key])
    assert summary["gross_local"] == "4050.15"  # legacy float: 4050.1499999999996
    json.dumps({"rows": rows, "summary": summary})


def test_scalar_money_helpers_return_decimal():
    emp = {"employee_id": "E", "salary_usd": "1000.05", "currency": "USD"}
    assert pol.resolve_payslip_disbursement_local(emp) == Decimal("1000.05")
    assert isinstance(pol.build_payroll_payment_context(emp)["amount"], Decimal)
    gross, rows, meta = pol.compute_payslip_gross_from_net("100.00", "ZA")
    assert isinstance(gross, Decimal) and isinstance(meta["total_tax_added_local"], str)
    assert pol._parse_employee_tax_overrides({"tax_overrides": {"paye": 12.5}}) == {
        "PAYE": Decimal("12.5")
    }


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "NaN", "abc", True])
def test_payroll_money_fails_closed(bad):
    with pytest.raises(ValueError):
        pol.payroll_money(bad)


def test_fractional_token_grant_is_not_truncated(monkeypatch):
    benefits = [
        {"name": "KORE", "value_type": "TOKEN_GRANT", "token_amount": "1000.5"},
        {"name": "KORE2", "value_type": "TOKEN_GRANT", "token_amount": 2500.0},
    ]
    ctx, _r, _s = _ctx(monkeypatch, 1000, benefits, "USD", "net")
    assert "KORE: 1,000.5 KORE / yr" in ctx["benefits_summary"]  # legacy: "1,000"
    assert "KORE2: 2,500 KORE / yr" in ctx["benefits_summary"]


# --- emergency_payroll_crm -----------------------------------------------------
@pytest.mark.parametrize(
    "raw",
    [
        0,
        1000.0,
        52300.0,
        5_350_770.0,
        267.5,
        1000.05,
        0.1,
        "1234.56",
        Decimal("99999.99"),
        Decimal("52300.00"),
    ],
)
def test_roster_wire_amount_identical_to_legacy_float(raw):
    row = {
        "employee_id": "E1",
        "full_name": "N",
        "salary_usd": raw,
        "currency": "USD",
        "account_number": "9030028229428",
    }
    line = epc.crm_payroll_row_to_roster_line(row)
    legacy = float(raw or 0)
    assert json.dumps(line["amount"]) == json.dumps(legacy)
    assert line["payable"] is (legacy > 0)
    case = epc.roster_employees_for_crm(
        {"employees": [{"beneficiaryId": "E1", "amount": raw}]}
    )
    assert json.dumps(case[0]["amount"]) == json.dumps(float(raw))


@pytest.mark.parametrize("bad", ["NaN", float("inf"), True, "abc"])
def test_roster_amount_fails_closed_on_non_finite(bad):
    with pytest.raises(ValueError):
        epc.crm_payroll_row_to_roster_line(
            {"employee_id": "E", "salary_usd": bad, "currency": "USD"}
        )


def test_roster_amount_fails_closed_when_json_number_would_lose_precision():
    with pytest.raises(ValueError, match="loss of precision"):
        epc.crm_payroll_row_to_roster_line(
            {
                "employee_id": "E",
                "salary_usd": Decimal("12345678901234567.89"),
                "currency": "USD",
            }
        )
