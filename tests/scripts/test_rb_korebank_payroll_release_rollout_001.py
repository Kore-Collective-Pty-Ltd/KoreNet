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
                        "status": {"readyReplicas": 1},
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
                                "status": {
                                    "conditions": [{"type": "Ready", "status": "True"}],
                                    "containerStatuses": [
                                        {
                                            "name": target.container,
                                            "ready": True,
                                            "imageID": f"docker-pullable://{rollback[target.key]}",
                                        }
                                    ],
                                }
                            }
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


def test_execute_rolls_back_changed_targets_in_reverse_order() -> None:
    value = parameters()
    images, rollback = module.validate_parameters(value)
    current = dict(rollback)
    set_calls: list[tuple[str, str]] = []

    def stateful_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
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
                current[target.key] = image
                set_calls.append((target.key, image))
            return completed(args, "deployment.apps/validated")
        if "deployment" in args and args[-2:] == ["-o", "json"]:
            name = args[args.index("deployment") + 1]
            target = next(item for item in module.TARGETS if item.deployment == name)
            return completed(
                args,
                json.dumps(
                    {
                        "spec": {
                            "replicas": 1,
                            "selector": {"matchLabels": {"app": target.deployment}},
                            "template": {
                                "spec": {
                                    "containers": [
                                        {
                                            "name": target.container,
                                            "image": current[target.key],
                                        }
                                    ]
                                }
                            },
                        },
                        "status": {"readyReplicas": 1},
                    }
                ),
            )
        if "pods" in args and args[-2:] == ["-o", "json"]:
            name = args[args.index("-l") + 1].split("=", 1)[1]
            target = next(item for item in module.TARGETS if item.deployment == name)
            return completed(
                args,
                json.dumps(
                    {
                        "items": [
                            {
                                "status": {
                                    "conditions": [{"type": "Ready", "status": "True"}],
                                    "containerStatuses": [
                                        {
                                            "name": target.container,
                                            "ready": True,
                                            "imageID": f"docker-pullable://{current[target.key]}",
                                        }
                                    ],
                                }
                            }
                        ]
                    }
                ),
            )
        return completed(args, "deployment.apps/validated")

    probes = 0

    def fail_second_rollout_probe(_: str) -> int:
        nonlocal probes
        probes += 1
        return 500 if probes == len(module.TARGETS) + 2 else 200

    with pytest.raises(module.RunbookError, match="public route failed"):
        module.rollout(
            images,
            rollback,
            execute=True,
            runner=stateful_runner,
            probe=fail_second_rollout_probe,
        )

    assert set_calls == [
        ("kcm1", images["kcm1"]),
        ("korebank", images["korebank"]),
        ("korebank", rollback["korebank"]),
        ("kcm1", rollback["kcm1"]),
    ]
