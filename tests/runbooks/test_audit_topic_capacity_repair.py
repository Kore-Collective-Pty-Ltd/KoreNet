from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_audit_topic_capacity_repair_001.py"
SPEC = importlib.util.spec_from_file_location("audit_topic_capacity_repair", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def context(monkeypatch, *, execute: bool = False) -> None:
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


def topic(max_size=1024, size=1_073_751_683):
    return {
        "name": runbook.TOPIC,
        "status": "Active",
        "sizeInBytes": size,
        "maxSizeInMegabytes": max_size,
    }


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
    result = json.loads(capsys.readouterr().out)

    assert result["changed"] is False
    assert updates == []


@pytest.mark.parametrize("execute", [False, True])
@pytest.mark.parametrize("size", [5120 * 1024 * 1024, 5120 * 1024 * 1024 + 558])
def test_full_maximum_cannot_be_reported_as_repaired(
    monkeypatch, capsys, execute, size
):
    context(monkeypatch, execute=execute)
    updates = []
    monkeypatch.setattr(runbook, "get_topic", lambda: topic(5120, size))
    monkeypatch.setattr(runbook, "update_capacity", updates.append)

    assert runbook.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "FAILED"
    assert "no capacity headroom" in result["reason"]
    assert updates == []


@pytest.mark.parametrize("size", [None, -1, True, "100"])
def test_invalid_size_cannot_produce_success(size):
    with pytest.raises(runbook.RunbookError, match="missing or invalid"):
        runbook.verify_topic(topic(5120, size), 5120)


def test_unexpected_target_parameter_is_rejected(monkeypatch, capsys):
    context(monkeypatch)
    parameters = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    parameters["topic"] = "other-topic"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    assert runbook.main() == 1
    assert (
        "Unexpected runbook parameters" in json.loads(capsys.readouterr().out)["reason"]
    )


def test_unexpected_existing_capacity_fails_closed(monkeypatch, capsys):
    context(monkeypatch)
    monkeypatch.setattr(runbook, "get_topic", lambda: topic(2048))

    assert runbook.main() == 1
    assert (
        "Unexpected existing topic max size"
        in json.loads(capsys.readouterr().out)["reason"]
    )


def test_failed_postcheck_does_not_shrink_when_data_exceeds_original(monkeypatch):
    records = [topic(size=1_073_751_683), topic(1024)]
    updates = []
    monkeypatch.setattr(runbook, "get_topic", lambda: records.pop(0))
    monkeypatch.setattr(runbook, "update_capacity", updates.append)

    try:
        runbook.execute("11111111-1111-4111-8111-111111111111", True)
    except runbook.RunbookError:
        pass
    else:
        raise AssertionError("Expected post-update verification failure")

    assert updates == [5120]


def test_arm_requests_are_fixed_to_the_canonical_topic(monkeypatch):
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
    assert request.full_url == runbook.TOPIC_RESOURCE_URL
    assert request.method == "PUT"
    assert timeout == 60


def test_update_capacity_preserves_only_writable_topic_properties(monkeypatch):
    calls = []
    current = {
        "name": runbook.TOPIC,
        "properties": {
            "status": "Active",
            "defaultMessageTimeToLive": "P3D",
            "requiresDuplicateDetection": True,
            "duplicateDetectionHistoryTimeWindow": "PT10M",
            "enableBatchedOperations": True,
            "enablePartitioning": False,
            "supportOrdering": True,
            "sizeInBytes": 1_075_244_088,
            "subscriptionCount": 11,
            "createdAt": "2026-01-01T00:00:00Z",
        },
    }

    def arm_json(method, body=None):
        calls.append((method, body))
        return current if method == "GET" else {}

    monkeypatch.setattr(runbook, "arm_json", arm_json)

    runbook.update_capacity(5120)

    assert calls[0] == ("GET", None)
    assert calls[1] == (
        "PUT",
        {
            "properties": {
                "status": "Active",
                "defaultMessageTimeToLive": "P3D",
                "requiresDuplicateDetection": True,
                "duplicateDetectionHistoryTimeWindow": "PT10M",
                "enableBatchedOperations": True,
                "enablePartitioning": False,
                "supportOrdering": True,
                "maxSizeInMegabytes": 5120,
            }
        },
    )
