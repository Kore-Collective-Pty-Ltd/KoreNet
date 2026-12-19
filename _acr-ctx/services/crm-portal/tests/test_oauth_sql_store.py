import sys
import html
import importlib.util
import re
from types import SimpleNamespace
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from oauth_sql_store import PURGE_SQL, PUT_SQL, TAKE_SQL, READY_SQL, SqlOAuthStore


class Database:
    def __init__(self):
        self.rows = {}
        self.calls = []
        self.commits = 0
        self.rollbacks = 0
        self.readiness = (1, 1, 1, 1)

    def connect(self):
        database = self

        class Connection:
            def cursor(self):
                return Cursor()

            def commit(self):
                database.commits += 1

            def rollback(self):
                database.rollbacks += 1

            def close(self):
                pass

        class Cursor:
            row = None

            def execute(self, sql, parameters=()):
                database.calls.append((sql, parameters))
                if sql == READY_SQL:
                    self.row = database.readiness
                elif sql == PUT_SQL:
                    identity = parameters[:3]
                    if identity in database.rows:
                        raise RuntimeError("duplicate")
                    database.rows[identity] = parameters[3]
                elif sql == TAKE_SQL:
                    value = database.rows.pop(tuple(parameters), None)
                    self.row = (value,) if value is not None else None
                else:
                    assert sql == PURGE_SQL

            def fetchone(self):
                return self.row

            def close(self):
                pass

        return Connection()


def test_flow_survives_store_instance_change_and_is_single_use():
    database = Database()
    first = SqlOAuthStore("tenant", "client", database.connect)
    second = SqlOAuthStore("tenant", "client", database.connect)
    state = "fixture-state-long-enough"
    first.put("oauth-flow", state, {"state": state, "code_verifier": "fixture"}, 900)
    assert second.take("oauth-flow", state)["state"] == state
    assert first.take("oauth-flow", state) is None
    assert all(state not in sql for sql, _ in database.calls)
    assert state not in repr(list(database.rows))
    assert "OUTPUT deleted.payload_json" in TAKE_SQL
    assert "expires_at > SYSUTCDATETIME()" in TAKE_SQL


def test_tenant_client_and_kind_are_isolated():
    database = Database()
    first = SqlOAuthStore("tenant", "client", database.connect)
    first.put("login-ticket", "fixture-ticket-long-enough", {"sub": "fixture"}, 120)
    assert SqlOAuthStore("other", "client", database.connect).take("login-ticket", "fixture-ticket-long-enough") is None
    assert first.take("oauth-flow", "fixture-ticket-long-enough") is None
    assert first.take("login-ticket", "fixture-ticket-long-enough") == {"sub": "fixture"}


def test_invalid_keys_and_ttl_fail_before_connecting():
    def unavailable():
        raise AssertionError("must not connect")

    store = SqlOAuthStore("tenant", "client", unavailable)
    with pytest.raises(ValueError):
        store.take("oauth-flow", "short")
    with pytest.raises(ValueError):
        store.put("oauth-flow", "fixture-state-long-enough", {}, 901)


def test_readiness_requires_existing_table_and_all_permissions_without_ddl():
    database = Database()
    store = SqlOAuthStore("tenant", "client", database.connect)
    store.assert_ready()
    for readiness in ((0, None, None, None), (1, 1, 0, 1), (1, 1, 1, 0)):
        database.readiness = readiness
        with pytest.raises(RuntimeError, match="schema or permissions"):
            store.assert_ready()
    assert all(sql == READY_SQL for sql, _ in database.calls)
    assert database.commits == 0


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_m365_callback_cross_replica_without_cookie_uses_sql_and_rejects_replay(monkeypatch, method):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("crm_sql_callback_auth", root / "korenet_auth.py")
    auth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auth)
    for name, value in {"AZURE_TENANT_ID": "fixture-tenant", "M365_CLIENT_ID": "fixture-client",
        "AZURE_CLIENT_ID": "fixture-client", "AzureAd__ClientId": "fixture-client",
        "MicrosoftGraph__ClientId": "fixture-client", "GRAPH_CLIENT_ID": "fixture-client",
        "M365_CLIENT_SECRET": "fixture-m365-secret", "AZURE_CLIENT_SECRET": "other-app-secret",
        "AUTH_SESSION_SECRET": "fixture-shared-session-key"}.items():
        monkeypatch.setenv(name, value)
    database = Database()
    state = "fixture-oauth-state-long-enough"
    exchanges = []

    class Msal:
        def initiate_auth_code_flow(self, **kwargs):
            assert kwargs["redirect_uri"] == "https://crm.korenet.cloud/auth/callback"
            return {"state": state, "code_verifier": "fixture-verifier", "auth_uri": "https://login.microsoftonline.com/fixture"}

        def acquire_token_by_auth_code_flow(self, flow, response):
            assert flow["state"] == response["state"]
            exchanges.append(response["code"])
            return {"id_token_claims": {"oid": "fixture-user", "tid": "fixture-tenant",
                "preferred_username": "fixture@example.invalid", "name": "Fixture"}}

    def build_msal(tenant, client, secret):
        assert (tenant, client, secret) == ("fixture-tenant", "fixture-client", "fixture-m365-secret")
        return Msal()

    monkeypatch.setattr(auth, "_build_msal_app", build_msal)
    clients = []
    for index in range(2):
        app = Flask(f"crm-replica-{index}")
        app.config["KORENET_OAUTH_STORE_FACTORY"] = lambda tenant, client: SqlOAuthStore(tenant, client, database.connect)
        auth.register_auth(app)
        clients.append(app.test_client())
    base = "https://crm.korenet.cloud"
    assert clients[0].get("/auth/login/m365?next=/customers", base_url=base).status_code == 302
    response = {"code": "fixture-authorization-code", "state": state}
    callback = clients[1].post("/auth/callback", data=response, base_url=base) if method == "POST" else clients[1].get(
        "/auth/callback", query_string=response, base_url=base)
    assert callback.status_code == 200
    assert exchanges == ["fixture-authorization-code"]
    assert clients[1].get("/auth/me", base_url=base).get_json()["authenticated"] is False
    link = html.unescape(re.search(r'href="([^"]*/auth/finalize[^\"]*)"', callback.get_data(as_text=True)).group(1))
    ticket = parse_qs(urlparse(link).query)["t"][0]
    finalize = clients[0].get(f"/auth/finalize?t={ticket}&next=https://external.invalid", base_url=base)
    assert finalize.status_code == 302
    assert finalize.headers["Location"] == "/customers"
    assert clients[0].get("/auth/me", base_url=base).get_json()["authenticated"] is True
    replay = clients[1].get("/auth/callback", query_string=response, base_url=base)
    assert replay.status_code == 302
    assert "expired" in replay.headers["Location"]
    assert exchanges == ["fixture-authorization-code"]
    replay_ticket = clients[1].get(f"/auth/finalize?t={ticket}", base_url=base)
    assert replay_ticket.status_code == 302
    assert "expired" in replay_ticket.headers["Location"]


def test_sql_finalize_rejects_ticket_from_another_browser(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("crm_sql_browser_binding_auth", root / "korenet_auth.py")
    auth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auth)
    for name, value in {"AZURE_TENANT_ID": "fixture-tenant", "AZURE_CLIENT_ID": "fixture-client",
        "AZURE_CLIENT_SECRET": "fixture-secret", "AUTH_SESSION_SECRET": "fixture-shared-session-key"}.items():
        monkeypatch.setenv(name, value)
    database = Database()
    captured = []

    def factory(tenant, client):
        store = SqlOAuthStore(tenant, client, database.connect)
        captured.append(store)
        return store

    app = Flask("crm-browser-binding")
    app.config["KORENET_OAUTH_STORE_FACTORY"] = factory
    auth.register_auth(app)
    import hashlib

    ticket = "fixture-stolen-ticket-long-enough"
    captured[0].put("login-ticket", ticket, {"identity": {"sub": "fixture", "roles": ["m365_user"]},
        "next": "/", "browser_binding_sha256": hashlib.sha256(b"original-browser").hexdigest()}, 120)
    other_browser = app.test_client()
    response = other_browser.get(f"/auth/finalize?t={ticket}", base_url="https://crm.korenet.cloud")
    assert response.status_code == 302
    assert "expired" in response.headers["Location"]
    assert other_browser.get("/auth/me", base_url="https://crm.korenet.cloud").get_json()["authenticated"] is False


def test_unrelated_m365_secret_is_not_paired_with_selected_generic_azure_client(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("crm_sql_client_pairing_auth", root / "korenet_auth.py")
    auth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auth)
    for name in ("AZURE_FEDERATED_TOKEN_FILE", "AzureAd__ClientId", "MicrosoftGraph__ClientId", "GRAPH_CLIENT_ID"):
        monkeypatch.delenv(name, raising=False)
    for name, value in {"AZURE_TENANT_ID": "fixture-tenant", "AZURE_CLIENT_ID": "generic-client",
        "AZURE_CLIENT_SECRET": "generic-secret", "M365_CLIENT_ID": "other-client",
        "M365_CLIENT_SECRET": "other-secret", "AUTH_SESSION_SECRET": "fixture-shared-session-key"}.items():
        monkeypatch.setenv(name, value)
    database = Database()

    class Msal:
        def initiate_auth_code_flow(self, **kwargs):
            return {"state": "fixture-state-long-enough", "auth_uri": "https://login.microsoftonline.com/fixture"}

    def build_msal(tenant, client, secret):
        assert (client, secret) == ("generic-client", "generic-secret")
        return Msal()

    monkeypatch.setattr(auth, "_build_msal_app", build_msal)
    app = Flask("crm-client-pairing")
    app.config["KORENET_OAUTH_STORE_FACTORY"] = lambda tenant, client: SqlOAuthStore(tenant, client, database.connect)
    auth.register_auth(app)
    response = app.test_client().get("/auth/login/m365", base_url="https://crm.korenet.cloud")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("https://login.microsoftonline.com/")


def test_missing_sql_readiness_fails_health_and_routes_only_redacted_error(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("crm_sql_readiness_auth", root / "korenet_auth.py")
    auth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auth)
    for name, value in {"AZURE_TENANT_ID": "fixture-tenant", "AZURE_CLIENT_ID": "fixture-client",
        "AZURE_CLIENT_SECRET": "fixture-secret", "AUTH_SESSION_SECRET": "fixture-shared-session-key"}.items():
        monkeypatch.setenv(name, value)
    errors = []

    class Observer:
        def __init__(self, **kwargs):
            self.logger = SimpleNamespace(error=lambda message, **context: errors.append((message, context)))

        def init_app(self, app):
            app.add_url_rule("/health", "fixture-health", lambda: {"status": "healthy"})

    class Unavailable:
        def assert_ready(self):
            raise RuntimeError("private-driver-credential")

    monkeypatch.setitem(sys.modules, "korenet_observability", SimpleNamespace(
        KoreObservability=Observer, CorrelationContext=object))
    app = Flask("crm-sql-readiness")
    app.config["KORENET_OAUTH_STORE_FACTORY"] = lambda tenant, client: Unavailable()
    auth.register_auth(app)
    response = app.test_client().get("/health", base_url="https://crm.korenet.cloud")
    assert response.status_code == 503
    assert response.get_json()["dependencies"]["oauth_sql"] == "unavailable"
    assert len(errors) == 1
    assert errors[0][1]["operation"] == "m365-sql-readiness"
    assert "private-driver-credential" not in repr(errors)