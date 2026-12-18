"""SLO error-budget burn-rate analysis.

For each SLO target we compute the error budget (1 - availabilityTarget), the
observed error rate across the service's region signals, and the burn-rate
multiplier (observedErrorRate / errorBudget). Standard SRE semantics: at
burn-rate 1 the budget lasts exactly the window; at burn-rate N it is exhausted
in window/N. A service is flagged `breaching` when the burn-rate meets or
exceeds the configured alert multiplier.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import ObservabilitySnapshot, RegionSignal, SloBurn, SloTarget


def _mean_error_rate(signals: List[RegionSignal]) -> float:
    if not signals:
        return 0.0
    total = sum(max(0.0, s.error_rate) for s in signals)
    return total / len(signals)


def compute_slo_burn(
    snapshot: ObservabilitySnapshot, settings: Settings
) -> List[SloBurn]:
    by_service: Dict[str, List[RegionSignal]] = {}
    for signal in snapshot.signals:
        by_service.setdefault(signal.service, []).append(signal)

    results: List[SloBurn] = []
    for slo in sorted(snapshot.slos, key=lambda s: s.service):
        signals = by_service.get(slo.service, [])
        observed = _mean_error_rate(signals)
        error_budget = max(0.0, 1.0 - slo.availability_target)
        burn_rate = _burn_rate(observed, error_budget)
        budget_remaining = _budget_remaining(burn_rate)
        projected = _projected_exhaustion(slo.window_hours, burn_rate)
        results.append(
            SloBurn(
                service=slo.service,
                availability_target=slo.availability_target,
                window_hours=slo.window_hours,
                observed_error_rate=round(observed, 6),
                error_budget=round(error_budget, 6),
                burn_rate=round(burn_rate, 6),
                budget_remaining=round(budget_remaining, 6),
                projected_exhaustion_hours=(
                    round(projected, 6) if projected is not None else None
                ),
                breaching=burn_rate >= settings.slo_burn_alert,
            )
        )
    return results


# Finite sentinel used when the error budget is zero and errors are observed
# (a 100% availability target). Keeps every output JSON-safe (no Infinity).
_MAX_BURN_RATE = 1_000_000.0


def _burn_rate(observed_error_rate: float, error_budget: float) -> float:
    if error_budget <= 0.0:
        # A zero (100% availability) budget means any error is an instant
        # breach; represent as a large-but-finite, JSON-safe burn signal.
        return _MAX_BURN_RATE if observed_error_rate > 0.0 else 0.0
    return observed_error_rate / error_budget


def _budget_remaining(burn_rate: float) -> float:
    if burn_rate <= 0.0:
        return 1.0
    return max(0.0, min(1.0, 1.0 / burn_rate))


def _projected_exhaustion(window_hours: float, burn_rate: float):
    if burn_rate <= 0.0:
        return None
    return window_hours / burn_rate
