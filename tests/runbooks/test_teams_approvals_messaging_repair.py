from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_teams_approvals_messaging_repair_001.py"
SPEC = importlib.util.spec_from_file_location("teams_approvals_messaging_repair", SCRIPT)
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
                    "setsCustomerVisible": True,
                },
                "execute": execute,
            }
        ),
    )


def records(subscription=None):
    return {
        "namespace": {
            "id": "/subscriptions/test/resourceGroups/korenetprod/providers/Microsoft.ServiceBus/namespaces/korenet-servicebus",
            "status": "Active",
        },
        "topic": {"name": runbook.TOPIC, "status": "Active"},
        "roles": [
            {"roleDefinitionName": "Azure Service Bus Data Receiver"},
            {"roleDefinitionName": "Azure Service Bus Data Sender"},
        ],
        "subscription": subscription,
    }


def fake_az(data, calls):
    def invoke(arguments, *, allow_not_found=False):
        calls.append(arguments)
        command = " ".join(arguments[:4])
        if command == "servicebus namespace show --resource-group":
            return data["namespace"]
        if command == "servicebus topic show --resource-group":
            return data["topic"]
        if command == "role assignment list --assignee-object-id":
            return data["roles"]
        if command == "servicebus topic subscription show":
            return data["subscription"]
        if command == "servicebus topic subscription create":
            data["subscription"] = {
                "name": runbook.SUBSCRIPTION,
                "status": "Active",
                "lockDuration": "PT1M",
                "maxDeliveryCount": 10,
            }
            return data["subscription"]
        raise AssertionError(arguments)

    return invoke


def test_dry_run_is_read_only(monkeypatch, capsys):
    context(monkeypatch)
    calls = []
    monkeypatch.setattr(runbook, "az_json", fake_az(records(), calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["mode"] == "DRY_RUN"
    assert result["plan"]["subscriptionExists"] is False
    assert not any("create" in call for call in calls)


def test_execute_creates_and_verifies_fixed_subscription(monkeypatch, capsys):
    context(monkeypatch, execute=True)
    calls = []
    data = records()
    monkeypatch.setattr(runbook, "az_json", fake_az(data, calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["created"] is True
    assert result["subscription"]["name"] == runbook.SUBSCRIPTION
    create = next(call for call in calls if "create" in call)
    assert runbook.RESOURCE_GROUP in create
    assert runbook.NAMESPACE in create
    assert runbook.TOPIC in create
    assert runbook.SUBSCRIPTION in create


def test_execute_is_idempotent_for_existing_subscription(monkeypatch, capsys):
    context(monkeypatch, execute=True)
    calls = []
    data = records(
        {
            "name": runbook.SUBSCRIPTION,
            "status": "Active",
            "lockDuration": "PT1M",
            "maxDeliveryCount": 10,
        }
    )
    monkeypatch.setattr(runbook, "az_json", fake_az(data, calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["created"] is False
    assert not any("create" in call for call in calls)


def test_missing_receiver_role_fails_closed(monkeypatch, capsys):
    context(monkeypatch)
    calls = []
    data = records()
    data["roles"] = [{"roleDefinitionName": "Azure Service Bus Data Sender"}]
    monkeypatch.setattr(runbook, "az_json", fake_az(data, calls))

    assert runbook.main() == 1
    assert "Data Receiver" in json.loads(capsys.readouterr().out)["reason"]


def test_unexpected_target_parameter_is_rejected(monkeypatch, capsys):
    context(monkeypatch)
    parameters = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    parameters["namespace"] = "other-namespace"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    assert runbook.main() == 1
    assert "Unexpected runbook parameters" in json.loads(capsys.readouterr().out)["reason"]


def test_azure_subscription_not_found_is_treated_as_absent(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "run",
        lambda _arguments: runbook.subprocess.CompletedProcess(
            [],
            3,
            "",
            "ERROR: (SubscriptionNotFound) Subscription does not exist",
        ),
    )

    assert runbook.az_json(["servicebus", "topic", "subscription", "show"], allow_not_found=True) is None


def test_post_create_failure_deletes_only_created_subscription(monkeypatch):
    data = records()
    calls = []
    deleted = []
    monkeypatch.setattr(runbook, "az_json", fake_az(data, calls))
    monkeypatch.setattr(runbook, "delete_created_subscription", lambda: deleted.append(True))
    monkeypatch.setattr(
        runbook,
        "verify_subscription",
        lambda _subscription: (_ for _ in ()).throw(runbook.RunbookError("postcheck failed")),
    )

    try:
        runbook.execute("11111111-1111-4111-8111-111111111111", True)
    except runbook.RunbookError as error:
        assert str(error) == "postcheck failed"
    else:
        raise AssertionError("Expected post-create verification failure")

    assert deleted == [True]