"""Tests for the KoreNet Digital Twin engine + API router.

Proves the real lifecycle (provision -> experiment -> teardown), that the
isolation guard fails CLOSED on production markers / prod subscription / prod
secrets, and that experiments are deterministic and synthetic-only.
"""

from __future__ import annotations

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import digital_twin_router as twin_module
from korenet_infrastructure.api.digital_twin_router import digital_twin_router
from korenet_infrastructure.services.digital_twin import (
    PROD_SUBSCRIPTION_ID,
    DigitalTwinManager,
    IsolationError,
    TwinState,
    generate_synthetic_dataset,
    verify_isolation,
)

TWIN_SUB = "00000000-0000-0000-0000-0000deadbeef"  # a non-prod (synthetic) sub


# --------------------------------------------------------------------------- #
# Isolation guard (unit)
# --------------------------------------------------------------------------- #


def test_isolation_passes_for_synthetic_nonprod():
    report = verify_isolation(
        data_profile="synthetic",
        twin_subscription=TWIN_SUB,
        source_config={"endpoint": "https://api.twin.local", "note": "safe"},
    )
    assert report["isolated"] is True
    assert report["violations"] == []


def test_isolation_fails_on_prod_subscription():
    report = verify_isolation(
        data_profile="synthetic", twin_subscription=PROD_SUBSCRIPTION_ID
    )
    assert report["isolated"] is False
    assert any("production subscription" in v for v in report["violations"])


def test_isolation_fails_on_bad_data_profile():
    report = verify_isolation(data_profile="production", twin_subscription=TWIN_SUB)
    assert report["isolated"] is False
    assert any("synthetic or anonymized" in v for v in report["violations"])


@pytest.mark.parametrize(
    "leaked",
    [
        {"host": "settlement.korenetprod.internal"},
        {"host": "https://api.korenet.cloud/v1"},
        {"conn": "Server=tcp:foo.database.windows.net;Password=abc123"},
        {"sb": "Endpoint=sb://x.servicebus.windows.net/;SharedAccessKey=zzz"},
    ],
)
def test_isolation_fails_on_prod_markers_and_secrets(leaked):
    report = verify_isolation(
        data_profile="synthetic", twin_subscription=TWIN_SUB, source_config=leaked
    )
    assert report["isolated"] is False
    assert report["violations"]


# --------------------------------------------------------------------------- #
# Synthetic dataset (unit)
# --------------------------------------------------------------------------- #


def test_synthetic_dataset_is_deterministic_and_synthetic():
    a = generate_synthetic_dataset(seed=1234, records=10)
    b = generate_synthetic_dataset(seed=1234, records=10)
    assert a["records"] == b["records"]  # deterministic for a given seed
    assert a["recordCount"] == 10
    assert all(r["syntheticId"].startswith("SYN-") for r in a["records"])
    # Only ISO test/no-currency codes — never a real currency.
    assert set(a["currencySet"]).issubset({"XTS", "XXX"})


# --------------------------------------------------------------------------- #
# Manager lifecycle (unit)
# --------------------------------------------------------------------------- #


def test_manager_full_lifecycle_and_events():
    mgr = DigitalTwinManager()
    rec = mgr.provision(twin_subscription=TWIN_SUB, records=12)
    twin_id = rec["twinId"]
    assert rec["state"] == TwinState.ACTIVE
    assert rec["datasetSummary"]["recordCount"] == 12

    replay = mgr.run_experiment(twin_id, name="r1", kind="replay")
    assert replay["result"]["replayed"] == 12

    whatif = mgr.run_experiment(
        twin_id, name="w1", kind="what-if", parameters={"amountMultiplier": "2"}
    )
    assert "projectedTotal" in whatif["result"]

    torn = mgr.teardown(twin_id)
    assert torn["state"] == TwinState.TORN_DOWN
    assert torn["tornDownAt"] is not None
    # Enforced teardown drops the synthetic dataset.
    assert mgr.get_dataset(twin_id) is None

    types = [e["eventType"] for e in mgr.events()]
    assert "korenet.twin.provisioned.v1" in types
    assert "korenet.twin.experiment.completed.v1" in types
    assert "korenet.twin.torndown.v1" in types


def test_manager_provision_fails_closed_on_breach():
    mgr = DigitalTwinManager()
    with pytest.raises(IsolationError):
        mgr.provision(twin_subscription=PROD_SUBSCRIPTION_ID)
    assert mgr.list() == []  # nothing provisioned
    assert any(
        e["eventType"] == "korenet.twin.isolation.breached.v1" for e in mgr.events()
    )


def test_experiment_on_torndown_twin_rejected():
    mgr = DigitalTwinManager()
    rec = mgr.provision(twin_subscription=TWIN_SUB)
    mgr.teardown(rec["twinId"])
    with pytest.raises(ValueError):
        mgr.run_experiment(rec["twinId"], name="x", kind="replay")


# --------------------------------------------------------------------------- #
# API router (integration)
# --------------------------------------------------------------------------- #


@pytest.fixture
def twin_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # Fresh manager per test so state does not leak between tests.
    monkeypatch.setattr(twin_module, "_manager", DigitalTwinManager())
    app = FastAPI()
    app.include_router(digital_twin_router)  # anonymous in the test harness
    return TestClient(app)


def test_api_provision_experiment_teardown(twin_client: TestClient):
    resp = twin_client.post(
        "/api/v1/twin/provision",
        json={"dataProfile": "synthetic", "twinSubscription": TWIN_SUB, "records": 8},
    )
    assert resp.status_code == 200, resp.text
    twin_id = resp.json()["twinId"]

    exp = twin_client.post(
        f"/api/v1/twin/{twin_id}/experiments",
        json={"name": "load", "kind": "load-shape"},
    )
    assert exp.status_code == 200, exp.text
    assert "valueByCorridor" in exp.json()["result"]

    listed = twin_client.get(f"/api/v1/twin/{twin_id}/experiments").json()
    assert listed["count"] == 1

    delete = twin_client.delete(f"/api/v1/twin/{twin_id}")
    assert delete.status_code == 200
    assert delete.json()["state"] == TwinState.TORN_DOWN


def test_api_provision_rejects_prod_subscription(twin_client: TestClient):
    resp = twin_client.post(
        "/api/v1/twin/provision",
        json={"dataProfile": "synthetic", "twinSubscription": PROD_SUBSCRIPTION_ID},
    )
    assert resp.status_code == 422, resp.text
    assert "isolationBreach" in resp.json()["detail"]


def test_api_verify_isolation_dry_run(twin_client: TestClient):
    resp = twin_client.post(
        "/api/v1/twin/verify-isolation",
        json={
            "dataProfile": "synthetic",
            "twinSubscription": TWIN_SUB,
            "sourceConfig": {"host": "https://api.korenet.cloud"},
        },
    )
    assert resp.status_code == 200
    assert resp.json()["isolated"] is False
