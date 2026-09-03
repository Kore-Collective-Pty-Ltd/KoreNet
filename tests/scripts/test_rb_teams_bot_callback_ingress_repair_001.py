from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_teams_bot_callback_ingress_repair_001.py"
SPEC = importlib.util.spec_from_file_location("teams_callback_repair", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def ingress() -> dict:
    return {
        "metadata": {
            "name": RUNBOOK.INGRESS,
            "namespace": RUNBOOK.NAMESPACE,
            "annotations": {
                "nginx.ingress.kubernetes.io/auth-url": "http://zero-trust/validate",
                "nginx.ingress.kubernetes.io/auth-snippet": "gate",
                "nginx.ingress.kubernetes.io/auth-response-headers": "X-Correlation-Id",
                "nginx.ingress.kubernetes.io/limit-rps": "50",
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
            },
        },
        "spec": {"rules": [{"host": RUNBOOK.HOST}]},
    }


def test_patch_removes_only_external_auth_annotations() -> None:
    operations = RUNBOOK.repair_patch(ingress())
    assert len(operations) == 3
    assert all(item["op"] == "remove" for item in operations)
    paths = {item["path"] for item in operations}
    assert not any("limit-rps" in path or "ssl-redirect" in path for path in paths)
    assert all("~1" in path for path in paths)


def test_parameter_contract_is_exact_and_non_financial() -> None:
    parameters = {
        "execute": False,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }
    assert RUNBOOK.validate_parameters(parameters) is None
    assert "Only execute" in RUNBOOK.validate_parameters({**parameters, "extra": True})


def test_failed_postcondition_restores_exact_ingress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = ingress()
    calls: list[tuple[list[str], str | None]] = []
    captures = iter(
        [
            (json.dumps(original), original),
            (
                json.dumps(
                    {
                        **original,
                        "metadata": {**original["metadata"], "annotations": {}},
                    }
                ),
                {**original, "metadata": {**original["metadata"], "annotations": {}}},
            ),
        ]
    )
    monkeypatch.setattr(RUNBOOK, "capture_ingress", lambda: next(captures))
    monkeypatch.setattr(RUNBOOK, "apply_patch", lambda operations: None)
    monkeypatch.setattr(
        RUNBOOK, "callback_reaches_application", lambda: (False, 401, "text/html")
    )
    monkeypatch.setattr(
        RUNBOOK,
        "run_kubectl",
        lambda args, input_text=None: calls.append((args, input_text)) or "",
    )

    assert RUNBOOK.execute_repair("2ca2a190-9059-4b75-9494-746579322789", True) == 10
    rollback = next(args for args, _ in calls if args[:2] == ["patch", "ingress"])
    assert rollback[rollback.index("--type=merge") : rollback.index("--type=merge") + 1]
    restored = json.loads(rollback[rollback.index("--patch") + 1])
    assert restored["metadata"]["annotations"] == {
        key: original["metadata"]["annotations"][key]
        for key in RUNBOOK.FORBIDDEN_ANNOTATIONS
    }


def test_executor_packaging_contract() -> None:
    index = (REPO / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (REPO / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    config = (REPO / f"config/runbooks/{RUNBOOK.RUNBOOK_ID}.yaml").read_text(
        encoding="utf-8"
    )
    assert RUNBOOK.RUNBOOK_ID in index
    assert SCRIPT.name in index
    assert SCRIPT.name in dockerfile
    assert RUNBOOK.EXPECTED_PHRASE in config
