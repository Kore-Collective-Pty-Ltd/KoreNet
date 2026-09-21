from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[1]
    / "Scripts"
    / "rb_executor_graph_authorization_bootstrap_001.py"
)
SPEC = importlib.util.spec_from_file_location("executor_graph_bootstrap", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
WORKFLOW = (
    Path(__file__).parents[1]
    / ".github"
    / "workflows"
    / "executor-graph-authorization-bootstrap.yml"
)


def graph_state():
    return {"assignments": [], "owners": [], "deleted": [], "hidden_reads": 0}


def test_workflow_authenticates_exact_main_fetch_then_removes_credentials():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "persist-credentials: true" in text
    assert "git fetch origin main" in text
    assert 'test "$(git rev-parse origin/main)" = "${SOURCE_SHA}"' in text
    assert "git config --local --unset-all http.https://github.com/.extraheader" in text
    assert text.index("git fetch origin main") < text.index(
        "git config --local --unset-all http.https://github.com/.extraheader"
    )
    assert text.index(
        "git config --local --unset-all http.https://github.com/.extraheader"
    ) < text.index("Azure login (OIDC)")


def test_windows_cli_resolution_prefers_command_shim(monkeypatch):
    monkeypatch.setattr(MODULE.os, "name", "nt")
    monkeypatch.setattr(
        MODULE.shutil,
        "which",
        lambda candidate: "C:/Azure/az.cmd" if candidate == "az.cmd" else None,
    )

    assert MODULE.azure_cli() == "C:/Azure/az.cmd"


def test_graph_token_is_not_sent_to_unapproved_host(monkeypatch):
    monkeypatch.setattr(MODULE, "_GRAPH_TOKEN", "masked-test-token")

    with pytest.raises(MODULE.BootstrapError, match="outside the approved host"):
        MODULE.graph_json("GET", "https://example.test/v1.0/applications")


def test_execution_gate_rejects_wrong_workflow_actor(monkeypatch):
    expected_environment = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": MODULE.EXPECTED_REPOSITORY,
        "GITHUB_ACTOR": "not-approved",
        "RUNNER_NAME": "FX-5",
        "GITHUB_WORKFLOW_REF": MODULE.EXPECTED_WORKFLOW_REF,
        "GITHUB_SHA": "a" * 40,
    }
    for name, value in expected_environment.items():
        monkeypatch.setenv(name, value)

    with pytest.raises(MODULE.BootstrapError, match="workflow identity"):
        MODULE.require_execution_gate(MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)


@pytest.mark.parametrize("runner_name", ["Bryan-4", "FX-4", "FX-5", "FX-12"])
def test_execution_gate_accepts_trusted_runner_pool(monkeypatch, runner_name):
    expected_environment = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": MODULE.EXPECTED_REPOSITORY,
        "GITHUB_ACTOR": MODULE.EXPECTED_ACTOR,
        "RUNNER_NAME": runner_name,
        "GITHUB_WORKFLOW_REF": MODULE.EXPECTED_WORKFLOW_REF,
        "GITHUB_SHA": "a" * 40,
    }
    for name, value in expected_environment.items():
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
    ["Bryan", "Bryan-prod", "Bryan-4-evil", "FX-prod", "FX-4-evil", ""],
)
def test_execution_gate_rejects_untrusted_runner_pool(monkeypatch, runner_name):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_REPOSITORY", MODULE.EXPECTED_REPOSITORY)
    monkeypatch.setenv("GITHUB_ACTOR", MODULE.EXPECTED_ACTOR)
    monkeypatch.setenv("RUNNER_NAME", runner_name)
    monkeypatch.setenv("GITHUB_WORKFLOW_REF", MODULE.EXPECTED_WORKFLOW_REF)

    with pytest.raises(MODULE.BootstrapError, match="workflow identity"):
        MODULE.require_execution_gate(MODULE.EXPECTED_CONFIRMATION, "a" * 40, "b" * 64)


def fake_graph(state, fail_verification=False):
    def call(method, path, body=None):
        if path.startswith(f"servicePrincipals/{MODULE.EXECUTOR_SP_OBJECT_ID}?"):
            return {
                "id": MODULE.EXECUTOR_SP_OBJECT_ID,
                "appId": MODULE.EXECUTOR_CLIENT_ID,
                "servicePrincipalType": "ManagedIdentity",
            }
        if path.startswith(f"applications/{MODULE.PORTAL_APP_OBJECT_ID}?"):
            return {"id": MODULE.PORTAL_APP_OBJECT_ID, "appId": MODULE.PORTAL_APP_ID}
        if path.startswith("servicePrincipals(appId="):
            return {
                "id": "graph-sp",
                "appId": MODULE.GRAPH_APP_ID,
                "appRoles": [
                    {
                        "id": "owned-by-role",
                        "value": MODULE.GRAPH_ROLE_VALUE,
                        "isEnabled": True,
                        "allowedMemberTypes": ["Application"],
                    },
                    {
                        "id": "user-read-all-role",
                        "value": "User.Read.All",
                        "isEnabled": True,
                        "allowedMemberTypes": ["Application"],
                    },
                ],
            }
        if path.endswith("/appRoleAssignments") and method == "GET":
            hidden = state["hidden_reads"] > 0
            state["hidden_reads"] -= int(hidden)
            return {"value": [] if hidden else state["assignments"]}
        if path.endswith("/appRoleAssignments") and method == "POST":
            assignment = {"id": "assignment-1", **body}
            state["assignments"].append(assignment)
            return assignment
        if "/appRoleAssignments/" in path and method == "DELETE":
            state["assignments"].clear()
            state["deleted"].append("assignment")
            return None
        if path.endswith("/owners?$select=id") and method == "GET":
            hidden = state["hidden_reads"] > 0
            state["hidden_reads"] -= int(hidden)
            return {"value": [] if hidden else state["owners"]}
        if path.endswith("/owners/$ref") and method == "POST":
            state["owners"].append({"id": MODULE.EXECUTOR_SP_OBJECT_ID})
            state["hidden_reads"] = 100 if fail_verification else 0
            return None
        if "/owners/" in path and method == "DELETE":
            if not state["owners"]:
                raise MODULE.BootstrapError("Graph DELETE owner failed (404): absent")
            state["owners"].clear()
            state["deleted"].append("owner")
            return None
        if "/ownedObjects/microsoft.graph.application" in path and method == "GET":
            value = (
                [{"id": MODULE.PORTAL_APP_OBJECT_ID, "appId": MODULE.PORTAL_APP_ID}]
                if state["owners"]
                else []
            )
            return {"value": value}
        raise AssertionError((method, path, body))

    return call


def test_dry_run_performs_no_writes(monkeypatch):
    state = graph_state()
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    result = MODULE.execute("11111111-1111-4111-8111-111111111111", True)

    assert result["status"] == "DRY_RUN_VALIDATED"
    assert state == graph_state()


def test_execute_rejects_direct_ungated_invocation(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "graph_json",
        lambda *args, **kwargs: pytest.fail("Graph must not be called before the gate"),
    )

    with pytest.raises(MODULE.BootstrapError, match="confirmation phrase"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", False)


def allow_execution(monkeypatch):
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *args: None)
    monkeypatch.setattr(
        MODULE,
        "require_pnr",
        lambda: {"state": "Armed", "killSwitchArmed": False},
    )
    monkeypatch.setattr(MODULE.time, "sleep", lambda _seconds: None)
    monotonic_values = itertools.count(0, 30)
    monkeypatch.setattr(MODULE.time, "monotonic", lambda: next(monotonic_values))


def test_execute_is_idempotent(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    first = MODULE.execute("11111111-1111-4111-8111-111111111111", False)
    second = MODULE.execute("22222222-2222-4222-8222-222222222222", False)

    assert first["status"] == second["status"] == "VERIFIED"
    assert len(state["assignments"]) == 1
    assert len(state["owners"]) == 1


def test_execute_waits_for_graph_eventual_consistency(monkeypatch):
    state = graph_state()
    state["hidden_reads"] = 2
    allow_execution(monkeypatch)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    result = MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert result["status"] == "VERIFIED"
    assert len(state["assignments"]) == 1
    assert len(state["owners"]) == 1


def test_governed_user_read_all_role_can_coexist(monkeypatch):
    state = graph_state()
    state["assignments"].append(
        {
            "id": "existing-user-read",
            "resourceId": "graph-sp",
            "appRoleId": "user-read-all-role",
        }
    )
    allow_execution(monkeypatch)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    result = MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert result["status"] == "VERIFIED"
    assert {assignment["appRoleId"] for assignment in state["assignments"]} == {
        "user-read-all-role",
        "owned-by-role",
    }
    assert len(state["owners"]) == 1


def test_unknown_graph_role_id_fails_closed(monkeypatch):
    state = graph_state()
    state["assignments"].append(
        {"id": "unknown", "resourceId": "graph-sp", "appRoleId": "unknown-role"}
    )
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    with pytest.raises(MODULE.BootstrapError, match="outside the approved role"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", True)


def test_each_created_authority_requires_fresh_pnr(monkeypatch):
    state = graph_state()
    monkeypatch.setattr(MODULE, "require_execution_gate", lambda *args: None)
    pnr_checks = []
    monkeypatch.setattr(
        MODULE,
        "require_pnr",
        lambda: pnr_checks.append("checked")
        or {"state": "Armed", "killSwitchArmed": False},
    )
    monkeypatch.setattr(MODULE.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state))

    MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert pnr_checks == ["checked", "checked"]


def test_unexpected_graph_role_fails_closed(monkeypatch):
    state = graph_state()
    state["assignments"].append(
        {"id": "unexpected", "resourceId": "graph-sp", "appRoleId": "other-role"}
    )
    graph_call = fake_graph(state)

    def graph_with_other_role(method, path, body=None):
        result = graph_call(method, path, body)
        if path.startswith("servicePrincipals(appId="):
            result["appRoles"].append({"id": "other-role", "value": "Mail.Read"})
        return result

    monkeypatch.setattr(MODULE, "graph_json", graph_with_other_role)

    with pytest.raises(MODULE.BootstrapError, match="outside the approved role"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", True)


def test_verification_failure_rolls_back_created_authority(monkeypatch):
    state = graph_state()
    allow_execution(monkeypatch)
    monkeypatch.setattr(MODULE, "graph_json", fake_graph(state, fail_verification=True))

    with pytest.raises(MODULE.BootstrapError, match="verification failed"):
        MODULE.execute("11111111-1111-4111-8111-111111111111", False)

    assert state["deleted"] == ["owner", "assignment"]
    assert state["assignments"] == []
    assert state["owners"] == []


def test_assignment_delete_404_is_idempotent(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "graph_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            MODULE.BootstrapError("Graph DELETE failed (404): absent")
        ),
    )

    MODULE.remove_assignment("already-absent")


def test_timeout_after_assignment_commit_is_reconciled(monkeypatch):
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
    monotonic_values = iter([0, 121])
    monkeypatch.setattr(MODULE.time, "monotonic", lambda: next(monotonic_values))
    monkeypatch.setattr(MODULE.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(MODULE, "remove_owner", lambda: None)
    monkeypatch.setattr(
        MODULE,
        "current_state",
        lambda *_args: (_ for _ in ()).throw(MODULE.BootstrapError("unavailable")),
    )

    errors = MODULE.reconcile_rollback(
        {"id": "graph-sp", "appRoles": []}, "owned-by-role", None, False
    )

    assert errors == ["final rollback verification failed: unavailable"]
