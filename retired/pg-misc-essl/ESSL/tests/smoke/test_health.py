<<<<<<< origin/main
"""Smoke tests for service health endpoints.

These tests can run against local or deployed environments.
Set environment variables to point to the correct URLs.
"""

from __future__ import annotations

import os

import httpx
import pytest

SERVICES = {
    "api-gateway": os.environ.get("API_GATEWAY_URL", "http://localhost:8000"),
    "graph-service": os.environ.get("GRAPH_SERVICE_URL", "http://localhost:8001"),
    "ingestion-service": os.environ.get(
        "INGESTION_SERVICE_URL", "http://localhost:8002"
    ),
    "simulation-service": os.environ.get(
        "SIMULATION_SERVICE_URL", "http://localhost:8003"
    ),
    "scoring-service": os.environ.get("SCORING_SERVICE_URL", "http://localhost:8004"),
}


@pytest.mark.parametrize("service_name,url", list(SERVICES.items()))
def test_service_health(service_name: str, url: str) -> None:
    try:
        r = httpx.get(f"{url}/health", timeout=10)
        assert r.status_code == 200
        data = r.json()
        assert "status" in data
        assert data["status"] in ("ok", "degraded")
        assert data["service"] == service_name
    except httpx.ConnectError:
        pytest.skip(f"{service_name} not running at {url}")


@pytest.mark.parametrize("service_name,url", list(SERVICES.items()))
def test_service_metrics(service_name: str, url: str) -> None:
    try:
        r = httpx.get(f"{url}/metrics", timeout=10)
        assert r.status_code == 200
    except httpx.ConnectError:
        pytest.skip(f"{service_name} not running at {url}")
=======
"""Smoke tests for service health endpoints.

These tests can run against local or deployed environments.
Set environment variables to point to the correct URLs.
"""

from __future__ import annotations

import os

import httpx
import pytest

SERVICES = {
    "api-gateway": os.environ.get("API_GATEWAY_URL", "http://localhost:8000"),
    "graph-service": os.environ.get("GRAPH_SERVICE_URL", "http://localhost:8001"),
    "ingestion-service": os.environ.get(
        "INGESTION_SERVICE_URL", "http://localhost:8002"
    ),
    "simulation-service": os.environ.get(
        "SIMULATION_SERVICE_URL", "http://localhost:8003"
    ),
    "scoring-service": os.environ.get("SCORING_SERVICE_URL", "http://localhost:8004"),
}


@pytest.mark.parametrize("service_name,url", list(SERVICES.items()))
def test_service_health(service_name: str, url: str) -> None:
    try:
        r = httpx.get(f"{url}/health", timeout=10)
        assert r.status_code == 200
        data = r.json()
        assert "status" in data
        assert data["status"] in ("ok", "degraded")
        assert data["service"] == service_name
    except httpx.ConnectError:
        pytest.skip(f"{service_name} not running at {url}")


@pytest.mark.parametrize("service_name,url", list(SERVICES.items()))
def test_service_metrics(service_name: str, url: str) -> None:
    try:
        r = httpx.get(f"{url}/metrics", timeout=10)
        assert r.status_code == 200
    except httpx.ConnectError:
        pytest.skip(f"{service_name} not running at {url}")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
