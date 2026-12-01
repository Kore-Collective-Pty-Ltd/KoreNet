import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_koretradex_operational_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("rb_koretradex_operational_rollout_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def parameters():
    return {
        "frontendImage": "korenetsacr.azurecr.io/kcm1-trading-frontend@sha256:" + "1" * 64,
        "backendImage": "korenetsacr.azurecr.io/koretradex-platform@sha256:" + "2" * 64,
        "identityClientId": "11111111-1111-4111-8111-111111111111",
        "executionIntentObject": {"action": "operational-rollout"},
    }


def test_parameters_require_fixed_immutable_images_and_identity():
    runbook.validate_parameters(parameters())
    with pytest.raises(runbook.RunbookError, match="frontendImage"):
        runbook.validate_parameters({**parameters(), "frontendImage": "repo:latest"})
    with pytest.raises(runbook.RunbookError, match="backendImage"):
        runbook.validate_parameters({**parameters(), "backendImage": "repo:latest"})
    with pytest.raises(runbook.RunbookError, match="identityClientId"):
        runbook.validate_parameters({**parameters(), "identityClientId": "not-a-guid"})


def test_ingress_routes_auth_before_workbench_and_preserves_other_hosts():
    existing = [
        {
            "host": runbook.HOST,
            "http": {
                "paths": [
                    {
                        "path": "/",
                        "backend": {"service": {"name": "old", "port": {"number": 80}}},
                    }
                ]
            },
        },
        {"host": "other.korenet.cloud", "http": {"paths": []}},
    ]
    result = runbook.desired_ingress_rules(existing)
    assert result[1] == existing[1]
    paths = result[0]["http"]["paths"]
    assert [item["path"] for item in paths] == ["/auth", "/"]
    assert paths[0]["backend"]["service"] == {
        "name": "admin-portal",
        "port": {"number": 8080},
    }
    assert paths[1]["backend"]["service"] == {
        "name": "kcm1-trading-frontend",
        "port": {"number": 80},
    }


def test_backend_template_enforces_auth_persistence_eventbus_and_workload_identity():
    template = {
        "metadata": {"labels": {"app": "koretradex-platform"}},
        "spec": {
            "containers": [
                {"name": "koretradex-platform", "image": "old", "env": []}
            ]
        },
    }
    result = runbook.desired_backend_template(
        template, parameters()["backendImage"], parameters()["identityClientId"]
    )
    assert result["metadata"]["labels"]["azure.workload.identity/use"] == "true"
    assert result["spec"]["serviceAccountName"] == runbook.SERVICE_ACCOUNT
    container = result["spec"]["containers"][0]
    assert container["image"] == parameters()["backendImage"]
    env = {item["name"]: item for item in container["env"]}
    assert env["KORETRADEX_REQUIRE_PERSISTENCE"]["value"] == "true"
    assert env["KORETRADEX_REQUIRE_EVENTBUS"]["value"] == "true"
    assert env["KORENET_JWT_SECRET"]["valueFrom"]["secretKeyRef"]["name"] == "korenet-portal-auth"
    assert env["KORENET_SQL_CONNECTION_STRING"]["valueFrom"]["secretKeyRef"]["name"] == "korenet-secrets"
    assert env["AZURE_CLIENT_ID"]["value"] == parameters()["identityClientId"]


def test_public_verification_requires_operational_durable_protected_surface(monkeypatch):
    responses = {
        f"https://{runbook.HOST}/": (200, "text/html", "<title>KoreTradeX | Trade Operations</title>"),
        f"https://{runbook.HOST}/readyz": (
            200,
            "application/json",
            '{"status":"ready","executionMode":"operator-workflow","persistence":{"backend":"sqlserver","durable":true},"eventBus":{"ready":true}}',
        ),
        f"https://{runbook.HOST}/auth/status": (200, "application/json", "{}"),
        f"https://{runbook.HOST}/api/v1/letters-of-credit": (
            401,
            "application/json",
            '{"error":"AUTH_REQUIRED"}',
        ),
    }
    monkeypatch.setattr(runbook, "fetch", lambda url: responses[url])
    runbook.verify_public()

    responses[f"https://{runbook.HOST}/readyz"] = (
        200,
        "application/json",
        '{"status":"ready","executionMode":"operator-workflow","persistence":{"backend":"memory","durable":false},"eventBus":{"ready":true}}',
    )
    with pytest.raises(runbook.RunbookError, match="persistence"):
        runbook.verify_public()