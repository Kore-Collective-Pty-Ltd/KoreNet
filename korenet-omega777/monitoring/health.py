"""Health check endpoint aggregator for Omega777."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ComponentHealth(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class HealthCheck:
    component: str
    status: ComponentHealth
    message: str = ""
    latency_ms: float = 0


class HealthAggregator:
    """Aggregates health status across all Omega777 components."""

    def __init__(self) -> None:
        self._checks: dict[str, HealthCheck] = {}

    def report(self, check: HealthCheck) -> None:
        self._checks[check.component] = check

    @property
    def overall_status(self) -> ComponentHealth:
        if not self._checks:
            return ComponentHealth.UNHEALTHY
        statuses = [c.status for c in self._checks.values()]
        if ComponentHealth.UNHEALTHY in statuses:
            return ComponentHealth.UNHEALTHY
        if ComponentHealth.DEGRADED in statuses:
            return ComponentHealth.DEGRADED
        return ComponentHealth.HEALTHY

    def get_health(self) -> dict:
        return {
            "status": self.overall_status,
            "components": {
                k: {"status": v.status, "message": v.message, "latency_ms": v.latency_ms}
                for k, v in self._checks.items()
            },
        }
