import ast
import importlib.util
import sys
from pathlib import Path

import pytest
from flask import Flask, g

CRM_ROOT = Path(__file__).parents[1] / "services" / "crm-portal"
sys.path.insert(0, str(CRM_ROOT))
SPEC = importlib.util.spec_from_file_location(
    "crm_control_panel", CRM_ROOT / "control_panel.py"
)
assert SPEC and SPEC.loader
control_panel = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(control_panel)
MONETISATION_SPEC = importlib.util.spec_from_file_location(
    "crm_monetisation", CRM_ROOT / "monetisation.py"
)
assert MONETISATION_SPEC and MONETISATION_SPEC.loader
monetisation = importlib.util.module_from_spec(MONETISATION_SPEC)
MONETISATION_SPEC.loader.exec_module(monetisation)
ECOSYSTEM_SPEC = importlib.util.spec_from_file_location(
    "crm_ecosystem_wiring", CRM_ROOT / "ecosystem_wiring.py"
)
assert ECOSYSTEM_SPEC and ECOSYSTEM_SPEC.loader
ecosystem_wiring = importlib.util.module_from_spec(ECOSYSTEM_SPEC)
ECOSYSTEM_SPEC.loader.exec_module(ecosystem_wiring)


def make_app(role=None):
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def set_test_identity():
        if role:
            g._auth_user = {
                "email": "guy@korenet.cloud",
                "roles": [role],
            }

    @app.post("/api/cards")
    def issue_card():
        return {}

    control_panel.register_control_panel(app)
    return app


def test_control_panel_requires_authentication():
    response = make_app().test_client().get("/api/control-panel/processes")

    assert response.status_code == 401


def test_control_panel_rejects_unprivileged_authenticated_user():
    response = make_app("m365_user").test_client().get("/api/control-panel/processes")

    assert response.status_code == 403
    assert "admin" in response.get_json()["required_roles"]


def test_control_panel_allows_guy_superadmin_role_and_resolves_live_routes():
    response = make_app("superadmin").test_client().get("/api/control-panel/processes")

    assert response.status_code == 200
    body = response.get_json()
    card_process = next(
        process for process in body["processes"] if process["key"] == "card-issuance"
    )
    issue_step = next(step for step in card_process["steps"] if step["key"] == "issue")
    assert issue_step["status"] == "AVAILABLE"


def test_control_panel_gaps_endpoint_uses_same_role_boundary():
    assert (
        make_app("m365_user").test_client().get("/api/control-panel/gaps").status_code
        == 403
    )
    assert (
        make_app("crm_admin").test_client().get("/api/control-panel/gaps").status_code
        == 200
    )


def test_monetisation_registration_follows_runtime_dependencies():
    tree = ast.parse((CRM_ROOT / "app.py").read_text(encoding="utf-8"))
    run_async_line = next(
        node.lineno
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "run_async"
    )
    pool_line = next(
        node.lineno
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "_pool"
    )
    registration_line = next(
        node.lineno
        for node in tree.body
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "register_monetisation"
    )

    assert registration_line > run_async_line
    assert registration_line > pool_line


def test_crm_template_renders_process_catalogue_without_execution_controls():
    template = (CRM_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

    assert "api('/control-panel/processes')" in template
    assert "Operational Processes" in template
    assert "_ccStepPill(step.status)" in template
    assert "executeControlPanelProcess" not in template


def test_monetisation_routes_enforce_privileged_roles_before_database_access():
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def set_unprivileged_identity():
        g._auth_user = {"email": "viewer@korenet.cloud", "roles": ["m365_user"]}

    def unexpected_run_async(_coro):
        raise AssertionError("database path must not run for a forbidden request")

    monetisation.register_monetisation(app, unexpected_run_async, lambda: None)
    response = app.test_client().post(
        "/api/instruments/INST-1/monetise",
        json={
            "method": "SALE",
            "counterpartyName": "Counterparty",
            "proceedsAmount": "100.00",
            "proceedsCurrency": "USD",
        },
    )

    assert response.status_code == 403


def test_privileged_user_cannot_bypass_runbook_gate_for_financial_mutations():
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def set_privileged_identity():
        g._auth_user = {"email": "guy@korenet.cloud", "roles": ["superadmin"]}

    def unexpected_run_async(_coro):
        raise AssertionError("database path must not run before a governed runbook")

    monetisation.register_monetisation(app, unexpected_run_async, lambda: None)
    client = app.test_client()

    monetise = client.post(
        "/api/instruments/INST-1/monetise",
        json={
            "method": "SALE",
            "counterpartyName": "Counterparty",
            "proceedsAmount": "100.00",
            "proceedsCurrency": "USD",
        },
    )
    confirm = client.post(
        "/api/instruments/monetisations/MON-1/confirm",
        json={"settlementReference": "REAL-BANK-REF"},
    )
    place = client.post("/api/treasuries/TR-1/place", json={"proceedsRef": "MON-1"})

    for response, operation in (
        (monetise, "instrument-monetisation"),
        (confirm, "monetisation-confirmation"),
        (place, "treasury-placement"),
    ):
        assert response.status_code == 403
        assert response.get_json()["error"] == "RUNBOOK_REQUIRED"
        assert response.get_json()["operation"] == operation


def test_ecosystem_fanout_is_local_notify_only_and_payload_bound(monkeypatch):
    monkeypatch.setattr(ecosystem_wiring, "_LICK_KEY", "test-key")
    monkeypatch.setattr(
        ecosystem_wiring,
        "registry",
        lambda: [
            {
                "key": "observer",
                "category": "panels",
                "subscribes": ["status"],
                "stateChanging": False,
            },
            {
                "key": "payments",
                "category": "services",
                "subscribes": ["status"],
                "stateChanging": True,
            },
        ],
    )
    ecosystem_wiring._ledger.clear()

    first = ecosystem_wiring.fan_out("status.changed", {"status": "READY"})
    second = ecosystem_wiring.fan_out("status.changed", {"status": "BLOCKED"})

    assert first["stateChanging"] is False
    assert first["targets"] == ["observer", "payments"]
    assert first["gatedTargets"] == ["payments"]
    assert first["payloadSha256"] != second["payloadSha256"]
    assert first["lickSignature"] != second["lickSignature"]
    assert ecosystem_wiring.ledger()["total"] == 2


def test_ecosystem_payload_must_be_canonical_json():
    with pytest.raises(ValueError, match="canonical JSON"):
        ecosystem_wiring._canonical_payload_digest({"invalid": object()})
