from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_infrastructure_events_capacity_repair_001.py"
EXECUTOR = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
SPEC = importlib.util.spec_from_file_location(
    "infrastructure_events_capacity_repair", SCRIPT
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def context(monkeypatch, *, execute: bool = False) -> None:
    monkeypatch.setenv("AZURE_SUBSCRIPTION_ID", "00000000-0000-4000-8000-000000000001")
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "11111111-1111-4111-8111-111111111111")
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": runbook.RUNBOOK_ID,
                    "requestedAction": runbook.REQUESTED_ACTION,
                    "movesMoney": False,
                    "setsCustomerVisible": False,
                },
                "execute": execute,
            }
        ),
    )


def topic(max_size=1024, size=1_074_016_168):
    return {
        "name": runbook.TOPIC,
        "status": "Active",
        "sizeInBytes": size,
        "maxSizeInMegabytes": max_size,
    }


def test_fixed_target_is_infrastructure_events_topic():
    assert runbook.RESOURCE_GROUP == "korenetprod"
    assert runbook.NAMESPACE == "korenet-servicebus-premium"
    assert runbook.TOPIC == "korenet-infrastructure-events"
    assert runbook.TARGET_MAX_SIZE_MIB == 5120
    assert not hasattr(runbook, "SUBSCRIPTION_ID")


def test_subscription_is_required_at_runtime(monkeypatch):
    monkeypatch.delenv("AZURE_SUBSCRIPTION_ID", raising=False)

    try:
        runbook.topic_resource_url()
    except runbook.RunbookError as error:
        assert "AZURE_SUBSCRIPTION_ID is required" in str(error)
    else:
        raise AssertionError("Missing subscription configuration was accepted")


def test_dry_run_is_read_only(monkeypatch, capsys):
    context(monkeypatch)
    updates = []
    monkeypatch.setattr(runbook, "get_topic", lambda: topic())
    monkeypatch.setattr(runbook, "update_capacity", updates.append)

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["mode"] == "DRY_RUN"
    assert result["plan"]["targetMaxSizeInMegabytes"] == 5120
    assert result["plan"]["messagesDeleted"] is False
    assert result["plan"]["subscriptionsChanged"] is False
    assert result["plan"]["retentionChanged"] is False
    assert updates == []


def test_execute_expands_and_verifies_without_message_operations(monkeypatch, capsys):
    context(monkeypatch, execute=True)
    records = [topic(), topic(5120)]
    updates = []
    monkeypatch.setattr(runbook, "get_topic", lambda: records.pop(0))
    monkeypatch.setattr(runbook, "update_capacity", updates.append)

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert updates == [5120]
    assert result["changed"] is True
    assert result["topic"]["maxSizeInMegabytes"] == 5120


def test_existing_capacity_is_idempotent(monkeypatch, capsys):
    context(monkeypatch, execute=True)
    updates = []
    monkeypatch.setattr(runbook, "get_topic", lambda: topic(5120))
    monkeypatch.setattr(runbook, "update_capacity", updates.append)

    assert runbook.main() == 0
    assert json.loads(capsys.readouterr().out)["changed"] is False
    assert updates == []


def test_target_override_is_rejected(monkeypatch, capsys):
    context(monkeypatch)
    parameters = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    parameters["topic"] = "other-topic"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    assert runbook.main() == 1
    assert (
        "Unexpected runbook parameters" in json.loads(capsys.readouterr().out)["reason"]
    )


def test_arm_requests_are_fixed_to_infrastructure_events(monkeypatch):
    monkeypatch.setenv("AZURE_SUBSCRIPTION_ID", "00000000-0000-4000-8000-000000000001")
    requests = []

    class Credential:
        def get_token(self, scope):
            assert scope == runbook.ARM_SCOPE
            return type("Token", (), {"token": "test-token"})()

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps({"name": runbook.TOPIC, "properties": {}}).encode()

    monkeypatch.setattr("azure.identity.DefaultAzureCredential", lambda: Credential())
    monkeypatch.setattr(
        runbook.urllib.request,
        "urlopen",
        lambda request, timeout: requests.append((request, timeout)) or Response(),
    )

    runbook.arm_json("PUT", {"properties": {"maxSizeInMegabytes": 5120}})

    request, timeout = requests[0]
    assert request.full_url == runbook.topic_resource_url()
    assert request.method == "PUT"
    assert timeout == 60


def test_executor_registration_and_packaging_use_bootstrap_audit_topic():
    executor = EXECUTOR.read_text(encoding="utf-8")
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    assert runbook.RUNBOOK_ID in executor
    assert "rb_infrastructure_events_capacity_repair_001.py" in executor
    assert "CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)" in executor
    assert "bootstrapAuditTopic: 'quest-decision-log'" in executor
    assert "RUNBOOK_DISABLE_INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR" in executor
    assert "Review fixed-target infrastructure events capacity diagnostics" in executor
    manifest = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_infrastructure_events_capacity_repair_001.py",
        "config/runbooks/RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml",
    ):
        assert f"{asset}|{asset}" in manifest
