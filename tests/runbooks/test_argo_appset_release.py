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
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
BOOTSTRAP = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"

SPEC = importlib.util.spec_from_file_location("argo_release", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)

TARGET_REVISION = "a" * 40
ROLLBACK_REVISION = "b" * 40


def parameters(execute=False, requested_action=None, baseline=None):
    action = requested_action or runbook.REQUESTED_ACTION
    result = {
        "targetRevision": TARGET_REVISION,
        "rollbackRevision": ROLLBACK_REVISION,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": action,
        },
    }
    if action == runbook.REQUESTED_ACTION:
        result["preExistingUnavailableDeployments"] = baseline or []
    return result


def test_release_parameters_are_immutable_and_prune_is_disabled():
    runbook.validate_parameters(parameters())
    patch = yaml.safe_load(runbook.appset_patch(TARGET_REVISION))
    spec = patch["spec"]["template"]["spec"]
    assert spec["source"]["targetRevision"] == TARGET_REVISION
    assert patch["spec"]["generators"][0]["list"]["elements"] == [
        {
            "cluster": "akskoreneet",
            "region": "eastus",
            "class": "m",
            "server": "https://kubernetes.default.svc",
            "clusterOverlay": "akskoreneet-eastus",
        }
    ]
    assert spec["syncPolicy"]["automated"]["prune"] is False
    assert spec["ignoreDifferences"][0]["jsonPointers"] == ["/data"]
    assert spec["ignoreDifferences"][1]["name"] == "korenet-akskoreneet-diplomat"


def test_release_runbook_has_no_compiled_in_target_or_rollback_sha():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "TARGET_REVISION =" not in source
    assert "ROLLBACK_REVISION =" not in source
    assert "rollbackRevision must equal the live ApplicationSet" in source


def test_source_appset_preserves_immutable_prune_disabled_contract():
    appset = yaml.safe_load(APPSET.read_text(encoding="utf-8"))
    spec = appset["spec"]["template"]["spec"]
    assert runbook.IMMUTABLE_REVISION.fullmatch(spec["source"]["targetRevision"])
    assert spec["source"]["targetRevision"] != "main"
    assert appset["spec"]["generators"][0]["list"]["elements"] == [
        {
            "cluster": "akskoreneet",
            "region": "eastus",
            "class": "m",
            "server": "https://kubernetes.default.svc",
            "clusterOverlay": "akskoreneet-eastus",
        }
    ]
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
    payload = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")

    assert runbook.RUNBOOK_ID in executor
    assert "rb_argo_appset_multicluster_release_001.py" in executor
    # The executor image stages runbook assets through the payload manifest.
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_argo_appset_multicluster_release_001.py",
        "config/runbooks/RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml",
    ):
        assert f"{asset}|{asset}" in payload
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
    assert "'preExistingUnavailableDeployments'" in executor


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
        "unavailableDeploymentNames": ["starting", "unavailable"],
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


def test_application_set_health_rejects_declared_destination_errors(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "run",
        lambda _args: SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {
                    "spec": {
                        "template": {"spec": {"source": {"targetRevision": "main"}}}
                    },
                    "status": {
                        "conditions": [
                            {
                                "type": "ErrorOccurred",
                                "status": "True",
                                "reason": "ApplicationValidationError",
                                "message": "destination cluster is not registered",
                            },
                            {"type": "ResourcesUpToDate", "status": "False"},
                        ]
                    },
                }
            ),
            stderr="",
        ),
    )

    with pytest.raises(RuntimeError, match="ApplicationSet is not ready"):
        runbook.require_application_set_ready()


def test_terminate_application_operation_clears_stale_operation(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args: calls.append(args)
        or SimpleNamespace(returncode=0, stdout="patched", stderr=""),
    )
    monkeypatch.setattr(runbook, "application_state", lambda: {})

    runbook.terminate_application_operation()

    assert calls == [
        [
            "kubectl",
            "patch",
            "application",
            runbook.APPLICATION_NAME,
            "-n",
            runbook.APPSET_NAMESPACE,
            "--type=merge",
            "--patch",
            '{"operation":null}',
        ]
    ]


def test_terminate_application_operation_fails_closed(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "run",
        lambda _args: SimpleNamespace(returncode=1, stdout="", stderr="denied"),
    )

    with pytest.raises(RuntimeError, match="operation termination failed"):
        runbook.terminate_application_operation()


def test_known_retired_destination_drift_is_reconcilable(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_set_health",
        lambda: {
            "targetRevision": ROLLBACK_REVISION,
            "destinations": sorted(runbook.KNOWN_RETIRED_DESTINATION_DRIFT),
            "resourcesUpToDate": False,
            "errors": [
                {
                    "reason": "ApplicationValidationError",
                    "message": "unable to find destination server: retired cluster",
                }
            ],
        },
    )

    result = runbook.require_application_set_reconcilable(
        {TARGET_REVISION, ROLLBACK_REVISION}
    )
    assert result["approvedDriftRemediation"] is True


def test_unknown_application_set_drift_is_rejected(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_set_health",
        lambda: {
            "targetRevision": "main",
            "destinations": ["https://unknown.example"],
            "resourcesUpToDate": False,
            "errors": [{"reason": "Unknown", "message": "unexpected drift"}],
        },
    )

    with pytest.raises(RuntimeError, match="drift is not approved"):
        runbook.require_application_set_reconcilable(
            {TARGET_REVISION, ROLLBACK_REVISION}
        )


def test_explicit_recovery_repins_reviewed_target_and_verifies(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(runbook, "application_set_revision", lambda: TARGET_REVISION)
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: {
            "deployments": 2,
            "pods": 2,
            "unavailableDeploymentNames": ["existing"],
            "unavailableDeployments": 1,
            "nonRunningPods": 1,
        },
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh", False))
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_recovery",
        lambda revision, _timeout, names, pods, _mutation: calls.append(
            ("wait", revision, names, pods)
        )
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
        (ROLLBACK_REVISION, True),
        (ROLLBACK_REVISION, False),
        ("refresh", False),
        ("wait", ROLLBACK_REVISION, ["existing"], 1),
    ]


def test_explicit_recovery_refuses_unreviewed_current_revision(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(runbook, "application_set_revision", lambda: "main")

    with pytest.raises(RuntimeError, match="unreviewed revision main"):
        runbook.execute(
            parameters(execute=True, requested_action=runbook.RECOVERY_ACTION),
            "corr-unreviewed",
        )

    assert calls == [(ROLLBACK_REVISION, True)]


def test_explicit_recovery_already_on_rollback_does_not_repatch(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append((revision, dry_run)),
    )
    monkeypatch.setattr(runbook, "application_set_revision", lambda: ROLLBACK_REVISION)
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: {
            "deployments": 2,
            "pods": 2,
            "unavailableDeploymentNames": [],
            "unavailableDeployments": 0,
            "nonRunningPods": 0,
        },
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh", False))
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_recovery",
        lambda revision, _timeout, names, pods, _mutation: calls.append(
            ("wait", revision, names, pods)
        )
        or {"revision": revision},
    )

    assert (
        runbook.execute(
            parameters(execute=True, requested_action=runbook.RECOVERY_ACTION),
            "corr-recovery-already-pinned",
        )
        == 0
    )
    assert calls == [
        (ROLLBACK_REVISION, True),
        ("refresh", False),
        ("wait", ROLLBACK_REVISION, [], 0),
    ]


@pytest.mark.parametrize(
    "baseline, message",
    [
        (["zeta", "alpha"], "sorted and unique"),
        (["alpha", "alpha"], "sorted and unique"),
        (["Invalid_Name"], "invalid deployment name"),
    ],
)
def test_release_baseline_must_be_sorted_unique_kubernetes_names(baseline, message):
    with pytest.raises(RuntimeError, match=message):
        runbook.validate_parameters(parameters(baseline=baseline))


def test_release_baseline_is_conditionally_required():
    candidate = parameters()
    del candidate["preExistingUnavailableDeployments"]
    with pytest.raises(RuntimeError, match="is required for release"):
        runbook.validate_parameters(candidate)


def test_requested_action_must_be_a_string():
    with pytest.raises(RuntimeError, match="requestedAction must be one of"):
        runbook.validate_parameters(parameters(requested_action={"recover": True}))


def test_reconciliation_contract_is_exact_and_disjoint():
    assert len(runbook.RECONCILE_CLEANUP_RESOURCES) == 17
    assert len(runbook.RECONCILE_RETAINED_RESOURCES) == 4
    cleanup = {(kind, name) for kind, name, _ in runbook.RECONCILE_CLEANUP_RESOURCES}
    retained = {(kind, name) for kind, name, _ in runbook.RECONCILE_RETAINED_RESOURCES}
    assert cleanup.isdisjoint(retained)
    _, _, action, baseline, target_revision, rollback_revision = (
        runbook.validate_parameters(
            parameters(requested_action=runbook.RECONCILE_ACTION)
        )
    )
    assert action == runbook.RECONCILE_ACTION
    assert baseline == []
    assert target_revision == TARGET_REVISION
    assert rollback_revision == ROLLBACK_REVISION
    assert runbook.LEGACY_RECONCILIATION_REVISION != ROLLBACK_REVISION


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("targetRevision", "main", "approval-bound immutable SHA"),
        ("rollbackRevision", "not-a-sha", "approval-bound immutable SHA"),
        ("rollbackRevision", TARGET_REVISION, "must differ"),
    ],
)
def test_revision_parameters_fail_closed(field, value, message):
    candidate = parameters()
    candidate[field] = value
    with pytest.raises(RuntimeError, match=message):
        runbook.validate_parameters(candidate)


@pytest.mark.parametrize(
    "target_revision,rollback_revision",
    [
        (
            "0123456789abcdef0123456789abcdef01234567",
            "89abcdef0123456789abcdef0123456789abcdef",
        ),
        ("f" * 40, "0" * 40),
    ],
)
def test_arbitrary_lowercase_immutable_revision_pairs_are_accepted(
    target_revision, rollback_revision
):
    candidate = parameters()
    candidate["targetRevision"] = target_revision
    candidate["rollbackRevision"] = rollback_revision

    *_, validated_target, validated_rollback = runbook.validate_parameters(candidate)

    assert validated_target == target_revision
    assert validated_rollback == rollback_revision


@pytest.mark.parametrize(
    "field,value",
    [
        ("targetRevision", "A" * 40),
        ("targetRevision", "a" * 39),
        ("targetRevision", "a" * 41),
        ("rollbackRevision", "g" * 40),
    ],
)
def test_revision_parameters_reject_noncanonical_sha_values(field, value):
    candidate = parameters()
    candidate[field] = value

    with pytest.raises(RuntimeError, match="approval-bound immutable SHA"):
        runbook.validate_parameters(candidate)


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
        runbook,
        "application_set_revision",
        lambda: runbook.LEGACY_RECONCILIATION_REVISION,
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
            "unavailableDeploymentNames": [],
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


def test_unapproved_baseline_drift_blocks_release_before_mutation(monkeypatch):
    calls = []
    monkeypatch.setattr(runbook, "application_set_revision", lambda: ROLLBACK_REVISION)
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
            "unavailableDeploymentNames": ["existing-a", "existing-b"],
            "unavailableDeployments": 2,
            "nonRunningPods": 0,
        },
    )
    monkeypatch.setattr(
        runbook,
        "require_application_set_reconcilable",
        lambda _allowed: {"resourcesUpToDate": True, "errors": []},
    )
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError, match="did not stabilize"):
        runbook.execute(parameters(execute=True, baseline=["existing-a"]), "corr-drift")

    assert calls == [(TARGET_REVISION, True)]


def test_release_refuses_rollback_revision_that_is_not_live(monkeypatch):
    monkeypatch.setattr(runbook, "application_set_revision", lambda: "c" * 40)

    with pytest.raises(RuntimeError, match="must equal the live ApplicationSet"):
        runbook.execute(parameters(), "corr-wrong-rollback")


def test_successful_release_terminates_active_operation_before_target_patch(
    monkeypatch,
):
    calls = []
    monkeypatch.setattr(runbook, "application_set_revision", lambda: ROLLBACK_REVISION)
    monkeypatch.setattr(
        runbook,
        "patch_revision",
        lambda revision, dry_run=False: calls.append(("patch", revision, dry_run)),
    )
    monkeypatch.setattr(
        runbook,
        "require_application_set_reconcilable",
        lambda allowed: calls.append(("reconcilable", allowed)) or {"ready": True},
    )
    monkeypatch.setattr(
        runbook,
        "stable_release_baseline",
        lambda approved: calls.append(("baseline", approved))
        or {
            "unavailableDeploymentNames": approved,
            "unavailableDeployments": len(approved),
            "nonRunningPods": 0,
        },
    )
    monkeypatch.setattr(
        runbook,
        "terminate_application_operation",
        lambda: calls.append(("terminate",)),
    )
    monkeypatch.setattr(
        runbook, "refresh_application", lambda: calls.append(("refresh",))
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_release",
        lambda revision, _timeout, names, pods, _mutation: calls.append(
            ("wait", revision, names, pods)
        )
        or {"revision": revision},
    )
    monkeypatch.setattr(
        runbook,
        "require_application_set_ready",
        lambda: calls.append(("ready",)) or {"ready": True},
    )

    assert runbook.execute(parameters(execute=True), "corr-success") == 0
    assert calls == [
        ("patch", TARGET_REVISION, True),
        ("reconcilable", {TARGET_REVISION, ROLLBACK_REVISION}),
        ("baseline", []),
        ("terminate",),
        ("patch", TARGET_REVISION, False),
        ("refresh",),
        ("wait", TARGET_REVISION, [], 0),
        ("ready",),
    ]


def application_state(revision, phase, health="Progressing", degraded=0):
    return {
        "spec": {"source": {"targetRevision": revision}},
        "status": {
            "sync": {"revision": revision},
            "health": {"status": health},
            "operationState": {"phase": phase},
            "resources": [{"health": {"status": "Degraded"}} for _ in range(degraded)],
        },
    }


def health(names, non_running=0):
    return {
        "deployments": 522,
        "pods": 949,
        "unavailableDeploymentNames": names,
        "unavailableDeployments": len(names),
        "nonRunningPods": non_running,
    }


def test_stable_baseline_tolerates_one_transient_extra_name(monkeypatch):
    states = iter(
        [
            health(["existing-a", "transient"]),
            health(["existing-a"]),
            health(["existing-a"]),
            health(["existing-a"]),
        ]
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    result = runbook.stable_release_baseline(["existing-a"])

    assert result["unavailableDeploymentNames"] == ["existing-a"]


def test_stable_baseline_accepts_recoveries_within_approved_names(monkeypatch):
    states = iter(
        [
            health(["existing-a", "existing-b"]),
            health(["existing-a"]),
            health(["existing-b"]),
        ]
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    result = runbook.stable_release_baseline(["existing-a", "existing-b"])

    assert result["unavailableDeploymentNames"] == ["existing-b"]


def test_stable_baseline_rejects_flapping_names(monkeypatch):
    states = iter(
        [
            health(["existing-a"]),
            health(["existing-a", "transient"]),
            health(["existing-a"]),
            health(["existing-a", "transient"]),
            health(["existing-a"]),
        ]
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError, match="did not stabilize"):
        runbook.stable_release_baseline(["existing-a"])


def test_stable_baseline_ignores_namespace_wide_non_running_pod_churn(monkeypatch):
    states = iter(
        [
            health(["existing-a"], 0),
            health(["existing-a"], 1),
            health(["existing-a"], 0),
            health(["existing-a"], 1),
            health(["existing-a"], 0),
        ]
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    result = runbook.stable_release_baseline(["existing-a"])

    assert result["unavailableDeploymentNames"] == ["existing-a"]


def test_release_accepts_approved_baseline_after_successful_sync(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: application_state(TARGET_REVISION, "Succeeded", "Degraded", 3),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: health(["existing-a", "existing-b"], 2),
    )

    result = runbook.wait_for_release(
        TARGET_REVISION,
        300,
        ["existing-a", "existing-b"],
        2,
        "2020-01-01T00:00:00+00:00",
    )

    assert result["unavailableDeploymentNames"] == ["existing-a", "existing-b"]
    assert result["nonRunningPods"] == 2


def test_release_accepts_improvement_within_approved_baseline(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: application_state(TARGET_REVISION, "Succeeded", "Degraded", 1),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: health(["existing-a"], 1),
    )

    result = runbook.wait_for_release(
        TARGET_REVISION,
        300,
        ["existing-a", "existing-b"],
        2,
        "2020-01-01T00:00:00+00:00",
    )

    assert result["unavailableDeploymentNames"] == ["existing-a"]
    assert result["nonRunningPods"] == 1


def test_release_tolerates_transient_new_unavailable_deployment(monkeypatch):
    states = iter(
        [
            application_state(ROLLBACK_REVISION, "Running"),
            application_state(TARGET_REVISION, "Succeeded"),
        ]
    )
    health_states = iter([health(["existing-a", "transient"]), health(["existing-a"])])
    monkeypatch.setattr(runbook, "application_state", lambda: next(states))
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(health_states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    result = runbook.wait_for_release(
        TARGET_REVISION, 300, ["existing-a"], 0, "2020-01-01T00:00:00+00:00"
    )

    assert result["unavailableDeploymentNames"] == ["existing-a"]


def test_release_rejects_persistent_new_unavailable_deployment(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: application_state(TARGET_REVISION, "Running"),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: health(["existing-a", "new-failure"]),
    )
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)
    with pytest.raises(RuntimeError, match="persistent unavailable deployments"):
        runbook.wait_for_release(
            TARGET_REVISION, 300, ["existing-a"], 0, "2020-01-01T00:00:00+00:00"
        )


def test_release_ignores_namespace_wide_non_running_pod_regression(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: application_state(TARGET_REVISION, "Succeeded"),
    )
    monkeypatch.setattr(
        runbook,
        "namespace_health",
        lambda: health(["existing-a"], 2),
    )
    result = runbook.wait_for_release(
        TARGET_REVISION, 300, ["existing-a"], 1, "2020-01-01T00:00:00+00:00"
    )

    assert result["nonRunningPods"] == 2


def test_release_allows_recovery_to_return_within_approved_baseline(monkeypatch):
    health_states = iter([health(["existing-a"]), health(["existing-a", "existing-b"])])
    states = iter(
        [
            application_state(ROLLBACK_REVISION, "Running"),
            application_state(TARGET_REVISION, "Succeeded"),
        ]
    )
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: next(states),
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: next(health_states))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    result = runbook.wait_for_release(
        TARGET_REVISION,
        300,
        ["existing-a", "existing-b"],
        0,
        "2020-01-01T00:00:00+00:00",
    )

    assert result["unavailableDeploymentNames"] == ["existing-a", "existing-b"]


def test_rollback_verification_accepts_only_approved_baseline(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: {
            "spec": {"source": {"targetRevision": ROLLBACK_REVISION}},
            **application_state(ROLLBACK_REVISION, "Succeeded"),
        },
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: health(["existing-a"], 1))
    result = runbook.wait_for_recovery(
        ROLLBACK_REVISION,
        300,
        ["existing-a", "existing-b"],
        1,
    )
    assert result["unavailableDeploymentNames"] == ["existing-a"]


def test_rollback_rejects_degraded_non_deployment_resources(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "application_state",
        lambda: {
            "spec": {"source": {"targetRevision": ROLLBACK_REVISION}},
            "status": {
                "sync": {"revision": ROLLBACK_REVISION},
                "operationState": {"phase": "Succeeded"},
                "resources": [
                    {
                        "namespace": runbook.WORKLOAD_NAMESPACE,
                        "kind": "Service",
                        "health": {"status": "Degraded"},
                    }
                ],
            },
        },
    )
    monkeypatch.setattr(runbook, "namespace_health", lambda: health(["existing-a"], 1))
    monotonic = iter([0, 0, 301])
    monkeypatch.setattr(runbook.time, "monotonic", lambda: next(monotonic))
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError, match="Recovery health gate timed out"):
        runbook.wait_for_recovery(
            ROLLBACK_REVISION,
            300,
            ["existing-a", "existing-b"],
            1,
        )


def test_failed_release_restores_recovery_pin(monkeypatch):
    calls = []
    monkeypatch.setattr(runbook, "application_set_revision", lambda: ROLLBACK_REVISION)
    monkeypatch.setattr(runbook, "terminate_application_operation", lambda: None)
    monkeypatch.setattr(
        runbook,
        "terminate_application_operation",
        lambda: calls.append(("terminate", False)),
    )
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
            "unavailableDeploymentNames": ["existing"],
            "unavailableDeployments": 1,
            "nonRunningPods": 0,
        },
    )

    monkeypatch.setattr(
        runbook,
        "wait_for_release",
        lambda _revision, _timeout, _names, _pods, _mutation: (_ for _ in ()).throw(
            RuntimeError("health gate failed")
        ),
    )
    monkeypatch.setattr(
        runbook,
        "wait_for_recovery",
        lambda revision, _timeout, _names, _pods, _mutation: {"revision": revision},
    )
    monkeypatch.setattr(
        runbook,
        "require_application_set_reconcilable",
        lambda _allowed: {"resourcesUpToDate": True, "errors": []},
    )

    with pytest.raises(RuntimeError, match="rollback="):
        runbook.execute(
            parameters(execute=True, baseline=["existing"]), "corr-rollback"
        )

    assert calls == [
        (TARGET_REVISION, True),
        ("terminate", False),
        (TARGET_REVISION, False),
        ("refresh", False),
        ("terminate", False),
        (ROLLBACK_REVISION, False),
        ("refresh", False),
    ]
