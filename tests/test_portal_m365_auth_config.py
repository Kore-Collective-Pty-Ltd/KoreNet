from __future__ import annotations

import importlib.util
from pathlib import Path

import jwt
import pytest
import yaml
from flask import Flask

REPO_ROOT = Path(__file__).resolve().parents[1]


_AUTH_MODULES = [
    (
        "crm_portal_auth_config",
        REPO_ROOT / "services" / "crm-portal" / "korenet_auth.py",
    ),
    (
        "ncd_portal_auth_config",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    ),
]
_CLUSTER_SITE_AUTH_MODULES = [
    (
        auth_path.parent.name.replace("-", "_") + "_auth_config",
        auth_path,
    )
    for auth_path in sorted((REPO_ROOT / "services").glob("*/korenet_auth.py"))
    if auth_path.parent.name not in {"crm-portal", "ncd-portal", "shared"}
]


def _workload_env(manifest_path: Path, kind: str, name: str) -> dict[str, str]:
    documents = yaml.safe_load_all(manifest_path.read_text(encoding="utf-8"))
    workload = next(
        document
        for document in documents
        if document
        and document.get("kind") == kind
        and document.get("metadata", {}).get("name") == name
    )
    container = next(
        item
        for item in workload["spec"]["template"]["spec"]["containers"]
        if item["name"] == name
    )
    return {
        item["name"]: item["value"]
        for item in container["env"]
        if "value" in item
    }


def _load_auth_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _clear_auth_env(monkeypatch):
    for env_name in (
        "AUTH_ALLOW_ALL_M365_USERS",
        "AUTH_BYPASS_PATHS",
        "AUTH_REQUIRE_M365_DOMAIN",
        "AUTH_SESSION_SECRET",
        "AUTH_SUPERADMIN_EMAILS",
        "AUTH_SUPERADMIN_EXTRA_EMAILS",
        "AZURE_CLIENT_ID",
        "AZURE_CLIENT_SECRET",
        "AZURE_TENANT_ID",
        "AzureAd__ClientId",
        "AzureAd__ClientSecret",
        "AzureAd__TenantId",
        "CRM_API_KEY",
        "CRM_PAYROLL_SERVICE_KEY",
        "CRM_SERVICE_SECRET",
        "GRAPH_CLIENT_ID",
        "GRAPH_CLIENT_SECRET",
        "GRAPH_TENANT_ID",
        "KORENET_JWT_SECRET",
        "KORENET_SERVICE_KEY",
        "KORENET_SERVICE_SECRET",
        "KORENET_SIGNING_KEY",
        "M365_CLIENT_ID",
        "M365_CLIENT_SECRET",
        "M365_TENANT_ID",
        "MicrosoftGraph__ClientId",
        "MicrosoftGraph__ClientSecret",
        "MicrosoftGraph__TenantId",
        "NCD_SERVICE_API_KEYS",
    ):
        monkeypatch.delenv(env_name, raising=False)


@pytest.mark.parametrize(("module_name", "module_path"), _AUTH_MODULES)
def test_portal_auth_defaults_to_all_m365_users(monkeypatch, module_name, module_path):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AzureAd__TenantId", "tenant-from-azuread")
    monkeypatch.setenv("MicrosoftGraph__ClientId", "client-from-graph")
    monkeypatch.setenv("MicrosoftGraph__ClientSecret", "secret-from-graph")
    monkeypatch.setenv("AUTH_REQUIRE_M365_DOMAIN", "korenet.cloud")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(module_name, module_path)
    app = Flask(module_name)
    module.register_auth(app, service_name="Auth Config Test")

    response = app.test_client().get("/auth/status")

    assert response.status_code == 200
    assert response.get_json() == {
        "service": "Auth Config Test",
        "m365_configured": True,
        "jwt_configured": False,
        "service_key_configured": False,
        "allow_all_m365_users": True,
        "required_domain": None,
        "tenant_id": "tenant-from-azuread",
    }


def test_crm_and_ncd_deployments_require_m365_without_domain_restriction():
    crm_env = _workload_env(
        REPO_ROOT / "services" / "crm-portal" / "k8s.yaml",
        "Deployment",
        "crm-portal",
    )
    ncd_env = _workload_env(
        REPO_ROOT / "services" / "ncd-portal" / "k8s.yaml",
        "StatefulSet",
        "ncd-portal",
    )

    assert crm_env["AUTH_ALLOW_ALL_M365_USERS"] == "true"
    assert ncd_env["AUTH_ALLOW_ALL_M365_USERS"] == "true"
    assert ncd_env["AUTH_BYPASS_PATHS"] == "/api/internal/migration"
    assert "/" not in ncd_env["AUTH_BYPASS_PATHS"].split(",")
    assert "/api" not in ncd_env["AUTH_BYPASS_PATHS"].split(",")


@pytest.mark.parametrize(("module_name", "module_path"), _AUTH_MODULES)
def test_portal_auth_can_still_fail_closed_to_domain_when_explicitly_configured(
    monkeypatch, module_name, module_path
):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("AUTH_ALLOW_ALL_M365_USERS", "false")
    monkeypatch.setenv("AUTH_REQUIRE_M365_DOMAIN", "korenet.cloud")

    module = _load_auth_module(module_name, module_path)
    app = Flask(f"{module_name}_restricted")
    module.register_auth(app, service_name="Auth Config Test")

    response = app.test_client().get("/auth/status")

    assert response.status_code == 200
    data = response.get_json()
    assert data["allow_all_m365_users"] is False
    assert data["required_domain"] == "korenet.cloud"
    assert data["m365_configured"] is True


@pytest.mark.parametrize(("module_name", "module_path"), _AUTH_MODULES)
def test_portal_auth_uses_shared_session_secret_fallback(
    monkeypatch, module_name, module_path
):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("KORENET_SIGNING_KEY", "shared-signing-key")

    module = _load_auth_module(f"{module_name}_session_fallback", module_path)
    app = Flask(f"{module_name}_session_fallback")
    module.register_auth(app, service_name="Auth Config Test")

    response = app.test_client().get("/auth/status")

    assert response.status_code == 200
    assert response.get_json()["m365_configured"] is True


def test_ncd_auth_sanitizes_jwt_next_url(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("KORENET_JWT_SECRET", "jwt-secret")

    module = _load_auth_module(
        "ncd_portal_safe_next",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    )
    app = Flask("ncd_portal_safe_next")
    module.register_auth(app, service_name="NCD Auth Config Test")
    token = jwt.encode(
        {"sub": "user-1", "name": "Test User", "email": "test@korenet.cloud"},
        "jwt-secret",
        algorithm="HS256",
    )

    response = app.test_client().post(
        "/auth/jwt",
        json={"token": token, "next": "https://evil.example/login"},
    )

    assert response.status_code == 200
    assert response.get_json()["redirect"] == "/"


def test_ncd_auth_accepts_crm_service_key_for_internal_callers(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("CRM_PAYROLL_SERVICE_KEY", "shared-service-key")

    module = _load_auth_module(
        "ncd_portal_crm_service_key",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    )
    app = Flask("ncd_portal_crm_service_key")
    module.register_auth(app, service_name="NCD Auth Config Test")

    @app.route("/api/private")
    def private_api():
        return {"ok": True}

    client = app.test_client()

    assert client.get("/api/private").status_code == 401
    response = client.get(
        "/api/private",
        headers={"X-KoreNet-Service-Key": "shared-service-key"},
    )

    assert response.status_code == 200
    assert response.get_json() == {"ok": True}


def test_ncd_m365_claims_grant_bryan_superadmin_roles(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")
    module = _load_auth_module(
        "ncd_portal_bryan_superadmin",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    )
    identity = module._grant_superadmin_roles("bryan@korenet.cloud", [])

    assert {"admin", "superadmin", "portal_admin"}.issubset(identity)


def test_ncd_aad_jwt_grants_bryan_superadmin_roles(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(
        "ncd_portal_bryan_superadmin_aad",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    )

    def mock_validate_aad_jwt(token, tenant_id, client_id):
        return {
            "sub": "user-1",
            "name": "Bryan Maiden",
            "email": "bryan@korenet.cloud",
            "roles": [],
        }

    monkeypatch.setattr(module, "_validate_aad_jwt", mock_validate_aad_jwt)
    app = Flask("ncd_portal_bryan_superadmin_aad")
    module.register_auth(app, service_name="NCD Auth Config Test")

    client = app.test_client()
    response = client.post(
        "/auth/jwt",
        json={"token": "aad-token"},
        headers={"Authorization": "Bearer aad-token"},
    )

    assert response.status_code == 200
    roles = client.get("/auth/me").get_json()["roles"]
    assert {"admin", "superadmin", "portal_admin", "m365_user"}.issubset(roles)


def test_shared_auth_grants_bryan_superadmin_roles_to_cluster_sites(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")

    module = _load_auth_module(
        "shared_portal_bryan_superadmin",
        REPO_ROOT / "services" / "shared" / "korenet_auth.py",
    )
    identity = module._grant_superadmin_roles("bryan@korenet.cloud", [])

    assert {"admin", "superadmin", "portal_admin"}.issubset(identity)


def test_shared_auth_keeps_probe_and_robot_paths_public(monkeypatch):
    _clear_auth_env(monkeypatch)

    module = _load_auth_module(
        "shared_portal_probe_bypass",
        REPO_ROOT / "services" / "shared" / "korenet_auth.py",
    )

    assert {"/health/live", "/health/ready", "/robots.txt"}.issubset(
        module._DEFAULT_BYPASS
    )


def test_crm_benjii_search_assets_are_public_but_query_is_protected(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    auth_module = _load_auth_module(
        "crm_portal_benjii_search_assets",
        REPO_ROOT / "services" / "crm-portal" / "korenet_auth.py",
    )
    ux_module = _load_auth_module(
        "crm_portal_benjii_search_ux",
        REPO_ROOT / "services" / "crm-portal" / "ux_enhancements.py",
    )
    app = Flask("crm_portal_benjii_search_assets")
    auth_module.register_auth(app, service_name="CRM Auth Config Test")
    ux_module.register_ux(
        app,
        service_name="CRM Auth Config Test",
        search_provider=lambda _query, _limit: [],
    )
    client = app.test_client()

    css_response = client.get("/benjii-search/widget.css")
    assert css_response.status_code == 200
    assert css_response.mimetype == "text/css"
    assert css_response.data.strip()
    assert not css_response.data.lstrip().lower().startswith(b"<!doctype html")

    js_response = client.get("/benjii-search/widget.js")
    assert js_response.status_code == 200
    assert js_response.mimetype == "application/javascript"
    assert js_response.data.strip()
    assert not js_response.data.lstrip().lower().startswith(b"<!doctype html")

    query_response = client.get("/benjii-search/api/query")
    assert query_response.status_code == 302
    assert query_response.headers["Location"].startswith(
        "/auth/login?next=/benjii-search/api/query"
    )


def test_patch_all_portals_auth_uses_full_admin_list_and_secret_ref():
    module = _load_auth_module(
        "patch_all_portals_auth_config",
        REPO_ROOT / "_patch_all_portals_auth.py",
    )

    # Owner-set 2026-09-23: admin/superadmin is this list only. Everyone else
    # keeps portal_admin via the M365/domain path.
    expected_admins = {
        "bryan@korenet.cloud",
        "buddyf@korenet.cloud",
        "lara@korenet.cloud",
        "luke@korenet.cloud",
        "guy@korenet.cloud",
        "millicent@korenet.cloud",
        "zaheer@korenet.cloud",
        "brett@korenet.cloud",
        "francis@korenet.cloud",
        "sarah@korenet.cloud",
        "kris@korenet.cloud",
        "michael@korenet.cloud",
        "corne@korenet.cloud",
        "shaun@korenet.cloud",
        "thabiso.mokoena@korenet.cloud",
        "morrisonbank@korenet.cloud",
    }
    configured_admins = set(module.SUPERADMIN_EMAILS.split(","))
    session_secret_env = next(
        env for env in module.AUTH_ENVS if env["name"] == "AUTH_SESSION_SECRET"
    )

    assert expected_admins == configured_admins
    assert "value" not in session_secret_env
    assert session_secret_env["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-portal-auth",
        "key": "AUTH_SESSION_SECRET",
    }
    assert {"AUTH_SESSION_SECRET", "AUTH_SUPERADMIN_EMAILS"}.issubset(
        module.FORCE_REPLACE_ENVS
    )


def test_shared_auth_aad_jwt_grants_bryan_superadmin_roles(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(
        "shared_portal_bryan_superadmin_aad",
        REPO_ROOT / "services" / "shared" / "korenet_auth.py",
    )

    def mock_validate_aad_jwt(token, tenant_id, client_id):
        return {
            "sub": "user-1",
            "name": "Bryan Maiden",
            "email": "bryan@korenet.cloud",
            "roles": [],
        }

    monkeypatch.setattr(module, "_validate_aad_jwt", mock_validate_aad_jwt)
    app = Flask("shared_portal_bryan_superadmin_aad")
    module.register_auth(app, service_name="Shared Auth Config Test")

    client = app.test_client()
    response = client.post(
        "/auth/jwt",
        json={"token": "aad-token"},
        headers={"Authorization": "Bearer aad-token"},
    )

    assert response.status_code == 200
    roles = client.get("/auth/me").get_json()["roles"]
    assert {"admin", "superadmin", "portal_admin", "m365_user"}.issubset(roles)


def test_banking_portal_keeps_legacy_login_routes_public(monkeypatch):
    _clear_auth_env(monkeypatch)
    module = _load_auth_module(
        "banking_portal_login_bypass",
        REPO_ROOT / "services" / "banking-portal" / "korenet_auth.py",
    )

    assert "/login" in module._DEFAULT_BYPASS
    assert "/login/" in module._DEFAULT_BYPASS


@pytest.mark.parametrize(("module_name", "module_path"), _CLUSTER_SITE_AUTH_MODULES)
def test_cluster_site_auth_grants_bryan_superadmin_roles(
    monkeypatch, module_name, module_path
):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")
    module = _load_auth_module(module_name + "_bryan_superadmin", module_path)
    roles = module._grant_superadmin_roles("bryan@korenet.cloud", [])

    assert {"admin", "superadmin", "portal_admin"}.issubset(roles)


@pytest.mark.parametrize(("module_name", "module_path"), _CLUSTER_SITE_AUTH_MODULES)
def test_cluster_site_aad_jwt_grants_bryan_superadmin_roles(
    monkeypatch, module_name, module_path
):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "bryan@korenet.cloud")
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(module_name + "_bryan_superadmin_aad", module_path)

    def mock_validate_aad_jwt(token, tenant_id, client_id):
        return {
            "sub": "user-1",
            "name": "Bryan Maiden",
            "email": "bryan@korenet.cloud",
            "roles": [],
        }

    monkeypatch.setattr(module, "_validate_aad_jwt", mock_validate_aad_jwt)
    app = Flask(module_name + "_bryan_superadmin_aad")
    module.register_auth(app, service_name="Cluster Site Auth Config Test")

    client = app.test_client()
    response = client.post(
        "/auth/jwt",
        json={"token": "aad-token"},
        headers={"Authorization": "Bearer aad-token"},
    )

    assert response.status_code == 200
    roles = client.get("/auth/me").get_json()["roles"]
    assert {"admin", "superadmin", "portal_admin", "m365_user"}.issubset(roles)


def test_crm_korenet_jwt_does_not_escalate_bryan_by_email(monkeypatch):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("KORENET_JWT_SECRET", "jwt-secret")

    module = _load_auth_module(
        "crm_portal_bryan_korenet_jwt_no_escalation",
        REPO_ROOT / "services" / "crm-portal" / "korenet_auth.py",
    )
    app = Flask("crm_portal_bryan_korenet_jwt_no_escalation")
    module.register_auth(app, service_name="CRM Auth Config Test")
    token = jwt.encode(
        {
            "sub": "user-1",
            "name": "Bryan Maiden",
            "email": "bryan@korenet.cloud",
            "roles": [],
        },
        "jwt-secret",
        algorithm="HS256",
    )

    client = app.test_client()
    response = client.post(
        "/auth/jwt",
        json={"token": token},
        headers={"Authorization": "Bearer " + token},
    )

    assert response.status_code == 200
    roles = client.get("/auth/me").get_json()["roles"]
    assert not {"admin", "superadmin", "crm_admin"}.intersection(roles)


@pytest.mark.parametrize(
    "portal", ["shared", "admin-portal", "superadmin-dashboard", "treasury-dashboard"]
)
def test_cross_portal_sso_reuses_browser_session(monkeypatch, portal):
    _clear_auth_env(monkeypatch)
    monkeypatch.setenv("AZURE_TENANT_ID", "test-tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "test-client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")
    module = _load_auth_module(
        "cross_portal_sso_" + portal.replace("-", "_"),
        REPO_ROOT / "services" / portal / "korenet_auth.py",
    )
    app = Flask(portal)
    module.register_auth(app)
    app.add_url_rule("/sso-probe", "sso_probe", lambda: "protected")
    calls = []

    class FakeMsal:
        def initiate_auth_code_flow(self, **kwargs):
            calls.append(kwargs)
            return {
                "state": "test-state",
                "auth_uri": "https://login.microsoftonline.com/test/authorize",
            }

    monkeypatch.setattr(module, "_build_msal_app", lambda *args: FakeMsal())
    if hasattr(module, "_store_oauth_flow"):
        monkeypatch.setattr(module, "_store_oauth_flow", lambda *args: None)
    with app.test_client() as client:
        response = client.get(
            "/sso-probe?view=ledger",
            headers={"Accept": "text/html", "Sec-Fetch-Dest": "document"},
            base_url="https://portal.korenet.cloud",
        )
        assert response.status_code == 302
        assert "/auth/login/m365?" in response.location
        assert "view%3Dledger" in response.location
        response = client.get(
            "/auth/login/m365?next=/sso-probe",
            base_url="https://portal.korenet.cloud",
        )
        assert response.status_code == 302
        assert calls[-1]["prompt"] is None
        response = client.get(
            "/auth/login/m365?switch=1",
            base_url="https://portal.korenet.cloud",
        )
        assert response.status_code == 302
        assert calls[-1]["prompt"] == "select_account"
        response = client.get(
            "/sso-probe",
            headers={"Accept": "application/json"},
            base_url="https://portal.korenet.cloud",
        )
        assert response.status_code == 401
