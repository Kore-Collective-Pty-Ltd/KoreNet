from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_omegafinal_product_fabric_consumers_rollout_001.py"


def _load():
    spec = importlib.util.spec_from_file_location("consumer_wiring", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runbook = _load()
DIGEST = "a" * 64


def parameters(execute=True):
    return {
        "contractSha256": DIGEST,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "WIRE_OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def resource(container, wired=False):
    pod = {"containers": [{"name": container}], "volumes": []}
    if wired:
        patch = runbook.desired_patch(container)["spec"]["template"]["spec"]
        pod = patch
    return {
        "spec": {"template": {"metadata": {"labels": {"app": container}}, "spec": pod}}
    }


def configmap():
    return {
        "immutable": True,
        "metadata": {"annotations": {"korenet.io/contract-sha256": DIGEST}},
    }


def test_patch_is_exact_and_non_financial():
    patch = runbook.desired_patch("crm-portal")
    pod = patch["spec"]["template"]["spec"]
    assert set(pod) == {"containers", "volumes"}
    assert runbook.is_wired({"spec": {"template": {"spec": pod}}}, "crm-portal")
    assert "image" not in json.dumps(patch)


def test_dry_run_patches_only_unwired_targets(monkeypatch, capsys):
    values = {("configmap", runbook.CONFIG_MAP): configmap()}
    for kind, name, container in runbook.TARGETS:
        values[(kind, name)] = resource(container, wired=name == "crm-portal")
    calls = []
    monkeypatch.setattr(runbook, "get_json", lambda kind, name: values[(kind, name)])
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args: calls.append(args)
        or runbook.subprocess.CompletedProcess(args, 0, "ok", ""),
    )

    assert runbook.execute(parameters(False), "corr") == 0
    dry_runs = [call for call in calls if "--dry-run=server" in call]
    assert len(dry_runs) == 2
    assert not any("rollout" in call for call in calls)
    assert '"mode": "DRY_RUN"' in capsys.readouterr().out


def test_apply_verifies_all_targets(monkeypatch, capsys):
    states = {
        (kind, name): resource(container) for kind, name, container in runbook.TARGETS
    }

    def get_json(kind, name):
        if kind == "configmap":
            return configmap()
        return states[(kind, name)]

    def fake_run(args):
        if "patch" in args and "--dry-run=server" not in args:
            kind, name = args[4], args[5]
            container = next(
                item[2] for item in runbook.TARGETS if item[:2] == (kind, name)
            )
            states[(kind, name)] = resource(container, True)
        return runbook.subprocess.CompletedProcess(args, 0, "ok", "")

    monkeypatch.setattr(runbook, "get_json", get_json)
    monkeypatch.setattr(runbook, "run", fake_run)
    assert runbook.execute(parameters(), "corr") == 0
    assert all(
        runbook.is_wired(states[(kind, name)], container)
        for kind, name, container in runbook.TARGETS
    )
    assert '"mode": "APPLIED"' in capsys.readouterr().out


def test_failure_restores_exact_templates_in_reverse_order(monkeypatch):
    states = {
        (kind, name): resource(container) for kind, name, container in runbook.TARGETS
    }
    restored = []
    rollout_count = 0

    def get_json(kind, name):
        if kind == "configmap":
            return configmap()
        return states[(kind, name)]

    def fake_run(args):
        nonlocal rollout_count
        if (
            "patch" in args
            and "--dry-run=server" not in args
            and "--type=strategic" in args
        ):
            kind, name = args[4], args[5]
            container = next(
                item[2] for item in runbook.TARGETS if item[:2] == (kind, name)
            )
            states[(kind, name)] = resource(container, True)
        if "rollout" in args:
            rollout_count += 1
            if rollout_count == 2:
                return runbook.subprocess.CompletedProcess(args, 1, "", "failed")
        if "--type=json" in args:
            restored.append((args[4], args[5]))
        return runbook.subprocess.CompletedProcess(args, 0, "ok", "")

    monkeypatch.setattr(runbook, "get_json", get_json)
    monkeypatch.setattr(runbook, "run", fake_run)
    with pytest.raises(runbook.RunbookError, match="rollout failed"):
        runbook.execute(parameters(), "corr")
    assert restored == [("statefulset", "ncd-portal"), ("deployment", "crm-portal")]


def test_wrong_digest_and_intent_fail_before_workload_reads(monkeypatch):
    calls = []
    monkeypatch.setattr(
        runbook,
        "get_json",
        lambda kind, name: calls.append((kind, name)) or configmap(),
    )
    bad = parameters(False)
    bad["contractSha256"] = "0" * 64
    with pytest.raises(runbook.RunbookError, match="digest"):
        runbook.execute(bad, "corr")
    assert calls == [("configmap", runbook.CONFIG_MAP)]

    calls.clear()
    bad = parameters(False)
    bad["executionIntentObject"]["movesMoney"] = True
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.execute(bad, "corr")
    assert calls == []
