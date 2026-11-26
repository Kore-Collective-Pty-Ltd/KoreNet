import importlib.util
import io
import json
import sys
import types
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Scripts" / "rb_koreoracle_repair_001.py"
SPEC = importlib.util.spec_from_file_location("koreoracle_repair", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class Response:
    def __init__(self, payload: bytes):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self.payload


def install_credential(monkeypatch, token="workload-token"):
    calls = []
    configurations = []

    class Credential:
        def __init__(self, **kwargs):
            configurations.append(kwargs)

        def get_token(self, scope):
            calls.append(scope)
            return types.SimpleNamespace(token=token)

    identity = types.ModuleType("azure.identity")
    identity.WorkloadIdentityCredential = Credential
    azure = types.ModuleType("azure")
    azure.identity = identity
    monkeypatch.setitem(sys.modules, "azure", azure)
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setenv(MODULE.GRAPH_CLIENT_ID_ENV, "graph-client-id")
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant-id")
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/tokens/oidc")
    MODULE._graph_credential = None
    return calls, configurations


def test_graph_json_uses_workload_identity_and_encodes_patch(monkeypatch):
    token_calls, configurations = install_credential(monkeypatch)
    captured = []

    def fake_urlopen(request, timeout):
        captured.append((request, timeout))
        return Response(b'{"updated":true}')

    monkeypatch.setattr(MODULE.urllib.request, "urlopen", fake_urlopen)
    result = MODULE.graph_json("PATCH", "applications/app-id", {"appRoles": []})

    request, timeout = captured[0]
    assert result == {"updated": True}
    assert token_calls == ["https://graph.microsoft.com/.default"]
    assert configurations == [
        {
            "tenant_id": "tenant-id",
            "client_id": "graph-client-id",
            "token_file_path": "/tokens/oidc",
        }
    ]
    assert request.full_url == "https://graph.microsoft.com/v1.0/applications/app-id"
    assert request.method == "PATCH"
    assert request.headers["Authorization"] == "Bearer workload-token"
    assert request.headers["Content-type"] == "application/json"
    assert json.loads(request.data) == {"appRoles": []}
    assert timeout == 180


def test_graph_json_reuses_credential_and_handles_empty_response(monkeypatch):
    token_calls, configurations = install_credential(monkeypatch)
    monkeypatch.setattr(
        MODULE.urllib.request,
        "urlopen",
        lambda request, timeout: Response(b""),
    )

    assert MODULE.graph_json("GET", "applications/app-id") is None
    assert MODULE.graph_json("GET", "applications/app-id") is None
    assert token_calls == [MODULE.GRAPH_SCOPE, MODULE.GRAPH_SCOPE]
    assert len(configurations) == 1


def test_graph_json_fails_closed_on_token_error(monkeypatch):
    class Credential:
        def get_token(self, scope):
            raise RuntimeError("token detail")

    identity = types.ModuleType("azure.identity")
    identity.WorkloadIdentityCredential = Credential
    azure = types.ModuleType("azure")
    azure.identity = identity
    monkeypatch.setitem(sys.modules, "azure", azure)
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setenv(MODULE.GRAPH_CLIENT_ID_ENV, "graph-client-id")
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/tokens/oidc")
    MODULE._graph_credential = None

    with pytest.raises(MODULE.RunbookError, match="token acquisition failed"):
        MODULE.graph_json("GET", "applications/app-id")


def test_graph_json_fails_closed_on_http_and_malformed_json(monkeypatch):
    install_credential(monkeypatch)
    monkeypatch.setattr(
        MODULE.urllib.request,
        "urlopen",
        lambda request, timeout: (_ for _ in ()).throw(
            urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)
        ),
    )
    with pytest.raises(MODULE.RunbookError, match="HTTP 403"):
        MODULE.graph_json("GET", "applications/app-id")

    monkeypatch.setattr(
        MODULE.urllib.request,
        "urlopen",
        lambda request, timeout: Response(b"not-json"),
    )
    with pytest.raises(MODULE.RunbookError, match="malformed JSON"):
        MODULE.graph_json("GET", "applications/app-id")


def test_graph_json_surfaces_only_sanitized_error_fields(monkeypatch):
    install_credential(monkeypatch, token="must-not-appear")
    body = json.dumps(
        {
            "error": {
                "code": "Request_BadRequest",
                "message": "Assignment failed\nfor this role",
                "innerError": {"request-id": "must-not-appear"},
            },
            "access_token": "must-not-appear",
        }
    ).encode("utf-8")

    def reject(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url, 400, "Bad Request", {}, io.BytesIO(body)
        )

    monkeypatch.setattr(MODULE.urllib.request, "urlopen", reject)
    with pytest.raises(MODULE.RunbookError) as error:
        MODULE.graph_json("POST", "servicePrincipals/id/appRoleAssignments", {})

    message = str(error.value)
    assert "Request_BadRequest: Assignment failed for this role" in message
    assert "request-id" not in message
    assert "access_token" not in message
    assert "must-not-appear" not in message


def test_graph_json_requires_dedicated_identity_configuration(monkeypatch):
    identity = types.ModuleType("azure.identity")
    identity.WorkloadIdentityCredential = object
    azure = types.ModuleType("azure")
    azure.identity = identity
    monkeypatch.setitem(sys.modules, "azure", azure)
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.delenv(MODULE.GRAPH_CLIENT_ID_ENV, raising=False)
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/tokens/oidc")
    MODULE._graph_credential = None

    with pytest.raises(MODULE.RunbookError, match="Dedicated KoreOracle Graph"):
        MODULE.graph_json("GET", "applications/app-id")


def test_dry_run_reads_entra_but_never_calls_kubernetes(monkeypatch, tmp_path, capsys):
    for relative in MODULE.MANIFEST_PATHS:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(relative.as_posix(), encoding="utf-8")
    parameters = {
        "backendImage": "korenetsacr.azurecr.io/koreoracle@sha256:" + "a" * 64,
        "mcpImage": "korenetsacr.azurecr.io/mcp/koreoracle@sha256:" + "b" * 64,
        "manifestSha256": MODULE.manifest_sha256(tmp_path),
        "executionIntentObject": {
            "runbookId": MODULE.RUNBOOK_ID,
            "movesMoney": False,
        },
        "execute": False,
    }
    monkeypatch.setenv("REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-dry-run")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setattr(MODULE, "read_entra_state", lambda: ([], {}))
    monkeypatch.setattr(
        MODULE,
        "run",
        lambda *args, **kwargs: pytest.fail("dry-run must not call Kubernetes"),
    )

    assert MODULE.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "COMPLETED"
    assert result["mode"] == "DRY_RUN"
    assert result["movesMoney"] is False
