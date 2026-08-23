from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[1]
    / "Scripts"
    / "rb_executor_graph_user_read_bootstrap_001.py"
)
SPEC = importlib.util.spec_from_file_location("executor_graph_user_read", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize(
    "runner_name", ["Bryan", "Bryan-2", "Bryan-4", "Bryan-12", "FX-4", "FX-6"]
)
def test_execution_gate_accepts_only_approved_runner_pool(monkeypatch, runner_name):
    environment = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": MODULE.EXPECTED_REPOSITORY,
        "GITHUB_ACTOR": MODULE.EXPECTED_ACTOR,
        "RUNNER_NAME": runner_name,
        "GITHUB_WORKFLOW_REF": MODULE.EXPECTED_WORKFLOW_REF,
        "GITHUB_SHA": "a" * 40,
    }
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(MODULE, "current_source_sha", lambda: "a" * 40)
    monkeypatch.setattr(MODULE, "current_script_sha256", lambda: "b" * 64)
    monkeypatch.setattr(
        MODULE,
        "azure_account",
        lambda: {
            "tenantId": MODULE.TENANT_ID,
            "user": {"type": "servicePrincipal", "name": MODULE.BOOTSTRAP_CLIENT_ID},
        },
    )

    MODULE.require_execution_gate(MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)


@pytest.mark.parametrize(
    "runner_name",
    ["FX", "FX-prod", "FX-4-evil", "Bryan-prod", "Bryan-4-evil", "bryan", ""],
)
def test_execution_gate_rejects_other_runners(monkeypatch, runner_name):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_REPOSITORY", MODULE.EXPECTED_REPOSITORY)
    monkeypatch.setenv("GITHUB_ACTOR", MODULE.EXPECTED_ACTOR)
    monkeypatch.setenv("RUNNER_NAME", runner_name)
    monkeypatch.setenv("GITHUB_WORKFLOW_REF", MODULE.EXPECTED_WORKFLOW_REF)

    with pytest.raises(MODULE.BootstrapError, match="workflow identity"):
        MODULE.require_execution_gate(MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)


def graph_state():
    return {"assignments": [], "deleted": [], "hide_reads": 0}


def fake_graph(state, verification_delay_reads=0):
    def call(method, path, body=None):
        if path.startswith(f"servicePrincipals/{MODULE.EXECUTOR_SP_OBJECT_ID}?"):
            return {
                "id": MODULE.EXECUTOR_SP_OBJECT_ID,
                "appId": MODULE.EXECUTOR_CLIENT_ID,
                "servicePrincipalType": "ManagedIdentity",
            }
        if path.startswith("servicePrincipals(appId="):
            return {
                "id": "graph-sp",
                "appId": MODULE.GRAPH_APP_ID,
                "appRoles": [
                    {
                        "id": MODULE.GRAPH_ROLE_ID,
                        "value": MODULE.GRAPH_ROLE_VALUE,
                        "isEnabled": True,
                        "allowedMemberTypes": ["Application"],
                    }
                ],
            }
        if path.endswith("/appRoleAssignments") and method == "GET":
            hidden = state["hide_reads"] > 0
            state["hide_reads"] -= int(hidden)
            return {"value": [] if hidden else state["assignments"]}
        if path.endswith("/appRoleAssignments") and method == "POST":
            assignment = {"id": "assignment-1", **body}
            state["assignments"].append(assignment)
            state["hide_reads"] = verification_delay_reads
            return assignment
        if "/appRoleAssignments/" in path and method == "DELETE":
            state["assignments"].clear()
            state["deleted"].append("assignment")
            return None
        raise AssertionError((method, path, body))

    return call


def allow_execution(monkeypatch):
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *args: None)
    monkeypatch.setattr(
        MODULE,
        "require_pnr",
        lambda: {"state": "Armed", "killSwitchArmed": False},
    )
    monkeypatch.setattr(MODULE.time, "sleep", lambda _seconds: None)
    values = itertools.count(0, 30)
    monkeypatch.setattr(MODULE.time, "monotonic", lambda: next(values))


def test_dry_run_performs_no_writes(monkeypatch):
    state = graph_state()
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    result = MODULE.execute("11111111-1111-4111-8111-111111111111", True)

    assert result["status"] == "DRY_RUN_VALIDATED"
    assert result["graphRole"] == "User.Read.All"
    assert state == graph_state()


def test_execute_rejects_direct_ungated_invocation(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "graph_json",
        lambda *args, **kwargs: pytest.fail("Graph must not be called before the gate"),
    )

    with pytest.raises(MODULE.BootstrapError, match="confirmation phrase"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", False)


def test_execute_is_idempotent(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    first = MODULE.execute("11111111-1111-4111-8111-111111111111", False)
    second = MODULE.execute("22222222-2222-4222-8222-222222222222", False)

    assert first["status"] == second["status"] == "VERIFIED"
    assert len(state["assignments"]) == 1


def test_created_role_requires_pnr(monkeypatch):
    state = graph_state()
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *args: None)
    pnr_checks = []
    monkeypatch.setattr(
        MODULE,
        "require_pnr",
        lambda: pnr_checks.append("checked")
        or {"state": "Armed", "killSwitchArmed": False},
    )
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert pnr_checks == ["checked"]


def test_execute_waits_for_eventual_consistency(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    monkeypatch.setattr(
        MODULE, "graph_json", fake_graph(state, verification_delay_reads=2)
    )

    result = MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert result["status"] == "VERIFIED"
    assert len(state["assignments"]) == 1


def test_wrong_role_id_fails_closed(monkeypatch):
    state = graph_state()
    graph_call = fake_graph(state)

    def graph_with_wrong_role(method, path, body=None):
        result = graph_call(method, path, body)
        if path.startswith("servicePrincipals(appId="):
            result["appRoles"][0]["id"] = "wrong-role"
        return result

    monkeypatch.setattr(MODULE, "graph_json", graph_with_wrong_role)

    with pytest.raises(MODULE.BootstrapError, match="not resolved uniquely"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", True)


def test_verification_failure_rolls_back_created_role(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    monkeypatch.setattr(
        MODULE, "graph_json", fake_graph(state, verification_delay_reads=100)
    )

    with pytest.raises(MODULE.BootstrapError, match="verification failed"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert state["deleted"] == ["assignment"]
    assert state["assignments"] == []


def test_remove_assignment_treats_not_found_as_idempotent(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "graph_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            MODULE.BootstrapError("Graph DELETE failed (404): absent")
        ),
    )

    MODULE.remove_assignment("already-removed")


def test_timeout_after_commit_is_reconciled(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    base_graph = fake_graph(state)

    def timeout_after_commit(method, path, body=None):
        if path.endswith("/appRoleAssignments") and method == "POST":
            base_graph(method, path, body)
            raise MODULE.BootstrapError("simulated response timeout")
        return base_graph(method, path, body)

    monkeypatch.setattr(MODULE, "graph_json", timeout_after_commit)

    with pytest.raises(MODULE.BootstrapError, match="simulated response timeout"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert state["deleted"] == ["assignment"]
    assert state["assignments"] == []


def test_nonconvergent_rollback_is_reported(monkeypatch):
    values = iter([0, 121])
    monkeypatch.setattr(MODULE.time, "monotonic", lambda: next(values))
    monkeypatch.setattr(MODULE.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(
        MODULE,
        "current_assignment",
        lambda *_args: (_ for _ in ()).throw(MODULE.BootstrapError("unavailable")),
    )

    errors = MODULE.reconcile_rollback({"id": "graph-sp"}, MODULE.GRAPH_ROLE_ID, None)

    assert errors == ["final rollback verification failed: unavailable"]
