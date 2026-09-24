"""Full behavioural tests for the Observability layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask  # noqa: E402

import observability as obs  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = obs._Store(tmp_path)
    app = Flask(__name__)
    obs.register_observability(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_percentile_deterministic():
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert obs.percentile(values, 50) == 50
    assert obs.percentile(values, 95) == 100
    assert obs.percentile(values, 0) == 10
    assert obs.percentile([], 50) is None


def test_linear_forecast_increasing():
    fc = obs.linear_forecast([1, 2, 3, 4, 5], 3)
    assert fc["slope"] == 1.0
    assert fc["forecast"] == [6.0, 7.0, 8.0]


def test_central_telemetry_ingest_and_query(client):
    r = _post(
        client,
        "/api/obs/telemetry",
        {"kind": "metric", "service": "settlement", "name": "tps", "value": 42},
    )
    assert r.status_code == 201
    q = client.get("/api/obs/telemetry?service=settlement").get_json()
    assert q["count"] == 1
    bad = _post(client, "/api/obs/telemetry", {"kind": "bogus", "service": "x"})
    assert bad.status_code == 400


def test_distributed_tracing(client):
    tid = "trace-1"
    _post(
        client,
        "/api/obs/telemetry",
        {
            "kind": "trace_span",
            "service": "api",
            "trace_id": tid,
            "span_id": "a",
            "duration_ms": 100,
        },
    )
    _post(
        client,
        "/api/obs/telemetry",
        {
            "kind": "trace_span",
            "service": "db",
            "trace_id": tid,
            "span_id": "b",
            "parent_span_id": "a",
            "duration_ms": 60,
        },
    )
    _post(
        client,
        "/api/obs/telemetry",
        {
            "kind": "trace_span",
            "service": "cache",
            "trace_id": tid,
            "span_id": "c",
            "parent_span_id": "a",
            "duration_ms": 20,
        },
    )
    t = client.get(f"/api/obs/traces/{tid}").get_json()
    assert t["span_count"] == 3
    assert t["critical_path"] == ["a", "b"]  # deepest cumulative branch
    assert client.get("/api/obs/traces/nope").status_code == 404


def test_event_correlation(client):
    cid = "corr-9"
    _post(
        client,
        "/api/obs/telemetry",
        {"kind": "log", "service": "api", "correlationId": cid},
    )
    _post(
        client,
        "/api/obs/telemetry",
        {"kind": "metric", "service": "settlement", "correlationId": cid, "value": 1},
    )
    r = client.get(f"/api/obs/correlate/{cid}").get_json()
    assert r["event_count"] == 2
    assert set(r["services_involved"]) == {"api", "settlement"}


def test_business_observability(client):
    _post(
        client,
        "/api/obs/business/metric",
        {"name": "settlement_volume", "value": 1000000, "unit": "USD"},
    )
    _post(
        client,
        "/api/obs/business/metric",
        {"name": "settlement_volume", "value": 1500000, "unit": "USD"},
    )
    b = client.get("/api/obs/business").get_json()
    assert b["kpi_count"] == 1
    assert b["kpis"][0]["value"] == 1500000  # latest wins


def test_user_analytics(client):
    _post(
        client,
        "/api/obs/user-event",
        {"user": "u1", "session": "s1", "action": "login"},
    )
    _post(
        client,
        "/api/obs/user-event",
        {"user": "u2", "session": "s2", "action": "login"},
    )
    _post(
        client,
        "/api/obs/user-event",
        {"user": "u1", "session": "s1", "action": "view_card"},
    )
    a = client.get("/api/obs/user-analytics").get_json()
    assert a["unique_users"] == 2
    assert a["total_events"] == 3
    assert a["top_actions"][0]["action"] == "login"


def test_fleet_analytics(client):
    _post(
        client, "/api/obs/telemetry", {"kind": "metric", "service": "svcA", "value": 1}
    )
    _post(
        client,
        "/api/obs/telemetry",
        {"kind": "log", "service": "svcA", "success": False},
    )
    fa = client.get("/api/obs/fleet-analytics").get_json()
    assert fa["services"]["svcA"]["events"] == 2
    assert fa["services"]["svcA"]["errors"] == 1


def test_performance_analytics(client):
    for d in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
        _post(
            client,
            "/api/obs/telemetry",
            {"kind": "trace_span", "service": "api", "name": "req", "duration_ms": d},
        )
    p = client.get("/api/obs/performance?service=api&name=req").get_json()
    assert p["stats"]["count"] == 10
    assert p["stats"]["p50"] == 50
    assert p["stats"]["max"] == 100


def test_sla_monitoring(client):
    _post(
        client,
        "/api/obs/slo",
        {"name": "api-avail", "service": "api", "target_pct": 99.0},
    )
    for _ in range(9):
        _post(
            client,
            "/api/obs/telemetry",
            {"kind": "metric", "service": "api", "success": True},
        )
    _post(
        client,
        "/api/obs/telemetry",
        {"kind": "metric", "service": "api", "success": False},
    )
    sla = client.get("/api/obs/sla").get_json()
    res = sla["results"][0]
    assert res["actual_pct"] == 90.0
    assert res["breached"] is True


def test_capacity_forecast(client):
    for v in [10, 20, 30, 40, 50]:
        _post(
            client,
            "/api/obs/telemetry",
            {"kind": "metric", "service": "api", "name": "conns", "value": v},
        )
    fc = client.get(
        "/api/obs/capacity/forecast?service=api&name=conns&horizon=2"
    ).get_json()
    assert fc["trend"] == "increasing"
    assert len(fc["forecast"]) == 2


def test_cost_analytics(client):
    _post(
        client,
        "/api/obs/cost",
        {"service": "aks", "category": "compute", "amount": "100.50"},
    )
    _post(
        client,
        "/api/obs/cost",
        {"service": "storage", "category": "storage", "amount": "25.25"},
    )
    c = client.get("/api/obs/cost-analytics").get_json()
    assert c["total_cost"] == "125.75"
    assert c["by_service"]["aks"] == "100.50"


def test_overview(client):
    _post(
        client,
        "/api/obs/telemetry",
        {"kind": "trace_span", "service": "api", "duration_ms": 50, "success": True},
    )
    o = client.get("/api/obs/overview").get_json()
    assert o["telemetry_events"] == 1
    assert o["latency"]["count"] == 1
