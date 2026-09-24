"""Health check executor — probes service endpoints for readiness."""

from __future__ import annotations

import asyncio
import time
from typing import Optional

import httpx
import structlog

from .models import HealthProbeType, HealthResult, ServiceEntry

logger = structlog.get_logger()


async def check_service_health(
    service: ServiceEntry,
    client: Optional[httpx.AsyncClient] = None,
) -> HealthResult:
    """Execute a health check against a single service.

    Constructs the in-cluster URL from service name + namespace and probes
    the configured health endpoint.
    """
    if service.health_probe == HealthProbeType.NONE:
        return HealthResult(
            service_name=service.name,
            namespace=service.namespace,
            healthy=True,
            status_code=None,
            latency_ms=0.0,
        )

    url = _build_health_url(service)
    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(timeout=10.0)

    try:
        start = time.monotonic()
        response = await client.get(url)
        latency_ms = (time.monotonic() - start) * 1000

        healthy = response.status_code == service.expected_status
        return HealthResult(
            service_name=service.name,
            namespace=service.namespace,
            healthy=healthy,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
    except httpx.ConnectError as e:
        return HealthResult(
            service_name=service.name,
            namespace=service.namespace,
            healthy=False,
            error=f"Connection refused: {e}",
        )
    except httpx.TimeoutException:
        return HealthResult(
            service_name=service.name,
            namespace=service.namespace,
            healthy=False,
            error="Timeout",
        )
    except Exception as e:
        return HealthResult(
            service_name=service.name,
            namespace=service.namespace,
            healthy=False,
            error=str(e),
        )
    finally:
        if owns_client:
            await client.aclose()


async def check_layer_health(
    services: list[ServiceEntry],
    client: Optional[httpx.AsyncClient] = None,
) -> list[HealthResult]:
    """Check health of all services in a layer concurrently."""
    tasks = [check_service_health(svc, client) for svc in services]
    return await asyncio.gather(*tasks)


def _build_health_url(service: ServiceEntry) -> str:
    """Build in-cluster URL for a service health endpoint.

    Pattern: http://{name}.{namespace}.svc.cluster.local:{port}{path}
    """
    host = f"{service.k8s_name}.{service.namespace}.svc.cluster.local"
    path = service.health_path if service.health_path.startswith("/") else f"/{service.health_path}"
    return f"http://{host}:{service.health_port}{path}"
