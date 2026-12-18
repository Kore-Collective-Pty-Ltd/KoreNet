"""MAD-based per-region anomaly detection.

For each service, and for each monitored metric (p95 latency, error rate,
saturation), we compute the median and Median Absolute Deviation (MAD) across
the participating regions, then flag regions whose Iglewicz-Hoaglin modified
z-score exceeds the configured threshold:

    modifiedZ = 0.6745 * (value - median) / MAD

When MAD is zero (identical values) we fall back to the mean absolute deviation
scaled by 1.253314; when that is also zero the distribution is degenerate and no
anomaly is raised. Fewer than three regions is treated as insufficient signal.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from .config import Settings
from .models import ObservabilitySnapshot, RegionAnomaly, RegionSignal

_MAD_SCALE = 0.6745
_MEANAD_SCALE = 1.253314
_MIN_SAMPLES = 3

# Metrics scored for anomalies: (label, accessor). All are "higher is worse".
_METRICS: List[Tuple[str, str]] = [
    ("latencyP95Ms", "latency_p95_ms"),
    ("errorRate", "error_rate"),
    ("saturation", "saturation"),
]


def _median(values: List[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _mad(values: List[float], median: float) -> float:
    return _median([abs(v - median) for v in values])


def _mean_abs_dev(values: List[float], median: float) -> float:
    if not values:
        return 0.0
    return sum(abs(v - median) for v in values) / len(values)


def _severity(modified_z: float, threshold: float) -> str:
    ratio = abs(modified_z) / threshold if threshold > 0 else 0.0
    if ratio >= 2.0:
        return "CRITICAL"
    if ratio >= 1.5:
        return "HIGH"
    return "MEDIUM"


def detect_anomalies(
    snapshot: ObservabilitySnapshot, settings: Settings
) -> List[RegionAnomaly]:
    by_service: Dict[str, List[RegionSignal]] = {}
    for signal in snapshot.signals:
        by_service.setdefault(signal.service, []).append(signal)

    threshold = settings.anomaly_z_threshold
    anomalies: List[RegionAnomaly] = []

    for service in sorted(by_service):
        signals = by_service[service]
        if len(signals) < _MIN_SAMPLES:
            continue
        for label, attr in _METRICS:
            values = [float(getattr(s, attr)) for s in signals]
            median = _median(values)
            mad = _mad(values, median)
            scale = mad / _MAD_SCALE if mad > 0.0 else 0.0
            if scale <= 0.0:
                mean_ad = _mean_abs_dev(values, median)
                scale = mean_ad * _MEANAD_SCALE if mean_ad > 0.0 else 0.0
            if scale <= 0.0:
                continue
            for signal in signals:
                value = float(getattr(signal, attr))
                # Robust modified z-score. With MAD>0, scale = MAD/0.6745 so
                # this equals 0.6745*(value-median)/MAD (Iglewicz-Hoaglin);
                # with the mean-abs-dev fallback, scale = meanAD*1.253314.
                modified_z = (value - median) / scale
                if abs(modified_z) <= threshold:
                    continue
                anomalies.append(
                    RegionAnomaly(
                        region_id=signal.region_id,
                        service=service,
                        metric=label,
                        value=round(value, 6),
                        median=round(median, 6),
                        mad=round(mad, 6),
                        modified_z=round(modified_z, 6),
                        threshold=threshold,
                        direction="high" if value >= median else "low",
                        severity=_severity(modified_z, threshold),
                    )
                )
    return anomalies
