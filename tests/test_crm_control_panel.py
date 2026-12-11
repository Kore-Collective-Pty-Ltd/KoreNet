import ast
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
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
ADMIN_SPEC = importlib.util.spec_from_file_location(
    "crm_admin_forms", CRM_ROOT / "admin_forms.py"
)
assert ADMIN_SPEC and ADMIN_SPEC.loader
admin_forms = importlib.util.module_from_spec(ADMIN_SPEC)
ADMIN_SPEC.loader.exec_module(admin_forms)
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


@pytest.fixture(autouse=True)
def crm_auth_module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "korenet_auth", CRM_ROOT / "korenet_auth.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, "korenet_auth", module)


def test_korenation_branding_preserves_service_identity():
    from flask import render_template, render_template_string

    import korenet_auth

    app = Flask(
        __name__,
        template_folder=str(CRM_ROOT / "templates"),
        static_folder=str(CRM_ROOT / "static"),
    )
    with app.test_request_context():
        shell = render_template("index.html", admin_forms_visible=True)
        login = render_template_string(
            korenet_auth._LOGIN_HTML,
            service_name="KoreNation Sovereign CRM",
            year=2026,
            m365_login_url="/auth/login/m365",
            next_url="/",
        )
    assert "<title>KoreNation Sovereign CRM</title>" in shell
    assert 'alt="KoreNation crest"' in shell
    assert "Sovereign CRM" in login and "KORENATION" in login
    assert 'href="/auth/login/m365"' in login
    for filename in (
        "korenation_crest.png",
        "korenation_seal.png",
        "korelation_logo.png",
    ):
        asset_path = f"/static/branding/{filename}"
        assert asset_path in shell and asset_path in login
        image = app.test_client().get(asset_path)
        assert image.status_code == 200
        assert image.mimetype == "image/png"
        assert image.data.startswith(b"\x89PNG\r\n\x1a\n")
        assert (
            image.data
            == (CRM_ROOT.parents[1] / "assets/branding" / filename).read_bytes()
        )
        image.close()
    assert 'alt="KoreNation seal"' in shell and 'alt="KoreNation seal"' in login
    assert 'alt="KoreNation"' in shell and 'alt="KoreNation"' in login
    source = (CRM_ROOT / "app.py").read_text(encoding="utf-8-sig")
    assert 'brand="KoreNation Sovereign CRM", service="crm-portal"' in source
    assert 'logging.getLogger("crm-portal")' in source


def test_health_service_name_satisfies_rollout_verifier(monkeypatch):
    """/health serviceName is a deployment contract, not a branding surface.

    RB-CRM-PORTAL-ROLLOUT-001 verifies `serviceName` contains "crm-portal" and
    rolls back when it does not. Branding the display name previously renamed
    this field, so every rollout failed verification with a healthy app.
    """
    import korenet_auth

    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-only-shared-secret")
    app = Flask(__name__)
    korenet_auth.register_auth(
        app,
        service_name="KoreNation Sovereign CRM · crm.korenet.cloud",
        observability_service="crm-portal",
    )

    response = app.test_client().get("/health")
    assert response.status_code == 200
    payload = response.get_json()

    # Exactly the check portalDeploymentRolloutRunbook.ts performs.
    service = payload.get("serviceName") or payload.get("service")
    assert payload["status"] == "healthy"
    assert isinstance(service, str)
    assert "crm-portal" in service.lower(), (
        f"serviceName {service!r} would fail RB-CRM-PORTAL-ROLLOUT-001 verification "
        "and roll the deployment back"
    )

    # The display name must still be free to carry branding.
    assert "KoreNation Sovereign CRM" in (CRM_ROOT / "app.py").read_text(
        encoding="utf-8-sig"
    )


def test_branding_display_name_cannot_rename_the_health_identity(monkeypatch):
    """Without the pin, a display rename silently breaks the rollout contract."""
    import korenet_auth

    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-only-shared-secret")
    unpinned = Flask(__name__)
    korenet_auth.register_auth(
        unpinned, service_name="KoreNation Sovereign CRM · crm.korenet.cloud"
    )
    service = unpinned.test_client().get("/health").get_json().get("serviceName", "")
    assert "crm-portal" not in service.lower()

    source = (CRM_ROOT / "app.py").read_text(encoding="utf-8-sig")
    assert 'observability_service="crm-portal"' in source


@pytest.mark.parametrize(
    "records,expected",
    [
        ([{"beneficiary_name": "Same Name"}], []),
        ([{"crm_beneficiary_id": "CRM-42"}], [0]),
        ([{"metadata": {"crm_beneficiary_id": "record-uuid"}}], [0]),
        ([{"crm_beneficiary_id": "OTHER", "beneficiary_name": "Same Name"}], []),
        (
            [
                {
                    "crm_beneficiary_id": "CRM-42",
                    "metadata": {"crm_beneficiary_id": "OTHER"},
                }
            ],
            [],
        ),
        ([{"crm_beneficiary_id": "CRM-42", "metadata": "invalid"}], []),
        ([{"crm_beneficiary_id": 42}, None, {"crm_beneficiary_id": " "}], []),
        (None, []),
    ],
)
def test_passport_ncd_links_require_recorded_identity(records, expected):
    source = ast.parse((CRM_ROOT / "app.py").read_text(encoding="utf-8-sig"))
    helper = next(
        node
        for node in source.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_passport_linked_ncd_records"
    )
    namespace = {}
    exec(
        compile(ast.Module(body=[helper], type_ignores=[]), "passport-helper", "exec"),
        namespace,
    )
    result = namespace[helper.name](records, "record-uuid", "CRM-42")
    assert result == [records[index] for index in expected]
    assert namespace[helper.name](records, "", None) == []
    route = next(
        node
        for node in source.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "api_enterprise_passport_beneficiary"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == helper.name
        for node in ast.walk(route)
    )


def test_passport_never_asserts_an_unearned_certification():
    """The passport digest is self-computed, so it must not claim to be certified.

    Nothing signs, issues or verifies it. Presenting it as a certification would
    assert a guarantee that does not exist.
    """
    import hashlib
    from datetime import datetime, timezone

    text = (CRM_ROOT / "app.py").read_text(encoding="utf-8-sig")
    source = ast.parse(text)
    helper = next(
        node
        for node in source.body
        if isinstance(node, ast.FunctionDef) and node.name == "_passport_record_digest"
    )
    namespace = {"_hashlib": hashlib, "datetime": datetime, "timezone": timezone}
    exec(
        compile(ast.Module(body=[helper], type_ignores=[]), "digest-helper", "exec"),
        namespace,
    )

    covered = [
        ("id", "b-1"),
        ("name", "ACME"),
        ("bic", "ABCDZAJJ"),
        ("account_number", "123"),
    ]
    result = namespace[helper.name]("SVC-BEN", covered)

    assert result["signed"] is False
    assert result["externally_verified"] is False
    assert result["issuing_authority"] is None
    assert result["status"] == "UNSIGNED_SELF_REPORTED"
    assert "CERTIFIED" not in json.dumps(result)

    # A third party must be able to recompute it from the declared fields alone.
    assert result["covered_fields"] == ["id", "name", "bic", "account_number"]
    expected = hashlib.sha256(b"b-1|ACME|ABCDZAJJ|123").hexdigest()
    assert result["content_digest"] == expected
    assert result["digest_id"].endswith(expected[:16].upper())

    # Absent fields must not silently shift the digest onto different values.
    assert (
        namespace[helper.name]("SVC-BEN", [("a", None), ("b", "x")])["content_digest"]
        == hashlib.sha256(b"|x").hexdigest()
    )

    for name in (
        "api_enterprise_passport_beneficiary",
        "api_enterprise_passport_contact",
        "api_enterprise_passport_institution",
    ):
        route = next(
            node
            for node in source.body
            if isinstance(node, ast.FunctionDef) and node.name == name
        )
        rendered = ast.dump(route)
        assert "sovereign_certification" not in rendered
        assert "record_digest" in rendered
        assert "CERTIFIED" not in rendered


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
    admin_forms.register_admin_forms(app)
    return app


@pytest.mark.parametrize(
    "role,expected",
    [
        (None, 401),
        ("m365_user", 403),
        ("service", 403),
        ("admin", 200),
        ("superadmin", 200),
        ("crm_admin", 200),
    ],
)
def test_admin_forms_authorization(role, expected):
    response = make_app(role).test_client().get("/api/admin-forms/korebank")
    assert response.status_code == expected
    if expected == 200:
        assert response.headers["Cache-Control"] == "no-store"
        assert response.get_json()["mode"] == "draft"


def test_admin_forms_preserve_complete_owner_handoff():
    document = (
        CRM_ROOT.parents[1]
        / "docs/specifications"
        / "KOREBANK_2_0_MASTER_IMPLEMENTATION_SPECIFICATION.md"
    ).read_text(encoding="utf-8")
    expected = json.loads(re.search(r"```json\n(.*?)\n```", document, re.S)[1])
    response = make_app("admin").test_client().get("/api/admin-forms/korebank")
    assert response.get_json()["configuration"] == expected


def test_admin_forms_do_not_apply_runtime_configuration():
    client = make_app("admin").test_client()
    before = client.get("/api/admin-forms/korebank").get_json()
    assert client.post("/api/admin-forms/korebank", json={}).status_code == 405
    assert client.get("/api/admin-forms/korebank").get_json() == before


@pytest.mark.parametrize(
    "role,visible", [(None, False), ("m365_user", False), ("admin", True)]
)
def test_admin_forms_menu_matches_server_role_boundary(role, visible):
    class MenuParser(HTMLParser):
        found = False

        def handle_starttag(self, tag, attrs):
            if dict(attrs).get("data-page") == "admin-forms":
                self.found = True

    app = Flask(__name__, template_folder=str(CRM_ROOT / "templates"))
    app.secret_key = "test-only"
    with app.test_request_context():
        if role:
            g._auth_user = {"roles": [role]}
        assert admin_forms.admin_forms_visible() is visible
        rendered = app.jinja_env.get_template("index.html").render(
            admin_forms_visible=admin_forms.admin_forms_visible()
        )
    parser = MenuParser()
    parser.feed(rendered)
    assert parser.found is visible
    assert ("const adminForms" in rendered) is visible


def test_admin_forms_editor_is_draft_only_and_registered():
    source = (CRM_ROOT / "app.py").read_text(encoding="utf-8")
    template = (CRM_ROOT / "templates/admin_forms.html").read_text(encoding="utf-8")
    assert "register_admin_forms(app)" in source
    assert "admin_forms_visible=admin_forms_visible()" in source
    assert "api('/admin-forms/korebank')" in template
    assert "financialExecution:false, submitted:false" in template
    assert "localStorage" not in template
    assert "method:" not in template
    assert 'role="tablist"' in template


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
