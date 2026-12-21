from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_deploy_001.py"
SPEC = importlib.util.spec_from_file_location("rb_deploy_001", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)

CORRELATION_ID = "5a716f2b-2bd8-4e4c-9e51-3d195c65d42f"


def valid_parameters(execute: bool) -> dict[str, Any]:
    return {
        "execute": execute,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def configure_environment(monkeypatch: pytest.MonkeyPatch, execute: bool) -> None:
    monkeypatch.setenv("REPO_ROOT", str(REPO))
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.EXPECTED_PHRASE)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters(execute))
    )


class FakeCredential:
    pass


class FakeArmClient:
    def __init__(self, credential: object) -> None:
        assert isinstance(credential, FakeCredential)


class FakeResponse:
    def __init__(self, status_code: int, body: dict[str, Any]) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict[str, Any]:
        return self._body


def configure_successful_preflight(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        RUNBOOK,
        "artifact_bundle_sha256",
        lambda: RUNBOOK.EXPECTED_ARTIFACT_SHA256,
    )
    monkeypatch.setattr(RUNBOOK, "load_deployment_payload", lambda: {"properties": {}})
    monkeypatch.setattr(
        RUNBOOK,
        "verify_origin",
        lambda: {"host": RUNBOOK.ORIGIN_HOST, "healthStatus": 200},
    )
    monkeypatch.setattr(
        RUNBOOK, "DefaultAzureCredential", lambda **kwargs: FakeCredential()
    )
    monkeypatch.setattr(
        RUNBOOK,
        "verify_error_relay",
        lambda credential, correlation_id: {
            "ready": True,
            "topic": RUNBOOK.ERROR_TOPIC,
        },
    )
    monkeypatch.setattr(RUNBOOK, "ArmClient", FakeArmClient)
    monkeypatch.setattr(RUNBOOK, "apim_exists", lambda client: False)
    monkeypatch.setattr(
        RUNBOOK,
        "run_arm_preflight",
        lambda client, payload: [
            {
                "resourceId": RUNBOOK.ALLOWED_RESOURCE_PREFIX,
                "changeType": "Create",
            }
        ],
    )


def test_artifact_bundle_is_bound_to_reviewed_generated_files(monkeypatch) -> None:
    monkeypatch.setenv("REPO_ROOT", str(REPO))

    assert RUNBOOK.artifact_bundle_sha256() == RUNBOOK.EXPECTED_ARTIFACT_SHA256
    payload = RUNBOOK.load_deployment_payload()
    parameters = payload["properties"]["parameters"]
    apim_resource = payload["properties"]["template"]["resources"]["apiManagement"]
    assert parameters["apiManagementName"]["value"] == RUNBOOK.APIM_NAME
    assert parameters["unifiedBackendUrl"]["value"] == (
        f"https://{RUNBOOK.ORIGIN_HOST}"
    )
    assert apim_resource["tags"] == {
        "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
        "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
    }


def test_error_relay_preflight_preserves_correlation_id(monkeypatch) -> None:
    class Token:
        token = "test-token"

    class Credential:
        def get_token(self, audience: str) -> Token:
            assert audience == "api://korenet-fleet/.default"
            return Token()

    class Response:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"ready": True, "topic": RUNBOOK.ERROR_TOPIC}

    captured: dict[str, Any] = {}

    def get(url: str, *, headers: dict[str, str], timeout: int) -> Response:
        captured.update(url=url, headers=headers, timeout=timeout)
        return Response()

    monkeypatch.setenv(
        "KORENET_APIM_ERROR_RELAY_PREFLIGHT_URL",
        "https://mcp-eventbus-relay.korenet.cloud/error-relay/readyz",
    )
    monkeypatch.setattr(RUNBOOK.requests, "get", get)

    result = RUNBOOK.verify_error_relay(Credential(), CORRELATION_ID)

    assert result["ready"] is True
    assert captured["headers"]["X-Correlation-Id"] == CORRELATION_ID
    assert captured["headers"]["Authorization"] == "Bearer test-token"
    assert captured["timeout"] == 20


def test_dry_run_performs_preflight_but_never_deploys(monkeypatch, capsys) -> None:
    configure_environment(monkeypatch, execute=False)
    configure_successful_preflight(monkeypatch)
    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda *args, **kwargs: pytest.fail("dry-run called deploy"),
    )

    assert RUNBOOK.main() == 0

    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "DRY_RUN"
    assert event["whatIfChangeCount"] == 1
    assert event["artifactSha256"] == RUNBOOK.EXPECTED_ARTIFACT_SHA256


def test_execute_deploys_only_after_all_preflights(monkeypatch, capsys) -> None:
    configure_environment(monkeypatch, execute=True)
    configure_successful_preflight(monkeypatch)
    calls: list[str] = []

    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda client, payload: calls.append("deploy")
        or {"properties": {"provisioningState": "Succeeded"}},
    )
    monkeypatch.setattr(
        RUNBOOK,
        "wait_for_apim_ready",
        lambda client: {"properties": {"provisioningState": "Succeeded"}},
    )

    assert RUNBOOK.main() == 0
    assert calls == ["deploy"]
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "COMPLETED"
    assert event["idempotentNoOp"] is False


def test_failed_new_deployment_attempts_bounded_rollback(monkeypatch, capsys) -> None:
    configure_environment(monkeypatch, execute=True)
    configure_successful_preflight(monkeypatch)
    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda client, payload: (_ for _ in ()).throw(RuntimeError("deploy failed")),
    )
    rollback_calls: list[str] = []
    monkeypatch.setattr(
        RUNBOOK,
        "rollback_created_apim",
        lambda client: rollback_calls.append(RUNBOOK.APIM_NAME) or None,
    )

    assert RUNBOOK.main() == 10
    assert rollback_calls == [RUNBOOK.APIM_NAME]
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "FAILED"
    assert "deploy failed" not in json.dumps(event)


def test_execute_verification_failure_does_not_rollback(monkeypatch, capsys) -> None:
    configure_environment(monkeypatch, execute=True)
    configure_successful_preflight(monkeypatch)
    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda client, payload: {"properties": {"provisioningState": "Succeeded"}},
    )
    monkeypatch.setattr(
        RUNBOOK,
        "wait_for_apim_ready",
        lambda client: (_ for _ in ()).throw(
            RuntimeError("APIM provisioning ended with failed")
        ),
    )
    rollback_calls: list[str] = []
    monkeypatch.setattr(
        RUNBOOK,
        "rollback_created_apim",
        lambda client: rollback_calls.append(RUNBOOK.APIM_NAME) or None,
    )

    assert RUNBOOK.main() == 10
    assert rollback_calls == []
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "FAILED"
    assert event["rollbackAttempted"] is False
    assert event["failureType"] == "RuntimeError"
    assert "deploy failed" not in json.dumps(event)


def test_preflight_failure_blocks_before_deploy(monkeypatch, capsys) -> None:
    configure_environment(monkeypatch, execute=True)
    monkeypatch.setattr(
        RUNBOOK,
        "artifact_bundle_sha256",
        lambda: RUNBOOK.EXPECTED_ARTIFACT_SHA256,
    )
    monkeypatch.setattr(RUNBOOK, "load_deployment_payload", lambda: {"properties": {}})
    monkeypatch.setattr(
        RUNBOOK,
        "verify_origin",
        lambda: (_ for _ in ()).throw(RuntimeError("origin unavailable")),
    )
    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda *args, **kwargs: pytest.fail("blocked preflight called deploy"),
    )

    assert RUNBOOK.main() == 9
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "BLOCKED"
    assert "origin unavailable" not in json.dumps(event)


def test_confirmation_and_parameter_contract_fail_closed(monkeypatch) -> None:
    assert RUNBOOK.validate_parameters(valid_parameters(False)) is None
    invalid = valid_parameters(False)
    invalid["extra"] = True
    assert "Only execute" in RUNBOOK.validate_parameters(invalid)

    configure_environment(monkeypatch, execute=False)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "CONFIRM SOMETHING ELSE")
    assert RUNBOOK.main() == 4


def test_what_if_rejects_deletes_and_resources_outside_apim_scope() -> None:
    with pytest.raises(RuntimeError, match="outside APIM scope"):
        RUNBOOK.validate_what_if_changes(
            {
                "properties": {
                    "changes": [
                        {
                            "resourceId": "/subscriptions/x/resourceGroups/y/providers/Microsoft.Storage/storageAccounts/z",
                            "changeType": "Create",
                        }
                    ]
                }
            }
        )


def test_existing_apim_requires_runbook_ownership_tags() -> None:
    class Client:
        def __init__(self, tags: dict[str, str]) -> None:
            self.tags = tags

        def request(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "location": RUNBOOK.APIM_LOCATION,
                    "sku": {"name": RUNBOOK.APIM_SKU},
                    "tags": self.tags,
                    "properties": {"provisioningState": "Succeeded"},
                },
            )

    with pytest.raises(RuntimeError, match="not owned"):
        RUNBOOK.apim_exists(Client({}))
    assert RUNBOOK.apim_exists(
        Client(
            {
                "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
                "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
            }
        )
    )

    class DisplayNameLocationClient(Client):
        def request(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "location": "East US",
                    "sku": {"name": RUNBOOK.APIM_SKU},
                    "tags": {
                        "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
                        "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
                    },
                    "properties": {"provisioningState": "Succeeded"},
                },
            )

    assert RUNBOOK.apim_exists(DisplayNameLocationClient({}))

    class WrongLocationClient(Client):
        def request(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "location": "West US",
                    "sku": {"name": RUNBOOK.APIM_SKU},
                    "tags": {
                        "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
                        "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
                    },
                    "properties": {"provisioningState": "Succeeded"},
                },
            )

    with pytest.raises(RuntimeError, match="location does not match"):
        RUNBOOK.apim_exists(WrongLocationClient({}))

    class NotReadyClient(Client):
        def request(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "location": RUNBOOK.APIM_LOCATION,
                    "sku": {"name": RUNBOOK.APIM_SKU},
                    "tags": {
                        "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
                        "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
                    },
                    "properties": {"provisioningState": "Failed"},
                },
            )

    with pytest.raises(RuntimeError, match="not Succeeded"):
        RUNBOOK.apim_exists(NotReadyClient({}))
    with pytest.raises(RuntimeError, match="deletion"):
        RUNBOOK.validate_what_if_changes(
            {
                "properties": {
                    "changes": [
                        {
                            "resourceId": RUNBOOK.ALLOWED_RESOURCE_PREFIX,
                            "changeType": "Delete",
                        }
                    ]
                }
            }
        )


def apim_body(state: str) -> dict[str, Any]:
    return {
        "location": RUNBOOK.APIM_LOCATION,
        "sku": {"name": RUNBOOK.APIM_SKU},
        "tags": {
            "korenet.runbookId": RUNBOOK.RUNBOOK_ID,
            "korenet.deploymentName": RUNBOOK.DEPLOYMENT_NAME,
        },
        "properties": {"provisioningState": state},
    }


def test_wait_for_apim_ready_polls_through_provisioning(monkeypatch) -> None:
    responses = iter([None, apim_body("Creating"), apim_body("Succeeded")])
    monkeypatch.setattr(RUNBOOK, "apim_resource", lambda client: next(responses))
    monkeypatch.setattr(RUNBOOK, "APIM_READY_POLL_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_TIMEOUT_SECONDS", 30)

    assert RUNBOOK.wait_for_apim_ready(object())["properties"][
        "provisioningState"
    ] == "Succeeded"


def test_wait_for_apim_ready_retries_transient_arm_errors(monkeypatch) -> None:
    calls = iter(
        [
            RuntimeError("ARM GET failed with HTTP 409: transitioning"),
            apim_body("Succeeded"),
        ]
    )

    def flaky(client):
        item = next(calls)
        if isinstance(item, Exception):
            item.status_code = 409
            raise item
        return item

    monkeypatch.setattr(RUNBOOK, "apim_resource", flaky)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_POLL_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_TIMEOUT_SECONDS", 30)

    assert RUNBOOK.wait_for_apim_ready(object())["properties"][
        "provisioningState"
    ] == "Succeeded"


def test_wait_for_apim_ready_fails_fast_on_terminal_state(monkeypatch) -> None:
    monkeypatch.setattr(
        RUNBOOK, "apim_resource", lambda client: apim_body("Failed")
    )
    monkeypatch.setattr(RUNBOOK, "APIM_READY_POLL_INTERVAL_SECONDS", 0)

    with pytest.raises(RuntimeError, match="provisioning ended with failed"):
        RUNBOOK.wait_for_apim_ready(object())


def test_wait_for_apim_ready_times_out_while_absent(monkeypatch) -> None:
    monkeypatch.setattr(RUNBOOK, "apim_resource", lambda client: None)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_POLL_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_TIMEOUT_SECONDS", 0)

    with pytest.raises(RuntimeError, match="did not reach Succeeded"):
        RUNBOOK.wait_for_apim_ready(object())


def test_execute_waits_for_apim_provisioning_without_rollback(
    monkeypatch, capsys
) -> None:
    configure_environment(monkeypatch, execute=True)
    configure_successful_preflight(monkeypatch)
    monkeypatch.setattr(
        RUNBOOK,
        "deploy",
        lambda client, payload: {"properties": {"provisioningState": "Succeeded"}},
    )
    monkeypatch.setattr(RUNBOOK, "APIM_READY_POLL_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(RUNBOOK, "APIM_READY_TIMEOUT_SECONDS", 30)
    responses = iter([None, apim_body("Creating"), apim_body("Succeeded")])
    monkeypatch.setattr(RUNBOOK, "apim_resource", lambda client: next(responses))
    rollback_calls: list[str] = []
    monkeypatch.setattr(
        RUNBOOK,
        "rollback_created_apim",
        lambda client: rollback_calls.append(RUNBOOK.APIM_NAME) or None,
    )

    assert RUNBOOK.main() == 0
    assert rollback_calls == []
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "COMPLETED"
    assert event["apimProvisioningState"] == "Succeeded"


def test_executor_registration_docker_staging_and_spec_are_bound() -> None:
    index = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (REPO / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    dockerignore = (REPO / ".dockerignore").read_text(encoding="utf-8")
    eventbus_deployment = (
        REPO / "deploy" / "k8s" / "mcp-eventbus" / "deployment.yaml"
    ).read_text(encoding="utf-8")
    executor_deployment = (
        REPO / "deploy" / "k8s" / "mcp-runbook-executor" / "deployment.yaml"
    ).read_text(encoding="utf-8")
    bootstrap_workflow = (
        REPO / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"
    ).read_text(encoding="utf-8")
    config = yaml.safe_load(
        (REPO / "config" / "runbooks" / f"{RUNBOOK.RUNBOOK_ID}.yaml").read_text(
            encoding="utf-8"
        )
    )["spec"]

    assert RUNBOOK.RUNBOOK_ID in index
    assert SCRIPT.name in index
    # The executor now stages its verified runtime payload through a curated
    # manifest, not hundreds of direct Dockerfile COPY layers. Ensure the
    # exact runbook and APIM assets remain in that manifest and the runtime.
    manifest = (
        REPO / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    assert f"Scripts/{SCRIPT.name}|Scripts/{SCRIPT.name}" in manifest
    assert (
        "Infrastructure/apim/korenet-api-gateway/generated/main.json"
        "|Infrastructure/apim/korenet-api-gateway/generated/main.json"
    ) in manifest
    assert (
        "Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json"
        "|Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json"
    ) in manifest
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    assert (
        "!Infrastructure/apim/korenet-api-gateway/generated/main.json" in dockerignore
    )
    assert (
        "!Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json"
        in dockerignore
    )
    assert config["registered"] is True
    assert config["executable"] is True
    assert config["dispatcherBound"] is True
    assert config["immutableScope"]["artifactSha256"] == (
        RUNBOOK.EXPECTED_ARTIFACT_SHA256
    )
    assert config["implementation"]["scriptPath"] == "Scripts/rb_deploy_001.py"
    relay_url = "https://mcp-eventbus-relay.korenet.cloud/error-relay/readyz"
    assert "name: ENTRA_JWT_AUDIENCE" in eventbus_deployment
    # Tokens scoped api://korenet-fleet/.default carry aud=<client id>, not the
    # identifier URI — see deploy/k8s/mcp-eventbus/README.md.
    assert 'value: "df2d2a45-9a91-46f1-aafc-278624be936c"' in eventbus_deployment
    assert relay_url in executor_deployment
    assert "name: KORENET_APIM_ERROR_RELAY_AUDIENCE" in executor_deployment
    assert 'value: "api://korenet-fleet/.default"' in executor_deployment
    assert relay_url in bootstrap_workflow
    assert "api://korenet-fleet/.default" in bootstrap_workflow
