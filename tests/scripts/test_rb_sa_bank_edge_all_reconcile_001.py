import hashlib
import importlib.util
import json
import os
import tempfile
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_all_reconcile_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_edge_all_reconcile", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def parameters(**intent_updates):
    bindings = {}
    for slug, namespace in MODULE.STACKS.BANKS.items():
        path = MODULE.STACKS.config_path(slug)
        bindings[slug] = {
            "namespace": namespace,
            "valuesPath": str(path),
            "valuesSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    intent = {
        "runbookId": MODULE.RUNBOOK_ID,
        "requestedAction": "RECONCILE_SA_BANK_EDGE_STACKS",
        "verificationOnly": False,
        "movesMoney": False,
        "submitsBankInstructions": False,
        "executeMode": False,
        **intent_updates,
    }
    return {"bindings": bindings, "executionIntentObject": intent, "execute": False}


def environment(monkeypatch, params):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-correlation")
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))


def test_all_twenty_one_bindings_are_required_and_hash_bound():
    valid = parameters()
    assert MODULE.validate_intent(valid["executionIntentObject"]) == {"execute": False}
    assert MODULE.validate_bindings(valid["bindings"]) is not None
    valid["bindings"].pop("absa")
    assert MODULE.validate_bindings(valid["bindings"]) is None


def test_execution_intent_rejects_money_or_bank_instructions():
    for field, value in [
        ("movesMoney", True),
        ("submitsBankInstructions", True),
        ("verificationOnly", True),
    ]:
        assert (
            MODULE.validate_intent(
                {**parameters()["executionIntentObject"], field: value}
            )
            is None
        )


def test_binding_digest_change_is_rejected():
    valid = parameters()
    valid["bindings"]["absa"]["valuesSha256"] = "0" * 64
    assert MODULE.validate_bindings(valid["bindings"]) is None


def test_dry_run_never_calls_helm_upgrade(monkeypatch, capsys):
    calls = []
    temporary = tempfile.TemporaryDirectory()
    plan = {
        slug: {
            "namespace": namespace,
            "secretPrerequisites": [],
            "renderedBytes": 0,
            "diff": {"sha256": "0" * 64, "objectCount": 0},
        }
        for slug, namespace in MODULE.STACKS.BANKS.items()
    }
    monkeypatch.setattr(
        MODULE.STACKS, "prepare_plan", lambda *args, **kwargs: (plan, temporary)
    )
    monkeypatch.setattr(
        MODULE.STACKS, "ensure_kubeconfig", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        MODULE.STACKS, "write_evidence", lambda *args: Path("evidence.json")
    )
    monkeypatch.setattr(
        MODULE.STACKS, "helm_upgrade", lambda *args, **kwargs: calls.append(args)
    )
    environment(monkeypatch, parameters())
    assert MODULE.main() == 0
    assert calls == []
    assert json.loads(capsys.readouterr().out)["status"] == "PREPARED"
    temporary.cleanup()


def test_execute_mode_calls_helm_upgrade_per_bank(monkeypatch, capsys):
    calls = []
    temporary = tempfile.TemporaryDirectory()
    plan = {
        slug: {
            "namespace": namespace,
            "secretPrerequisites": [],
            "renderedBytes": 0,
            "diff": {"sha256": "0" * 64, "objectCount": 0},
        }
        for slug, namespace in MODULE.STACKS.BANKS.items()
    }
    monkeypatch.setattr(
        MODULE.STACKS, "prepare_plan", lambda *args, **kwargs: (plan, temporary)
    )
    monkeypatch.setattr(
        MODULE.STACKS, "ensure_kubeconfig", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        MODULE.STACKS, "write_evidence", lambda *args: Path("evidence.json")
    )
    monkeypatch.setattr(
        MODULE.STACKS,
        "helm_release_state",
        lambda *args, **kwargs: {
            "status": "deployed",
            "storageDriver": "configmap",
            "revision": "1",
        },
    )
    monkeypatch.setattr(
        MODULE.STACKS, "read_yaml_file", lambda path: {"bank": {"slug": "x"}}
    )
    monkeypatch.setattr(
        MODULE.STACKS, "helm_upgrade", lambda *args, **kwargs: calls.append(kwargs)
    )
    monkeypatch.setattr(
        MODULE.STACKS,
        "verify_bank",
        lambda *args: {"namespace": args[1], "helmStatus": "deployed"},
    )
    params = parameters()
    params["executionIntentObject"]["executeMode"] = True
    params["execute"] = True
    environment(monkeypatch, params)
    assert MODULE.main() == 0
    assert len(calls) == len(MODULE.STACKS.BANKS)
    assert all(call.get("take_ownership") is False for call in calls)
    temporary.cleanup()


def test_executor_approval_envelope_is_not_read_or_asserted(monkeypatch):
    environment(monkeypatch, parameters())
    monkeypatch.setenv(
        "KORENET_APPROVAL_ENVELOPE_JSON", json.dumps({"signature": "test-only"})
    )
    assert "KORENET_APPROVAL_ENVELOPE_JSON" not in Path(MODULE_PATH).read_text(
        encoding="utf-8"
    )


def test_confirmation_mismatch_never_prepares_plan(monkeypatch):
    called = []
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test")
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters()))
    monkeypatch.setattr(
        MODULE.STACKS, "prepare_plan", lambda *args, **kwargs: called.append(True)
    )
    assert MODULE.main() == 2
    assert called == []


def test_missing_runbook_id_is_rejected(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    assert MODULE.main() == 2
