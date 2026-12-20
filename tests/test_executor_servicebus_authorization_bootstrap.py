from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Scripts" / "rb_executor_servicebus_authorization_bootstrap_001.py"
SPEC = importlib.util.spec_from_file_location("executor_servicebus_bootstrap", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def fixed_records(existing=False):
    return {
        "account": {
            "tenantId": MODULE.TENANT_ID,
            "id": MODULE.SUBSCRIPTION_ID,
            "user": {"type": "servicePrincipal", "name": MODULE.BOOTSTRAP_CLIENT_ID},
        },
        "principal": {
            "id": MODULE.EXECUTOR_PRINCIPAL_ID,
            "servicePrincipalType": "ManagedIdentity",
        },
        "namespace": {"id": MODULE.SCOPE, "status": "Active"},
        "role": [{"roleName": MODULE.ROLE_NAME}],
        "assignments": (
            [
                {
                    "principalId": MODULE.EXECUTOR_PRINCIPAL_ID,
                    "roleDefinitionId": f"/providers/Microsoft.Authorization/roleDefinitions/{MODULE.ROLE_DEFINITION_ID}",
                    "scope": MODULE.SCOPE,
                }
            ]
            if existing
            else []
        ),
    }


def fake_az(records, calls):
    def invoke(arguments):
        calls.append(arguments)
        command = " ".join(arguments[:3])
        if command == "account show":
            return records["account"]
        if command == "ad sp show":
            return records["principal"]
        if command == "servicebus namespace show":
            return records["namespace"]
        if command == "role definition list":
            return records["role"]
        if command == "role assignment list":
            return records["assignments"]
        if command == "role assignment create":
            records["assignments"] = fixed_records(True)["assignments"]
            return records["assignments"][0]
        if command == "role assignment delete":
            records["assignments"] = []
            return None
        raise AssertionError(arguments)

    return invoke


def test_dry_run_is_read_only(monkeypatch):
    records = fixed_records()
    calls = []
    monkeypatch.setattr(MODULE, "az_json", fake_az(records, calls))

    result = MODULE.execute(True)

    assert result["status"] == "DRY_RUN_VALIDATED"
    assert result["plan"]["scope"] == MODULE.SCOPE
    assert result["plan"]["broaderScopeGranted"] is False
    assert not any("create" in call for call in calls)


def test_execute_creates_one_fixed_assignment(monkeypatch):
    records = fixed_records()
    calls = []
    monkeypatch.setattr(MODULE, "az_json", fake_az(records, calls))
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *_args: None)
    monkeypatch.setattr(
        MODULE, "require_pnr", lambda: {"state": "Armed", "killSwitchArmed": False}
    )

    result = MODULE.execute(False, MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)

    assert result["status"] == "VERIFIED"
    assert result["created"] is True
    create = next(call for call in calls if "create" in call)
    assert MODULE.EXECUTOR_PRINCIPAL_ID in create
    assert MODULE.ROLE_DEFINITION_ID in create
    assert MODULE.SCOPE in create
    assert len(records["assignments"]) == 1


def test_execute_is_idempotent(monkeypatch):
    records = fixed_records(True)
    calls = []
    monkeypatch.setattr(MODULE, "az_json", fake_az(records, calls))
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *_args: None)
    monkeypatch.setattr(
        MODULE, "require_pnr", lambda: {"state": "Armed", "killSwitchArmed": False}
    )

    result = MODULE.execute(False, MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)

    assert result["created"] is False
    assert not any("create" in call for call in calls)


def test_failed_verification_rolls_back_only_created_assignment(monkeypatch):
    records = fixed_records()
    calls = []
    base = fake_az(records, calls)
    reads = 0

    def fail_postcheck(arguments):
        nonlocal reads
        if "list" in arguments and "assignment" in arguments:
            reads += 1
            if reads > 1:
                return []
        return base(arguments)

    monkeypatch.setattr(MODULE, "az_json", fail_postcheck)
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *_args: None)
    monkeypatch.setattr(
        MODULE, "require_pnr", lambda: {"state": "Armed", "killSwitchArmed": False}
    )

    with pytest.raises(MODULE.BootstrapError, match="verification failed"):
        MODULE.execute(False, MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)

    assert any("delete" in call for call in calls)


def test_timeout_after_assignment_commit_is_reconciled(monkeypatch):
    records = fixed_records()
    calls = []
    base = fake_az(records, calls)

    def timeout_after_commit(arguments):
        if "create" in arguments:
            base(arguments)
            raise MODULE.BootstrapError("simulated response timeout")
        return base(arguments)

    monkeypatch.setattr(MODULE, "az_json", timeout_after_commit)
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *_args: None)
    monkeypatch.setattr(
        MODULE, "require_pnr", lambda: {"state": "Armed", "killSwitchArmed": False}
    )

    result = MODULE.execute(False, MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)

    assert result["status"] == "VERIFIED"
    assert result["created"] is True
    assert len(records["assignments"]) == 1


def test_execution_gate_rejects_wrong_context(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_REPOSITORY", MODULE.EXPECTED_REPOSITORY)
    monkeypatch.setenv("GITHUB_ACTOR", "not-approved")
    monkeypatch.setenv("RUNNER_NAME", "FX-4")
    monkeypatch.setenv("GITHUB_WORKFLOW_REF", MODULE.EXPECTED_WORKFLOW_REF)

    with pytest.raises(MODULE.BootstrapError, match="workflow identity"):
        MODULE.require_execution_gate(MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)


def test_assignment_id_is_deterministic_and_scope_is_namespace_only():
    assert MODULE.ASSIGNMENT_ID == "4384098d-85cc-5bff-b14f-d6799aa0ae61"
    assert MODULE.SCOPE.endswith("/namespaces/korenet-servicebus-premium")
    assert "/topics/" not in MODULE.SCOPE


def test_workflow_is_hash_bound_pnr_gated_and_bootstrap_audited():
    workflow = (
        ROOT
        / ".github"
        / "workflows"
        / "executor-servicebus-authorization-bootstrap.yml"
    ).read_text(encoding="utf-8")

    assert "cancel-in-progress: false" in workflow
    assert 'test "${GITHUB_SHA}" = "${SOURCE_SHA}"' in workflow
    assert "git fetch origin main" not in workflow
    assert "sha256sum" in workflow
    assert "PNR_PREFLIGHT_DISABLED: 'false'" in workflow
    assert "RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001" in workflow
    assert "quest-decision-log/messages" in workflow
    assert "korenet-infrastructure-errors/messages" not in workflow
    assert MODULE.BOOTSTRAP_CLIENT_ID in workflow
