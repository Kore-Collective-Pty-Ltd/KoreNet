"""KoreLend domain aggregates — event-sourced tests (no stubs).

Run:
    cd services/korelend-platform
    PYTHONPATH="$PWD" pytest test_korelend.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from domain import (
    DepositAccount,
    DepositState,
    LendError,
    Loan,  # noqa: E402
    LoanState,
)
from money import Money  # noqa: E402

# --------------------------------------------------------------------------- deposits


def _deposit() -> DepositAccount:
    acct, _ = DepositAccount.open(
        holder="Ada Lovelace",
        principal=Money.of("100000.00", "USD"),
        annual_rate_bps=500,
        term_days=365,
        start_date=date(2026, 1, 1),
        correlation_id="c",
    )
    return acct


def test_deposit_accrual_and_maturity_is_propose_only():
    acct = _deposit()
    assert acct.state == DepositState.OPEN
    acct.accrue(as_of=date(2026, 1, 31), correlation_id="c")  # 30 days
    assert acct.accrued_interest.to_string() == "410.95"
    acct.accrue(
        as_of=date(2027, 1, 1), correlation_id="c"
    )  # capped at maturity (365 days)
    # cumulative reaches 4999.99 (410.95 + 4589.04) — each period rounds DOWN
    # conservatively, so it is one cent under the naive full-year 5000.00.
    assert acct.accrued_interest.to_string() == "4999.99"
    evt = acct.mature(
        as_of=date(2027, 1, 1),
        runbook_id="RB-BANK-DEPOSIT-PAYOUT-001",
        correlation_id="c",
    )
    assert acct.state == DepositState.MATURED
    assert evt.maturity_value["amount"] == "104999.99"
    # propose-only: no payout execution path
    assert not hasattr(acct, "payout") and not hasattr(acct, "pay")


def test_deposit_cannot_mature_early_or_accrue_backwards():
    acct = _deposit()
    with pytest.raises(LendError):
        acct.mature(as_of=date(2026, 6, 1), runbook_id="RB", correlation_id="c")
    acct.accrue(as_of=date(2026, 3, 1), correlation_id="c")
    with pytest.raises(LendError):
        acct.accrue(as_of=date(2026, 2, 1), correlation_id="c")  # backwards


def test_deposit_rehydration_matches():
    acct = _deposit()
    events = [
        acct.accrue(as_of=date(2026, 4, 1), correlation_id="c"),
        acct.accrue(as_of=date(2027, 1, 1), correlation_id="c"),
        acct.mature(
            as_of=date(2027, 1, 1),
            runbook_id="RB-BANK-DEPOSIT-PAYOUT-001",
            correlation_id="c",
        ),
    ]
    _, genesis = DepositAccount.open(
        holder="Ada Lovelace",
        principal=Money.of("100000.00", "USD"),
        annual_rate_bps=500,
        term_days=365,
        start_date=date(2026, 1, 1),
        correlation_id="c",
        aggregate_id=acct.aggregate_id,
    )
    rebuilt = DepositAccount.rehydrate(acct.aggregate_id, [genesis] + events)
    assert rebuilt.snapshot() == acct.snapshot()


# --------------------------------------------------------------------------- loans


def _loan(**kw) -> Loan:
    base = dict(
        borrower="Grace Hopper",
        principal=Money.of("120000.00", "USD"),
        annual_rate_bps=900,
        term_months=60,
        gross_monthly_income=Money.of("15000.00", "USD"),
        existing_monthly_debt=Money.of("1000.00", "USD"),
        credit_score=740,
        collateral_value=Money.of("200000.00", "USD"),
        correlation_id="c",
    )
    base.update(kw)
    loan, _ = Loan.apply_for(**base)
    return loan


def test_loan_approve_flow_is_propose_only():
    loan = _loan()
    assert loan.state == LoanState.APPLIED
    with pytest.raises(LendError):
        loan.propose_disbursement(
            runbook_id="RB", correlation_id="c"
        )  # not underwritten
    evt = loan.underwrite(correlation_id="c")
    assert evt.approved is True and loan.state == LoanState.APPROVED
    # full amortization schedule available + zero residual
    sch = loan.schedule()
    assert sch["installments"][-1]["closingBalance"]["amount"] == "0.00"
    loan.propose_disbursement(
        runbook_id="RB-BANK-LOAN-DISBURSE-001", correlation_id="c"
    )
    assert loan.state == LoanState.DISBURSEMENT_PROPOSED
    assert not hasattr(loan, "disburse") and not hasattr(loan, "release")


def test_loan_declined_cannot_disburse():
    loan = _loan(
        gross_monthly_income=Money.of("2500.00", "USD"),
        existing_monthly_debt=Money.of("1500.00", "USD"),
        credit_score=520,
        annual_rate_bps=1600,
        term_months=12,
    )
    evt = loan.underwrite(correlation_id="c")
    assert evt.approved is False and loan.state == LoanState.DECLINED
    with pytest.raises(LendError):
        loan.propose_disbursement(runbook_id="RB", correlation_id="c")


def test_loan_rehydration_matches():
    loan = _loan()
    events = [
        loan.underwrite(correlation_id="c"),
        loan.propose_disbursement(
            runbook_id="RB-BANK-LOAN-DISBURSE-001", correlation_id="c"
        ),
    ]
    _, genesis = Loan.apply_for(
        borrower="Grace Hopper",
        principal=Money.of("120000.00", "USD"),
        annual_rate_bps=900,
        term_months=60,
        gross_monthly_income=Money.of("15000.00", "USD"),
        existing_monthly_debt=Money.of("1000.00", "USD"),
        credit_score=740,
        collateral_value=Money.of("200000.00", "USD"),
        correlation_id="c",
        aggregate_id=loan.aggregate_id,
    )
    rebuilt = Loan.rehydrate(loan.aggregate_id, [genesis] + events)
    assert rebuilt.snapshot() == loan.snapshot()


def test_loan_invalid_application_raises():
    with pytest.raises(LendError):
        Loan.apply_for(
            borrower="X",
            principal=Money.zero("USD"),
            annual_rate_bps=900,
            term_months=60,
            gross_monthly_income=Money.of("1.00", "USD"),
            existing_monthly_debt=Money.of("0.00", "USD"),
            credit_score=700,
            correlation_id="c",
        )
