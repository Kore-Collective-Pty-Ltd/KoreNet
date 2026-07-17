"""Dataset freshness analysis (exact Decimal ratios).

`ageMinutes = asOf - lastUpdated`; `stalenessRatio = ageMinutes /
expectedIntervalMinutes`. A dataset is stale when the ratio reaches the breach
ratio, and severity grades by how far past the SLA it is.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import DatasetProfile, FreshnessStatus, Severity

_R4 = Decimal("0.0001")
_R2 = Decimal("0.01")


def _q(value: Decimal, q: Decimal) -> Decimal:
    return value.quantize(q, rounding=ROUND_HALF_UP)


def _age_minutes(dataset: DatasetProfile) -> Decimal:
    if dataset.last_updated is None:
        return Decimal("0")
    reference = dataset.as_of
    if reference is None:
        # No explicit as-of: use "now" in the same awareness as last_updated.
        reference = datetime.now(timezone.utc if dataset.last_updated.tzinfo else None)
    delta_seconds = (reference - dataset.last_updated).total_seconds()
    if delta_seconds < 0:
        delta_seconds = 0.0
    return _q(Decimal(str(delta_seconds)) / Decimal("60"), _R2)


def analyze_freshness(
    datasets: List[DatasetProfile], settings: Settings
) -> List[FreshnessStatus]:
    breach = Decimal(str(settings.freshness_breach_ratio))
    out: List[FreshnessStatus] = []
    for d in datasets:
        interval = d.expected_interval_minutes if d.expected_interval_minutes > 0 else 1
        age = _age_minutes(d)
        ratio = _q(age / Decimal(interval), _R4)
        stale = ratio >= breach and d.last_updated is not None

        if not stale:
            sev = Severity.LOW
        elif ratio >= breach * 2:
            sev = Severity.CRITICAL
        elif ratio >= breach * Decimal("1.5"):
            sev = Severity.HIGH
        else:
            sev = Severity.MEDIUM

        out.append(
            FreshnessStatus(
                dataset=d.dataset,
                ageMinutes=age,
                expectedIntervalMinutes=d.expected_interval_minutes,
                stalenessRatio=ratio,
                stale=stale,
                severity=sev,
            )
        )
    out.sort(key=lambda f: f.staleness_ratio, reverse=True)
    return out
