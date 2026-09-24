"""Tests for Citidirect UETR registry and production fail-closed gates."""

from __future__ import annotations

import os
import uuid

import pytest


@pytest.fixture(autouse=True)
def _dev_volatile(monkeypatch):
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PRODUCTION", raising=False)


def test_citidirect_uetr_anchor_and_resolve():
    from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
        register_dispatch_anchor,
        register_observed_uetr,
        resolve_portal_uetr,
    )

    canonical = str(uuid.uuid4())
    register_dispatch_anchor(
        canonical=canonical,
        transaction_id="TXN-CITI-001",
        kore_id="KORE-001",
        citi_reference="CITI-REF-001",
        channel="CITIDIRECT_BE",
        state="PENDING_DISPATCH",
    )
    observed = canonical[:-1]  # truncated 35-char portal form
    register_observed_uetr(canonical=canonical, observed_uetr=observed)
    result = resolve_portal_uetr(observed)
    assert result["found"] is True
    assert result["canonicalUetr"] == canonical


def test_uetr_preserved_when_credentials_missing(monkeypatch):
    monkeypatch.delenv("CITIBANK_CLIENT_ID", raising=False)
    monkeypatch.delenv("CITIBANK_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("CITIBANK_API_KEY", raising=False)
    from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
        anchor_uetr_for_credentials_gap,
        citibank_credentials_configured,
        resolve_by_transaction,
    )

    assert citibank_credentials_configured() is False
    canonical = str(uuid.uuid4())
    record = anchor_uetr_for_credentials_gap(
        canonical=canonical,
        transaction_id="TXN-NO-CREDS",
        kore_id="KORE-NO-CREDS",
    )
    assert record["state"] == "CREDENTIALS_PENDING"
    assert record["uetrPortalVisible"] is False
    assert record["uetrStrippedReason"] == "CITICONNECT_NOT_AUTHENTICATED"
    resolved = resolve_by_transaction("TXN-NO-CREDS")
    assert resolved["found"] is True
    assert resolved["canonicalUetr"] == canonical


def test_scaffold_persistence_requires_backend_without_dev_volatile(monkeypatch):
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    from korenet_infrastructure.services.scaffold_persistence import (
        ScaffoldPersistenceRequired,
        ScaffoldStore,
    )

    store = ScaffoldStore("production_gate_test")
    with pytest.raises(ScaffoldPersistenceRequired):
        store.upsert("item-1", {"x": 1})


def test_live_readiness_fail_closed_in_production(monkeypatch):
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    from korenet_infrastructure.api.dashboard_live import live_readiness

    result = live_readiness("TestService", "test-domain")
    assert result["ready"] is False
    assert result["error"] == "PERSISTENCE_REQUIRED"


def test_citidirect_endpoints_module_loads():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "citidirect_uetr_endpoints.py"
    spec = importlib.util.spec_from_file_location("citidirect_uetr_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.router is not None


def test_scaffold_store_mirrors_uetr_to_redis(monkeypatch):
    from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

    captured: dict[str, dict] = {}

    class _FakeMirror:
        def set_record(self, service_name: str, item_id: str, payload: dict, **kwargs) -> bool:
            captured[f"{service_name}:{item_id}"] = payload
            return True

        def get_record(self, service_name: str, item_id: str):
            return captured.get(f"{service_name}:{item_id}")

        def delete_record(self, service_name: str, item_id: str) -> bool:
            captured.pop(f"{service_name}:{item_id}", None)
            return True

        def list_records(self, service_name: str):
            prefix = f"{service_name}:"
            return [v for k, v in captured.items() if k.startswith(prefix)]

    monkeypatch.setattr(
        "korenet_infrastructure.services.scaffold_persistence.ScaffoldStore._mirror_redis",
        lambda self: _FakeMirror(),
    )

    store = ScaffoldStore("citidirect_uetr_registry")
    canonical = str(uuid.uuid4())
    payload = {
        "canonicalUetr": canonical,
        "transactionId": "TXN-REDIS-1",
        "state": "CREDENTIALS_PENDING",
    }
    store.upsert(canonical, payload)
    assert captured[f"citidirect_uetr_registry:{canonical}"]["transactionId"] == "TXN-REDIS-1"

    monkeypatch.setattr(
        store,
        "_db",
        lambda: type("DB", (), {"is_pg": False})(),
    )
    monkeypatch.setattr(store, "_file_get", lambda item_id: payload if item_id == canonical else None)
    monkeypatch.setattr(store, "_mirror_redis_get", lambda item_id: captured.get(f"citidirect_uetr_registry:{item_id}"))

    resolved = store.get(canonical)
    assert resolved is not None
    assert resolved["canonicalUetr"] == canonical
