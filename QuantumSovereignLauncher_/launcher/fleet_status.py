"""Fleet health status aggregation — real-time fleet readiness."""

from __future__ import annotations

import asyncio
from typing import Optional

import httpx
import structlog

from .config import load_boot_sequence
from .health import check_service_health
from .models import BootSequence, HealthResult, ServiceEntry

logger = structlog.get_logger()


class FleetStatus:
    """Aggregates health across all sovereign stack services."""

    def __init__(self, boot_sequence: Optional[BootSequence] = None):
        self.boot_sequence = boot_sequence or load_boot_sequence()
        self._cache: dict[str, HealthResult] = {}

    @property
    def total_services(self) -> int:
        return sum(len(layer.services) for layer in self.boot_sequence.layers)

    @property
    def healthy_count(self) -> int:
        return sum(1 for r in self._cache.values() if r.healthy)

    @property
    def readiness_pct(self) -> float:
        if self.total_services == 0:
            return 0.0
        return (self.healthy_count / self.total_services) * 100.0

    async def refresh(self) -> dict[str, HealthResult]:
        """Refresh health for all services across all layers."""
        all_services: list[ServiceEntry] = []
        for layer in self.boot_sequence.layers:
            all_services.extend(layer.services)

        async with httpx.AsyncClient(timeout=10.0) as client:
            tasks = [check_service_health(svc, client) for svc in all_services]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        self._cache.clear()
        for result in results:
            if isinstance(result, HealthResult):
                self._cache[f"{result.namespace}/{result.service_name}"] = result
            elif isinstance(result, Exception):
                logger.warning("health_check_exception", error=str(result))

        return self._cache

    def get_layer_status(self, layer_num: int) -> dict:
        """Get health summary for a specific layer."""
        for layer in self.boot_sequence.layers:
            if layer.layer == layer_num:
                services_status = []
                for svc in layer.services:
                    key = f"{svc.namespace}/{svc.name}"
                    result = self._cache.get(key)
                    services_status.append({
                        "name": svc.name,
                        "namespace": svc.namespace,
                        "healthy": result.healthy if result else False,
                        "latency_ms": result.latency_ms if result else None,
                        "error": result.error if result else "not checked",
                    })
                healthy = sum(1 for s in services_status if s["healthy"])
                return {
                    "layer": layer.layer,
                    "name": layer.name,
                    "total": len(services_status),
                    "healthy": healthy,
                    "services": services_status,
                }
        return {"error": f"Layer {layer_num} not found"}

    def get_summary(self) -> dict:
        """Get overall fleet health summary."""
        layers_summary = []
        for layer in self.boot_sequence.layers:
            layer_healthy = 0
            for svc in layer.services:
                key = f"{svc.namespace}/{svc.name}"
                result = self._cache.get(key)
                if result and result.healthy:
                    layer_healthy += 1
            layers_summary.append({
                "layer": layer.layer,
                "name": layer.name,
                "total": len(layer.services),
                "healthy": layer_healthy,
            })

        return {
            "total_services": self.total_services,
            "healthy_services": self.healthy_count,
            "readiness_pct": round(self.readiness_pct, 1),
            "layers": layers_summary,
        }
