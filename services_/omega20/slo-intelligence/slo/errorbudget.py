"""Error-budget computation (exact Decimal arithmetic).

For an SLO with success objective `o` over a compliance window, the error
budget is the allowed error rate `1 - o`. Given `total` observed events and
`bad` failed events so far:

  allowed_bad             = total * (1 - o)
  observed_success_ratio  = 1 - bad/total
  budget_consumed         = bad / allowed_bad         (fraction of budget spent)
  budget_remaining        = 1 - budget_consumed
  compliant               = observed_success_ratio >= o   (budget_consumed <= 1)
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import ErrorBudgetStatus, SloSpec

_R6 = Decimal("0.000001")
_R2 = Decimal("0.01")


def _ratio(value: Decimal) -> Decimal:
    return value.quantize(_R6, rounding=ROUND_HALF_UP)


def allowed_error_rate(spec: SloSpec) -> Decimal:
    o = spec.objective
    if o < 0:
        o = Decimal("0")
    if o > 1:
        o = Decimal("1")
    return Decimal("1") - o


def compute_error_budgets(
    slos: List[SloSpec], settings: Settings
) -> List[ErrorBudgetStatus]:
    out: List[ErrorBudgetStatus] = []
    for spec in slos:
        total = Decimal(spec.total_events)
        bad = Decimal(spec.bad_events)
        aer = allowed_error_rate(spec)
        allowed_bad = _ratio(total * aer)

        if total > 0:
            observed_error_rate = bad / total
        else:
            observed_error_rate = Decimal("0")
        observed_success_ratio = Decimal("1") - observed_error_rate

        if allowed_bad > 0:
            consumed = bad / allowed_bad
        else:
            # Zero-tolerance SLO (objective == 1): any failure exhausts.
            consumed = Decimal("0") if bad == 0 else Decimal("1")

        remaining = Decimal("1") - consumed
        compliant = observed_success_ratio >= spec.objective
        exhausted = consumed >= Decimal("1")

        out.append(
            ErrorBudgetStatus(
                sloName=spec.slo_name,
                sli=spec.sli,
                objective=spec.objective,
                windowDays=spec.window_days,
                totalEvents=spec.total_events,
                badEvents=spec.bad_events,
                allowedBad=allowed_bad,
                observedSuccessRatio=_ratio(observed_success_ratio),
                budgetConsumedFraction=_ratio(consumed),
                budgetRemainingFraction=_ratio(remaining),
                compliant=compliant,
                exhausted=exhausted,
            )
        )
    out.sort(key=lambda s: s.budget_consumed_fraction, reverse=True)
    return out
