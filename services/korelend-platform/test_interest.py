"""KoreLend interest & amortization + underwriting — unit tests (no stubs).

Run:
    cd services/korelend-platform
    PYTHONPATH="$PWD" pytest test_interest.py -v
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from interest import InterestError, accrue_simple, amortization_schedule  # noqa: E402
from money import Money  # noqa: E402
from underwrite import UnderwritingPolicy, underwrite_loan  # noqa: E402

# --------------------------------------------------------------------------- accrual


def test_simple_accrual_is_exact_and_rounds_down():
    p = Money.of("100000.00", "USD")
    # 5% for 365/365 -> 5000.00
    assert (
        accrue_simple(principal=p, annual_rate_bps=500, days=365).to_string()
        == "5000.00"
    )
    # 5% for 30 days ACT/365 -> 410.9589... -> ROUND_DOWN -> 410.95
    assert (
        accrue_simple(principal=p, annual_rate_bps=500, days=30).to_string() == "410.95"
    )
    # zero days -> zero
    assert accrue_simple(principal=p, annual_rate_bps=500, days=0).is_zero


def test_accrual_rejects_bad_inputs():
    p = Money.of("100.00", "USD")
    with pytest.raises(InterestError):
        accrue_simple(principal=p, annual_rate_bps=-1, days=10)
    with pytest.raises(InterestError):
        accrue_simple(principal=p, annual_rate_bps=500, days=-1)
    with pytest.raises(InterestError):
        accrue_simple(principal=p, annual_rate_bps=500, days=10, day_count=366)


# --------------------------------------------------------------------------- amortization


def test_amortization_zero_residual_and_totals():
    p = Money.of("12000.00", "USD")
    sch = amortization_schedule(
        principal=p, annual_rate_bps=1200, term_months=12
    )  # 12% p.a.
    assert len(sch.installments) == 12
    # closing balance is EXACTLY zero
    assert sch.installments[-1].balance.to_string() == "0.00"
    # sum of principal components == original principal
    total_principal = sum((i.principal.amount for i in sch.installments), Decimal(0))
    assert total_principal == Decimal("12000.00")
    # total repayable == principal + total interest
    assert sch.total_repayable.amount == p.amount + sch.total_interest.amount
    # every installment payment is positive
    assert all(i.payment.is_positive for i in sch.installments)


def test_amortization_zero_interest():
    p = Money.of("1200.00", "USD")
    sch = amortization_schedule(principal=p, annual_rate_bps=0, term_months=12)
    assert sch.total_interest.is_zero
    assert sch.installments[-1].balance.to_string() == "0.00"
    total_principal = sum((i.principal.amount for i in sch.installments), Decimal(0))
    assert total_principal == Decimal("1200.00")


def test_amortization_rejects_bad_inputs():
    p = Money.of("1000.00", "USD")
    with pytest.raises(InterestError):
        amortization_schedule(principal=p, annual_rate_bps=1200, term_months=0)
    with pytest.raises(InterestError):
        amortization_schedule(
            principal=Money.zero("USD"), annual_rate_bps=1200, term_months=12
        )


# --------------------------------------------------------------------------- underwriting


def test_underwrite_approves_affordable_loan():
    d = underwrite_loan(
        principal=Money.of("100000.00", "USD"),
        annual_rate_bps=900,
        term_months=60,
        gross_monthly_income=Money.of("12000.00", "USD"),
        existing_monthly_debt=Money.of("1000.00", "USD"),
        credit_score=720,
        collateral_value=Money.of("150000.00", "USD"),
    )
    assert d.approved is True
    assert d.declines == ()
    assert d.monthly_installment.is_positive


def test_underwrite_declines_on_dti_ltv_and_score():
    d = underwrite_loan(
        principal=Money.of("100000.00", "USD"),
        annual_rate_bps=1500,
        term_months=12,
        gross_monthly_income=Money.of("3000.00", "USD"),
        existing_monthly_debt=Money.of("1500.00", "USD"),
        credit_score=500,
        collateral_value=Money.of("100000.00", "USD"),
    )
    codes = {x["code"] for x in d.declines}
    assert d.approved is False
    assert "DTI_TOO_HIGH" in codes
    assert "CREDIT_SCORE_TOO_LOW" in codes
    assert "LTV_TOO_HIGH" in codes  # 100000/100000 = 1.0 > 0.90


def test_underwrite_respects_custom_policy_max_principal():
    policy = UnderwritingPolicy(max_principal=Money.of("50000.00", "USD"))
    d = underwrite_loan(
        principal=Money.of("100000.00", "USD"),
        annual_rate_bps=800,
        term_months=60,
        gross_monthly_income=Money.of("20000.00", "USD"),
        existing_monthly_debt=Money.of("0.00", "USD"),
        credit_score=800,
        policy=policy,
    )
    assert d.approved is False
    assert "OVER_MAX_PRINCIPAL" in {x["code"] for x in d.declines}


def test_underwrite_is_deterministic():
    kw = dict(
        principal=Money.of("50000.00", "USD"),
        annual_rate_bps=1000,
        term_months=36,
        gross_monthly_income=Money.of("10000.00", "USD"),
        existing_monthly_debt=Money.of("500.00", "USD"),
        credit_score=680,
    )
    a = underwrite_loan(**kw)
    b = underwrite_loan(**kw)
    assert a.to_dict() == b.to_dict()
