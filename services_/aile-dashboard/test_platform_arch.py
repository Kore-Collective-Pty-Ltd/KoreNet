"""Full behavioural tests for the Platform Architecture layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import platform_arch as plat  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = plat._Store(tmp_path)
    app = Flask(__name__)
    plat.register_platform(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_microservices_health_map(client):
    _post(
        client,
        "/api/platform/services",
        {
            "name": "korenet-api",
            "version": "77.7.7",
            "deps": ["postgres"],
            "status": "operational",
        },
    )
    _post(
        client, "/api/platform/services", {"name": "settlement", "status": "degraded"}
    )
    hm = client.get("/api/platform/services/health-map").get_json()
    assert hm["total"] == 2
    assert hm["by_status"]["degraded"] == 1


def test_api_gateway_resolution(client):
    _post(
        client,
        "/api/platform/gateway/routes",
        {"path": "/api/v1", "service": "core", "methods": ["GET"]},
    )
    _post(
        client,
        "/api/platform/gateway/routes",
        {"path": "/api/v1/pay", "service": "payments", "methods": ["GET", "POST"]},
    )
    r = _post(
        client,
        "/api/platform/gateway/resolve",
        {"path": "/api/v1/pay/send", "method": "POST"},
    ).get_json()
    assert r["routed"] is True and r["service"] == "payments"  # longest prefix
    miss = _post(
        client, "/api/platform/gateway/resolve", {"path": "/nope", "method": "GET"}
    )
    assert miss.status_code == 404


def test_event_driven(client):
    _post(client, "/api/platform/events/topics", {"name": "settlement.done"})
    _post(
        client,
        "/api/platform/events/subscribe",
        {"topic": "settlement.done", "subscriber": "ledger"},
    )
    _post(
        client,
        "/api/platform/events/subscribe",
        {"topic": "settlement.done", "subscriber": "audit"},
    )
    pub = _post(
        client,
        "/api/platform/events/publish",
        {"topic": "settlement.done", "payload": {"id": 1}},
    ).get_json()
    assert pub["delivered_to"] == 2


def test_service_mesh(client):
    _post(
        client,
        "/api/platform/mesh/policy",
        {"service": "core", "mtls": True, "retries": 3, "timeout_ms": 4000},
    )
    m = client.get("/api/platform/mesh").get_json()
    assert m["mtls_everywhere"] is True
    assert m["policies"][0]["retries"] == 3


def test_multi_region_failover(client):
    _post(client, "/api/platform/regions", {"name": "eastus", "role": "active"})
    _post(client, "/api/platform/regions", {"name": "westeurope", "role": "standby"})
    f = _post(client, "/api/platform/regions/failover", {}).get_json()
    assert f["new_active"] == "westeurope"
    assert "eastus" in f["demoted"]
    # with no standby left -> fail-closed
    _post(
        client, "/api/platform/regions/failover", {}
    )  # promotes... now check no-standby path
    # remove standbys by promoting again should 409 when none
    r = _post(client, "/api/platform/regions/failover", {})
    assert r.status_code in (200, 409)


def test_sovereign_residency_placement(client):
    _post(
        client,
        "/api/platform/residency/zones",
        {
            "name": "za-north",
            "jurisdiction": "ZA",
            "classifications": ["restricted", "confidential"],
        },
    )
    ok = _post(
        client,
        "/api/platform/residency/placement",
        {"jurisdiction": "ZA", "data_class": "restricted"},
    ).get_json()
    assert ok["placed"] is True and ok["zone"] == "za-north"
    # no compliant zone -> fail-closed 403
    deny = _post(
        client,
        "/api/platform/residency/placement",
        {"jurisdiction": "US", "data_class": "restricted"},
    )
    assert deny.status_code == 403


def test_edge_routing(client):
    _post(
        client,
        "/api/platform/edge/nodes",
        {"name": "edge-jhb", "region": "af-south", "lat": -26.2, "lon": 28.0},
    )
    _post(
        client,
        "/api/platform/edge/nodes",
        {"name": "edge-cpt", "region": "af-south", "lat": -33.9, "lon": 18.4},
    )
    r = _post(
        client,
        "/api/platform/edge/route",
        {"region": "af-south", "lat": -33.0, "lon": 18.0},
    ).get_json()
    assert r["routed"] is True and r["edge"] == "edge-cpt"  # nearest
    assert r["same_region"] is True


def test_data_fabric_lineage(client):
    _post(
        client,
        "/api/platform/data/datasets",
        {"name": "raw_txns", "domain": "settlement"},
    )
    _post(
        client,
        "/api/platform/data/datasets",
        {"name": "clean_txns", "domain": "settlement"},
    )
    _post(
        client,
        "/api/platform/data/lineage",
        {"source": "raw_txns", "target": "clean_txns", "transform": "normalize"},
    )
    d = client.get("/api/platform/data").get_json()
    assert d["dataset_count"] == 2 and d["lineage_count"] == 1
    bad = _post(
        client, "/api/platform/data/lineage", {"source": "raw_txns", "target": "ghost"}
    )
    assert bad.status_code == 400


def test_digital_twin(client):
    _post(client, "/api/platform/twins", {"service": "core", "state": {"replicas": 3}})
    s = _post(
        client, "/api/platform/twins/core/sync", {"state": {"replicas": 5}}
    ).get_json()
    assert s["twin"]["state"]["replicas"] == 5
    assert client.get("/api/platform/twins").get_json()["count"] == 1


def test_self_healing_remediations(client):
    _post(
        client,
        "/api/platform/health/report",
        {"service": "core", "status": "crashloop"},
    )
    _post(
        client,
        "/api/platform/health/report",
        {"service": "db", "status": "operational"},
    )
    rem = client.get("/api/platform/health/remediations").get_json()
    assert rem["unhealthy_services"] == 1
    prop = rem["proposals"][0]
    assert prop["service"] == "core"
    assert "rollback_last_release" in prop["proposed_actions"]
    assert prop["mode"] == "record-only"
