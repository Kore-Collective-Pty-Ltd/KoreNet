"""DORA delivery metrics.

Computes the four DORA metrics deterministically from the delivery snapshot and
classifies each into an ELITE / HIGH / MEDIUM / LOW performance band using the
canonical thresholds. Overall band is the conservative (worst) of the four.

  * Deployment frequency  — successful deployments per day over the window.
  * Lead time for changes — mean commit->deploy seconds.
  * Change failure rate   — failed deployments / total deployments.
  * Time to restore        — mean restore seconds after a failed deployment.
"""

from __future__ import annotations

from typing import List, Optional

from .models import Deployment, DeployStatus, DoraMetrics, PerformanceBand

_DAY = 86400.0
_HOUR = 3600.0
_WEEK = 604800.0
_MONTH = 2592000.0

_BAND_ORDER = {
    PerformanceBand.ELITE: 3,
    PerformanceBand.HIGH: 2,
    PerformanceBand.MEDIUM: 1,
    PerformanceBand.LOW: 0,
}


def _freq_band(per_day: float) -> PerformanceBand:
    if per_day >= 1.0:
        return PerformanceBand.ELITE  # on-demand / multiple per day
    if per_day >= 1.0 / 7.0:
        return PerformanceBand.HIGH  # weekly+
    if per_day >= 1.0 / 30.0:
        return PerformanceBand.MEDIUM  # monthly+
    return PerformanceBand.LOW


def _lead_band(seconds: Optional[float]) -> PerformanceBand:
    if seconds is None:
        return PerformanceBand.LOW
    if seconds < _HOUR:
        return PerformanceBand.ELITE
    if seconds < _DAY:
        return PerformanceBand.HIGH
    if seconds < _WEEK:
        return PerformanceBand.MEDIUM
    return PerformanceBand.LOW


def _cfr_band(rate: float) -> PerformanceBand:
    if rate <= 0.15:
        return PerformanceBand.ELITE
    if rate <= 0.30:
        return PerformanceBand.HIGH
    if rate <= 0.45:
        return PerformanceBand.MEDIUM
    return PerformanceBand.LOW


def _restore_band(seconds: Optional[float]) -> PerformanceBand:
    if seconds is None:
        return PerformanceBand.ELITE  # no failures to restore from
    if seconds < _HOUR:
        return PerformanceBand.ELITE
    if seconds < _DAY:
        return PerformanceBand.HIGH
    if seconds < _WEEK:
        return PerformanceBand.MEDIUM
    return PerformanceBand.LOW


def _mean(values: List[float]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 3)


def compute_dora(deployments: List[Deployment], window_days: float) -> DoraMetrics:
    window = window_days if window_days and window_days > 0 else 1.0
    total = len(deployments)
    successes = [d for d in deployments if d.status == DeployStatus.SUCCESS]
    failures = [d for d in deployments if d.status == DeployStatus.FAILURE]

    freq_per_day = round(len(successes) / window, 6)
    lead = _mean(
        [d.lead_time_seconds for d in successes if d.lead_time_seconds is not None]
    )
    cfr = round(len(failures) / total, 6) if total > 0 else 0.0
    restore = _mean(
        [d.restore_seconds for d in failures if d.restore_seconds is not None]
    )

    freq_band = _freq_band(freq_per_day)
    lead_band = _lead_band(lead)
    cfr_band = _cfr_band(cfr)
    restore_band = _restore_band(restore)

    overall = min(
        (freq_band, lead_band, cfr_band, restore_band), key=lambda b: _BAND_ORDER[b]
    )

    return DoraMetrics(
        deploymentFrequencyPerDay=freq_per_day,
        meanLeadTimeSeconds=lead,
        changeFailureRate=cfr,
        meanTimeToRestoreSeconds=restore,
        deploymentFrequencyBand=freq_band,
        leadTimeBand=lead_band,
        changeFailureBand=cfr_band,
        restoreTimeBand=restore_band,
        overallBand=overall,
    )
