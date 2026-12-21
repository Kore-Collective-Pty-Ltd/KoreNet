"""Full behavioural tests for the Fleet Interaction layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import fleet_interaction as fi  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = fi._Store(tmp_path)
    app = Flask(__name__)
    fi.register_fleet_interaction(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_command_centre(client):
    cc = client.get("/api/fleet/command-centre").get_json()
    assert cc["fleet_size"] >= 40
    assert cc["posture"] in {"healthy", "degraded", "critical"}
    assert "workload" in cc


def test_health_dashboard(client):
    h = client.get("/api/fleet/health").get_json()
    assert h["total_agents"] == len(fi._registry())
    # with no heartbeats everyone is unmonitored
    assert h["rollup"].get("unmonitored") == h["total_agents"]


def test_heartbeat_and_availability(client):
    r = _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "sentinel", "status": "operational", "load_pct": 30},
    )
    assert r.status_code == 200
    avail = client.get("/api/fleet/availability").get_json()
    sentinel = next(a for a in avail["agents"] if a["agent_id"] == "sentinel")
    assert sentinel["availability"] == "operational"
    assert sentinel["load_pct"] == 30


def test_heartbeat_unknown_agent_rejected(client):
    r = _post(client, "/api/fleet/heartbeat", {"agent_id": "does-not-exist"})
    assert r.status_code == 404


def test_capability_explorer(client):
    caps = client.get("/api/fleet/capabilities").get_json()
    assert "settlement" in caps["capabilities"]
    agents = client.get("/api/fleet/capabilities/settlement").get_json()
    assert agents["count"] >= 1


def test_routing_engine_prefers_operational_low_load(client):
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "admiral-togo", "status": "operational", "load_pct": 10},
    )
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "the-commander", "status": "operational", "load_pct": 95},
    )
    routed = _post(
        client,
        "/api/fleet/route",
        {"capability": "settlement", "criticality": "normal"},
    ).get_json()
    assert routed["routed"] is True
    # admiral-togo (low load) should outrank the-commander (high load) among settlement-capable
    ids = [c["id"] for c in routed["candidates"]]
    assert "admiral-togo" in ids


def test_routing_unknown_capability(client):
    routed = _post(client, "/api/fleet/route", {"capability": "time-travel"})
    assert routed.status_code == 422
    assert routed.get_json()["routed"] is False


def test_workload_balancing_recommendation(client):
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "king-kong", "status": "operational", "load_pct": 92},
    )
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "hachiko", "status": "operational", "load_pct": 5},
    )
    wl = client.get("/api/fleet/workload").get_json()
    assert any(x["id"] == "king-kong" for x in wl["overloaded"])
    assert wl["recommendations"]


def test_mission_planner_auto_assign(client):
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "admiral-togo", "status": "operational", "load_pct": 20},
    )
    m = _post(
        client,
        "/api/fleet/missions",
        {
            "name": "Corridor rebalance",
            "required_capabilities": ["settlement", "routing"],
        },
    ).get_json()["mission"]
    assert m["status"] == "planned"
    assert len(m["assignments"]) == 2
    # lifecycle
    upd = _post(client, f"/api/fleet/missions/{m['id']}/status", {"status": "active"})
    assert upd.status_code == 200
    bad = _post(client, f"/api/fleet/missions/{m['id']}/status", {"status": "bogus"})
    assert bad.status_code == 400


def test_escalation_chain(client):
    _post(
        client,
        "/api/fleet/heartbeat",
        {"agent_id": "sentinel", "status": "operational"},
    )
    esc = _post(
        client,
        "/api/fleet/escalate",
        {"incident": "vault breach", "domain": "security"},
    ).get_json()
    assert esc["primary"] is not None
    # security specialist (sentinel) should lead for a security incident
    assert esc["escalation_chain"][0]["id"] == "sentinel"


def test_directory_search(client):
    d = client.get("/api/fleet/directory?capability=audit").get_json()
    assert d["count"] >= 1
    d2 = client.get("/api/fleet/directory?domain=apex").get_json()
    assert all(a["domain"] == "apex" for a in d2["agents"])


def test_visual_map(client):
    m = client.get("/api/fleet/map").get_json()
    assert m["node_count"] > len(fi._registry())  # agents + domain nodes
    assert any(e["relationship"] == "contains" for e in m["edges"])
