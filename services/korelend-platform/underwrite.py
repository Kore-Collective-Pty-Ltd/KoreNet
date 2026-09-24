"""KoreLend loan underwriting — deterministic & explainable decisioning.

A genuine, transparent affordability + risk decision engine (not a placeholder).
Given a loan application it computes the monthly installment (via the exact
amortization engine), the debt-to-income (DTI) and loan-to-value (LTV) ratios,
and returns APPROVE/DECLINE with the full set of triggered decline reasons and
the computed metrics. Deterministic for a given application.

Policy thresholds (configurable per call, sane defaults):
  * max DTI (all debt incl. new installment / gross monthly income)   0.45
  * max LTV (principal / collateral value), when secured              0.90
  * minimum credit score                                              580
  * maximum principal                                                 (per call)

Fail-closed: missing/invalid inputs RAISE (``UnderwriteError``); an unaffordable
or over-exposed application DECLINES — it is never approved on partial data.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Tuple

from interest import InterestError, amortization_schedule
from money import Money

__all__ = [
    "UnderwriteError",
    "UnderwritingPolicy",
    "UnderwritingDecision",
    "underwrite_loan",
]


class UnderwriteError(Exception):
    """Raised on structurally invalid underwriting input (fail-closed)."""


@dataclass(frozen=True)
class UnderwritingPolicy:
    max_dti: Decimal = Decimal("0.45")
    max_ltv: Decimal = Decimal("0.90")
    min_credit_score: int = 580
    max_principal: Optional[Money] = None


@dataclass(frozen=True)
class UnderwritingDecision:
    approved: bool
    declines: Tuple[Dict[str, str], ...]
    monthly_installment: Money
    dti: str
    ltv: Optional[str]
    metrics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "approved": self.approved,
            "declines": list(self.declines),
            "monthlyInstallment": self.monthly_installment.to_dict(),
            "dti": self.dti,
            "ltv": self.ltv,
            "metrics": self.metrics,
        }


def _ratio_str(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def underwrite_loan(
    *,
    principal: Money,
    annual_rate_bps: int,
    term_months: int,
    gross_monthly_income: Money,
    existing_monthly_debt: Money,
    credit_score: int,
    collateral_value: Optional[Money] = None,
    policy: Optional[UnderwritingPolicy] = None,
) -> UnderwritingDecision:
    """Underwrite a loan application deterministically."""
    policy = policy or UnderwritingPolicy()
    if not isinstance(principal, Money) or not principal.is_positive:
        raise UnderwriteError("principal must be a positive Money")
    if (
        not isinstance(gross_monthly_income, Money)
        or not gross_monthly_income.is_positive
    ):
        raise UnderwriteError("gross_monthly_income must be a positive Money")
    if (
        not isinstance(existing_monthly_debt, Money)
        or existing_monthly_debt.is_negative
    ):
        raise UnderwriteError("existing_monthly_debt must be a non-negative Money")
    for label, m in (
        ("income", gross_monthly_income),
        ("existing_debt", existing_monthly_debt),
    ):
        if m.currency != principal.currency:
            raise UnderwriteError(
                f"{label} currency {m.currency} != principal currency "
                f"{principal.currency}"
            )
    if not (300 <= credit_score <= 900):
        raise UnderwriteError("credit_score must be in [300,900]")

    try:
        schedule = amortization_schedule(
            principal=principal,
            annual_rate_bps=annual_rate_bps,
            term_months=term_months,
        )
    except InterestError as exc:
        raise UnderwriteError(str(exc)) from exc
    installment = schedule.level_payment

    total_debt = existing_monthly_debt.amount + installment.amount
    dti = total_debt / gross_monthly_income.amount

    ltv: Optional[Decimal] = None
    if collateral_value is not None:
        if collateral_value.currency != principal.currency:
            raise UnderwriteError("collateral currency mismatch")
        if not collateral_value.is_positive:
            raise UnderwriteError("collateral_value must be positive when provided")
        ltv = principal.amount / collateral_value.amount

    declines: List[Dict[str, str]] = []
    if dti > policy.max_dti:
        declines.append(
            {
                "code": "DTI_TOO_HIGH",
                "detail": f"DTI {_ratio_str(dti)} exceeds max {policy.max_dti}",
            }
        )
    if ltv is not None and ltv > policy.max_ltv:
        declines.append(
            {
                "code": "LTV_TOO_HIGH",
                "detail": f"LTV {_ratio_str(ltv)} exceeds max {policy.max_ltv}",
            }
        )
    if credit_score < policy.min_credit_score:
        declines.append(
            {
                "code": "CREDIT_SCORE_TOO_LOW",
                "detail": f"score {credit_score} below minimum {policy.min_credit_score}",
            }
        )
    if policy.max_principal is not None and principal > policy.max_principal:
        declines.append(
            {
                "code": "OVER_MAX_PRINCIPAL",
                "detail": f"principal {principal.to_string()} exceeds max "
                f"{policy.max_principal.to_string()}",
            }
        )

    metrics = {
        "levelPayment": installment.to_dict(),
        "totalInterest": schedule.total_interest.to_dict(),
        "totalRepayable": schedule.total_repayable.to_dict(),
        "grossMonthlyIncome": gross_monthly_income.to_dict(),
        "existingMonthlyDebt": existing_monthly_debt.to_dict(),
        "creditScore": credit_score,
    }
    return UnderwritingDecision(
        approved=not declines,
        declines=tuple(declines),
        monthly_installment=installment,
        dti=_ratio_str(dti),
        ltv=(_ratio_str(ltv) if ltv is not None else None),
        metrics=metrics,
    )
