from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_korebank_payroll_release_rollout_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("payroll_release_rollout", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


module = load_module()


def digest(repository: str, character: str) -> str:
    return f"{repository}@sha256:{character * 64}"


def parameters() -> dict[str, object]:
    images = {
        key: digest(target.target_repositories[0], "a")
        for key, target in module.TARGET_BY_KEY.items()
    }
    rollback = {
        key: digest(target.rollback_repositories[0], "b")
        for key, target in module.TARGET_BY_KEY.items()
    }
    return {
        "images": images,
        "rollbackImages": rollback,
        "sourceCommit": "c" * 40,
        "rollbackOnFailure": True,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": "ROLLOUT_KOREBANK_PAYROLL_RELEASE_SURFACES",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def completed(args: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr="")


def fake_runner_factory(rollback: dict[str, str]):
    def fake_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
        if "deployment" in args and args[-2:] == ["-o", "json"]:
            name = args[args.index("deployment") + 1]
            target = next(item for item in module.TARGETS if item.deployment == name)
            return completed(
                args,
                json.dumps(
                    {
                        "metadata": {
                            "uid": f"deployment-{target.key}",
                            "generation": 1,
                        },
                        "spec": {
                            "replicas": 1,
                            "selector": {"matchLabels": {"app": target.deployment}},
                            "template": {
                                "spec": {
                                    "containers": [
                                        {
                                            "name": target.container,
                                            "image": rollback[target.key],
                                        }
                                    ]
                                }
                            },
                        },
                        "status": {
                            "replicas": 1,
                            "updatedReplicas": 1,
                            "readyReplicas": 1,
                            "availableReplicas": 1,
                            "observedGeneration": 1,
                        },
                    }
                ),
            )
        if "pods" in args and args[-2:] == ["-o", "json"]:
            selector = args[args.index("-l") + 1].split("=", 1)[1]
            target = next(
                item for item in module.TARGETS if item.deployment == selector
            )
            return completed(
                args,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {
                                    "uid": f"pod-{target.key}",
                                    "ownerReferences": [
                                        {
                                            "apiVersion": "apps/v1",
                                            "kind": "ReplicaSet",
                                            "controller": True,
                                            "uid": f"replicaset-{target.key}",
                                        }
                                    ],
                                },
                                "status": {
                                    "phase": "Running",
                                    "conditions": [{"type": "Ready", "status": "True"}],
                                    "containerStatuses": [
                                        {
                                            "name": target.container,
                                            "ready": True,
                                            "imageID": f"docker-pullable://{rollback[target.key]}",
                                        }
                                    ],
                                },
                            }
                        ]
                    }
                ),
            )
        if "replicasets" in args:
            return completed(
                args,
                json.dumps(
                    {
                        "items": [
                            {
                                "metadata": {
                                    "uid": f"replicaset-{target.key}",
                                    "ownerReferences": [
                                        {
                                            "apiVersion": "apps/v1",
                                            "kind": "Deployment",
                                            "controller": True,
                                            "uid": f"deployment-{target.key}",
                                        }
                                    ],
                                }
                            }
                            for target in module.TARGETS
                        ]
                    }
                ),
            )
        return completed(args, "deployment.apps/validated")

    return fake_runner


def test_parameter_scope_rejects_extra_target() -> None:
    value = parameters()
    value["images"]["unexpected"] = digest("korenetsacr.azurecr.io/unexpected", "d")

    with pytest.raises(
        module.RunbookError, match="exactly the fixed release target keys"
    ):
        module.validate_parameters(value)


@pytest.mark.parametrize("resource", ["pods", "replicasets"])
@pytest.mark.parametrize("api_version", [None, "foreign.example/v1", "v1"])
def test_attestation_rejects_untrusted_owner_api_version(resource, api_version):
    _, rollback = module.validate_parameters(parameters())
    baseline = fake_runner_factory(rollback)

    def runner(args):
        result = baseline(args)
        if resource in args:
            document = json.loads(result.stdout)
            for item in document["items"]:
                owner = item["metadata"]["ownerReferences"][0]
                if api_version is None:
                    owner.pop("apiVersion")
                else:
                    owner["apiVersion"] = api_version
            return completed(args, json.dumps(document))
        return result

    target = module.TARGETS[0]
    assert not module.ready_pod_attests(runner, target, rollback[target.key])


@pytest.mark.parametrize("execute", ["true", "false", 1, 0, None, [], {}])
def test_execute_must_be_a_json_boolean(execute):
    value = parameters()
    value["execute"] = execute
    with pytest.raises(module.RunbookError, match="execute must be a boolean"):
        module.validate_parameters(value)


@pytest.mark.parametrize("execute", [True, False])
def test_boolean_execute_is_accepted(execute):
    value = parameters()
    value["execute"] = execute
    module.validate_parameters(value)


def test_dry_run_requires_attested_rollback_images() -> None:
    value = parameters()
    images, rollback = module.validate_parameters(value)

    result = module.rollout(
        images,
        rollback,
        execute=False,
        runner=fake_runner_factory(rollback),
        probe=lambda _: 200,
    )

    assert result["mode"] == "DRY_RUN"
    assert len(result["evidence"]) == 7


@pytest.mark.parametrize("case", ["mixed", "consistent", "duplicate", "extra"])
def test_complete_uma_replica_set_attestation(case: str) -> None:
    value = parameters()
    images, rollback = module.validate_parameters(value)
    baseline = fake_runner_factory(rollback)
    mutations = []

    def runner(args):
        if "set" in args and "--dry-run=server" not in args:
            mutations.append(args)
        result = baseline(args)
        if "deployment" in args and "uma" in args and case != "extra":
            document = json.loads(result.stdout)
            document["spec"]["replicas"] = 2
            for field in (
                "replicas",
                "updatedReplicas",
                "readyReplicas",
                "availableReplicas",
            ):
                document["status"][field] = 2
            return completed(args, json.dumps(document))
        if "pods" in args and "app=uma" in args:
            document = json.loads(result.stdout)
            other = json.loads(json.dumps(document["items"][0]))
            if case != "duplicate":
                other["metadata"]["uid"] = "pod-uma-other"
            if case == "mixed":
                other["status"]["containerStatuses"][0]["imageID"] = digest(
                    "korenetsacr.azurecr.io/uma", "f"
                )
            document["items"].append(other)
            return completed(args, json.dumps(document))
        return result

    if case != "consistent":
        with pytest.raises(module.RunbookError, match="attested"):
            module.rollout(
                images, rollback, execute=True, runner=runner, probe=lambda _: 200
            )
    else:
        assert (
            module.rollout(
                images, rollback, execute=False, runner=runner, probe=lambda _: 200
            )["mode"]
            == "DRY_RUN"
        )
    assert mutations == []


def test_replicaset_read_failure_prevents_mutation() -> None:
    images, rollback = module.validate_parameters(parameters())
    baseline = fake_runner_factory(rollback)
    mutations = []

    def runner(args):
        if "set" in args and "--dry-run=server" not in args:
            mutations.append(args)
        if "replicasets" in args:
            return subprocess.CompletedProcess(args, 1, stdout="", stderr="Forbidden")
        return baseline(args)

    with pytest.raises(module.RunbookError):
        module.rollout(
            images, rollback, execute=True, runner=runner, probe=lambda _: 200
        )
    assert mutations == []


@pytest.mark.parametrize(
    "resource,path,value",
    [
        ("deployment", ("status", "observedGeneration"), 0),
        ("deployment", ("status", "updatedReplicas"), 0),
        ("deployment", ("status", "availableReplicas"), 0),
        ("deployment", ("status", "replicas"), 2),
        ("deployment", ("spec", "replicas"), None),
        ("deployment", ("metadata", "uid"), ""),
        ("pods", ("items", 0, "metadata", "uid"), ""),
        ("pods", ("items", 0, "metadata", "deletionTimestamp"), "2026-01-01T00:00:00Z"),
        ("pods", ("items", 0, "metadata", "ownerReferences", 0, "uid"), "foreign-rs"),
        ("pods", ("items", 0, "metadata", "ownerReferences", 0, "controller"), False),
        ("pods", ("items", 0, "status", "phase"), "Pending"),
        ("pods", ("items", 0, "status", "conditions", 0, "status"), "False"),
        ("pods", ("items", 0, "status", "containerStatuses"), []),
        ("pods", ("items", 0, "status", "containerStatuses", 0, "ready"), False),
        ("pods", ("items",), []),
        (
            "replicasets",
            ("items", 0, "metadata", "ownerReferences", 0, "uid"),
            "foreign-deployment",
        ),
        (
            "replicasets",
            ("items", 0, "metadata", "ownerReferences", 0, "controller"),
            False,
        ),
    ],
)
def test_incomplete_or_unowned_evidence_prevents_mutation(
    resource, path, value
) -> None:
    images, rollback = module.validate_parameters(parameters())
    baseline = fake_runner_factory(rollback)
    mutations = []

    def runner(args):
        if "set" in args and "--dry-run=server" not in args:
            mutations.append(args)
        result = baseline(args)
        if resource in args:
            document = json.loads(result.stdout)
            parent = document
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            return completed(args, json.dumps(document))
        return result

    with pytest.raises(module.RunbookError, match="attested|fully ready"):
        module.rollout(
            images, rollback, execute=True, runner=runner, probe=lambda _: 200
        )
    assert mutations == []


def test_mutable_image_is_rejected() -> None:
    value = parameters()
    value["images"]["uma"] = "korenetsacr.azurecr.io/uma:latest"

    with pytest.raises(module.RunbookError, match="approved immutable digest"):
        module.validate_parameters(value)


def test_kma_legacy_admin_portal_digest_is_rollback_only() -> None:
    value = parameters()
    legacy = digest("korenetsacr.azurecr.io/admin-portal", "d")
    value["rollbackImages"]["kma"] = legacy
    module.validate_parameters(value)

    value["images"]["kma"] = legacy
    with pytest.raises(module.RunbookError, match="images.kma"):
        module.validate_parameters(value)


def test_korebank_dedicated_repository_is_approved() -> None:
    value = parameters()
    value["images"]["korebank"] = digest("korenetsacr.azurecr.io/korebank-portal", "d")
    value["rollbackImages"]["korebank"] = digest(
        "korenetsacr.azurecr.io/korebank-portal", "e"
    )

    module.validate_parameters(value)


def test_already_current_target_is_an_attested_no_op() -> None:
    value = parameters()
    value["images"] = dict(value["rollbackImages"])
    images, rollback = module.validate_parameters(value)
    set_calls: list[list[str]] = []
    runner = fake_runner_factory(rollback)

    def recording_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
        if "set" in args and "image" in args and "--dry-run=server" not in args:
            set_calls.append(args)
        return runner(args)

    result = module.rollout(
        images,
        rollback,
        execute=True,
        runner=recording_runner,
        probe=lambda _: 200,
    )

    assert result["mode"] == "EXECUTE"
    assert (
        next(item for item in result["evidence"] if item["target"] == "korebank")[
            "noOp"
        ]
        is True
    )
    assert not any("deployment/banking-portal" in call for call in set_calls)


def test_no_op_rejects_deployment_image_mismatch() -> None:
    value = parameters()
    value["images"]["korebank"] = value["rollbackImages"]["korebank"]
    images, rollback = module.validate_parameters(value)
    runner = fake_runner_factory(rollback)

    def mismatched_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
        result = runner(args)
        if "deployment" in args and args[-2:] == ["-o", "json"]:
            document = json.loads(result.stdout)
            name = args[args.index("deployment") + 1]
            if name == "banking-portal":
                document["spec"]["template"]["spec"]["containers"][0]["image"] = digest(
                    "korenetsacr.azurecr.io/banking-portal", "f"
                )
                return completed(args, json.dumps(document))
        return result

    with pytest.raises(module.RunbookError, match="no-op target is not the current"):
        module.rollout(
            images,
            rollback,
            execute=False,
            runner=mismatched_runner,
            probe=lambda _: 200,
        )


@pytest.mark.parametrize("recovery_failure", [None, "set", "wait", "digest", "http"])
def test_execute_rolls_back_changed_targets_in_reverse_order(recovery_failure) -> None:
    value = parameters()
    images, rollback = module.validate_parameters(value)
    current = dict(rollback)
    set_calls: list[tuple[str, str]] = []
    recovering = False

    def stateful_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal recovering
        if "get" in args:
            result = fake_runner_factory(current)(args)
            if (
                recovering
                and recovery_failure == "digest"
                and "pods" in args
                and "app=banking-portal" in args
            ):
                document = json.loads(result.stdout)
                document["items"][0]["status"]["containerStatuses"][0]["imageID"] = (
                    images["korebank"]
                )
                return completed(args, json.dumps(document))
            return result
        if (
            recovering
            and recovery_failure == "wait"
            and "rollout" in args
            and "deployment/banking-portal" in args
        ):
            return subprocess.CompletedProcess(
                args, 1, stdout="", stderr="rollback wait failed"
            )
        if "set" in args and "image" in args:
            deployment_name = next(
                part.split("/", 1)[1] for part in args if part.startswith("deployment/")
            )
            assignment = next(
                part for part in args if "=" in part and not part.startswith("app=")
            )
            image = assignment.split("=", 1)[1]
            target = next(
                item for item in module.TARGETS if item.deployment == deployment_name
            )
            if "--dry-run=server" not in args:
                set_calls.append((target.key, image))
                if image == rollback[target.key]:
                    recovering = True
                    if recovery_failure == "set" and target.key == "korebank":
                        return subprocess.CompletedProcess(
                            args, 1, stdout="", stderr="rollback set failed"
                        )
                current[target.key] = image
            return completed(args, "deployment.apps/validated")
        return completed(args, "deployment.apps/validated")

    probes = 0

    def fail_second_rollout_probe(host: str) -> int:
        nonlocal probes
        probes += 1
        if (
            recovering
            and recovery_failure == "http"
            and host == "korebank.korenet.cloud"
        ):
            return 500
        return 500 if probes == len(module.TARGETS) + 2 else 200

    with pytest.raises(module.RunbookError, match="public route failed") as raised:
        module.rollout(
            images,
            rollback,
            execute=True,
            runner=stateful_runner,
            probe=fail_second_rollout_probe,
        )

    if recovery_failure:
        assert "rollback incomplete: korebank:" in str(raised.value)
        assert raised.value.__cause__ is not None
    else:
        assert "rollback incomplete" not in str(raised.value)

    assert set_calls == [
        ("kcm1", images["kcm1"]),
        ("korebank", images["korebank"]),
        ("korebank", rollback["korebank"]),
        ("kcm1", rollback["kcm1"]),
    ]
