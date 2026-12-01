# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Tests for the supernode, node and global pipeline desk console."""

from __future__ import annotations

import base64
import json
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import node_pipelines as np  # noqa: E402
from flask import Flask  # noqa: E402

REPO_INVENTORY = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "config",
    "fleet",
    "service-inventory.option3.yaml",
)

_ENV = (
    "FLEET_INVENTORY_PATH",
    "NODE_PIPELINES_LICK_KEY",
    "LICK_HMAC_KEY",
    "AZURE_DEVOPS_PAT",
    "AZURE_DEVOPS_ORG",
    "AZURE_DEVOPS_PROJECT",
    "GITHUB_TOKEN",
    "GH_TOKEN",
    "GITHUB_REPOSITORY",
)


class _Resp:
    def __init__(self, status=200, body=None, raw=None):
        self.status_code = status
        self._body = body
        self.content = raw if raw is not None else json.dumps(body or {}).encode()

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


class _Http:
    def __init__(self, responses=None, exc=None):
        self.calls = []
        self.responses = list(responses or [])
        self.exc = exc

    def request(
        self, method, url, params=None, headers=None, timeout=None, allow_redirects=True
    ):
        self.calls.append(
            {
                "method": method,
                "url": url,
                "params": params,
                "headers": headers,
                "allow_redirects": allow_redirects,
            }
        )
        if self.exc:
            raise self.exc
        return self.responses.pop(0) if self.responses else _Resp()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FLEET_INVENTORY_PATH", os.path.abspath(REPO_INVENTORY))


def _client(http):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    np.register_node_pipelines(app, page=lambda t, a, b: f"<h1>{t}</h1>{b}", http=http)
    client = app.test_client()
    return client


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ops@kore", "name": "Ops", "roles": ["operator"]}


def _inventory(tmp_path, body):
    path = tmp_path / "inv.yaml"
    path.write_text(body)
    return str(path)


def test_nav_and_page():
    assert np.NAV == [("Infrastructure", "Nodes & Pipelines", "/node-pipelines")]
    html = _client(_Http()).get("/node-pipelines").get_data(as_text=True)
    assert "Nodes &amp; Pipelines" in html or "Nodes & Pipelines" in html
    assert "/api/node-pipelines/" in html
    assert "Trigger deployment</button>" in html and "disabled" in html


@pytest.mark.parametrize(
    "path",
    [
        "dependencies",
        "inventory",
        "nodes/koretradex/health",
        "azure-devops/pipelines",
        "github/runs",
    ],
)
def test_apis_require_session(path):
    http = _Http()
    r = _client(http).get(f"/api/node-pipelines/{path}")
    assert r.status_code == 401
    assert http.calls == []


def test_inventory_reads_repo_inventory():
    import yaml

    with open(REPO_INVENTORY, encoding="utf-8") as fh:
        expected = yaml.safe_load(fh)
    client = _client(_Http())
    _login(client)
    r = client.get(
        "/api/node-pipelines/inventory", headers={"X-Correlation-Id": "corr-12345678"}
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    data = r.get_json()
    assert len(data["nodes"]) == len(expected["services"])
    assert [s["name"] for s in data["supernodes"]] == [
        d["name"] for d in expected["serviceDomains"]
    ]
    assert (
        data["healthContract"] == expected["sharedCore"]["healthContract"]["endpoints"]
    )
    by_key = {n["key"]: n for n in data["nodes"]}
    assert by_key["koretradex"]["probeable"] is True
    assert by_key["koremessages"]["probeable"] is False


def test_inventory_missing_is_activation_required(monkeypatch, tmp_path):
    monkeypatch.setenv("FLEET_INVENTORY_PATH", str(tmp_path / "absent.yaml"))
    client = _client(_Http())
    _login(client)
    r = client.get("/api/node-pipelines/inventory")
    assert r.status_code == 503
    body = r.get_json()
    assert body["error"] == "activation_required"
    assert body["dependency"] == "FLEET_INVENTORY_PATH"


def test_dependencies_report_without_values(monkeypatch):
    monkeypatch.setenv("AZURE_DEVOPS_PAT", "pat-secret-value")
    client = _client(_Http())
    _login(client)
    r = client.get("/api/node-pipelines/dependencies")
    assert r.status_code == 200
    deps = r.get_json()["dependencies"]
    assert deps["AZURE_DEVOPS_PAT"] == "configured"
    assert deps["GITHUB_TOKEN"].startswith("missing")
    assert deps["NODE_PIPELINES_LICK_KEY (or LICK_HMAC_KEY)"].startswith("missing")
    assert "pat-secret-value" not in r.get_data(as_text=True)


def test_health_requires_lick_key():
    http = _Http()
    client = _client(http)
    _login(client)
    r = client.get("/api/node-pipelines/nodes/koretradex/health")
    assert r.status_code == 503
    assert r.get_json()["dependency"] == "NODE_PIPELINES_LICK_KEY"
    assert http.calls == []


def test_health_probe_is_lick_signed(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "FLEET_INVENTORY_PATH",
        _inventory(
            tmp_path,
            "services:\n"
            "  - key: ledger\n"
            "    host: ledger.korenet.cloud\n"
            "    domain: payments-settlement\n"
            "    healthPath: /healthz\n"
            "    readinessPath: /readyz\n"
            "    expected: {root: 200, health: 200}\n",
        ),
    )
    monkeypatch.setenv("NODE_PIPELINES_LICK_KEY", "k")
    http = _Http(
        [_Resp(200, {"status": "Healthy"}), _Resp(503, {"status": "Unhealthy"})]
    )
    client = _client(http)
    _login(client)
    r = client.get(
        "/api/node-pipelines/nodes/ledger/health",
        headers={"X-Correlation-Id": "corr-abcdefgh"},
    )
    assert r.status_code == 200
    data = r.get_json()
    assert data["health"]["statusCode"] == 200
    assert data["health"]["reportedStatus"] == "Healthy"
    assert data["readiness"]["statusCode"] == 503
    assert data["matchesExpected"] is True
    assert [c["url"] for c in http.calls] == [
        "https://ledger.korenet.cloud/healthz",
        "https://ledger.korenet.cloud/readyz",
    ]
    h = http.calls[0]["headers"]
    assert http.calls[0]["allow_redirects"] is False
    assert h["X-Correlation-Id"] == "corr-abcdefgh"
    actor = json.loads(base64.urlsafe_b64decode(h["X-Kore-Actor"] + "=="))
    assert actor["sub"] == "ops@kore"
    assert h["X-Kore-LICK-Signature"] == wf.sign(
        "k",
        "GET",
        "/healthz",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )


def test_health_mismatch_and_falls_back_to_lick_hmac_key(monkeypatch):
    monkeypatch.setenv("LICK_HMAC_KEY", "k2")
    http = _Http([_Resp(503, raw=b"<html>")])
    client = _client(http)
    _login(client)
    data = client.get("/api/node-pipelines/nodes/koretradex/health").get_json()
    assert data["health"]["statusCode"] == 503
    assert data["matchesExpected"] is False
    assert data["healthy"] is False
    assert http.calls[0]["url"] == "https://koretradex.korenet.cloud/health"


def test_health_unreachable_is_502(monkeypatch):
    monkeypatch.setenv("NODE_PIPELINES_LICK_KEY", "k")
    client = _client(_Http(exc=requests.ConnectionError("down")))
    _login(client)
    r = client.get("/api/node-pipelines/nodes/koretradex/health")
    assert r.status_code == 502
    assert r.get_json()["error"] == "node_unreachable"


def test_health_unknown_invalid_and_hostless(monkeypatch):
    monkeypatch.setenv("NODE_PIPELINES_LICK_KEY", "k")
    http = _Http()
    client = _client(http)
    _login(client)
    assert (
        client.get("/api/node-pipelines/nodes/nope-not-here/health").status_code == 404
    )
    assert client.get("/api/node-pipelines/nodes/Bad_Key/health").status_code == 404
    r = client.get("/api/node-pipelines/nodes/koremessages/health")
    assert r.status_code == 200
    assert r.get_json()["probed"] is False
    assert http.calls == []


def test_health_refuses_non_korenet_host(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "FLEET_INVENTORY_PATH",
        _inventory(tmp_path, "services:\n  - key: evil\n    host: 169.254.169.254\n"),
    )
    monkeypatch.setenv("NODE_PIPELINES_LICK_KEY", "k")
    http = _Http()
    client = _client(http)
    _login(client)
    assert (
        client.get("/api/node-pipelines/nodes/evil/health").get_json()["probed"]
        is False
    )
    assert http.calls == []


def test_ado_requires_pat():
    client = _client(_Http())
    _login(client)
    r = client.get("/api/node-pipelines/azure-devops/pipelines")
    assert r.status_code == 503
    assert r.get_json()["dependency"] == "AZURE_DEVOPS_PAT"


def test_ado_reads_definitions_and_runs(monkeypatch):
    monkeypatch.setenv("AZURE_DEVOPS_PAT", "pat")
    build = {
        "id": 9,
        "buildNumber": "20261101.1",
        "status": "completed",
        "result": "succeeded",
        "sourceBranch": "refs/heads/main",
        "definition": {"name": "go-live-korenet-api"},
        "_links": {
            "web": {
                "href": "https://dev.azure.com/KoreNet/KoreNet/_build/results?buildId=9"
            }
        },
    }
    defs = {
        "value": [
            {
                "id": 1,
                "name": "go-live-korenet-api",
                "process": {"yamlFilename": "pipelines/go-live-korenet-api.yml"},
                "latestBuild": build,
            },
            {
                "id": 2,
                "name": "legacy",
                "process": {"yamlFilename": "azure-pipelines.yml"},
            },
        ]
    }
    http = _Http([_Resp(200, defs), _Resp(200, {"value": [build]})])
    client = _client(http)
    _login(client)
    r = client.get(
        "/api/node-pipelines/azure-devops/pipelines",
        headers={"X-Correlation-Id": "corr-ado-0001"},
    )
    assert r.status_code == 200
    data = r.get_json()
    assert [d["fromPipelinesDir"] for d in data["definitions"]] == [True, False]
    assert data["definitions"][0]["latestBuild"]["result"] == "succeeded"
    assert data["recentRuns"][0]["definition"] == "go-live-korenet-api"
    assert (
        http.calls[0]["url"]
        == "https://dev.azure.com/KoreNet/KoreNet/_apis/build/definitions"
    )
    assert (
        http.calls[1]["url"]
        == "https://dev.azure.com/KoreNet/KoreNet/_apis/build/builds"
    )
    assert all(c["method"] == "GET" for c in http.calls)
    h = http.calls[0]["headers"]
    assert h["Authorization"] == "Basic " + base64.b64encode(b":pat").decode()
    assert h["X-Correlation-Id"] == "corr-ado-0001"


def test_ado_rejected_pat_203_is_502(monkeypatch):
    monkeypatch.setenv("AZURE_DEVOPS_PAT", "pat")
    http = _Http([_Resp(203, raw=b"<html>sign in</html>")])
    client = _client(http)
    _login(client)
    r = client.get("/api/node-pipelines/azure-devops/pipelines")
    assert r.status_code == 502
    assert r.get_json()["error"] == "azure_devops_rejected"
    assert len(http.calls) == 1


def test_ado_unreachable_is_502(monkeypatch):
    monkeypatch.setenv("AZURE_DEVOPS_PAT", "pat")
    client = _client(_Http(exc=requests.Timeout()))
    _login(client)
    r = client.get("/api/node-pipelines/azure-devops/pipelines")
    assert r.status_code == 502
    assert r.get_json()["error"] == "azure_devops_unreachable"


def test_github_requires_token():
    client = _client(_Http())
    _login(client)
    r = client.get("/api/node-pipelines/github/runs")
    assert r.status_code == 503
    assert r.get_json()["dependency"] == "GITHUB_TOKEN"


def test_github_reads_runs(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghs")
    body = {
        "total_count": 1,
        "workflow_runs": [
            {
                "id": 5,
                "name": "CI",
                "path": ".github/workflows/ci.yml",
                "run_number": 42,
                "status": "completed",
                "conclusion": "failure",
                "head_branch": "main",
                "actor": {"login": "Bryankore"},
                "html_url": "https://github.com/x/y/actions/runs/5",
            }
        ],
    }
    http = _Http([_Resp(200, body)])
    client = _client(http)
    _login(client)
    r = client.get("/api/node-pipelines/github/runs?branch=main&status=failure")
    assert r.status_code == 200
    run = r.get_json()["runs"][0]
    assert run["conclusion"] == "failure" and run["actor"] == "Bryankore"
    call = http.calls[0]
    assert (
        call["url"]
        == "https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/actions/runs"
    )
    assert call["params"] == {"per_page": 50, "branch": "main", "status": "failure"}
    assert call["headers"]["Authorization"] == "Bearer ghs"
    assert call["headers"]["X-Correlation-Id"]


def test_github_rejects_bad_filters_and_errors(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghs")
    http = _Http([_Resp(401, {"message": "Bad credentials"})])
    client = _client(http)
    _login(client)
    assert client.get("/api/node-pipelines/github/runs?branch=a b").status_code == 400
    assert (
        client.get("/api/node-pipelines/github/runs?status=deploy").status_code == 400
    )
    r = client.get("/api/node-pipelines/github/runs")
    assert r.status_code == 502
    assert r.get_json()["error"] == "github_rejected"


def test_github_unreachable_is_502(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghs")
    client = _client(_Http(exc=requests.ConnectionError()))
    _login(client)
    r = client.get("/api/node-pipelines/github/runs")
    assert r.status_code == 502
    assert r.get_json()["error"] == "github_unreachable"


def test_dashboard_registers_console(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    import app as dashboard

    rules = {r.rule for r in dashboard.app.url_map.iter_rules()}
    assert "/node-pipelines" in rules
    assert "/api/node-pipelines/nodes/<key>/health" in rules
    for rule in dashboard.app.url_map.iter_rules():
        if rule.rule.startswith("/api/node-pipelines/"):
            assert rule.methods <= {"GET", "HEAD", "OPTIONS"}
