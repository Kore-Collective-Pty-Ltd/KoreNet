"""Full behavioural tests for the Operations layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask  # noqa: E402

import operations as ops  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = ops._Store(tmp_path)
    app = Flask(__name__)
    ops.register_operations(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_workflow_orchestration(client):
    wf = _post(
        client,
        "/api/ops/workflows",
        {"name": "deploy", "steps": ["build", "test", "ship"]},
    ).get_json()["workflow"]
    run = _post(client, f"/api/ops/workflows/{wf['id']}/run", {}).get_json()["run"]
    assert run["current_step"] == "build"
    r1 = _post(client, f"/api/ops/runs/{run['id']}/advance", {}).get_json()["run"]
    assert r1["current_step"] == "test"
    _post(client, f"/api/ops/runs/{run['id']}/advance", {})
    r3 = _post(client, f"/api/ops/runs/{run['id']}/advance", {}).get_json()["run"]
    assert r3["status"] == "completed"


def test_workflow_requires_steps(client):
    assert _post(client, "/api/ops/workflows", {"name": "x"}).status_code == 400


def test_runbook_confirmation_gate(client):
    rb = _post(client, "/api/ops/runbooks", {"name": "restart-pod"}).get_json()
    rid = rb["runbook"]["id"]
    assert rb["confirmation_phrase"] == f"CONFIRM RUNBOOK EXECUTION: {rid}"
    # wrong phrase -> 403 fail-closed
    bad = _post(
        client, f"/api/ops/runbooks/{rid}/execute", {"confirmation_phrase": "nope"}
    )
    assert bad.status_code == 403
    # exact phrase -> record-only execution
    ok = _post(
        client,
        f"/api/ops/runbooks/{rid}/execute",
        {"confirmation_phrase": f"CONFIRM RUNBOOK EXECUTION: {rid}"},
    )
    assert ok.status_code == 200
    assert "record-only" in ok.get_json()["note"]


def test_incident_lifecycle_and_mttr(client):
    inc = _post(
        client, "/api/ops/incidents", {"title": "api down", "severity": "sev1"}
    ).get_json()["incident"]
    iid = inc["id"]
    assert (
        _post(
            client, f"/api/ops/incidents/{iid}/transition", {"status": "acknowledged"}
        ).status_code
        == 200
    )
    assert (
        _post(
            client, f"/api/ops/incidents/{iid}/transition", {"status": "resolved"}
        ).status_code
        == 200
    )
    # illegal: closed -> mitigating
    _post(client, f"/api/ops/incidents/{iid}/transition", {"status": "closed"})
    bad = _post(
        client, f"/api/ops/incidents/{iid}/transition", {"status": "mitigating"}
    )
    assert bad.status_code == 409
    analytics = client.get("/api/ops/analytics").get_json()
    assert analytics["mtta_minutes"] is not None
    assert analytics["mttr_minutes"] is not None


def test_bad_severity_rejected(client):
    assert (
        _post(
            client, "/api/ops/incidents", {"title": "x", "severity": "sev9"}
        ).status_code
        == 400
    )


def test_service_and_asset_management(client):
    _post(client, "/api/ops/services", {"name": "payments", "status": "degraded"})
    _post(client, "/api/ops/assets", {"name": "aks-node-1", "type": "compute"})
    assert client.get("/api/ops/services").get_json()["count"] == 1
    assert client.get("/api/ops/assets?type=compute").get_json()["count"] == 1


def test_change_management_approval_gate(client):
    chg = _post(client, "/api/ops/changes", {"title": "db upgrade"}).get_json()[
        "change"
    ]
    cid = chg["id"]
    # approve without approver -> fail-closed 400
    assert (
        _post(
            client, f"/api/ops/changes/{cid}/status", {"status": "approved"}
        ).status_code
        == 400
    )
    ok = _post(
        client,
        f"/api/ops/changes/{cid}/status",
        {"status": "approved", "approver": "cab@korenet.cloud"},
    )
    assert ok.status_code == 200
    assert ok.get_json()["change"]["approver"] == "cab@korenet.cloud"


def test_release_staged_promotion(client):
    rel = _post(
        client, "/api/ops/releases", {"name": "api", "version": "77.7.7"}
    ).get_json()["release"]
    rid = rel["id"]
    assert (
        _post(
            client, f"/api/ops/releases/{rid}/promote", {"stage": "staged"}
        ).status_code
        == 200
    )
    # illegal skip staged->production
    assert (
        _post(
            client, f"/api/ops/releases/{rid}/promote", {"stage": "production"}
        ).status_code
        == 409
    )
    assert (
        _post(
            client, f"/api/ops/releases/{rid}/promote", {"stage": "canary"}
        ).status_code
        == 200
    )


def test_automation_marketplace(client):
    a = _post(
        client, "/api/ops/automations", {"name": "auto-scale", "category": "scaling"}
    ).get_json()["automation"]
    assert a["enabled"] is False
    en = _post(
        client, f"/api/ops/automations/{a['id']}/enable", {"enabled": True}
    ).get_json()["automation"]
    assert en["enabled"] is True
    assert client.get("/api/ops/automations?category=scaling").get_json()["count"] == 1


def test_command_hub(client):
    _post(client, "/api/ops/incidents", {"title": "x", "severity": "sev2"})
    _post(client, "/api/ops/services", {"name": "s1", "status": "degraded"})
    hub = client.get("/api/ops/hub").get_json()
    assert hub["active_incidents"] == 1
    assert hub["degraded_services"] == 1
    assert "analytics" in hub
