"""Cost-anomaly, budget-forecast, and commitment-coverage analysis (Decimal)."""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import List

from .config import Settings
from .models import (
    Budget,
    BudgetStatus,
    Commitment,
    CommitmentGap,
    CostAnomaly,
    CostRecord,
    Severity,
)

_CENTS = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def detect_anomalies(costs: List[CostRecord], settings: Settings) -> List[CostAnomaly]:
    """Per-service daily spend vs the service's median daily spend."""
    by_service = defaultdict(list)
    for c in costs:
        by_service[c.service].append(c)

    anomalies: List[CostAnomaly] = []
    for service, records in by_service.items():
        if len(records) < 3:
            continue
        amounts = [r.amount for r in records]
        med = Decimal(str(median([float(a) for a in amounts])))
        if med <= 0:
            continue
        for r in records:
            ratio = float(r.amount / med) if med > 0 else 0.0
            if ratio >= settings.anomaly_ratio:
                if ratio >= settings.anomaly_ratio * 2:
                    sev = Severity.CRITICAL
                elif ratio >= settings.anomaly_ratio * 1.5:
                    sev = Severity.HIGH
                else:
                    sev = Severity.MEDIUM
                anomalies.append(
                    CostAnomaly(
                        service=service,
                        day=r.day,
                        expected=_money(med),
                        actual=_money(r.amount),
                        deviationRatio=round(ratio, 4),
                        severity=sev,
                    )
                )
    anomalies.sort(key=lambda a: a.deviation_ratio, reverse=True)
    return anomalies


def forecast_budgets(budgets: List[Budget]) -> List[BudgetStatus]:
    out: List[BudgetStatus] = []
    for b in budgets:
        day = max(1, b.day_of_month)
        days = max(day, b.days_in_month)
        # Linear run-rate forecast to end of month.
        daily = b.spent / Decimal(day)
        forecast = _money(daily * Decimal(days))
        util = float(b.spent / b.monthly_limit) if b.monthly_limit > 0 else 0.0
        breach = forecast > b.monthly_limit
        out.append(
            BudgetStatus(
                scope=b.scope,
                spent=_money(b.spent),
                limit=_money(b.monthly_limit),
                forecastEndOfMonth=forecast,
                utilization=round(util, 4),
                breachForecast=breach,
            )
        )
    out.sort(key=lambda s: s.forecast_end_of_month, reverse=True)
    return out


def analyze_commitments(
    commitments: List[Commitment], settings: Settings
) -> List[CommitmentGap]:
    gaps: List[CommitmentGap] = []
    for c in commitments:
        total = c.covered_spend + c.on_demand_spend
        coverage = float(c.covered_spend / total) if total > 0 else 1.0
        if coverage < settings.commitment_coverage_floor and c.on_demand_spend > 0:
            # Recommend committing the steady-state on-demand spend.
            recommended = _money(c.on_demand_spend)
            gaps.append(
                CommitmentGap(
                    scope=c.scope,
                    coverage=round(coverage, 4),
                    onDemandSpend=_money(c.on_demand_spend),
                    recommendedCommitment=recommended,
                )
            )
    gaps.sort(key=lambda g: g.on_demand_spend, reverse=True)
    return gaps
