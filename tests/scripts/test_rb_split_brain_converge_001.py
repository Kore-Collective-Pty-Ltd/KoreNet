import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Scripts"))
import rb_split_brain_converge_001 as module

fixture_spec = importlib.util.spec_from_file_location(
    "payroll_fixtures",
    Path(__file__).with_name("test_rb_korebank_payroll_release_rollout_001.py"),
)
fixtures = importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixtures)


def setup_case(key="uma"):
    images, rollback = fixtures.module.validate_parameters(fixtures.parameters())
    target = fixtures.module.TARGET_BY_KEY[key]
    baseline = fixtures.fake_runner_factory(rollback)
    item = {
        "namespace": target.namespace,
        "deployment": target.deployment,
        "container": target.container,
        "image": images[key],
        "recoveryImage": rollback[key],
        "imageEvidenceSha256": "d" * 64,
        "recoveryEvidenceSha256": "e" * 64,
    }
    mutations = []
    current = {}

    def runner(args):
        if "patch" in args:
            patch = json.loads(args[args.index("-p") + 1])
            assert patch[0]["path"] == "/metadata/uid"
            assert patch[1]["path"] == "/metadata/resourceVersion"
            assert patch[2]["path"] == "/spec"
            result = deepcopy(current)
            assert patch[2]["value"] == result["spec"]
            result["spec"]["template"]["spec"]["containers"][0]["image"] = patch[3][
                "value"
            ]
            if "--dry-run=server" not in args:
                mutations.append(patch[3]["value"])
                current.update(result)
            return fixtures.completed(args, json.dumps(result))
        if "deployment" in args:
            if not current:
                current.update(json.loads(baseline(args).stdout))
                current["metadata"]["resourceVersion"] = "10"
                current["spec"]["template"]["spec"]["containers"][0][
                    "readinessProbe"
                ] = {"httpGet": {"path": "/health", "port": 8080}}
            return fixtures.completed(args, json.dumps(current))
        if "pods" in args:
            result = json.loads(baseline(args).stdout)
            result["items"][0]["status"]["containerStatuses"][0]["imageID"] = current[
                "spec"
            ]["template"]["spec"]["containers"][0]["image"]
            return fixtures.completed(args, json.dumps(result))
        return baseline(args)

    _, item["expectedSnapshot"] = module.snapshot(runner, item)
    parameters = {
        "targets": [item],
        "sourceCommit": "c" * 40,
        "executionIntentObject": {
            "runbookId": module.UMA_ID,
            "requestedAction": "CONVERGE_APPROVED_DEPLOYMENT_IMAGES",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }
    return parameters, runner, mutations, current


@pytest.mark.parametrize("execute", [False, True])
def test_convergence_and_dry_run(execute):
    parameters, runner, mutations, _ = setup_case()
    parameters["execute"] = execute
    result = module.converge(parameters, module.UMA_ID, runner)
    assert result["mode"] == ("EXECUTE" if execute else "DRY_RUN")
    assert mutations == ([parameters["targets"][0]["image"]] if execute else [])


def test_rejected_noop_does_not_install_recovery_image():
    parameters, baseline, mutations, current = setup_case()
    parameters["execute"] = True
    item = parameters["targets"][0]
    current["spec"]["template"]["spec"]["containers"][0]["image"] = item["image"]
    _, item["expectedSnapshot"] = module.snapshot(baseline, item)
    rejected = False

    def runner(args):
        nonlocal rejected
        if "patch" in args and "--dry-run=server" not in args and not rejected:
            rejected = True
            current["metadata"]["resourceVersion"] = "11"
            return fixtures.subprocess.CompletedProcess(
                args, 1, stdout="", stderr="resourceVersion test failed"
            )
        return baseline(args)

    with pytest.raises(module.RunbookError, match="convergence failed"):
        module.converge(parameters, module.UMA_ID, runner)
    assert rejected
    assert mutations == []
    assert (
        current["spec"]["template"]["spec"]["containers"][0]["image"] == item["image"]
    )


@pytest.mark.parametrize(
    "case",
    [
        "snapshot",
        "tag",
        "foreign",
        "sidecar",
        "duplicate",
        "execute",
        "intent",
        "probe",
    ],
)
def test_refusal_before_mutation(case):
    parameters, runner, mutations, current = setup_case()
    parameters["execute"] = True
    item = parameters["targets"][0]
    if case == "snapshot":
        item["expectedSnapshot"]["specSha256"] = "0" * 64
    elif case == "tag":
        item["image"] = "korenetsacr.azurecr.io/uma:7.7.7"
    elif case == "foreign":
        item["deployment"] = "other"
    elif case == "sidecar":
        item["container"] = "sidecar"
    elif case == "duplicate":
        parameters["targets"].append(deepcopy(item))
    elif case == "execute":
        parameters["execute"] = "true"
    elif case == "intent":
        parameters["executionIntentObject"]["movesMoney"] = True
    else:
        del current["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]
    with pytest.raises(module.RunbookError):
        module.converge(parameters, module.UMA_ID, runner)
    assert mutations == []


def test_allowlist_has_fleet_and_uma():
    targets = module.allowed_targets()
    assert targets[("korenet", "uma")] == "uma"
    assert targets[("default", "banking-portal")] == "banking-portal"


def test_failed_rollout_restores_approved_recovery():
    parameters, baseline, mutations, _ = setup_case()
    parameters["execute"] = True
    failed = False

    def runner(args):
        nonlocal failed
        if "rollout" in args and not failed:
            failed = True
            return fixtures.subprocess.CompletedProcess(
                args, 1, stdout="", stderr="rollout failed"
            )
        return baseline(args)

    with pytest.raises(module.RunbookError, match="convergence failed"):
        module.converge(parameters, module.UMA_ID, runner)
    item = parameters["targets"][0]
    assert mutations == [item["image"], item["recoveryImage"]]


@pytest.mark.parametrize("runbook_id", [module.UMA_ID, module.FLEET_ID])
def test_mixed_owned_pods_converge_only_from_exact_snapshot(runbook_id):
    parameters, baseline, mutations, current = setup_case()
    parameters["execute"] = True
    parameters["executionIntentObject"]["runbookId"] = runbook_id
    current["spec"]["replicas"] = 2
    for field in ("replicas", "readyReplicas", "updatedReplicas", "availableReplicas"):
        current["status"][field] = 2

    def runner(args):
        result = baseline(args)
        if "pods" in args:
            document = json.loads(result.stdout)
            other = deepcopy(document["items"][0])
            other["metadata"]["uid"] = "second-pod"
            if not mutations:
                other["status"]["containerStatuses"][0]["imageID"] = (
                    "korenetsacr.azurecr.io/uma@sha256:" + "f" * 64
                )
            document["items"].append(other)
            return fixtures.completed(args, json.dumps(document))
        return result

    item = parameters["targets"][0]
    _, item["expectedSnapshot"] = module.snapshot(runner, item)
    assert module.converge(parameters, runbook_id, runner)["mode"] == "EXECUTE"
    assert mutations == [item["image"]]


@pytest.mark.parametrize(
    "case", ["pod_changed", "foreign_owner", "terminating", "missing_uid"]
)
def test_pod_evidence_refused_before_patch(case):
    parameters, baseline, mutations, _ = setup_case()
    parameters["execute"] = True

    def runner(args):
        result = baseline(args)
        if "pods" in args:
            document = json.loads(result.stdout)
            pod = document["items"][0]
            if case == "pod_changed":
                pod["metadata"]["uid"] = "replacement-pod"
            elif case == "foreign_owner":
                pod["metadata"]["ownerReferences"][0]["uid"] = "foreign"
            elif case == "terminating":
                pod["metadata"]["deletionTimestamp"] = "2026-09-12T00:00:00Z"
            else:
                del pod["metadata"]["uid"]
            return fixtures.completed(args, json.dumps(document))
        return result

    with pytest.raises(module.RunbookError):
        module.converge(parameters, module.UMA_ID, runner)
    assert mutations == []


def test_concurrent_spec_change_is_not_overwritten_by_recovery():
    parameters, baseline, mutations, current = setup_case()
    parameters["execute"] = True

    def runner(args):
        if "rollout" in args:
            current["spec"]["template"]["spec"]["containers"][0]["env"] = [
                {"name": "OWNER_EDIT", "value": "preserve"}
            ]
            return fixtures.subprocess.CompletedProcess(
                args, 1, stdout="", stderr="rollout failed"
            )
        return baseline(args)

    with pytest.raises(
        module.RunbookError, match="recovery refused concurrent deployment change"
    ):
        module.converge(parameters, module.UMA_ID, runner)
    assert mutations == [parameters["targets"][0]["image"]]
    assert (
        current["spec"]["template"]["spec"]["containers"][0]["env"][0]["value"]
        == "preserve"
    )


def test_mutation_applied_before_transport_failure_is_recovered():
    parameters, baseline, mutations, _ = setup_case()
    parameters["execute"] = True

    def runner(args):
        result = baseline(args)
        if "patch" in args and "--dry-run=server" not in args and len(mutations) == 1:
            raise TimeoutError("response lost after patch")
        return result

    with pytest.raises(module.RunbookError, match="response lost after patch"):
        module.converge(parameters, module.UMA_ID, runner)
    item = parameters["targets"][0]
    assert mutations == [item["image"], item["recoveryImage"]]


def test_fleet_scope_accepts_listed_target_but_uma_scope_rejects_it():
    parameters, _, _, _ = setup_case()
    item = parameters["targets"][0]
    item.update(
        namespace="default", deployment="banking-portal", container="banking-portal"
    )
    item["image"] = item["image"].replace("/uma@", "/banking-portal@")
    item["recoveryImage"] = item["recoveryImage"].replace("/uma@", "/banking-portal@")
    with pytest.raises(module.RunbookError, match="unauthorized target"):
        module.validate(parameters, module.UMA_ID)
    parameters["executionIntentObject"]["runbookId"] = module.FLEET_ID
    assert module.validate(parameters, module.FLEET_ID) == [item]


def test_multi_target_recovery_continues_after_failure():
    first, first_runner, first_changes, _ = setup_case("uma")
    second, second_runner, second_changes, _ = setup_case("korebank")
    first["targets"].extend(second["targets"])
    first["executionIntentObject"]["runbookId"] = module.FLEET_ID
    first["execute"] = True
    changes = []

    def runner(args):
        target_runner = first_runner if args[1] == "korenet" else second_runner
        if "rollout" in args and args[1] == "default":
            return fixtures.subprocess.CompletedProcess(
                args, 1, stdout="", stderr="health failed"
            )
        if "patch" in args and "--dry-run=server" not in args:
            changes.append(args[1])
        return target_runner(args)

    with pytest.raises(module.RunbookError, match="default/banking-portal"):
        module.converge(first, module.FLEET_ID, runner)
    assert changes == ["korenet", "default", "default", "korenet"]
    assert first_changes == [
        first["targets"][0]["image"],
        first["targets"][0]["recoveryImage"],
    ]
    assert second_changes == [
        second["targets"][0]["image"],
        second["targets"][0]["recoveryImage"],
    ]


def test_both_registrations_are_packaged_and_use_signed_dispatch():
    workflow = module.yaml.safe_load(
        (ROOT / ".github/workflows/runbook-executor-ci.yml").read_text("utf-8")
    )
    triggers = workflow.get("on", workflow.get(True))
    for trigger in ("push", "pull_request"):
        for path in (
            "Scripts/rb_split_brain_converge_001.py",
            "Scripts/rb_korebank_payroll_release_rollout_001.py",
            "tests/scripts/test_rb_split_brain_converge_001.py",
            "tests/scripts/test_rb_korebank_payroll_release_rollout_001.py",
            "config/runbooks/rb-krn-split-brain-converge-001.yaml",
            "config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml",
            "config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml",
        ):
            assert path in triggers[trigger]["paths"]
    steps = workflow["jobs"]["verify"]["steps"]
    assert any(
        step.get("run")
        == "python -m pytest tests/scripts/test_rb_split_brain_converge_001.py tests/scripts/test_rb_korebank_payroll_release_rollout_001.py --noconftest -o addopts='' -q"
        and step.get("working-directory") == "${{ github.workspace }}"
        and not step.get("continue-on-error", False)
        for step in steps
    )
    source = (ROOT / "Tools/runbook-executor/src/index.ts").read_text("utf-8")
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text("utf-8")
    # 70b99662e1 replaced per-file Dockerfile COPY layers with a curated
    # payload manifest assembled in one layer.
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
        "utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    staging = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(
        "utf-8"
    )
    for runbook_id in (module.FLEET_ID, module.UMA_ID):
        assert f"'{runbook_id}'" in source
    assert "SPLIT_BRAIN_CONVERGE_RUNBOOK_IDS.includes(runbookId)" in source
    assert "confirmationPhrase, runbookId, parameters, 18_000_000" in source
    for path in (
        "Scripts/rb_split_brain_converge_001.py",
        "Scripts/rb_korebank_payroll_release_rollout_001.py",
        "config/runbooks/rb-krn-split-brain-converge-001.yaml",
        "config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml",
    ):
        assert f"{path}|{path}" in manifest.splitlines()
        assert f'Copy-RepoPath "{path}"' in staging
    for spec_path in (
        module.SPEC,
        ROOT / "config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml",
    ):
        spec = module.yaml.safe_load(spec_path.read_text("utf-8"))
        assert spec["disabledForExecution"] is False
        # owner-directive-2026-11-22 live-production conversion (RB-CONVERT)
        assert spec["contract"]["dryRunByDefault"] is False
        assert spec["contract"]["amendedBy"] == "owner-directive-2026-11-22"
        assert spec["contract"]["executablePosture"] == "live-production"
        assert (
            spec["implementation"]["scriptPath"]
            == "Scripts/rb_split_brain_converge_001.py"
        )


def test_timeout_error_does_not_disclose_patch(monkeypatch):
    monkeypatch.delenv("KUBERNETES_SERVICE_HOST", raising=False)
    monkeypatch.setattr(module.Path, "exists", lambda _: False)

    def timeout(*args, **kwargs):
        raise module.subprocess.TimeoutExpired(["kubectl", "private-patch-value"], 30)

    monkeypatch.setattr(module.subprocess, "run", timeout)
    with pytest.raises(module.RunbookError, match="TimeoutExpired") as raised:
        module.runner(["get", "deployment"])
    assert "private-patch-value" not in str(raised.value)


@pytest.mark.parametrize("valid_phrase", [True, False])
def test_main_reports_correlated_result_without_financial_execution(
    monkeypatch, capsys, valid_phrase
):
    parameters, baseline, mutations, _ = setup_case()
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.UMA_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-correlation")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE",
        f"CONFIRM RUNBOOK EXECUTION: {module.UMA_ID}" if valid_phrase else "yes",
    )
    monkeypatch.setattr(module, "runner", baseline)
    assert module.main() == (0 if valid_phrase else 10)
    event = json.loads(capsys.readouterr().out)
    assert event["eventType"] == "deployment.split-brain.convergence"
    assert event["runbookId"] == module.UMA_ID
    assert event["correlationId"] == event["causationId"] == "test-correlation"
    assert event["status"] == ("COMPLETED" if valid_phrase else "FAILED")
    assert event["movesMoney"] is False
    assert mutations == []


@pytest.mark.parametrize("in_cluster", [False, True])
def test_runner_pins_connection_and_sanitizes_errors(monkeypatch, in_cluster):
    monkeypatch.setenv("KUBECONFIG", "untrusted-config")
    if in_cluster:
        monkeypatch.setenv("KUBERNETES_SERVICE_HOST", "10.0.0.1")
    else:
        monkeypatch.delenv("KUBERNETES_SERVICE_HOST", raising=False)
    monkeypatch.setattr(module.Path, "exists", lambda _: in_cluster)
    monkeypatch.setattr(module.Path, "read_text", lambda _: "korenet-copilot")

    def run(args, **kwargs):
        assert args[1] == (
            "--kubeconfig=/dev/null" if in_cluster else "--context=akskoreneet"
        )
        if in_cluster:
            assert "KUBECONFIG" not in kwargs["env"]
        return fixtures.subprocess.CompletedProcess(
            args, 1, stdout="private-output", stderr="private-error"
        )

    monkeypatch.setattr(module.subprocess, "run", run)
    result = module.runner(["get", "deployment"])
    assert result.returncode == 1
    assert result.stdout == ""
    assert "private" not in result.stderr
