"""
API Rate Analytics - Round 13 Feature 7.
Per-endpoint rate tracking with trend analysis.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class EndpointMetric:
    endpoint: str = ""
    method: str = "GET"
    total_requests: int = 0
    total_errors: int = 0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    latency_samples: List[float] = field(default_factory=list)
    def error_rate(self) -> float:
        return round(self.total_errors / max(self.total_requests, 1) * 100, 2)
    def to_dict(self) -> Dict[str, Any]:
        return {"endpoint": self.endpoint, "method": self.method, "total_requests": self.total_requests, "total_errors": self.total_errors, "error_rate": self.error_rate(), "avg_latency_ms": round(self.avg_latency_ms, 2), "p95_latency_ms": round(self.p95_latency_ms, 2), "p99_latency_ms": round(self.p99_latency_ms, 2)}

class APIRateAnalytics:
    """Per-endpoint rate tracking with trend analysis."""
    def __init__(self) -> None:
        self._metrics: Dict[str, EndpointMetric] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def record_request(self, endpoint: str, method: str = "GET", latency_ms: float = 0.0, is_error: bool = False) -> EndpointMetric:
        key = f"{method}:{endpoint}"
        if key not in self._metrics:
            self._metrics[key] = EndpointMetric(endpoint=endpoint, method=method)
        m = self._metrics[key]
        m.total_requests += 1
        if is_error: m.total_errors += 1
        m.latency_samples.append(latency_ms)
        samples = sorted(m.latency_samples)
        m.avg_latency_ms = sum(samples) / len(samples)
        p95_idx = int(len(samples) * 0.95)
        p99_idx = int(len(samples) * 0.99)
        m.p95_latency_ms = samples[min(p95_idx, len(samples)-1)]
        m.p99_latency_ms = samples[min(p99_idx, len(samples)-1)]
        return m

    def get_metric(self, endpoint: str, method: str = "GET") -> Optional[EndpointMetric]:
        return self._metrics.get(f"{method}:{endpoint}")

    def list_metrics(self) -> List[EndpointMetric]:
        return sorted(self._metrics.values(), key=lambda m: m.total_requests, reverse=True)

    def get_slowest_endpoints(self, limit: int = 10) -> List[EndpointMetric]:
        return sorted(self._metrics.values(), key=lambda m: m.avg_latency_ms, reverse=True)[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        all_m = list(self._metrics.values())
        total_req = sum(m.total_requests for m in all_m)
        total_err = sum(m.total_errors for m in all_m)
        return {"total_endpoints": len(all_m), "total_requests": total_req, "total_errors": total_err, "overall_error_rate": round(total_err / max(total_req, 1) * 100, 2), "initialized_at": self._initialized_at}
