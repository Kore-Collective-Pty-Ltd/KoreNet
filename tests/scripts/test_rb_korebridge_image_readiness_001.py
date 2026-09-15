import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Scripts"))
import rb_korebridge_image_readiness_001 as module


def parameters():
    return {
        "sourceCommit": "c" * 40,
        "targets": [
            {
                "namespace": "korenet-bridges",
                "deployment": "bitcoin-bsc-bridge",
                "container": "bridge",
                "image": "korenetsacr.azurecr.io/korebridge@sha256:" + "a" * 64,
                "recoveryImage": "korenetsacr.azurecr.io/korebridge@sha256:" + "b" * 64,
                "imageEvidenceSha256": "d" * 64,
                "recoveryEvidenceSha256": "e" * 64,
                "expectedSnapshot": {
                    "deploymentUid": "uid",
                    "specSha256": "f" * 64,
                    "podsSha256": "0" * 64,
                },
            }
        ],
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": "DEPLOY_KOREBRIDGE_IMAGE_AND_READINESS",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def document():
    return {
        "metadata": {"uid": "uid", "resourceVersion": "1"},
        "spec": {
            "replicas": 2,
            "template": {
                "spec": {
                    "containers": [
                        {"name": "sidecar", "image": "untouched"},
                        {
                            "name": "bridge",
                            "image": "original",
                            "env": [{"name": "SOURCE_CHAIN", "value": "BITCOIN"}],
                        },
                    ]
                }
            },
        },
    }


def test_validates_exact_target():
    assert module.validate(parameters())["container"] == "bridge"


@pytest.mark.parametrize("namespace,deployment", sorted(module.TARGETS))
def test_all_four_targets_supported(namespace, deployment):
    request = parameters()
    request["targets"][0].update(namespace=namespace, deployment=deployment)
    assert module.validate(request)["deployment"] == deployment


def test_refuses_multiple_targets():
    request = parameters()
    other = deepcopy(request["targets"][0])
    other["deployment"] = "ethereum-bsc-bridge"
    request["targets"].append(other)
    with pytest.raises(module.core.RunbookError, match="exactly one"):
        module.validate(request)


def test_stale_snapshot_never_patches():
    request = parameters()
    request["execute"] = True
    with (
        patch.object(module, "baseline", return_value=(document(), {})),
        patch.object(module, "patch") as mutate,
    ):
        with pytest.raises(module.core.RunbookError, match="snapshot"):
            module.deploy(request, None)
    mutate.assert_not_called()


def test_executor_packaging_and_contract():
    import yaml

    root = Path(__file__).resolve().parents[2]
    staging = (root / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text()
    assert 'Copy-RepoPath "Scripts/rb_korebridge_image_readiness_001.py"' in staging
    assert 'Copy-RepoPath "config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml"' in staging
    contract = yaml.safe_load(
        (root / "config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml").read_text()
    )
    assert contract["readinessProbe"] == module.PROBE
    assert set(contract["targets"]) == {"/".join(target) for target in module.TARGETS}
    assert contract["contract"]["allowedFields"] == ["image", "readinessProbe"]
    executor = (root / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (root / "Tools/runbook-executor/Dockerfile").read_text()
    assert module.RUNBOOK_ID in executor
    assert (
        "? 'rb_korebridge_image_readiness_001.py' : 'rb_split_brain_converge_001.py'"
        in executor
    )
    assert "COPY Scripts/rb_korebridge_image_readiness_001.py" in dockerfile
    assert "COPY config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml" in dockerfile


@pytest.mark.parametrize(
    "field,value",
    [
        ("deployment", "other"),
        ("container", "sidecar"),
        ("image", "korenetsacr.azurecr.io/korebridge:latest"),
    ],
)
def test_refuses_other_scope(field, value):
    request = parameters()
    request["targets"][0][field] = value
    with pytest.raises(module.core.RunbookError):
        module.validate(request)


def test_patch_preserves_every_other_field():
    before = document()
    item = parameters()["targets"][0]
    expected = module.desired_spec(before, item, item["image"])
    response = deepcopy(before)
    response["spec"] = expected
    with patch.object(
        module.core.payroll, "kubectl_json", return_value=response
    ) as invoke:
        assert module.patch(None, item, before, item["image"], True) == expected
    import json

    args = invoke.call_args.args[1]
    operations = json.loads(args[args.index("-p") + 1])
    assert [entry["op"] for entry in operations] == [
        "test",
        "test",
        "test",
        "replace",
        "add",
    ]
    assert "--dry-run=server" in args
    restored = deepcopy(expected)
    restored["template"]["spec"]["containers"][1]["image"] = "original"
    del restored["template"]["spec"]["containers"][1]["readinessProbe"]
    assert restored == before["spec"]


@pytest.mark.parametrize("case", ["argo", "strategy"])
def test_baseline_refuses_unsafe_owner_or_strategy(case):
    before = document()
    if case == "argo":
        before["metadata"]["annotations"] = {"argocd.argoproj.io/tracking-id": "owner"}
    else:
        before["spec"]["strategy"] = {"type": "Recreate"}
    with patch.object(module.core, "snapshot", return_value=(before, {})):
        with pytest.raises(module.core.RunbookError):
            module.baseline(None, parameters()["targets"][0])


@pytest.mark.parametrize("execute", [False, True])
def test_dry_run_and_execution(execute):
    request = parameters()
    request["execute"] = execute
    before = document()
    with (
        patch.object(
            module,
            "baseline",
            return_value=(before, request["targets"][0]["expectedSnapshot"]),
        ),
        patch.object(module, "patch", return_value=before["spec"]) as mutate,
        patch.object(module.core, "verify") as verify,
    ):
        result = module.deploy(request, None)
    assert result["mode"] == ("EXECUTE" if execute else "DRY_RUN")
    assert mutate.call_count == (3 if execute else 2)
    assert verify.call_count == int(execute)


def test_failed_verification_recovers_with_probe_and_digest():
    request = parameters()
    request["execute"] = True
    item = request["targets"][0]
    before = document()
    proposed = module.desired_spec(before, item, item["image"])
    current = deepcopy(before)
    current["spec"] = proposed
    with (
        patch.object(
            module, "baseline", return_value=(before, item["expectedSnapshot"])
        ),
        patch.object(module, "patch", return_value=proposed) as mutate,
        patch.object(module.core, "verify", side_effect=[RuntimeError("failed"), None]),
        patch.object(module.core.payroll, "deployment", return_value=current),
    ):
        with pytest.raises(module.core.RunbookError, match="recovery verified"):
            module.deploy(request, None)
    assert mutate.call_args.args[3] == item["recoveryImage"]


def test_concurrent_change_refuses_recovery():
    request = parameters()
    request["execute"] = True
    before = document()
    current = deepcopy(before)
    current["spec"]["replicas"] = 4
    with (
        patch.object(
            module,
            "baseline",
            return_value=(before, request["targets"][0]["expectedSnapshot"]),
        ),
        patch.object(module, "patch", return_value=before["spec"]) as mutate,
        patch.object(module.core, "verify", side_effect=RuntimeError("failed")),
        patch.object(module.core.payroll, "deployment", return_value=current),
    ):
        with pytest.raises(module.core.RunbookError, match="recovery failed"):
            module.deploy(request, None)
    assert mutate.call_count == 3


def test_failure_reason_carries_the_underlying_message():
    # A refused kubectl call arrives as RunbookError("... failed: <stderr>"). Emitting
    # only the class name made an RBAC Forbidden read as a snapshot conflict.
    forbidden = module.core.RunbookError(
        'kubectl JSON query failed: deployments.apps "bitcoin-bsc-bridge" is '
        'forbidden: User "system:serviceaccount:korenet-copilot:'
        'mcp-runbook-executor-sa" cannot get resource "deployments"'
    )
    captured = {}

    def record(runbook_id, correlation, status, reason, **extra):
        captured["status"] = status
        captured["reason"] = reason

    with (
        patch.dict(
            module.os.environ,
            {
                "KORENET_CORRELATION_ID": "c" * 8,
                "KORENET_RUNBOOK_ID": module.RUNBOOK_ID,
                "KORENET_CONFIRMATION_PHRASE": (
                    f"CONFIRM RUNBOOK EXECUTION: {module.RUNBOOK_ID}"
                ),
                "KORENET_RUNBOOK_PARAMETERS": "{}",
            },
            clear=False,
        ),
        patch.object(module, "deploy", side_effect=forbidden),
        patch.object(module.core, "emit", side_effect=record),
    ):
        assert module.main() == 10

    assert captured["status"] == "FAILED"
    assert "RunbookError" in captured["reason"], "exception type must survive"
    assert "forbidden" in captured["reason"], "the actionable detail must survive"
    assert "mcp-runbook-executor-sa" in captured["reason"], (
        "the refused identity is the whole point of the message"
    )