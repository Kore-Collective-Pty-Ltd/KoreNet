"""Full behavioural tests for the User Experience layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import ux_platform as ux  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = ux._Store(tmp_path)
    app = Flask(__name__)
    ux.register_ux_platform(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_design_system(client):
    ds = client.get("/api/ux/design-system").get_json()
    assert "palette" in ds and "dark" in ds["palette"] and "light" in ds["palette"]
    assert ds["version"]


def test_adaptive_dashboard(client):
    d = client.get("/api/ux/dashboard?user=op@k&role=operator").get_json()
    assert d["source"] == "role_default"
    assert "pending_queue" in d["widgets"]
    # save override
    save = _post(
        client,
        "/api/ux/dashboard",
        {"user": "op@k", "widgets": ["sla_status", "incidents"]},
    )
    assert save.status_code == 200
    d2 = client.get("/api/ux/dashboard?user=op@k&role=operator").get_json()
    assert d2["source"] == "user"
    assert d2["widgets"] == ["sla_status", "incidents"]
    # unknown widget rejected
    assert (
        _post(
            client, "/api/ux/dashboard", {"user": "op@k", "widgets": ["nope"]}
        ).status_code
        == 400
    )


def test_homepage(client):
    _post(
        client, "/api/ux/homepage", {"user": "u@k", "homepage": {"landing": "/vaults"}}
    )
    h = client.get("/api/ux/homepage?user=u@k").get_json()
    assert h["homepage"]["landing"] == "/vaults"


def test_dynamic_layouts(client):
    r = _post(
        client,
        "/api/ux/layouts",
        {"user": "u@k", "name": "grid1", "grid": [{"w": "a"}]},
    )
    lid = r.get_json()["layout"]["id"]
    re = _post(
        client, f"/api/ux/layouts/{lid}/reorder", {"grid": [{"w": "b"}, {"w": "a"}]}
    )
    assert re.status_code == 200
    assert len(re.get_json()["layout"]["grid"]) == 2


def test_theme(client):
    r = _post(client, "/api/ux/theme", {"user": "u@k", "mode": "light"})
    assert r.get_json()["mode"] == "light"
    assert r.get_json()["tokens"]["colors"]["bg"] == "#f6f8fc"
    assert (
        _post(client, "/api/ux/theme", {"user": "u@k", "mode": "neon"}).status_code
        == 400
    )
    # system resolves to dark tokens
    sysm = _post(client, "/api/ux/theme", {"user": "u@k", "mode": "system"}).get_json()
    assert sysm["preference"] == "system" and sysm["mode"] == "dark"


def test_accessibility_and_audit(client):
    _post(
        client,
        "/api/ux/accessibility",
        {
            "user": "u@k",
            "reduce_motion": True,
            "high_contrast": True,
            "font_scale": 1.25,
        },
    )
    a = client.get("/api/ux/accessibility?user=u@k").get_json()
    assert a["accessibility"]["reduce_motion"] is True
    audit = client.get("/api/ux/accessibility/audit?user=u@k").get_json()
    assert audit["wcag_level"] == "AA"
    assert audit["passing"] is True


def test_responsive_recommendation(client):
    r = client.get("/api/ux/responsive").get_json()
    assert r["strategy"] == "mobile-first"
    phone = _post(
        client, "/api/ux/responsive/recommend", {"viewport_width": 375}
    ).get_json()
    assert phone["columns"] == 1 and phone["layout"] == "stack"
    desktop = _post(
        client, "/api/ux/responsive/recommend", {"viewport_width": 1400}
    ).get_json()
    assert desktop["breakpoint"] == "xl" and desktop["columns"] == 4


def test_offline_mode(client):
    _post(
        client,
        "/api/ux/offline/queue",
        {"user": "u@k", "action": "save_form", "payload": {"x": 1}},
    )
    _post(client, "/api/ux/offline/queue", {"user": "u@k", "action": "mark_read"})
    q = client.get("/api/ux/offline/queue?user=u@k").get_json()
    assert q["pending"] == 2
    s = _post(client, "/api/ux/offline/sync", {"user": "u@k"}).get_json()
    assert s["replayed"] == 2
    assert client.get("/api/ux/offline/queue?user=u@k").get_json()["pending"] == 0


def test_pwa(client):
    m = client.get("/api/ux/pwa/manifest").get_json()
    assert m["display"] == "standalone"
    assert m["short_name"] == "KoreNet"
    cfg = client.get("/api/ux/pwa/config").get_json()
    assert cfg["service_worker"] is True


def test_personalized_widgets(client):
    cat = client.get("/api/ux/widgets?role=operator").get_json()
    assert all("operator" in w["roles"] for w in cat["widgets"])
    _post(client, "/api/ux/widgets/enable", {"user": "u@k", "widget_id": "sla_status"})
    _post(client, "/api/ux/widgets/pin", {"user": "u@k", "widget_id": "sla_status"})
    uw = client.get("/api/ux/widgets/user?user=u@k").get_json()
    assert "sla_status" in uw["enabled_widgets"]
    assert "sla_status" in uw["pinned"]
    assert (
        _post(
            client, "/api/ux/widgets/enable", {"user": "u@k", "widget_id": "ghost"}
        ).status_code
        == 400
    )
