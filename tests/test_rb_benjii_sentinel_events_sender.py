from __future__ import annotations

import importlib.util
import json
import sys
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "Scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location(
    "benjii_sender_runbook", SCRIPTS / "rb_benjii_sentinel_events_sender_001.py"
)
runbook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runbook)


@pytest.fixture
def context(monkeypatch):
    correlation_id = str(uuid.uuid4())
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation_id)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {runbook.RUNBOOK_ID}")
    parameters = {"executionIntentObject": {
        "runbookId": runbook.RUNBOOK_ID,
        "requestedAction": runbook.REQUESTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": False,
    }}
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    return correlation_id, parameters


def assignment():
    return {"id": runbook.ASSIGNMENT_SCOPE, "properties": {
        "principalId": runbook.PRINCIPAL_ID,
        "principalType": "ServicePrincipal",
        "roleDefinitionId": runbook.ROLE_ID,
        "scope": runbook.TOPIC_SCOPE,
    }}


def arm_fake(monkeypatch, existing=None, wrong_identity=False, failed_create=False):
    calls = []
    observed = existing

    def request(method, url, api, body=None, **kwargs):
        nonlocal observed
        calls.append((method, url, body))
        if url.endswith(runbook.IDENTITY_SCOPE):
            return {"id": runbook.IDENTITY_SCOPE, "properties": {
                "clientId": runbook.CLIENT_ID,
                "principalId": "wrong" if wrong_identity else runbook.PRINCIPAL_ID,
            }}
        if url.endswith(runbook.TOPIC_SCOPE):
            return {"id": runbook.TOPIC_SCOPE, "properties": {"status": "Active"}}
        assert url == runbook.ARM_BASE + runbook.ASSIGNMENT_SCOPE
        if method == "PUT":
            if failed_create:
                raise runbook.RunbookError("ambiguous ARM failure")
            observed = assignment()
        return observed

    monkeypatch.setattr(runbook, "arm_json", request)
    return calls


def test_context_defaults_to_dry_run(context):
    assert runbook.validate_context() == (context[0], False)


@pytest.mark.parametrize("name,value", [
    ("KORENET_CONFIRMATION_PHRASE", "go ahead"),
    ("KORENET_RUNBOOK_ID", "other"),
    ("KORENET_CORRELATION_ID", "invalid"),
])
def test_rejects_invalid_execution_context(context, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(runbook.RunbookError):
        runbook.validate_context()


@pytest.mark.parametrize("extra", [{"topic": "other"}, {"execute": "true"}])
def test_rejects_scope_override_and_nonboolean_execute(context, monkeypatch, extra):
    parameters = {**context[1], **extra}
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    with pytest.raises(runbook.RunbookError):
        runbook.validate_context()


def test_dry_run_never_writes(context, monkeypatch):
    calls = arm_fake(monkeypatch)
    assert runbook.execute(context[0], False)["mode"] == "DRY_RUN"
    assert all(method == "GET" for method, _, _ in calls)


def test_create_is_exact_topic_sender_only(context, monkeypatch):
    calls = arm_fake(monkeypatch)
    result = runbook.execute(context[0], True)
    writes = [(url, body) for method, url, body in calls if method != "GET"]
    assert len(writes) == 1
    assert writes[0][0] == runbook.ARM_BASE + runbook.ASSIGNMENT_SCOPE
    assert writes[0][1]["properties"]["principalId"] == runbook.PRINCIPAL_ID
    assert writes[0][1]["properties"]["roleDefinitionId"] == runbook.ROLE_ID
    assert result["assignmentVerified"] is True
    assert result["dataPlanePublicationVerified"] is False


def test_existing_assignment_is_preserved(context, monkeypatch):
    calls = arm_fake(monkeypatch, existing=assignment())
    assert runbook.execute(context[0], True)["created"] is False
    assert all(method == "GET" for method, _, _ in calls)


def test_wrong_identity_prevents_mutation(context, monkeypatch):
    calls = arm_fake(monkeypatch, wrong_identity=True)
    with pytest.raises(runbook.RunbookError, match="identity mismatch"):
        runbook.execute(context[0], True)
    assert all(method == "GET" for method, _, _ in calls)


@pytest.mark.parametrize("field,value", [
    ("principalId", "other"), ("scope", "/wrong-scope"),
    ("roleDefinitionId", "owner-role"), ("condition", "unexpected"),
])
def test_conflicting_assignment_prevents_mutation(context, monkeypatch, field, value):
    conflict = assignment()
    conflict["properties"][field] = value
    calls = arm_fake(monkeypatch, existing=conflict)
    with pytest.raises(runbook.RunbookError, match="conflicts"):
        runbook.execute(context[0], True)
    assert all(method == "GET" for method, _, _ in calls)


def test_ambiguous_failure_never_deletes_assignment(context, monkeypatch, capsys):
    parameters = {**context[1], "execute": True}
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    calls = arm_fake(monkeypatch, failed_create=True)
    assert runbook.main() == 1
    assert all(method != "DELETE" for method, _, _ in calls)
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "FAILED"
    assert event["requiresStateReconciliation"] is True
    assert event["correlationId"] == context[0]


def test_executor_registration_and_packaging_contract():
    import yaml

    root = SCRIPTS.parent
    executor = root / "Tools" / "runbook-executor"
    index = (executor / "src" / "index.ts").read_text(encoding="utf-8")
    dockerfile = (executor / "Dockerfile").read_text(encoding="utf-8")
    staging = (SCRIPTS / "deploy" / "stage-runbook-executor-context.ps1").read_text(encoding="utf-8")
    specification = root / "config" / "runbooks" / f"{runbook.RUNBOOK_ID}.yaml"
    contract = yaml.safe_load(specification.read_text(encoding="utf-8"))
    assert contract["runbookId"] == runbook.RUNBOOK_ID
    assert contract["fixedTarget"]["principalId"] == runbook.PRINCIPAL_ID
    assert contract["fixedTarget"]["topic"] == "sentinel-events"
    assert contract["contract"]["dryRunByDefault"] is True
    assert contract["contract"]["approvalEnvelopeRequired"] is True
    assert contract["contract"]["pnrPreflightRequired"] is True
    assert contract["rollback"]["preExistingAssignmentIsNeverDeleted"] is True
    assert index.count("runbookId: BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID") == 2
    assert "runbookId === BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID" in index
    assert "path.join('Scripts', 'rb_benjii_sentinel_events_sender_001.py')" in index
    for artifact in (
        "Scripts/rb_benjii_sentinel_events_sender_001.py",
        f"config/runbooks/{runbook.RUNBOOK_ID}.yaml",
    ):
        assert artifact in dockerfile
        assert artifact in staging
    freeze = (executor / "src" / "changeFreeze.ts").read_text(encoding="utf-8")
    assert runbook.RUNBOOK_ID not in freeze