import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_argo_appset_multicluster_release_001.py"
RBAC = (
    ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-argo-appset-release.yaml"
)
APPSET = ROOT / "deploy" / "korenet-prod" / "gitops" / "argocd-appset-multicluster.yaml"
EXECUTOR = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
BOOTSTRAP = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"

SPEC = importlib.util.spec_from_file_location("argo_release", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def parameters(execute=False, requested_action=None):
    return {
        "targetRevision": runbook.TARGET_REVISION,
        "rollbackRevision": runbook.ROLLBACK_REVISION,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": requested_action or runbook.REQUESTED_ACTION,
        },
    }


def test_release_parameters_are_immutable_and_prune_is_disabled():
    runbook.validate_parameters(parameters())
    patch = yaml.safe_load(runbook.appset_patch(runbook.TARGET_REVISION))
    spec = patch["spec"]["template"]["spec"]
    assert spec["source"]["targetRevision"] == runbook.TARGET_REVISION
    assert spec["syncPolicy"]["automated"]["prune"] is False
    assert spec["ignoreDifferences"][0]["jsonPointers"] == ["/data"]
    assert spec["ignoreDifferences"][1]["name"] == "korenet-akskoreneet-diplomat"


def test_source_appset_targets_validated_sha_without_prune():
    appset = yaml.safe_load(APPSET.read_text(encoding="utf-8"))
    spec = appset["spec"]["template"]["spec"]
    assert spec["source"]["targetRevision"] == runbook.TARGET_REVISION
    assert spec["source"]["targetRevision"] != "main"
    assert spec["syncPolicy"]["automated"]["prune"] is False


def test_release_rbac_is_namespaced_and_service_account_scoped():
    (
        argo_role,
        argo_binding,
        health_role,
        health_binding,
        diplomat_role,
        diplomat_binding,
    ) = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    assert argo_role["metadata"]["namespace"] == "argocd"
    assert argo_role["rules"][0]["resourceNames"] == ["korenet-umbrella-multicluster"]
    assert argo_role["rules"][1]["resourceNames"] == ["korenet-akskoreneet"]
    assert health_role["metadata"]["namespace"] == "korenet"
    assert {
        resource for rule in health_role["rules"] for resource in rule["resources"]
    } >= {
        "deployments",
        "pods",
        "services",
        "ingresses",
        "serviceaccounts",
        "secretproviderclasses",
    }
    assert diplomat_role["metadata"]["namespace"] == "korenet-umbrella"
    assert diplomat_role["rules"][0]["resourceNames"] == [
        "korenet-akskoreneet-aegis",
        "korenet-akskoreneet-diplomat",
        "korenet-akskoreneet-praetor",
        "korenet-akskoreneet-veritas",
    ]
    assert diplomat_role["rules"][0]["verbs"] == ["get"]
    assert diplomat_role["rules"][1]["resourceNames"] == [
        "korenet-akskoreneet-diplomat"
    ]
    assert diplomat_role["rules"][1]["verbs"] == ["patch"]
    for binding in (argo_binding, health_binding, diplomat_binding):
        assert binding["subjects"][0]["name"] == "mcp-runbook-executor-sa"
        assert binding["subjects"][0]["namespace"] == "korenet-copilot"


def test_executor_packages_registers_and_bootstraps_release_runbook():
    executor = EXECUTOR.read_text(encoding="utf-8")
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")

    assert runbook.RUNBOOK_ID in executor
    assert "rb_argo_appset_multicluster_release_001.py" in executor
    assert "rb_argo_appset_multicluster_release_001.py" in dockerfile
    assert "RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml" in dockerfile
    assert "rbac-argo-appset-release.yaml" in bootstrap
    assert (
        "patch applicationsets.argoproj.io/korenet-umbrella-multicluster" in bootstrap
    )
    assert "patch applications.argoproj.io/korenet-akskoreneet" in bootstrap

    dispatch_start = executor.index(
        "} else if (runbookId === ARGO_APPSET_MULTICLUSTER_RELEASE_RUNBOOK_ID)"
    )
    dispatch_end = executor.index("} else if (", dispatch_start + 1)
    dispatch = executor[dispatch_start:dispatch_end]
    assert "await dispatchSimplePythonRunbookAsync(" in dispatch
    assert "const dispatched = dispatchSimplePythonRunbook(" not in dispatch


def test_namespace_health_uses_compact_fields_and_preserves_counts(monkeypatch):
    calls = []
    results = iter(
        [
            SimpleNamespace(
                returncode=0,
                stdout="healthy 2 2\nunavailable 3 2\nstarting 1 <none>\n",
                stderr="",
            ),
            SimpleNamespace(
                returncode=0,
                stdout="ready Running\njob Succeeded\nwaiting Pending\n",
                stderr="",
            ),
        ]
    )

    def run(args):
        calls.append(args)
        return next(results)

    monkeypatch.setattr(runbook, "run", run)

    assert runbook.namespace_health() == {
        "deployments": 3,
        "pods": 3,
        "unavailableDeployments": 2,
        "nonRunningPods": 1,
    }
    assert all("json" not in call for call in calls)
    assert all("--no-headers" in call for call in calls)
    assert "AVAILABLE:.status.availableReplicas" in " ".join(calls[0])
    assert "PHASE:.status.phase" in " ".join(calls[1])


def test_namespace_health_rejects_malformed_compact_output(monkeypatch):
    results = iter(
        [
            SimpleNamespace(returncode=0, stdout="missing-columns\n", stderr=""),
            SimpleNamespace(returncode=0, stdout="ready Running\n", stderr=""),
        ]
    )
    monkeypatch.setattr(runbook, "run", lambda _args: next(results))

    with pytest.raises(RuntimeError, match="deployment output malformed"):
        runbook.namespace_health()


def test_explicit_recovery_repins_reviewed_target_and_verifies(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(
        runbook, "application_set_revision", lambda: runbook.TARGET_REVISION
    )
    monkeypatch.setattr(
        runbook,
        "recovery_cleanup",
        lambda dry_run=False: calls.append(("cleanup", dry_run)) or ["reviewed"],
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh", False))
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_recovery",
        lambda revision, _timeout: calls.append(("wait", revision))
        or {"revision": revision},
    )

    assert (
        runbook.execute(
            parameters(execute=True, requested_action=runbook.RECOVERY_ACTION),
            "corr-recovery",
        )
        == 0
    )
    assert calls == [
        (runbook.ROLLBACK_REVISION, True),
        ("cleanup", True),
        (runbook.ROLLBACK_REVISION, False),
        ("cleanup", False),
        ("refresh", False),
        ("wait", runbook.ROLLBACK_REVISION),
    ]


def test_explicit_recovery_refuses_unreviewed_current_revision(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(runbook, "application_set_revision", lambda: "main")
    monkeypatch.setattr(runbook, "recovery_cleanup", lambda dry_run=False: [])

    with pytest.raises(RuntimeError, match="unreviewed revision main"):
        runbook.execute(
            parameters(execute=True, requested_action=runbook.RECOVERY_ACTION),
            "corr-unreviewed",
        )

    assert calls == [(runbook.ROLLBACK_REVISION, True)]


def test_recovery_cleanup_deletes_only_reviewed_tracking_ids(monkeypatch):
    calls = []

    def run(args):
        calls.append(args)
        if args[1] == "get":
            resource = args[2]
            name = args[3]
            expected = next(
                tracking_id
                for kind, candidate, tracking_id in runbook.RECOVERY_CLEANUP_RESOURCES
                if kind == resource and candidate == name
            )
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    {
                        "metadata": {
                            "annotations": {"argocd.argoproj.io/tracking-id": expected}
                        }
                    }
                ),
                stderr="",
            )
        return SimpleNamespace(returncode=0, stdout="deleted", stderr="")

    monkeypatch.setattr(runbook, "run", run)

    deleted = runbook.recovery_cleanup()

    assert deleted == [
        f"{kind}/{name}" for kind, name, _ in runbook.RECOVERY_CLEANUP_RESOURCES
    ]
    delete_calls = [call for call in calls if call[1] == "delete"]
    assert len(delete_calls) == 5
    assert all("--ignore-not-found" in call for call in delete_calls)


def test_recovery_cleanup_rejects_wrong_tracking_id(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "run",
        lambda _args: SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {
                    "metadata": {
                        "annotations": {"argocd.argoproj.io/tracking-id": "another-app"}
                    }
                }
            ),
            stderr="",
        ),
    )

    with pytest.raises(RuntimeError, match="tracking ID mismatch"):
        runbook.recovery_cleanup()


def test_requested_action_must_be_a_string():
    with pytest.raises(RuntimeError, match="requestedAction must be one of"):
        runbook.validate_parameters(parameters(requested_action={"recover": True}))


def test_reconciliation_contract_is_exact_and_disjoint():
    assert len(runbook.RECONCILE_CLEANUP_RESOURCES) == 17
    assert len(runbook.RECONCILE_RETAINED_RESOURCES) == 4
    cleanup = {(kind, name) for kind, name, _ in runbook.RECONCILE_CLEANUP_RESOURCES}
    retained = {(kind, name) for kind, name, _ in runbook.RECONCILE_RETAINED_RESOURCES}
    assert cleanup.isdisjoint(retained)
    _, _, action = runbook.validate_parameters(
        parameters(requested_action=runbook.RECONCILE_ACTION)
    )
    assert action == runbook.RECONCILE_ACTION


def test_diplomat_repair_adds_service_bus_environment(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "tracked_resource",
        lambda *_args: {"metadata": {"name": "korenet-akskoreneet-diplomat"}},
    )
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args: calls.append(args)
        or SimpleNamespace(returncode=0, stdout="patched", stderr=""),
    )

    runbook.repair_recovery_diplomat(dry_run=True)

    patch = json.loads(calls[0][calls[0].index("--patch") + 1])
    env = patch["spec"]["template"]["spec"]["containers"][0]["env"]
    assert {item["name"] for item in env} == {
        "AZURE_SERVICEBUS_CONNECTION_STRING",
        "MessageBus__ServiceBusConnectionString",
    }
    assert "--dry-run=server" in calls[0]


def test_reconciliation_orders_repair_before_cleanup(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook, "application_set_revision", lambda: runbook.ROLLBACK_REVISION
    )
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append(("patch", revision, dry_run)),
    )
    monkeypatch.setattr(
        runbook,
        "repair_recovery_diplomat",
        lambda dry_run=False: calls.append(("diplomat", dry_run)),
    )
    monkeypatch.setattr(
        runbook,
        "reconciliation_cleanup",
        lambda dry_run=False: calls.append(("cleanup", dry_run)) or ["cleaned"],
    )
    monkeypatch.setattr(
        runbook,
        "retain_reconciled_resources",
        lambda dry_run=False: calls.append(("retain", dry_run)) or ["retained"],
    )
    monkeypatch.setattr(
        runbook,
        "assert_no_reconciliation_consumers",
        lambda: calls.append(("consumers",)),
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh",))
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_deployment",
        lambda *_args: calls.append(("wait-diplomat",)),
    )
    monkeypatch.setattr(
        runbook,
        "assert_reconciliation_replacements",
        lambda: calls.append(("replacements",)),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: {
            "deployments": 1,
            "pods": 1,
            "unavailableDeployments": 0,
            "nonRunningPods": 0,
        },
    )
    monkeypatch.setattr(runbook, "wait_for_public_host", lambda *_args: 200)

    assert (
        runbook.execute(
            parameters(execute=True, requested_action=runbook.RECONCILE_ACTION),
            "corr-reconcile",
        )
        == 0
    )
    assert calls.index(("diplomat", False)) < calls.index(("cleanup", False))
    assert calls.index(("replacements",)) < calls.index(("cleanup", False))
    assert ("retain", False) in calls


def test_unhealthy_baseline_blocks_release_before_mutation(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: {
            "deployments": 522,
            "pods": 949,
            "unavailableDeployments": 1,
            "nonRunningPods": 0,
        },
    )

    with pytest.raises(RuntimeError, match="Pre-release namespace is not healthy"):
        runbook.execute(parameters(execute=True), "corr-unhealthy")

    assert calls == [(runbook.TARGET_REVISION, True)]


def test_failed_release_restores_recovery_pin(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh", False))
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: {
            "deployments": 522,
            "pods": 949,
            "unavailableDeployments": 0,
            "nonRunningPods": 0,
        },
    )

    monkeypatch.setattr(
        runbook,
        "wait_for_release",
        lambda _revision, _timeout: (_ for _ in ()).throw(
            RuntimeError("health gate failed")
        ),
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_recovery",
        lambda revision, _timeout: {"revision": revision},
    )

    with pytest.raises(RuntimeError, match="rollback="):
        runbook.execute(parameters(execute=True), "corr-rollback")

    assert calls == [
        (runbook.TARGET_REVISION, True),
        (runbook.TARGET_REVISION, False),
        ("refresh", False),
        (runbook.ROLLBACK_REVISION, False),
        ("refresh", False),
    ]
