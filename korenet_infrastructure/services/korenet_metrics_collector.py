"""
KoreNet Metrics Collector - Round 15 Feature 8.
Platform-wide metrics collection with trend tracking.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class MetricType(Enum):
    COUNTER = "COUNTER"
    GAUGE = "GAUGE"
    HISTOGRAM = "HISTOGRAM"

@dataclass
class MetricSample:
    name: str = ""
    value: float = 0.0
    labels: Dict[str, str] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class MetricSeries:
    name: str = ""
    metric_type: MetricType = MetricType.COUNTER
    description: str = ""
    samples: List[MetricSample] = field(default_factory=list)
    current_value: float = 0.0
    min_value: float = float("inf")
    max_value: float = float("-inf")
    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "type": self.metric_type.value, "current_value": round(self.current_value, 4), "min_value": round(self.min_value, 4) if self.min_value != float("inf") else 0, "max_value": round(self.max_value, 4) if self.max_value != float("-inf") else 0, "sample_count": len(self.samples)}

class KoreNetMetricsCollector:
    """Platform-wide metrics collection."""
    def __init__(self) -> None:
        self._series: Dict[str, MetricSeries] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_metric(self, name: str, metric_type: str = "COUNTER", description: str = "") -> MetricSeries:
        series = MetricSeries(name=name, metric_type=MetricType(metric_type), description=description)
        self._series[name] = series
        return series

    def record(self, name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> MetricSample:
        if name not in self._series:
            self.register_metric(name)
        series = self._series[name]
        sample = MetricSample(name=name, value=value, labels=labels or {})
        series.samples.append(sample)
        if series.metric_type == MetricType.COUNTER:
            series.current_value += value
        else:
            series.current_value = value
        series.min_value = min(series.min_value, value)
        series.max_value = max(series.max_value, value)
        return sample

    def get_metric(self, name: str) -> Optional[MetricSeries]:
        return self._series.get(name)

    def get_value(self, name: str) -> float:
        series = self._series.get(name)
        return series.current_value if series else 0.0

    def list_metrics(self) -> List[MetricSeries]:
        return list(self._series.values())

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._series.values())
        return {"total_metrics": len(all_s), "total_samples": sum(len(s.samples) for s in all_s), "counters": sum(1 for s in all_s if s.metric_type == MetricType.COUNTER), "gauges": sum(1 for s in all_s if s.metric_type == MetricType.GAUGE), "histograms": sum(1 for s in all_s if s.metric_type == MetricType.HISTOGRAM), "initialized_at": self._initialized_at}
