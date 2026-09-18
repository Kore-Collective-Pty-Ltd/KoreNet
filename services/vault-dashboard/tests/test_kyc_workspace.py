import importlib.util
import secrets
import uuid
from pathlib import Path

import pytest
from flask import Flask

MODULE_PATH = Path(__file__).resolve().parents[1] / "kyc_workspace.py"
spec = importlib.util.spec_from_file_location("vault_kyc_workspace_test", MODULE_PATH)
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("KOREVAULTS_KYC_ORIGIN", raising=False)
    app = Flask(__name__)
    app.config.update(TESTING=True, SECRET_KEY=secrets.token_hex(32))
    workspace.register_kyc_workspace(app)
    return app.test_client()


def sign_in(client):
    with client.session_transaction() as state:
        state["user"] = {"sub": "fictional-user", "email": "fictional@example.test"}


@pytest.mark.parametrize("path", ["/kyc", "/api/kyc-workspace"])
def test_workspace_requires_authenticated_session(client, path):
    response = client.get(path)
    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def test_missing_configuration_is_not_ready(client):
    sign_in(client)
    assert client.get("/kyc").status_code == 503
    result = client.get("/api/kyc-workspace").json
    assert result["basePlatform"] == "KoreVaults"
    assert result["state"] == "MISSING_CONFIGURATION"
    assert result["financialVaultMutation"] is False


def test_launch_uses_only_pinned_origin_without_identity_or_return_parameters(client, monkeypatch):
    sign_in(client)
    monkeypatch.setenv("KOREVAULTS_KYC_ORIGIN", "https://kyc.example.test")
    response = client.get("/kyc?next=https://other.example.test&token=fictional-token&vaultId=private")
    assert response.status_code == 303
    assert response.headers["Location"] == "https://kyc.example.test/"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert "fictional-user" not in response.get_data(as_text=True)
    assert "fictional-token" not in response.get_data(as_text=True)
    assert client.get("/api/kyc-workspace").json["state"] == "CONFIGURED_NOT_VERIFIED"


@pytest.mark.parametrize("origin", [
    "http://kyc.example.test", "//kyc.example.test", "https://user:password@kyc.example.test",
    "https://kyc.example.test/path", "https://kyc.example.test?token=test", "https://kyc.example.test#fragment",
    " https://kyc.example.test", "https://kyc.example.test:bad", "https://kyc.example.test:8443",
    "https://kyc.example.test\\@other.example.test", "https://kyc.example.test\n", "https://kyc.example.test%2fother",
])
def test_invalid_configuration_fails_closed(client, monkeypatch, origin):
    sign_in(client)
    monkeypatch.setenv("KOREVAULTS_KYC_ORIGIN", origin)
    assert client.get("/kyc").status_code == 503


def test_dashboard_registers_workspace_and_renders_local_entrypoint():
    text = (MODULE_PATH.parent / "app.py").read_text(encoding="utf-8")
    assert "register_kyc_workspace(app)" in text
    assert 'href="/kyc"' in text


@pytest.mark.parametrize("signed_in", [False, True])
@pytest.mark.parametrize("path", ["/kyc", "/api/kyc-workspace"])
def test_correlation_survives_auth_and_configuration_responses(client, signed_in, path):
    if signed_in:
        sign_in(client)
    correlation = str(uuid.uuid4())
    response = client.get(path, headers={"X-Correlation-ID": correlation})
    assert response.headers["X-Correlation-ID"] == correlation
    assert response.json["correlationId"] == correlation
    assert response.headers["Referrer-Policy"] == "no-referrer"


@pytest.mark.parametrize("value", ["", "not-a-uuid", "a" * 512, "00000000000000000000000000000000", "{00000000-0000-0000-0000-000000000000}"])
def test_malformed_correlation_is_replaced_not_reflected(client, value):
    response = client.get("/api/kyc-workspace", headers={"X-Correlation-ID": value})
    correlation = response.headers["X-Correlation-ID"]
    assert str(uuid.UUID(correlation)) == correlation
    assert correlation != value
    assert response.json["correlationId"] == correlation


def test_launch_preserves_trace_header_without_forwarding_trace_to_destination(client, monkeypatch):
    sign_in(client)
    monkeypatch.setenv("KOREVAULTS_KYC_ORIGIN", "https://kyc.example.test")
    correlation = str(uuid.uuid4()).upper()
    response = client.get("/kyc", headers={"X-Correlation-ID": correlation})
    assert response.headers["X-Correlation-ID"] == correlation
    assert response.headers["Location"] == "https://kyc.example.test/"
    assert correlation not in response.get_data(as_text=True)


def test_global_auth_rejection_before_blueprint_still_gets_private_trace_headers():
    app = Flask(__name__)
    app.config.update(TESTING=True, SECRET_KEY=secrets.token_hex(32))

    @app.before_request
    def reject_before_blueprint():
        return {"code": "global_auth_required"}, 401

    workspace.register_kyc_workspace(app)
    correlation = str(uuid.uuid4())
    response = app.test_client().get("/api/kyc-workspace", headers={"X-Correlation-ID": correlation})
    assert response.status_code == 401
    assert response.json["code"] == "global_auth_required"
    assert response.headers["X-Correlation-ID"] == correlation
    assert response.headers["Cache-Control"] == "no-store"