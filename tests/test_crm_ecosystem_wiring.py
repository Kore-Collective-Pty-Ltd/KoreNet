import importlib.util
import sys
from pathlib import Path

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
