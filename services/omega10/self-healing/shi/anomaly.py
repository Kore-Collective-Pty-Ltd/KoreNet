"""Anomaly detection on metric series.

Uses a robust median / MAD (median absolute deviation) z-score so a single
spike does not poison the baseline (unlike mean/stddev). A point is anomalous
when |modified z-score| exceeds the configured threshold. Direction is SPIKE
(above baseline) or DROP (below baseline). Fully self-contained (stdlib only).
"""

from __future__ import annotations

from statistics import median
from typing import List

from .config import Settings
from .models import Anomaly, AnomalyDirection, MetricSeries

# Consistency constant so MAD approximates the standard deviation for normal data.
_MAD_SCALE = 0.6744897501960817


class AnomalyDetector:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def detect(self, series: MetricSeries) -> List[Anomaly]:
        points = series.points
        if len(points) < 5:
            # Not enough history for a robust baseline.
            return []
        values = [p.value for p in points]
        med = median(values)
        abs_dev = [abs(v - med) for v in values]
        mad = median(abs_dev)

        anomalies: List[Anomaly] = []

        if mad == 0:
            # Degenerate spread: fall back to flagging any value != median.
            for p in points:
                if p.value != med:
                    direction = (
                        AnomalyDirection.SPIKE
                        if p.value > med
                        else AnomalyDirection.DROP
                    )
                    anomalies.append(
                        Anomaly(
                            metric=series.name,
                            service=series.service,
                            value=p.value,
                            baseline=med,
                            zScore=float("inf"),
                            direction=direction,
                            ts=p.ts,
                        )
                    )
            return anomalies

        threshold = self._settings.anomaly_z_threshold
        for p in points:
            z = _MAD_SCALE * (p.value - med) / mad
            if abs(z) >= threshold:
                anomalies.append(
                    Anomaly(
                        metric=series.name,
                        service=series.service,
                        value=p.value,
                        baseline=round(med, 6),
                        zScore=round(z, 4),
                        direction=(
                            AnomalyDirection.SPIKE if z > 0 else AnomalyDirection.DROP
                        ),
                        ts=p.ts,
                    )
                )
        return anomalies

    def detect_all(self, series_list: List[MetricSeries]) -> List[Anomaly]:
        found: List[Anomaly] = []
        for series in series_list:
            found.extend(self.detect(series))
        # Most extreme first.
        found.sort(key=lambda a: abs(a.z_score), reverse=True)
        return found
