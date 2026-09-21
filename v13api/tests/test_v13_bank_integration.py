import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from v13api.app import korenet_v13_global_bank_integration as integration
from v13api.app.korenet_v13_global_bank_integration import (
    KoreNetV13GlobalBankRegistry,
    V13Settings,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "config" / "accounts" / "correspondent-index.json"


def settings(**overrides) -> V13Settings:
    values = {
        "bank_registry_path": str(REGISTRY_PATH),
        "routing_endpoint": "",
        "sanctions_endpoint": "",
        "regulatory_endpoint": "",
        "connector_catalog_endpoint": "",
        "workflow_endpoint": "",
        "workflow_definition_id": "",
        "upstream_bearer_token": "",
        "upstream_timeout_s": 1.0,
    }
    values.update(overrides)
    return V13Settings(**values)


def transaction(**overrides):
    value = {
        "sender_swift": "CHASUS33",
        "receiver_swift": "ABSAZAJJ",
        "amount": "1000.00",
        "currency": "USD",
        "initiated_by": "test-operator",
        "idempotency_key": "idem-v13-0001",
        "correlation_id": "corr-v13-0001",
    }
    value.update(overrides)
    return value


def test_registry_loads_only_the_approved_correspondent_index():
    registry = KoreNetV13GlobalBankRegistry(settings())

    assert len(registry.banks) == 35_400
    chase = registry.banks["CHASUS33"]
    assert chase.name == "JPMORGAN CHASE BANK, N.A."
    assert chase.registry_source == "correspondent-index"
    assert chase.kore_vault_id is None
    assert chase.quantum_enabled is False


@pytest.mark.asyncio
async def test_missing_providers_block_without_starting_movement():
    registry = KoreNetV13GlobalBankRegistry(settings())

    result = await registry.route_global_transaction(transaction())

    assert result["status"] == "BLOCKED"
    assert result["movementExecuted"] is False
    assert result["routing"]["performed"] is False
    assert set(result["compliance"]["unavailable_checks"]) == {
        "sanctions_screening",
        "cross_border_regulations",
    }
    assert result["workflow_processing"]["status"] == "BLOCKED"


@pytest.mark.asyncio
async def test_unknown_bank_is_rejected_before_provider_calls(monkeypatch):
    calls = []

    async def fake_post(*args, **kwargs):
        calls.append((args, kwargs))
        return {}

    monkeypatch.setattr(integration, "_post_upstream", fake_post)
    registry = KoreNetV13GlobalBankRegistry(settings(routing_endpoint="https://routing"))

    result = await registry.route_global_transaction(
        transaction(receiver_swift="ZZZZZZZZ")
    )

    assert result["status"] == "REJECTED"
    assert result["movementExecuted"] is False
    assert result["unknown_swifts"] == ["ZZZZZZZZ"]
    assert calls == []


@pytest.mark.asyncio
async def test_malformed_sanctions_evidence_blocks_bpm(monkeypatch):
    called = []

    async def fake_post(endpoint, payload, timeout_s, headers=None):
        called.append(endpoint)
        if endpoint == "https://routing":
            return {
                "routeId": "route-1",
                "connectorId": "TEMENOS",
                "path": ["CHASUS33", "ABSAZAJJ"],
                "reference": "routing-proof-1",
            }
        if endpoint == "https://sanctions":
            return {}
        if endpoint == "https://regulatory":
            return {"status": "CLEAR", "reference": "reg-proof-1"}
        raise AssertionError("BPM must not be called")

    async def fake_get(endpoint, timeout_s, headers=None):
        if endpoint == "https://connectors":
            return [{"connectorId": "TEMENOS", "systemName": "Temenos", "version": "1"}]
        if endpoint == "https://connectors/TEMENOS/health":
            return {"isHealthy": True}
        raise AssertionError(f"unexpected GET {endpoint}")

    monkeypatch.setattr(integration, "_post_upstream", fake_post)
    monkeypatch.setattr(integration, "_get_upstream", fake_get)
    registry = KoreNetV13GlobalBankRegistry(
        settings(
            routing_endpoint="https://routing",
            sanctions_endpoint="https://sanctions",
            regulatory_endpoint="https://regulatory",
            connector_catalog_endpoint="https://connectors",
            workflow_endpoint="https://bpm",
            workflow_definition_id="WFD-V13",
        )
    )

    result = await registry.route_global_transaction(transaction())

    assert result["status"] == "BLOCKED"
    assert result["compliance"]["checks"]["sanctions_screening"]["performed"] is False
    assert not any(endpoint.startswith("https://bpm") for endpoint in called)


@pytest.mark.asyncio
async def test_sanctions_match_blocks_bpm(monkeypatch):
    called = []

    async def fake_post(endpoint, payload, timeout_s, headers=None):
        called.append(endpoint)
        if endpoint == "https://routing":
            return {
                "routeId": "route-1",
                "connectorId": "TEMENOS",
                "path": ["CHASUS33", "ABSAZAJJ"],
            }
        if endpoint == "https://sanctions":
            return {"sanctions_match": True, "reference": "ofac-proof-1"}
        if endpoint == "https://regulatory":
            return {"status": "CLEAR", "reference": "reg-proof-1"}
        raise AssertionError("BPM must not be called")

    async def fake_get(endpoint, timeout_s, headers=None):
        if endpoint == "https://connectors":
            return [{"connectorId": "TEMENOS", "systemName": "Temenos", "version": "1"}]
        if endpoint == "https://connectors/TEMENOS/health":
            return {"isHealthy": True}
        raise AssertionError(f"unexpected GET {endpoint}")

    monkeypatch.setattr(integration, "_post_upstream", fake_post)
    monkeypatch.setattr(integration, "_get_upstream", fake_get)
    registry = KoreNetV13GlobalBankRegistry(
        settings(
            routing_endpoint="https://routing",
            sanctions_endpoint="https://sanctions",
            regulatory_endpoint="https://regulatory",
            connector_catalog_endpoint="https://connectors",
            workflow_endpoint="https://bpm",
            workflow_definition_id="WFD-V13",
        )
    )

    result = await registry.route_global_transaction(transaction())

    assert result["status"] == "BLOCKED"
    assert result["compliance"]["checks"]["sanctions_screening"]["status"] == "MATCH"
    assert result["movementExecuted"] is False
    assert not any(endpoint.startswith("https://bpm") for endpoint in called)


@pytest.mark.asyncio
async def test_clear_evidence_starts_bpm_and_never_moves_money(monkeypatch):
    calls = []
    get_calls = []

    async def fake_post(endpoint, payload, timeout_s, headers=None):
        calls.append((endpoint, payload, headers))
        if endpoint == "https://routing":
            return {
                "routeId": "route-1",
                "connectorId": "TEMENOS",
                "path": ["CHASUS33", "KORE-ROUTER", "ABSAZAJJ"],
                "reference": "routing-proof-1",
            }
        if endpoint == "https://sanctions":
            return {"sanctions_match": False, "reference": "ofac-proof-1"}
        if endpoint == "https://regulatory":
            return {"status": "CLEAR", "reference": "reg-proof-1", "score": 0.99}
        if endpoint == "https://bpm/api/v1/bpm/instances":
            assert payload["definition_id"] == "WFD-V13"
            assert payload["context"]["movementExecuted"] is False
            assert payload["context"]["idempotencyKey"] == "idem-v13-0001"
            return {"instance_id": "WFI-V13-1", "current_state": "submitted"}
        raise AssertionError(f"unexpected endpoint {endpoint}")

    async def fake_get(endpoint, timeout_s, headers=None):
        get_calls.append((endpoint, headers))
        if endpoint == "https://connectors":
            return [{"connectorId": "TEMENOS", "systemName": "Temenos", "version": "1"}]
        if endpoint == "https://connectors/TEMENOS/health":
            return {"isHealthy": True, "reference": "connector-health-1"}
        raise AssertionError(f"unexpected GET {endpoint}")

    monkeypatch.setattr(integration, "_post_upstream", fake_post)
    monkeypatch.setattr(integration, "_get_upstream", fake_get)
    registry = KoreNetV13GlobalBankRegistry(
        settings(
            routing_endpoint="https://routing",
            sanctions_endpoint="https://sanctions",
            regulatory_endpoint="https://regulatory",
            connector_catalog_endpoint="https://connectors",
            workflow_endpoint="https://bpm",
            workflow_definition_id="WFD-V13",
            upstream_bearer_token="test-token",
        )
    )

    result = await registry.route_global_transaction(transaction())

    assert result["status"] == "WORKFLOW_STARTED"
    assert result["movementExecuted"] is False
    assert result["workflow_processing"]["bpmInstanceId"] == "WFI-V13-1"
    assert len(calls) == 4
    assert len(get_calls) == 2
    assert all(call[2]["X-Correlation-Id"] == "corr-v13-0001" for call in calls)
    assert all(call[2]["Authorization"] == "Bearer test-token" for call in calls)


def test_http_validation_and_fail_closed_readiness(monkeypatch):
    monkeypatch.setenv("KORENET_V13_BANK_REGISTRY_PATH", str(REGISTRY_PATH))
    monkeypatch.delenv("KORENET_V13_ROUTING_ENDPOINT", raising=False)
    monkeypatch.delenv("KORENET_V13_SANCTIONS_ENDPOINT", raising=False)
    monkeypatch.delenv("KORENET_V13_REGULATORY_ENDPOINT", raising=False)
    monkeypatch.delenv("KORENET_V13_CONNECTOR_CATALOG_ENDPOINT", raising=False)
    monkeypatch.delenv("KORENET_V13_WORKFLOW_ENDPOINT", raising=False)
    monkeypatch.delenv("KORENET_V13_WORKFLOW_DEFINITION_ID", raising=False)

    from v13api.app import main

    monkeypatch.setattr(main, "bank_registry", KoreNetV13GlobalBankRegistry(V13Settings.from_env()))
    client = TestClient(main.app)

    readiness = client.get("/readyz")
    invalid = client.post(
        "/api/v13/route-transaction",
        json={
            "sender_swift": "not-a-bic",
            "receiver_swift": "ABSAZAJJ",
            "amount": 0,
            "currency": "US",
            "initiated_by": "operator",
            "idempotency_key": "idem-v13-0001",
        },
    )

    assert readiness.status_code == 503
    assert readiness.json()["missing"] == [
        "routing",
        "sanctions",
        "regulatory",
        "connector_catalog",
        "bpm",
    ]
    assert invalid.status_code == 422
