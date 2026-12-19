<<<<<<< origin/main
"""Integration tests for API Gateway.

These tests require running services (docker-compose up).
Run with: pytest tests/integration/ -v
"""

from __future__ import annotations

import os

import httpx
import pytest

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")


@pytest.fixture(scope="module")
def api_client() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=30)


@pytest.fixture(scope="module")
def auth_headers(api_client: httpx.Client) -> dict[str, str]:
    r = api_client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "test@essl.dev",
            "password": "testpass123",
            "tenant_name": "test-tenant",
        },
    )
    if r.status_code == 409:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "testuser",
                "password": "testpass123",
            },
        )
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestHealth:
    def test_health_endpoint(self, api_client: httpx.Client) -> None:
        r = api_client.get("/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] in ("ok", "degraded")
        assert data["service"] == "api-gateway"
        assert "dependencies" in data

    def test_metrics_endpoint(self, api_client: httpx.Client) -> None:
        r = api_client.get("/metrics")
        assert r.status_code == 200


class TestAuth:
    def test_login(self, api_client: httpx.Client) -> None:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "testuser",
                "password": "testpass123",
            },
        )
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_invalid(self, api_client: httpx.Client) -> None:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "nonexistent",
                "password": "wrong",
            },
        )
        assert r.status_code == 401


class TestProjectsCRUD:
    def test_create_and_list(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "Integration Test Project",
                "description": "Testing",
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        project = r.json()
        assert project["name"] == "Integration Test Project"

        r = api_client.get("/projects/", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestEntitiesAndDependencies:
    def test_entity_crud(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "Entity Test Project",
                "description": "Testing entities",
            },
            headers=auth_headers,
        )
        project_id = r.json()["id"]

        r = api_client.post(
            f"/projects/{project_id}/entities/",
            json={
                "type": "bank",
                "name": "Test Bank",
                "region": "Test",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.8,
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        entity = r.json()
        assert entity["name"] == "Test Bank"

        r = api_client.get(f"/projects/{project_id}/entities/", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestEndToEnd:
    """Integration test: seed -> run scenario -> verify results."""

    def test_full_workflow(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "E2E Test",
                "description": "End to end",
            },
            headers=auth_headers,
        )
        project_id = r.json()["id"]

        entities = [
            {
                "type": "reservoir",
                "name": "Water Source",
                "buffer_capacity": 0.3,
                "failure_threshold": 0.8,
            },
            {
                "type": "farm",
                "name": "Farm A",
                "buffer_capacity": 0.2,
                "failure_threshold": 0.7,
            },
            {
                "type": "bank",
                "name": "Bank X",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.9,
            },
        ]
        r = api_client.post(
            f"/projects/{project_id}/entities/bulk", json=entities, headers=auth_headers
        )
        assert r.status_code == 201
        created = r.json()
        assert len(created) == 3

        entity_map = {e["name"]: e["id"] for e in created}
        deps = [
            {
                "source_entity_id": entity_map["Water Source"],
                "target_entity_id": entity_map["Farm A"],
                "dependency_type": "water",
                "strength": 0.9,
                "lag_time": 1,
                "substitutability": 0.2,
            },
            {
                "source_entity_id": entity_map["Farm A"],
                "target_entity_id": entity_map["Bank X"],
                "dependency_type": "supply",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.3,
            },
        ]
        r = api_client.post(
            f"/projects/{project_id}/dependencies/bulk", json=deps, headers=auth_headers
        )
        assert r.status_code == 201

        r = api_client.post(
            f"/projects/{project_id}/scenarios/",
            json={
                "name": "E2E Drought",
                "description": "Test cascade",
                "params": {
                    "initial_shocks": {entity_map["Water Source"]: 0.95},
                    "max_steps": 10,
                },
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        scenario_id = r.json()["id"]

        r = api_client.get(
            f"/projects/{project_id}/scenarios/{scenario_id}", headers=auth_headers
        )
        assert r.status_code == 200
        assert r.json()["name"] == "E2E Drought"
=======
"""Integration tests for API Gateway.

These tests require running services (docker-compose up).
Run with: pytest tests/integration/ -v
"""

from __future__ import annotations

import os

import httpx
import pytest

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")


@pytest.fixture(scope="module")
def api_client() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=30)


@pytest.fixture(scope="module")
def auth_headers(api_client: httpx.Client) -> dict[str, str]:
    r = api_client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "test@essl.dev",
            "password": "REDACTED_ROTATE",
            "tenant_name": "test-tenant",
        },
    )
    if r.status_code == 409:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "testuser",
                "password": "REDACTED_ROTATE",
            },
        )
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestHealth:
    def test_health_endpoint(self, api_client: httpx.Client) -> None:
        r = api_client.get("/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] in ("ok", "degraded")
        assert data["service"] == "api-gateway"
        assert "dependencies" in data

    def test_metrics_endpoint(self, api_client: httpx.Client) -> None:
        r = api_client.get("/metrics")
        assert r.status_code == 200


class TestAuth:
    def test_login(self, api_client: httpx.Client) -> None:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "testuser",
                "password": "REDACTED_ROTATE",
            },
        )
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_invalid(self, api_client: httpx.Client) -> None:
        r = api_client.post(
            "/auth/login",
            json={
                "username": "nonexistent",
                "password": "wrong",
            },
        )
        assert r.status_code == 401


class TestProjectsCRUD:
    def test_create_and_list(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "Integration Test Project",
                "description": "Testing",
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        project = r.json()
        assert project["name"] == "Integration Test Project"

        r = api_client.get("/projects/", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestEntitiesAndDependencies:
    def test_entity_crud(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "Entity Test Project",
                "description": "Testing entities",
            },
            headers=auth_headers,
        )
        project_id = r.json()["id"]

        r = api_client.post(
            f"/projects/{project_id}/entities/",
            json={
                "type": "bank",
                "name": "Test Bank",
                "region": "Test",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.8,
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        entity = r.json()
        assert entity["name"] == "Test Bank"

        r = api_client.get(f"/projects/{project_id}/entities/", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestEndToEnd:
    """Integration test: seed -> run scenario -> verify results."""

    def test_full_workflow(
        self, api_client: httpx.Client, auth_headers: dict[str, str]
    ) -> None:
        r = api_client.post(
            "/projects/",
            json={
                "name": "E2E Test",
                "description": "End to end",
            },
            headers=auth_headers,
        )
        project_id = r.json()["id"]

        entities = [
            {
                "type": "reservoir",
                "name": "Water Source",
                "buffer_capacity": 0.3,
                "failure_threshold": 0.8,
            },
            {
                "type": "farm",
                "name": "Farm A",
                "buffer_capacity": 0.2,
                "failure_threshold": 0.7,
            },
            {
                "type": "bank",
                "name": "Bank X",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.9,
            },
        ]
        r = api_client.post(
            f"/projects/{project_id}/entities/bulk", json=entities, headers=auth_headers
        )
        assert r.status_code == 201
        created = r.json()
        assert len(created) == 3

        entity_map = {e["name"]: e["id"] for e in created}
        deps = [
            {
                "source_entity_id": entity_map["Water Source"],
                "target_entity_id": entity_map["Farm A"],
                "dependency_type": "water",
                "strength": 0.9,
                "lag_time": 1,
                "substitutability": 0.2,
            },
            {
                "source_entity_id": entity_map["Farm A"],
                "target_entity_id": entity_map["Bank X"],
                "dependency_type": "supply",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.3,
            },
        ]
        r = api_client.post(
            f"/projects/{project_id}/dependencies/bulk", json=deps, headers=auth_headers
        )
        assert r.status_code == 201

        r = api_client.post(
            f"/projects/{project_id}/scenarios/",
            json={
                "name": "E2E Drought",
                "description": "Test cascade",
                "params": {
                    "initial_shocks": {entity_map["Water Source"]: 0.95},
                    "max_steps": 10,
                },
            },
            headers=auth_headers,
        )
        assert r.status_code == 201
        scenario_id = r.json()["id"]

        r = api_client.get(
            f"/projects/{project_id}/scenarios/{scenario_id}", headers=auth_headers
        )
        assert r.status_code == 200
        assert r.json()["name"] == "E2E Drought"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
