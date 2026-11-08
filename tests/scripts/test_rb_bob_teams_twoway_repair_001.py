from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_bob_teams_twoway_repair_001.py"
SPEC = importlib.util.spec_from_file_location("bob_teams_twoway_repair", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)

CORRELATION_ID = "5a716f2b-2bd8-4e4c-9e51-3d195c65d42f"
SECRET_SENTINEL = "never-print-this-secret-value"
TEST_BOT_SLOT = 7
BOB_NAME_ENV, BOB_APP_ID_ENV, BOB_PASSWORD_ENV = RUNBOOK.bob_env_names(TEST_BOT_SLOT)


def valid_parameters(execute: bool) -> dict[str, Any]:
    return {
        "execute": execute,
        "botSlotIndex": TEST_BOT_SLOT,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def deployment_payload(repaired: bool) -> str:
    environment = [
        {"name": "Unrelated", "value": "preserved"},
        {
            "name": BOB_NAME_ENV,
            "value": RUNBOOK.BOB_NAME if repaired else "Bob",
        },
        {
            "name": BOB_APP_ID_ENV,
            "value": RUNBOOK.BOB_APP_ID if repaired else "stale-app-id",
        },
        (
            {
                "name": BOB_PASSWORD_ENV,
                "valueFrom": {
                    "secretKeyRef": {
                        "name": RUNBOOK.SECRET_NAME,
                        "key": RUNBOOK.SECRET_KEY,
                    }
                },
            }
            if repaired
            else {"name": BOB_PASSWORD_ENV, "value": "stale-reference"}
        ),
    ]
    return json.dumps(
        {
            "metadata": {
                "name": RUNBOOK.DEPLOYMENT_NAME,
                "namespace": RUNBOOK.DEPLOYMENT_NAMESPACE,
            },
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": RUNBOOK.CONTAINER_NAME, "env": environment}
                        ]
                    }
                }
            },
        }
    )


def ingress_payload() -> str:
    return yaml.safe_dump(
        {
            "apiVersion": "networking.k8s.io/v1",
            "kind": "Ingress",
            "metadata": {
                "name": RUNBOOK.STALE_INGRESS_NAME,
                "namespace": RUNBOOK.STALE_INGRESS_NAMESPACE,
            },
            "spec": {"rules": [{"host": RUNBOOK.EXPECTED_HOST}]},
        }
    )


class FakeCluster:
    def __init__(self, *, repaired: bool, ingress_present: bool = True) -> None:
        self.repaired = repaired
        self.ingress_present = ingress_present
        self.commands: list[tuple[list[str], str | None]] = []
        self.fail_absence_check = False

    def kubectl(
        self,
        args: list[str],
        *,
        input_text: str | None = None,
        allow_not_found: bool = False,
    ) -> str | None:
        self.commands.append((args, input_text))
        if args[:2] == ["get", "secret"]:
            return "present"
        if args[:2] == ["get", "deployment"]:
            return deployment_payload(self.repaired)
        if args[:2] == ["get", "ingress"]:
            if self.fail_absence_check and "name" in args:
                raise RuntimeError("simulated post-delete verification failure")
            if not self.ingress_present:
                return None
            return (
                ingress_payload()
                if "yaml" in args
                else f"ingress/{RUNBOOK.STALE_INGRESS_NAME}"
            )
        if args[:2] == ["patch", "deployment"]:
            self.repaired = True
            return "patched"
        if args[:2] == ["delete", "ingress"]:
            self.ingress_present = False
            return "deleted"
        if args[:2] == ["apply", "--filename"]:
            assert input_text == ingress_payload()
            self.ingress_present = True
            return "restored"
        if args[:2] == ["replace", "--filename"]:
            restored = json.loads(input_text or "{}")
            assert restored["metadata"]["name"] == RUNBOOK.DEPLOYMENT_NAME
            self.repaired = False
            return "restored"
        if args[:2] == ["rollout", "status"]:
            return "ready"
        raise AssertionError(f"Unexpected kubectl arguments: {args}")


def configure_environment(monkeypatch: pytest.MonkeyPatch, execute: bool) -> None:
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.EXPECTED_PHRASE)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters(execute))
    )


def command_names(cluster: FakeCluster) -> list[tuple[str, str]]:
    return [(args[0], args[1]) for args, _ in cluster.commands]


def test_dry_run_is_default_safe_and_never_outputs_secret_value(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = FakeCluster(repaired=False)
    configure_environment(monkeypatch, execute=False)
    monkeypatch.setattr(RUNBOOK, "run_kubectl", cluster.kubectl)

    assert RUNBOOK.main() == 0

    output = capsys.readouterr().out
    event = json.loads(output)
    assert event["status"] == "DRY_RUN"
    assert event["correlationId"] == CORRELATION_ID
    assert SECRET_SENTINEL not in output
    assert not {"patch", "delete", "apply"} & {
        name for name, _ in command_names(cluster)
    }


def test_execute_json_patches_only_bob_then_deletes_exact_ingress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cluster = FakeCluster(repaired=False)
    configure_environment(monkeypatch, execute=True)
    monkeypatch.setattr(RUNBOOK, "run_kubectl", cluster.kubectl)
    monkeypatch.setattr(RUNBOOK, "health_ready", lambda: True)

    assert RUNBOOK.main() == 0

    patch_args = next(
        args for args, _ in cluster.commands if args[:2] == ["patch", "deployment"]
    )
    patch = json.loads(patch_args[patch_args.index("--patch") + 1])
    assert patch_args[2] == RUNBOOK.DEPLOYMENT_NAME
    assert (
        patch_args[patch_args.index("--namespace") + 1] == RUNBOOK.DEPLOYMENT_NAMESPACE
    )
    assert patch_args[patch_args.index("--type") + 1] == "json"
    assert {item["value"]["name"] for item in patch} == {
        BOB_NAME_ENV,
        BOB_APP_ID_ENV,
        BOB_PASSWORD_ENV,
    }
    assert all(item["op"] == "replace" for item in patch)
    assert all("/env/" in item["path"] for item in patch)
    delete_args = next(
        args for args, _ in cluster.commands if args[:2] == ["delete", "ingress"]
    )
    assert delete_args[2] == RUNBOOK.STALE_INGRESS_NAME
    assert (
        delete_args[delete_args.index("--namespace") + 1]
        == RUNBOOK.STALE_INGRESS_NAMESPACE
    )
    assert command_names(cluster).index(("patch", "deployment")) < command_names(
        cluster
    ).index(("delete", "ingress"))


def test_post_patch_health_failure_rolls_back_without_deleting_ingress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cluster = FakeCluster(repaired=False)
    configure_environment(monkeypatch, execute=True)
    monkeypatch.setattr(RUNBOOK, "run_kubectl", cluster.kubectl)
    monkeypatch.setattr(RUNBOOK, "health_ready", lambda: False)

    assert RUNBOOK.main() == 10

    assert ("replace", "--filename") in command_names(cluster)
    assert ("delete", "ingress") not in command_names(cluster)
    assert cluster.ingress_present


def test_failure_after_ingress_delete_rolls_back_and_restores_captured_yaml(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cluster = FakeCluster(repaired=False)
    configure_environment(monkeypatch, execute=True)
    monkeypatch.setattr(RUNBOOK, "run_kubectl", cluster.kubectl)
    health_results = iter([True, False])
    monkeypatch.setattr(RUNBOOK, "health_ready", lambda: next(health_results))

    assert RUNBOOK.main() == 10

    assert ("replace", "--filename") in command_names(cluster)
    assert ("apply", "--filename") in command_names(cluster)
    assert cluster.ingress_present


def test_already_repaired_and_pruned_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = FakeCluster(repaired=True, ingress_present=False)
    configure_environment(monkeypatch, execute=True)
    monkeypatch.setattr(RUNBOOK, "run_kubectl", cluster.kubectl)
    monkeypatch.setattr(RUNBOOK, "health_ready", lambda: True)

    assert RUNBOOK.main() == 0

    event = json.loads(capsys.readouterr().out)
    assert event["idempotentNoOp"] is True
    assert ("patch", "deployment") not in command_names(cluster)
    assert ("delete", "ingress") not in command_names(cluster)
    assert ("replace", "--filename") not in command_names(cluster)


def test_parameter_and_confirmation_contract_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert RUNBOOK.validate_parameters(valid_parameters(False)) is None
    invalid = valid_parameters(False)
    invalid["extra"] = True
    assert "Only execute" in RUNBOOK.validate_parameters(invalid)

    configure_environment(monkeypatch, execute=False)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "CONFIRM SOMETHING ELSE")
    assert RUNBOOK.main() == 4


@pytest.mark.parametrize("slot", [None, True, -1, 1000, "7"])
def test_invalid_slot_is_rejected(slot):
    parameters = valid_parameters(False)
    parameters["botSlotIndex"] = slot
    assert RUNBOOK.validate_parameters(parameters) is not None


def test_missing_slot_is_rejected():
    parameters = valid_parameters(False)
    del parameters["botSlotIndex"]
    assert RUNBOOK.validate_parameters(parameters) is not None


def test_executor_registration_docker_staging_and_runbook_config_are_bound() -> None:
    index = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (REPO / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    payload_manifest = (
        REPO / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    config = (REPO / "config" / "runbooks" / f"{RUNBOOK.RUNBOOK_ID}.yaml").read_text(
        encoding="utf-8"
    )
    assert RUNBOOK.RUNBOOK_ID in index
    assert SCRIPT.name in index
    # The image stages runtime scripts via the payload manifest, not per-file COPY.
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    script_path = f"Scripts/{SCRIPT.name}"
    assert f"{script_path}|{script_path}" in payload_manifest.splitlines()
    assert RUNBOOK.EXPECTED_PHRASE in config
    assert RUNBOOK.DEPLOYMENT_NAME in config
    assert RUNBOOK.STALE_INGRESS_NAME in config
