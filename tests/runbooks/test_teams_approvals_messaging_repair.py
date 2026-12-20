from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_teams_approvals_messaging_repair_001.py"
SPEC = importlib.util.spec_from_file_location(
    "teams_approvals_messaging_repair", SCRIPT
)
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
            "id": "/subscriptions/test/resourceGroups/korenetprod/providers/Microsoft.ServiceBus/namespaces/korenet-servicebus-premium",
            "properties": {"status": "Active"},
        },
        "topic": {"name": runbook.TOPIC, "status": "Active"},
        "roles": [
            {"roleDefinitionName": "Azure Service Bus Data Receiver"},
            {"roleDefinitionName": "Azure Service Bus Data Sender"},
        ],
        "subscription": subscription,
    }


def resource(name, properties):
    return {"name": name, "properties": properties}


def fake_arm(data, calls):
    def invoke(method, url, api_version, body=None, *, allow_not_found=False):
        calls.append((method, url, api_version, body))
        if url == runbook.NAMESPACE_URL:
            return data["namespace"]
        if url == runbook.TOPIC_URL:
            return resource(runbook.TOPIC, data["topic"])
        if "roleAssignments" in url:
            role_ids = {
                "Azure Service Bus Data Receiver": "4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0",
                "Azure Service Bus Data Sender": "69a216fc-b8fb-44d8-bc22-1f3c2cd27a39",
            }
            return {
                "value": [
                    {
                        "properties": {
                            "principalId": runbook.APPROVALS_PRINCIPAL_OBJECT_ID,
                            "roleDefinitionId": f"/providers/Microsoft.Authorization/roleDefinitions/{role_ids[item['roleDefinitionName']]}",
                        }
                    }
                    for item in data["roles"]
                ]
            }
        if url == runbook.SUBSCRIPTION_URL and method == "GET":
            if data["subscription"] is None and allow_not_found:
                return None
            return resource(runbook.SUBSCRIPTION, data["subscription"])
        if url == runbook.SUBSCRIPTION_URL and method == "PUT":
            data["subscription"] = {
                "name": runbook.SUBSCRIPTION,
                "status": "Active",
                "lockDuration": "PT1M",
                "maxDeliveryCount": 10,
            }
            return resource(runbook.SUBSCRIPTION, data["subscription"])
        if url == runbook.SUBSCRIPTION_URL and method == "DELETE":
            data["subscription"] = None
            return {}
        raise AssertionError((method, url, api_version, body))

    return invoke


def test_dry_run_is_read_only(monkeypatch, capsys):
    context(monkeypatch)
    calls = []
    monkeypatch.setattr(runbook, "arm_json", fake_arm(records(), calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["mode"] == "DRY_RUN"
    assert result["plan"]["subscriptionExists"] is False
    assert not any(call[0] == "PUT" for call in calls)


def test_execute_creates_and_verifies_fixed_subscription(monkeypatch, capsys):
    context(monkeypatch, execute=True)
    calls = []
    data = records()
    monkeypatch.setattr(runbook, "arm_json", fake_arm(data, calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["created"] is True
    assert result["subscription"]["name"] == runbook.SUBSCRIPTION
    create = next(call for call in calls if call[0] == "PUT")
    assert create[1] == runbook.SUBSCRIPTION_URL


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
    monkeypatch.setattr(runbook, "arm_json", fake_arm(data, calls))

    assert runbook.main() == 0
    result = json.loads(capsys.readouterr().out)

    assert result["created"] is False
    assert not any(call[0] == "PUT" for call in calls)


def test_missing_receiver_role_fails_closed(monkeypatch, capsys):
    context(monkeypatch)
    calls = []
    data = records()
    data["roles"] = [{"roleDefinitionName": "Azure Service Bus Data Sender"}]
    monkeypatch.setattr(runbook, "arm_json", fake_arm(data, calls))

    assert runbook.main() == 1
    assert "Data Receiver" in json.loads(capsys.readouterr().out)["reason"]


def test_unexpected_target_parameter_is_rejected(monkeypatch, capsys):
    context(monkeypatch)
    parameters = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    parameters["namespace"] = "other-namespace"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))

    assert runbook.main() == 1
    assert (
        "Unexpected runbook parameters" in json.loads(capsys.readouterr().out)["reason"]
    )


def test_post_create_failure_deletes_only_created_subscription(monkeypatch):
    data = records()
    calls = []
    deleted = []
    monkeypatch.setattr(runbook, "arm_json", fake_arm(data, calls))
    monkeypatch.setattr(
        runbook, "delete_created_subscription", lambda: deleted.append(True)
    )
    monkeypatch.setattr(
        runbook,
        "verify_subscription",
        lambda _subscription: (_ for _ in ()).throw(
            runbook.RunbookError("postcheck failed")
        ),
    )

    try:
        runbook.execute("11111111-1111-4111-8111-111111111111", True)
    except runbook.RunbookError as error:
        assert str(error) == "postcheck failed"
    else:
        raise AssertionError("Expected post-create verification failure")

    assert deleted == [True]


def test_arm_targets_are_fixed_to_canonical_resources():
    assert runbook.NAMESPACE_URL.endswith("/namespaces/korenet-servicebus-premium")
    assert runbook.TOPIC_URL.endswith("/topics/korenet-graph-events")
    assert runbook.SUBSCRIPTION_URL.endswith(
        "/topics/korenet-graph-events/subscriptions/teams-approval-integration"
    )
