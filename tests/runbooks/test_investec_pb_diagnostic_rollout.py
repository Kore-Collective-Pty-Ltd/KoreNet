from __future__ import annotations

import importlib.util
import io
import json
import sys
import urllib.error
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "investec_diagnostic_rollout",
    ROOT / "Scripts" / "rb_investec_pb_diagnostic_rollout_001.py",
)
assert SPEC and SPEC.loader
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)
CID = "1e80138c-42ed-49c8-b799-8de1ef4902f0"


def baseline():
    return {
        "metadata": {
            "name": rb.DEPLOYMENT,
            "namespace": rb.NAMESPACE,
            "uid": rb.DEPLOYMENT_UID,
            "generation": 34,
            "resourceVersion": "123",
        },
        "spec": {
            "replicas": 2,
            "selector": {"matchLabels": {"app": rb.DEPLOYMENT}},
            "template": {
                "spec": {
                    "serviceAccountName": rb.SERVICE_ACCOUNT,
                    "containers": [
                        {
                            "name": rb.CONTAINER,
                            "image": rb.PARENT_IMAGE,
                            "env": [
                                {
                                    "name": "EXISTING",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "existing",
                                            "key": "value",
                                        }
                                    },
                                }
                            ],
                        }
                    ],
                }
            },
        },
        "status": {
            "observedGeneration": 34,
            "replicas": 2,
            "readyReplicas": 2,
            "updatedReplicas": 2,
            "availableReplicas": 2,
        },
    }


def parameters():
    return {
        "image": rb.CANDIDATE_IMAGE,
        "expectedCurrentImage": rb.PARENT_IMAGE,
        "expectedDeploymentUid": rb.DEPLOYMENT_UID,
        "expectedGeneration": 34,
        "expectedSpecSha256": rb.fingerprint(baseline()["spec"]),
        "verificationReceiptSha256": rb.fingerprint(
            json.loads(rb.EVIDENCE.read_text())
        ),
        "executionIntentObject": deepcopy(rb.INTENT),
    }


@pytest.fixture()
def isolated(monkeypatch):
    state = {"deployment": baseline(), "patches": []}

    def command(*args):
        if args[:2] == ("get", "deployment"):
            return json.dumps(state["deployment"])
        return ""

    def patch(kind, name, before, after):
        assert kind == "deployment" and name == rb.DEPLOYMENT
        assert state["deployment"]["spec"] == before["spec"]
        state["patches"].append(deepcopy(after))
        state["deployment"]["spec"] = deepcopy(after["spec"])
        state["deployment"]["metadata"]["generation"] += 1
        state["deployment"]["status"]["observedGeneration"] += 1

    monkeypatch.setattr(rb, "command", command)
    monkeypatch.setattr(rb, "patch_resource", patch)
    monkeypatch.setattr(rb, "verify_owned_pods", Mock())
    monkeypatch.setattr(
        rb,
        "probe",
        Mock(
            return_value={
                "bankAccessValidated": False,
                "providerCode": "invalid_client",
            }
        ),
    )
    return state


def test_dry_run_never_changes_state_or_contacts_bank(isolated):
    assert rb.rollout(parameters(), CID) == {
        "status": "DRY_RUN_VALIDATED",
        "executed": False,
        "bankProbePerformed": False,
    }
    assert isolated["patches"] == []
    rb.probe.assert_not_called()


def test_diagnostic_rejection_is_not_claimed_as_bank_recovery(isolated):
    result = rb.rollout({**parameters(), "execute": True}, CID)
    assert result["status"] == "ROLLED_OUT_DIAGNOSTICS_COLLECTED"
    assert result["diagnostic"]["bankAccessValidated"] is False
    assert result["financialExecution"] is False
    assert len(isolated["patches"]) == 1
    assert isolated["deployment"]["spec"] == rb.image_spec(
        baseline()["spec"], rb.CANDIDATE_IMAGE
    )
    rb.probe.assert_called_once_with(CID)


@pytest.mark.parametrize(
    "key,value",
    [
        ("image", "korenetsacr.azurecr.io/investec-pb:latest"),
        ("expectedCurrentImage", rb.CANDIDATE_IMAGE),
        ("expectedDeploymentUid", "other"),
        ("expectedGeneration", True),
        ("expectedGeneration", 0),
        ("expectedSpecSha256", "short"),
        ("verificationReceiptSha256", "0" * 64),
        ("execute", "true"),
        ("namespace", "other"),
        ("url", "https://other.invalid"),
    ],
)
def test_invalid_parameters_fail_before_cluster_access(monkeypatch, key, value):
    read = Mock(side_effect=AssertionError("cluster access forbidden"))
    monkeypatch.setattr(rb, "deployment", read)
    with pytest.raises(rb.RunbookError):
        rb.rollout({**parameters(), key: value}, CID)
    read.assert_not_called()


@pytest.mark.parametrize(
    "key,value",
    [
        ("movesMoney", True),
        ("financialExecution", True),
        ("setsCustomerVisible", True),
        ("requestedAction", "PAY"),
        ("runbookId", "OTHER"),
        ("extra", False),
    ],
)
def test_intent_effects_cannot_be_widened(key, value):
    p = parameters()
    p["executionIntentObject"][key] = value
    with pytest.raises(rb.RunbookError):
        rb.validate(p)


@pytest.mark.parametrize(
    "mutation",
    [
        "uid",
        "generation",
        "image",
        "env",
        "replicas",
        "service-account",
        "gitops",
        "helm",
    ],
)
def test_baseline_drift_refuses_without_patching(isolated, mutation):
    d = isolated["deployment"]
    if mutation == "uid":
        d["metadata"]["uid"] = "other"
    elif mutation == "generation":
        d["metadata"]["generation"] += 1
    elif mutation == "image":
        d["spec"]["template"]["spec"]["containers"][0]["image"] = rb.CANDIDATE_IMAGE
    elif mutation == "env":
        d["spec"]["template"]["spec"]["containers"][0]["env"] = []
    elif mutation == "replicas":
        d["spec"]["replicas"] = 3
    elif mutation == "service-account":
        d["spec"]["template"]["spec"]["serviceAccountName"] = "other"
    elif mutation == "gitops":
        d["metadata"]["annotations"] = {"argocd.argoproj.io/tracking-id": "owner"}
    else:
        d["metadata"]["labels"] = {"app.kubernetes.io/managed-by": "Helm"}
    with pytest.raises(rb.RunbookError):
        rb.rollout({**parameters(), "execute": True}, CID)
    assert isolated["patches"] == []


def test_failed_candidate_rolls_back_and_verifies_original(isolated, monkeypatch):
    real = rb.verify_rollout

    def verify(spec, generation, image):
        if image == rb.CANDIDATE_IMAGE:
            raise rb.RunbookError("candidate unhealthy")
        real(spec, generation, image)

    monkeypatch.setattr(rb, "verify_rollout", verify)
    with pytest.raises(rb.RunbookError, match="recovery=ROLLED_BACK"):
        rb.rollout({**parameters(), "execute": True}, CID)
    assert len(isolated["patches"]) == 2
    assert isolated["deployment"]["spec"] == baseline()["spec"]
    assert isolated["deployment"]["metadata"]["generation"] == 36


def test_concurrent_change_is_never_overwritten_by_rollback(isolated, monkeypatch):
    def verify(*args):
        isolated["deployment"]["spec"]["template"]["spec"]["containers"][0]["env"] = [
            {"name": "NEW"}
        ]
        raise rb.RunbookError("concurrent change")

    monkeypatch.setattr(rb, "verify_rollout", verify)
    with pytest.raises(rb.RunbookError, match="rollback unverified"):
        rb.rollout({**parameters(), "execute": True}, CID)
    assert len(isolated["patches"]) == 1


def test_post_rollout_probe_failure_uses_guarded_rollback(isolated, monkeypatch):
    monkeypatch.setattr(
        rb, "probe", Mock(side_effect=rb.RunbookError("probe unavailable"))
    )
    with pytest.raises(rb.RunbookError, match="recovery=ROLLED_BACK"):
        rb.rollout({**parameters(), "execute": True}, CID)
    assert isolated["deployment"]["spec"] == baseline()["spec"]


def test_repeated_execution_cannot_patch_or_probe_again(isolated):
    p = {**parameters(), "execute": True}
    rb.rollout(p, CID)
    with pytest.raises(rb.RunbookError, match="baseline changed"):
        rb.rollout(p, CID)
    assert len(isolated["patches"]) == 1
    assert rb.probe.call_count == 1


def test_shared_patch_fences_uid_resource_version_and_complete_spec(monkeypatch):
    import rb_gadget_portal_rollout_001 as shared

    calls = []
    monkeypatch.setattr(shared, "command", lambda *args: calls.append(args))
    before = baseline()
    after = deepcopy(before)
    after["spec"] = rb.image_spec(before["spec"], rb.CANDIDATE_IMAGE)
    shared.patch_resource("deployment", rb.DEPLOYMENT, before, after)
    patch = json.loads(calls[0][-1])
    assert [entry["path"] for entry in patch[:3]] == [
        "/metadata/uid",
        "/metadata/resourceVersion",
        "/spec",
    ]
    assert patch[-1] == {"op": "replace", "path": "/spec", "value": after["spec"]}


def owned_resources():
    replica_set = {
        "kind": "ReplicaSet",
        "metadata": {
            "uid": "rs-1",
            "ownerReferences": [{"uid": rb.DEPLOYMENT_UID, "controller": True}],
        },
    }
    pods = [
        {
            "kind": "Pod",
            "metadata": {
                "name": f"test-{i}",
                "ownerReferences": [{"uid": "rs-1", "controller": True}],
            },
            "spec": {
                "serviceAccountName": rb.SERVICE_ACCOUNT,
                "containers": [
                    {"name": rb.CONTAINER, "image": rb.CANDIDATE_IMAGE},
                ],
            },
            "status": {
                "phase": "Running",
                "conditions": [{"type": "Ready", "status": "True"}],
                "containerStatuses": [
                    {"name": rb.CONTAINER, "ready": True, "imageID": rb.CANDIDATE_IMAGE}
                ],
            },
        }
        for i in range(2)
    ]
    return [replica_set, *pods]


def test_owned_ready_pods_are_verified_against_runtime_digest(monkeypatch):
    resources = owned_resources()
    monkeypatch.setattr(rb, "command", lambda *args: json.dumps({"items": resources}))
    rb.verify_owned_pods(baseline(), rb.CANDIDATE_IMAGE)


@pytest.mark.parametrize(
    "mutation",
    [
        "extra-pod",
        "missing-pod",
        "owner",
        "terminating",
        "service-account",
        "container-image",
        "runtime-digest",
        "readiness",
    ],
)
def test_owned_pod_mismatches_fail_closed(monkeypatch, mutation):
    resources = owned_resources()
    pod = resources[1]
    if mutation == "extra-pod":
        resources.append(deepcopy(pod))
    elif mutation == "missing-pod":
        resources.pop()
    elif mutation == "owner":
        pod["metadata"]["ownerReferences"][0]["uid"] = "other"
    elif mutation == "terminating":
        pod["metadata"]["deletionTimestamp"] = "2026-01-01T00:00:00Z"
    elif mutation == "service-account":
        pod["spec"]["serviceAccountName"] = "other"
    elif mutation == "container-image":
        pod["spec"]["containers"][0]["image"] = rb.PARENT_IMAGE
    elif mutation == "runtime-digest":
        pod["status"]["containerStatuses"][0]["imageID"] = rb.PARENT_IMAGE
    else:
        pod["status"]["containerStatuses"][0]["ready"] = False
    monkeypatch.setattr(rb, "command", lambda *args: json.dumps({"items": resources}))
    with pytest.raises(rb.RunbookError):
        rb.verify_owned_pods(baseline(), rb.CANDIDATE_IMAGE)


def health_responses(result):
    return [
        (200, {"service": "investec-pb", "status": "ok"}),
        (200, {"credentialsPresent": True, "bankAccessChecked": False}),
        result,
    ]


def test_successful_bank_probe_returns_counts_not_account_details(monkeypatch):
    responses = iter(
        health_responses(
            (
                200,
                {
                    "correlationId": CID,
                    "data": {
                        "data": {
                            "accounts": [
                                {
                                    "accountId": "PRIVATE_ACCOUNT_ID",
                                    "accountNumber": "PRIVATE_ACCOUNT_NUMBER",
                                }
                            ]
                        },
                    },
                },
            )
        )
    )
    paths = []

    def read(path, cid):
        assert cid == CID
        paths.append(path)
        return next(responses)

    monkeypatch.setattr(rb, "read_json", read)
    result = rb.probe(CID)
    assert result == {"bankAccessValidated": True, "accountCount": 1, "httpStatus": 200}
    assert paths == ["/health", "/readyz", "/api/v1/accounts"]
    assert "PRIVATE" not in str(result)


def test_rejected_probe_persists_only_allowlisted_fields(monkeypatch):
    diagnostics = {
        "stage": "oauth-token",
        "providerCode": "invalid_client",
        "providerRequestId": None,
        "providerResponseFormat": "json",
        "privateRawBody": "PRIVATE_TOKEN",
    }
    responses = iter(
        health_responses(
            (
                503,
                {
                    "detail": {
                        "correlationId": CID,
                        "error": "PRIVATE_RESPONSE",
                        "diagnostics": diagnostics,
                    }
                },
            )
        )
    )
    monkeypatch.setattr(rb, "read_json", lambda *args: next(responses))
    result = rb.probe(CID)
    assert result["bankAccessValidated"] is False
    assert result["providerCode"] == "invalid_client"
    assert "PRIVATE" not in str(result)


@pytest.mark.parametrize(
    "mutation", ["correlation", "code", "request-id", "stage", "format"]
)
def test_untrusted_probe_fields_fail_closed(monkeypatch, mutation):
    diag = {
        "stage": "oauth-token",
        "providerCode": None,
        "providerRequestId": None,
        "providerResponseFormat": "json",
    }
    body = {"detail": {"correlationId": CID, "diagnostics": diag}}
    if mutation == "correlation":
        body["detail"]["correlationId"] = "OTHER"
    else:
        key = {
            "code": "providerCode",
            "request-id": "providerRequestId",
            "stage": "stage",
            "format": "providerResponseFormat",
        }[mutation]
        diag[key] = "PRIVATE_UNTRUSTED"
    responses = iter(health_responses((503, body)))
    monkeypatch.setattr(rb, "read_json", lambda *args: next(responses))
    with pytest.raises((rb.RunbookError, ValueError)) as error:
        rb.probe(CID)
    assert "PRIVATE_UNTRUSTED" not in str(error.value)


def test_http_error_response_is_read_only_and_bounded(monkeypatch):
    def open_request(request, timeout):
        assert request.method == "GET" and timeout == 20
        assert request.full_url == rb.ORIGIN + "/api/v1/accounts"
        raise urllib.error.HTTPError(
            request.full_url,
            503,
            "unavailable",
            {},
            io.BytesIO(b'{"detail":{}}'),
        )

    opener = Mock()
    opener.open.side_effect = open_request
    monkeypatch.setattr(rb.urllib.request, "build_opener", lambda *_args: opener)
    assert rb.read_json("/api/v1/accounts", CID) == (503, {"detail": {}})


def test_probe_does_not_follow_redirects_to_other_services():
    request = rb.urllib.request.Request(rb.ORIGIN + "/health")
    assert (
        rb.NoRedirect().redirect_request(
            request, None, 302, "redirect", {}, "https://other.invalid"
        )
        is None
    )


def test_malformed_account_collection_does_not_assert_bank_recovery(monkeypatch):
    responses = iter(
        health_responses(
            (
                200,
                {
                    "correlationId": CID,
                    "data": {"data": {"accounts": [{}]}},
                },
            )
        )
    )
    monkeypatch.setattr(rb, "read_json", lambda *args: next(responses))
    with pytest.raises(rb.RunbookError, match="account collection"):
        rb.probe(CID)


def test_main_requires_enablement_and_exact_confirmation(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", CID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rb.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "yes")
    monkeypatch.setenv(rb.ENABLE_FLAG, "true")
    action = Mock(side_effect=AssertionError("execution must stay gated"))
    monkeypatch.setattr(rb, "rollout", action)
    assert rb.main() == 1
    action.assert_not_called()
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["correlationId"] == CID and receipt["severity"] == "HIGH"
