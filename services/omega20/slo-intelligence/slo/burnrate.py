"""Multi-window burn-rate alerting and error-budget exhaustion forecasting.

Burn rate is the observed error rate divided by the allowed error rate. A burn
rate of 1 spends the budget exactly over the compliance window; a burn rate of
14.4 spends 2% of a 30-day budget in one hour (Google SRE fast-burn). Forecast
linearly extrapolates the current consumption to the end of the window.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .errorbudget import allowed_error_rate
from .models import BudgetForecast, BurnRate, Severity, SloSpec

_R6 = Decimal("0.000001")
_R4 = Decimal("0.0001")
_R2 = Decimal("0.01")


def _q(value: Decimal, q: Decimal) -> Decimal:
    return value.quantize(q, rounding=ROUND_HALF_UP)


def _severity(burn: Decimal, settings: Settings) -> Severity:
    fast = Decimal(str(settings.fast_burn_threshold))
    slow = Decimal(str(settings.slow_burn_threshold))
    if burn >= fast:
        return Severity.CRITICAL
    if burn >= slow:
        return Severity.HIGH
    if burn >= Decimal("1"):
        return Severity.MEDIUM
    return Severity.LOW


def compute_burn_rates(slos: List[SloSpec], settings: Settings) -> List[BurnRate]:
    out: List[BurnRate] = []
    slow = Decimal(str(settings.slow_burn_threshold))
    for spec in slos:
        aer = allowed_error_rate(spec)
        for w in spec.burn_windows:
            if w.total_events < settings.min_window_events:
                continue
            total = Decimal(w.total_events)
            bad = Decimal(w.bad_events)
            observed_error_rate = bad / total if total > 0 else Decimal("0")
            if aer > 0:
                burn = observed_error_rate / aer
            else:
                burn = Decimal("0") if bad == 0 else Decimal("999999")
            sev = _severity(burn, settings)
            out.append(
                BurnRate(
                    sloName=spec.slo_name,
                    window=w.window,
                    observedErrorRate=_q(observed_error_rate, _R6),
                    allowedErrorRate=_q(aer, _R6),
                    burnRate=_q(burn, _R4),
                    severity=sev,
                    thresholdExceeded=burn >= slow,
                )
            )
    out.sort(key=lambda b: b.burn_rate, reverse=True)
    return out


def forecast_budgets(slos: List[SloSpec], settings: Settings) -> List[BudgetForecast]:
    out: List[BudgetForecast] = []
    for spec in slos:
        aer = allowed_error_rate(spec)
        total = Decimal(spec.total_events)
        bad = Decimal(spec.bad_events)
        allowed_bad = total * aer
        observed_error_rate = bad / total if total > 0 else Decimal("0")
        current_burn = observed_error_rate / aer if aer > 0 else Decimal("0")

        if allowed_bad > 0:
            consumed = bad / allowed_bad
        else:
            consumed = Decimal("0") if bad == 0 else Decimal("1")

        window_hours = Decimal(spec.window_days) * Decimal("24")
        elapsed = Decimal(str(spec.elapsed_hours))
        remaining = Decimal("1") - consumed

        hours_to_exhaustion = None
        if elapsed > 0 and consumed > 0 and remaining > 0:
            per_hour = consumed / elapsed
            if per_hour > 0:
                hours_to_exhaustion = _q(remaining / per_hour, _R2)

        if elapsed > 0:
            projected = consumed * (window_hours / elapsed)
        else:
            projected = consumed

        exhaustion_within_window = consumed >= Decimal("1") or (
            hours_to_exhaustion is not None
            and (elapsed + hours_to_exhaustion) <= window_hours
        )

        out.append(
            BudgetForecast(
                sloName=spec.slo_name,
                currentBurnRate=_q(current_burn, _R4),
                budgetConsumedFraction=_q(consumed, _R6),
                hoursToExhaustion=hours_to_exhaustion,
                exhaustionWithinWindow=exhaustion_within_window,
                projectedEndConsumption=_q(projected, _R6),
            )
        )
    out.sort(key=lambda f: f.projected_end_consumption, reverse=True)
    return out
