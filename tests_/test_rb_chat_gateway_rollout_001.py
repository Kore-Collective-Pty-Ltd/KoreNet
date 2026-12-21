import copy
import importlib.util
import json
import sys
import urllib.error
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "chat_rollout", ROOT / "Scripts" / "rb_chat_gateway_rollout_001.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)
UID = "c4fd7cc5-f462-46a7-b872-78cb296c2587"
CID = "04a43431-09ee-4fe2-8644-236081bdf60f"
OLD = "korenetsacr.azurecr.io/chat-gateway:77.7.7@sha256:" + "a" * 64


def baseline():
    return {
        "metadata": {"uid": UID, "resourceVersion": "1", "generation": 1},
        "spec": {
            "replicas": 2,
            "template": {
                "spec": {"containers": [{"name": "chat-gateway", "image": OLD}]}
            },
        },
        "status": {
            "readyReplicas": 2,
            "updatedReplicas": 2,
            "availableReplicas": 2,
            "observedGeneration": 1,
        },
    }


def parameters(execute=False):
    return {
        "image": rb.APPROVED_IMAGE,
        "expectedCurrentImage": OLD,
        "expectedDeploymentUid": UID,
        "expectedDeploymentSpecSha256": rb.fingerprint(baseline()["spec"]),
        "execute": execute,
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": rb.ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


@pytest.fixture
def state(monkeypatch):
    value = baseline()
    mutations = []
    monkeypatch.setattr(rb, "deployment", lambda: copy.deepcopy(value))

    def patch(before, after):
        assert before["spec"] == value["spec"]
        value["spec"] = copy.deepcopy(after["spec"])
        mutations.append(copy.deepcopy(after["spec"]))

    monkeypatch.setattr(rb, "patch", patch)
    monkeypatch.setattr(rb, "verify_delivery", Mock())
    monkeypatch.setattr(rb, "verify_deployment", Mock())
    monkeypatch.setattr(rb, "verify_public", Mock())
    return value, mutations


def test_dry_run_never_mutates_or_notifies(state):
    assert rb.rollout(parameters(), CID)["status"] == "DRY_RUN_VALIDATED"
    assert not state[1]
    rb.verify_delivery.assert_not_called()


@pytest.mark.parametrize(
    "key,value",
    [
        ("image", "chat:latest"),
        ("image", rb.APPROVED_IMAGE[:-1] + "b"),
        ("execute", "true"),
        ("namespace", "default"),
        ("expectedDeploymentUid", "invalid"),
        ("expectedDeploymentSpecSha256", "bad"),
    ],
)
def test_invalid_parameters_fail_before_cluster_access(monkeypatch, key, value):
    read = Mock()
    monkeypatch.setattr(rb, "deployment", read)
    p = parameters()
    p[key] = value
    with pytest.raises((rb.RunbookError, ValueError)):
        rb.rollout(p, CID)
    read.assert_not_called()


@pytest.mark.parametrize("fault", ["uid", "spec", "unready", "gitops"])
def test_concurrency_or_bad_baseline_refuses_mutation(state, fault):
    current = state[0]
    if fault == "uid":
        current["metadata"]["uid"] = "replacement"
    elif fault == "spec":
        current["spec"]["template"]["spec"]["other"] = "changed"
    elif fault == "unready":
        current["status"]["readyReplicas"] = 1
    else:
        current["metadata"]["annotations"] = {
            "argocd.argoproj.io/tracking-id": "tracked"
        }
    with pytest.raises(rb.RunbookError):
        rb.rollout(parameters(True), CID)
    assert not state[1]


def test_success_only_changes_image(state):
    assert rb.rollout(parameters(True), CID)["status"] == "ROLLED_OUT"
    assert rb.image(state[0]) == rb.APPROVED_IMAGE
    assert len(state[1]) == 1


def test_public_failure_restores_full_spec(state):
    rb.verify_public.side_effect = rb.RunbookError("failed check")
    with pytest.raises(rb.RunbookError, match="original full deployment spec restored"):
        rb.rollout(parameters(True), CID)
    assert state[0]["spec"] == baseline()["spec"]
    assert len(state[1]) == 2


def test_ambiguous_patch_recovers_owned_state(state, monkeypatch):
    original = rb.patch
    first = True

    def ambiguous(before, after):
        nonlocal first
        original(before, after)
        if first:
            first = False
            raise rb.RunbookError("lost response")

    monkeypatch.setattr(rb, "patch", ambiguous)
    with pytest.raises(rb.RunbookError, match="original full deployment spec restored"):
        rb.rollout(parameters(True), CID)
    assert state[0]["spec"] == baseline()["spec"]


def test_rollback_does_not_overwrite_concurrent_work(state):
    def fail():
        state[0]["spec"]["concurrent"] = True
        raise rb.RunbookError("verification failed")

    rb.verify_public.side_effect = fail
    with pytest.raises(rb.RunbookError, match="rollback requires review"):
        rb.rollout(parameters(True), CID)
    assert state[0]["spec"]["concurrent"] is True
    assert len(state[1]) == 1


def test_delivery_failure_prevents_rollout(state):
    rb.verify_delivery.side_effect = rb.RunbookError("topic full")
    with pytest.raises(rb.RunbookError, match="topic full"):
        rb.rollout(parameters(True), CID)
    assert not state[1]


def test_patch_cas_tests_full_baseline(monkeypatch):
    command = Mock()
    monkeypatch.setattr(rb, "command", command)
    rb.patch(baseline(), baseline())
    args = command.call_args.args
    assert args[:5] == ("patch", "deployment", "chat-gateway", "-n", "korenet-copilot")
    operations = json.loads(args[-1])
    assert [p["path"] for p in operations[:3]] == [
        "/metadata/uid",
        "/metadata/resourceVersion",
        "/spec",
    ]


def test_missing_confirmation_never_touches_cluster(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", CID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rb.RUNBOOK_ID)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    read = Mock()
    monkeypatch.setattr(rb, "deployment", read)
    assert rb.main() == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"
    read.assert_not_called()


def test_public_verification_requires_real_bundle_and_anonymous_denial(monkeypatch):
    monkeypatch.setattr(
        rb,
        "http_json",
        Mock(
            side_effect=[
                {"service": "chat-gateway"},
                {
                    "enabled": True,
                    "tenantId": "tenant",
                    "clientId": "client",
                    "audience": "audience",
                    "scopes": ["scope"],
                },
            ]
        ),
    )

    def read(url):
        if url == rb.ORIGIN + "/":
            return b'<title>KoreNet Chat</title><script type="module" src="/assets/index-test.js"></script>'
        if url.endswith(".js"):
            return b"Global Audit OmegaFinal /api/audit/workspace"
        cause = urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)
        raise rb.RunbookError("HTTP verification failed (401)") from cause

    monkeypatch.setattr(rb, "http_bytes", read)
    rb.verify_public()


def test_public_verification_rejects_missing_authentication_configuration(monkeypatch):
    monkeypatch.setattr(
        rb,
        "http_json",
        Mock(
            side_effect=[
                {"service": "chat-gateway"},
                {"enabled": False},
            ]
        ),
    )
    with pytest.raises(rb.RunbookError, match="delegated authentication"):
        rb.verify_public()


def test_delivery_checks_both_sinks_and_rejects_false_receipts(monkeypatch):
    post = Mock(
        side_effect=[
            rb.RunbookError("topic full"),
            {"status": "DELIVERY_FAILED", "message": {"delivered": False}},
        ]
    )
    monkeypatch.setattr(rb, "http_json", post)
    with pytest.raises(rb.RunbookError, match="EventBus:.*Teams:"):
        rb.verify_delivery(CID)
    assert post.call_count == 2
