from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))


def _client(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    import app as dashboard

    dashboard.app.config["TESTING"] = True
    return dashboard, dashboard.app.test_client()


def test_api_commandos_lists_desks_and_activation(monkeypatch):
    dashboard, client = _client(monkeypatch)
    monkeypatch.setenv("KORENEXT_URL", "http://korenext")
    monkeypatch.setenv("KORENEXT_DESK_LICK_KEY", "secret-value")
    monkeypatch.delenv("OMEGA777_URL", raising=False)
    monkeypatch.delenv("OMEGA777_DESK_LICK_KEY", raising=False)
    with dashboard.app.test_request_context("/api/commandos"):
        body = dashboard.commandos_landing().get_json()
    assert body["portal"] == "KoreNet Commandos"
    paths = {d["path"] for s in body["sections"] for d in s["desks"]}
    assert "/workflow-fabric" in paths
    ups = {u["name"]: u for u in body["upstreams"]}
    assert ups["KoreNext"] == {
        "name": "KoreNext",
        "status": "configured",
        "missing": [],
    }
    assert ups["Omega777"]["status"] == "activation-required"
    assert ups["Omega777"]["missing"] == ["OMEGA777_URL", "OMEGA777_DESK_LICK_KEY"]
    assert "secret-value" not in str(body)


def test_root_negotiates_json(monkeypatch):
    dashboard, _ = _client(monkeypatch)
    with dashboard.app.test_request_context(
        "/", headers={"Accept": "application/json"}
    ):
        assert dashboard.dashboard().get_json()["service"] == "command-dashboard"
    with dashboard.app.test_request_context("/", headers={"Accept": "text/html,*/*"}):
        assert "<html" in dashboard.dashboard().lower()
