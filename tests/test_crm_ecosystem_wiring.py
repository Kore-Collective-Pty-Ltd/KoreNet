import importlib.util
import io
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest
from flask import Flask, g

CRM_ROOT = Path(__file__).parents[1] / "services" / "crm-portal"
sys.path.insert(0, str(CRM_ROOT))
SPEC = importlib.util.spec_from_file_location(
    "crm_ecosystem_wiring", CRM_ROOT / "ecosystem_wiring.py"
)
assert SPEC and SPEC.loader
ecosystem = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ecosystem)


def make_app(role=None):
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def set_test_identity():
        if role:
            g._auth_user = {"email": "guy@korenet.cloud", "roles": [role]}

    ecosystem.register_ecosystem_wiring(app)
    return app


def test_surfaces_requires_authentication():
    assert make_app().test_client().get("/api/ecosystem/surfaces").status_code == 401


def test_surfaces_rejects_unprivileged_user():
    resp = make_app("m365_user").test_client().get("/api/ecosystem/surfaces")
    assert resp.status_code == 403
    assert "admin" in resp.get_json()["required_roles"]


def test_surfaces_covers_every_requested_category():
    resp = make_app("superadmin").test_client().get("/api/ecosystem/surfaces")
    assert resp.status_code == 200
    body = resp.get_json()
    required = {
        "orchestrators",
        "control-planes",
        "master-control-planes",
        "gateways",
        "services",
        "fibre",
        "meshes",
        "topology",
        "agents",
        "bots",
        "applications",
        "websites",
        "functions",
        "panels",
        "boards",
    }
    assert required.issubset(set(body["categories"]))
    # The vector mesh specifically must be wired.
    mesh_keys = {s["key"] for s in body["surfaces"]["meshes"]}
    assert "vector-mesh" in mesh_keys


def test_topology_wires_every_surface_to_the_crm_hub():
    resp = make_app("crm_admin").test_client().get("/api/ecosystem/topology")
    assert resp.status_code == 200
    topo = resp.get_json()
    surface_count = len(ecosystem.registry())
    assert topo["totals"]["nodes"] == surface_count + 1  # + crm hub
    assert topo["totals"]["edges"] == surface_count
    assert all(edge["from"] == "crm" for edge in topo["edges"])


def test_fanout_is_notify_only_and_never_state_changing():
    client = make_app("superadmin").test_client()
    resp = client.post(
        "/api/ecosystem/fanout", json={"eventType": "crm.contact.updated"}
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["success"] is True
    assert body["stateChanging"] is False
    assert body["targetsResolved"] > 0
    assert body["fanoutId"].startswith("XFAN-")
    # State-changing surfaces are surfaced as gated, never executed.
    assert isinstance(body["gatedTargets"], list)

    ledger = client.get("/api/ecosystem/fanout/ledger").get_json()
    assert ledger["total"] >= 1
    assert ledger["fanouts"][0]["fanoutId"] == body["fanoutId"]


def test_fanout_requires_event_type():
    resp = make_app("superadmin").test_client().post("/api/ecosystem/fanout", json={})
    assert resp.status_code == 400


@pytest.mark.parametrize(
    "content_type,body,healthy,reason",
    [
        ("application/json", b'{"status":"healthy"}', True, "health_confirmed"),
        ("application/json", b'{"status":"ready","ok":false}', False, "backend_unhealthy"),
        ("text/plain", b"Healthy", True, "health_confirmed"),
        ("text/html", b"<html>Sign in</html>", None, "unrecognized_health_response"),
        ("application/json", b"{}", None, "unrecognized_health_response"),
        ("application/json", b"null", None, "unrecognized_health_response"),
        ("application/json", b"broken", None, "invalid_health_response"),
        ("text/plain", b"x" * 65537, None, "response_too_large"),
    ],
    ids=["healthy-json", "explicit-failure", "healthy-text", "login-html", "empty-object", "null", "malformed", "oversized"],
)
def test_probe_distinguishes_health_from_reachability(monkeypatch, content_type, body, healthy, reason):
    response = io.BytesIO(body)
    response.status = 200
    response.headers = Message()
    response.headers["Content-Type"] = content_type

    class Opener:
        def open(self, request, timeout):
            assert request.get_method() == "GET"
            assert timeout == 1.5
            return response

    monkeypatch.setattr(ecosystem.urllib.request, "build_opener", lambda handler: Opener())
    result = ecosystem._probe_one("https://cards.example.test", "/health", 1.5)
    assert result["reachable"] is True
    assert result["healthy"] is healthy
    assert result["reason"] == reason


@pytest.mark.parametrize("status,reason,healthy", [(302, "redirect_not_followed", None), (401, "authentication_required", None), (403, "authentication_required", None), (503, "http_error", False)])
def test_probe_preserves_http_failure_meaning(monkeypatch, status, reason, healthy):
    class Opener:
        def open(self, request, timeout):
            raise urllib.error.HTTPError(request.full_url, status, "private detail", {}, None)

    monkeypatch.setattr(ecosystem.urllib.request, "build_opener", lambda handler: Opener())
    result = ecosystem._probe_one("https://cards.example.test", "/health", 1.5)
    assert result["status"] == status
    assert result["healthy"] is healthy
    assert result["reason"] == reason
    assert "private detail" not in str(result)


def test_probe_sanitizes_transport_errors(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise TimeoutError("sensitive upstream detail")

    monkeypatch.setattr(ecosystem.urllib.request, "build_opener", lambda handler: Opener())
    result = ecosystem._probe_one("https://cards.example.test", "/health", 1.5)
    assert result["reachable"] is False
    assert result["healthy"] is None
    assert result["error"] == "TimeoutError"
    assert "sensitive" not in str(result)


def test_probe_redirect_handler_refuses_followup():
    assert ecosystem._NoProbeRedirect().redirect_request(None, None, 302, "", {}, "https://login.example.test") is None


def test_health_can_select_cards_and_crm_without_probing_other_targets(monkeypatch):
    calls = []

    def probe(base, path, timeout):
        calls.append((base, path, timeout))
        return {"reachable": True, "healthy": None, "status": 401}

    monkeypatch.setattr(ecosystem, "_probe_one", probe)
    response = make_app("admin").test_client().get(
        "/api/ecosystem/health?probe=true&targets=cards-portal,crm-portal&limit=2"
    )
    assert response.status_code == 200
    report = response.get_json()["probe"]
    assert {target["key"] for target in report["targets"]} == {"cards-portal", "crm-portal"}
    assert len(calls) == 2
    assert report["healthy"] == 0
    assert report["unhealthy"] == 0
    assert report["unverified"] == 2
    assert report["notChecked"] == 0


@pytest.mark.parametrize("query", ["limit=0", "limit=17", "timeout=nan", "timeout=inf", "timeout=4", "targets=", "targets=unknown", "targets=crm-portal,crm-portal", "limit=1&limit=2", "url=https://example.test"])
def test_health_rejects_invalid_selection_before_network(monkeypatch, query):
    def unexpected(*args):
        pytest.fail("invalid queries must not probe")

    monkeypatch.setattr(ecosystem, "_probe_one", unexpected)
    response = make_app("admin").test_client().get("/api/ecosystem/health?probe=true&" + query)
    assert response.status_code == 400
    assert response.get_json()["error"] == "invalid_health_query"


def test_health_without_probe_never_contacts_dependencies(monkeypatch):
    def unexpected(*args):
        pytest.fail("discovery must be read-only metadata")

    monkeypatch.setattr(ecosystem, "_probe_one", unexpected)
    response = make_app("admin").test_client().get("/api/ecosystem/health")
    assert response.status_code == 200
    assert "probe" not in response.get_json()


def test_fanout_category_filter_narrows_targets():
    client = make_app("admin").test_client()
    resp = client.post(
        "/api/ecosystem/fanout",
        json={"eventType": "crm.mesh.sync", "categories": ["meshes"]},
    )
    assert resp.status_code == 201
    body = resp.get_json()
    mesh_count = sum(1 for s in ecosystem.registry() if s["category"] == "meshes")
    assert body["targetsResolved"] == mesh_count
