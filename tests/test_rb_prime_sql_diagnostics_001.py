import copy
import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
spec = importlib.util.spec_from_file_location(
    "prime_diagnostics", ROOT / "Scripts" / "rb_prime_sql_diagnostics_001.py"
)
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


def fixture(monkeypatch):
    current = {
        "metadata": {
            "uid": "known-uid",
            "resourceVersion": "1",
            "name": "korenet-prime",
        },
        "spec": {
            "replicas": 1,
            "template": {
                "spec": {"containers": [{"name": "korenet-prime", "image": "old"}]}
            },
        },
        "status": {"readyReplicas": 0},
    }
    params = {
        "image": rb.IMAGE,
        "expectedDeploymentUid": "known-uid",
        "expectedSpecSha256": rb.fingerprint(current["spec"]),
        "execute": True,
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": "INSTALL_PRIME_SQLSTATE_DIAGNOSTICS",
            "movesMoney": False,
            "setsCustomerVisible": False,
        },
    }
    state = copy.deepcopy(current)
    reads = Mock(side_effect=lambda *a, **k: copy.deepcopy(state))

    def kube(*args):
        assert args[:3] == ("patch", "deployment", "korenet-prime")
        operations = json.loads(args[args.index("-p") + 1])
        assert operations[0]["value"] == "known-uid"
        assert operations[1]["value"] == "1"
        assert operations[2]["value"] == current["spec"]
        state["spec"] = operations[3]["value"]
        state["metadata"]["generation"] = 26

    mutate = Mock(side_effect=kube)
    gate = Mock()
    monkeypatch.setattr(rb, "resource", reads)
    monkeypatch.setattr(rb, "kube", mutate)
    monkeypatch.setattr(rb, "commit_allowed", gate)
    monkeypatch.setattr(rb, "admission_preview", lambda c, d: d)
    return params, state, reads, mutate, gate


def test_image_only_install_on_unavailable_baseline_never_claims_healing(monkeypatch):
    params, state, reads, mutate, gate = fixture(monkeypatch)
    result = rb.install(params)
    assert result["status"] == "COMPLETED"
    assert result["serviceHealed"] is False
    assert result["readinessVerified"] is False
    assert state["spec"]["template"]["spec"]["containers"][0]["image"] == rb.IMAGE
    gate.assert_called_once()
    mutate.assert_called_once()


def test_dry_run_never_calls_gate_or_mutates(monkeypatch):
    params, _, _, mutate, gate = fixture(monkeypatch)
    params["execute"] = False
    assert rb.install(params)["status"] == "DRY_RUN_VALIDATED"
    mutate.assert_not_called()
    gate.assert_not_called()


@pytest.mark.parametrize(
    "fault", ["image", "uid", "spec", "extra", "boolean", "intent"]
)
def test_invalid_scope_and_changed_baselines_fail_closed(monkeypatch, fault):
    params, _, _, mutate, _ = fixture(monkeypatch)
    if fault == "image":
        params["image"] = "unreviewed"
    elif fault == "uid":
        params["expectedDeploymentUid"] = "other"
    elif fault == "spec":
        params["expectedSpecSha256"] = "0" * 64
    elif fault == "extra":
        params["namespace"] = "other"
    elif fault == "boolean":
        params["execute"] = "true"
    else:
        params["executionIntentObject"]["movesMoney"] = 0
    with pytest.raises(rb.BackendRepairError):
        rb.install(params)
    mutate.assert_not_called()


def test_revoked_or_expired_approval_refuses_write(monkeypatch):
    params, _, _, mutate, gate = fixture(monkeypatch)
    gate.side_effect = rb.BackendRepairError("Approval expired")
    with pytest.raises(rb.BackendRepairError, match="expired"):
        rb.install(params)
    mutate.assert_not_called()


def test_concurrent_change_after_patch_is_not_reported_as_success(monkeypatch):
    params, state, _, mutate, _ = fixture(monkeypatch)
    original = mutate.side_effect

    def concurrent(*args):
        original(*args)
        state["spec"]["replicas"] = 2

    mutate.side_effect = concurrent
    with pytest.raises(rb.BackendRepairError, match="not verified"):
        rb.install(params)
