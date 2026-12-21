"""Tests for the read-only agent fleet console."""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import agent_fleet as af  # noqa: E402
from flask import Flask  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


class _Resp:
    def __init__(self, status=200, body=b"{}"):
        self.status_code = status
        self.content = body
        self.headers = {}


class _Http:
    def __init__(self, resp=None, exc=None):
        self.calls = []
        self.resp = resp or _Resp()
        self.exc = exc

    def request(self, method, url, data=None, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "headers": headers})
        if self.exc:
            raise self.exc
        return self.resp


def _app(**kw):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    af.register(app, lambda t, a, b: f"<h1>{t}</h1>{b}", **kw)
    return app


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ops@kore", "name": "Ops", "roles": ["viewer"]}


def _mini_repo(tmp_path):
    (tmp_path / ".github" / "agents").mkdir(parents=True)
    (tmp_path / "config" / "fleet").mkdir(parents=True)
    (tmp_path / ".github" / "agents" / "alpha.agent.md").write_text(
        "---\nname: Alpha\ndescription: >\n  Watches things. Second sentence.\n"
        "version: v1\ntools: ['read', 'graph-mcp/*']\n---\nbody\n"
    )
    (tmp_path / ".github" / "agents" / "beta.agent.md").write_text(
        "---\nname: Beta\ndescription: Builds.\n---\n"
    )
    (tmp_path / ".github" / "agents" / "broken.agent.md").write_text("no front matter")
    (tmp_path / "config" / "fleet" / "x.option3.yaml").write_text(
        "sovereignPosture: {sovereigntyTier: quantum-sovereign, authority: superadmin,"
        " bypassesStateChangeGate: false}\n"
        "agents:\n  - {name: Alpha, slug: alpha, role: watcher, status: registered}\n"
        "tier:\n  members: [beta, unknown]\n"
        "planes:\n  - {key: p, agent: .github/agents/alpha.agent.md, postureModes: [monitor]}\n"
    )
    (tmp_path / "config" / "fleet" / "ignored.yaml").write_text(
        "agents: [{slug: alpha}]\n"
    )
    return tmp_path


def test_registry_requires_session(tmp_path):
    client = _app(repo_root=str(_mini_repo(tmp_path))).test_client()
    assert client.get("/api/agent-fleet/registry").status_code == 401


def test_registry_parses_declared_sources(tmp_path):
    client = _app(repo_root=str(_mini_repo(tmp_path))).test_client()
    _login(client)
    r = client.get(
        "/api/agent-fleet/registry", headers={"X-Correlation-Id": "corr-12345"}
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-Id"] == "corr-12345"
    body = r.get_json()
    assert body["readOnly"] is True and body["count"] == 3
    agents = {a["slug"]: a for a in body["agents"]}
    alpha = agents["alpha"]
    assert alpha["role"] == "Watches things."
    assert alpha["grants"] == ["read", "graph-mcp/*"] and alpha["grantsDeclared"]
    sources = {p["source"]: p["declared"] for p in alpha["posture"]}
    assert sources["config/fleet/x.option3.yaml#agents[0]"]["status"] == "registered"
    assert sources["config/fleet/x.option3.yaml#planes[0]"]["postureModes"] == [
        "monitor"
    ]
    assert agents["beta"]["grantsDeclared"] is False
    assert agents["beta"]["posture"] == [
        {
            "source": "config/fleet/x.option3.yaml#tier.members",
            "declared": {"listedIn": "members"},
        }
    ]
    assert (
        body["fleetPosture"]["config/fleet/x.option3.yaml#sovereignPosture"][
            "bypassesStateChangeGate"
        ]
        is False
    )
    assert any(e["source"].endswith("broken.agent.md") for e in body["errors"])
    assert "config/fleet/ignored.yaml" not in body["sources"]


def test_registry_activation_required_without_checkout(tmp_path):
    client = _app(repo_root=str(tmp_path)).test_client()
    _login(client)
    r = client.get("/api/agent-fleet/registry")
    assert r.status_code == 503
    assert r.get_json()["error"] == "activation_required"
    assert "AGENT_FLEET_REPO_ROOT" in r.get_json()["detail"]


def test_registry_reads_real_repo_fleet():
    body = af.build_registry(REPO)
    slugs = {a["slug"] for a in body["agents"]}
    assert {"sentinel", "orchestrator", "benjii-prime"} <= slugs
    orch = next(a for a in body["agents"] if a["slug"] == "orchestrator")
    assert any(
        "orchestration-agents.option3.yaml" in p["source"] for p in orch["posture"]
    )


def test_health_activation_required_names_missing_vars(monkeypatch):
    for v in ("KORENET_API_URL", "KORENET_FLEET_API_KEY", "AGENT_FLEET_LICK_KEY"):
        monkeypatch.delenv(v, raising=False)
    client = _app(api_url="http://api", http=_Http()).test_client()
    _login(client)
    r = client.get("/api/agent-fleet/health/agents")
    assert r.status_code == 503
    assert r.get_json()["missing"] == ["KORENET_FLEET_API_KEY", "AGENT_FLEET_LICK_KEY"]


def test_health_rejects_unlisted_path_and_anonymous():
    http = _Http()
    client = _app(
        api_url="http://api", api_key="k", lick_key="l", http=http
    ).test_client()
    assert client.get("/api/agent-fleet/health/agents").status_code == 401
    _login(client)
    assert client.get("/api/agent-fleet/health/route").status_code == 404
    assert http.calls == []


def test_health_proxies_signed_get():
    http = _Http(_Resp(200, b'{"agents":[]}'))
    client = _app(
        api_url="http://api/api/v1", api_key="apikey", lick_key="lk", http=http
    ).test_client()
    _login(client)
    r = client.get(
        "/api/agent-fleet/health/agents", headers={"X-Correlation-Id": "corr-abcdef"}
    )
    assert r.status_code == 200 and r.headers["X-Correlation-Id"] == "corr-abcdef"
    call = http.calls[0]
    assert call["method"] == "GET"
    assert call["url"] == "http://api/api/v1/fleet/agents?status=all"
    h = call["headers"]
    assert h["X-Api-Key"] == "apikey" and h["X-Correlation-Id"] == "corr-abcdef"
    expected = wf.sign(
        "lk",
        "GET",
        "/api/v1/fleet/agents?status=all",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected
    pad = "=" * (-len(h["X-Kore-Actor"]) % 4)
    assert (
        json.loads(base64.urlsafe_b64decode(h["X-Kore-Actor"] + pad))["sub"]
        == "ops@kore"
    )


def test_health_unreachable_is_502():
    http = _Http(exc=requests.ConnectionError("down"))
    client = _app(
        api_url="http://api", api_key="k", lick_key="l", http=http
    ).test_client()
    _login(client)
    r = client.get("/api/agent-fleet/health/comms")
    assert r.status_code == 502 and r.get_json()["error"] == "upstream_unreachable"


def test_page_is_read_only():
    client = _app().test_client()
    html = client.get("/agent-fleet").get_data(as_text=True)
    assert "Read-only view" in html
    assert "method:'POST'" not in html and "<button" not in html
    assert af.NAV == [("Operations", "Agent Fleet", "/agent-fleet")]
