import copy
import hashlib
import importlib.util
import json
import urllib.error
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "gadget_portal_rollout", ROOT / "Scripts" / "rb_gadget_portal_rollout_001.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)
CID = "ced73478-4b03-4178-9b8f-bcd4907c6065"
OLD = "korenetsacr.azurecr.io/gadget-portal:77.7.7@sha256:" + "a" * 64


def deployment():
    return {
        "metadata": {
            "uid": "1e3d2235-2b9a-4b8e-b8eb-2d60f8f1919c",
            "resourceVersion": "5",
            "generation": 2,
        },
        "spec": {
            "replicas": 2,
            "template": {
                "metadata": {"labels": {"app": "gadget-portal"}},
                "spec": {"containers": [{"name": "gadget-portal", "image": OLD}]},
            },
        },
        "status": {
            "readyReplicas": 2,
            "availableReplicas": 2,
            "updatedReplicas": 2,
            "observedGeneration": 2,
        },
    }


def ingress():
    return {
        "metadata": {
            "uid": "3e34cab2-42dc-4407-a078-a0a31e3c764f",
            "resourceVersion": "7",
            "namespace": "default",
            "name": "inspectorgadget",
            "annotations": {
                rb.APP_ROOT: "/swagger/index.html",
                "preserved-header": "existing",
            },
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [rb.HOST], "secretName": "wildcardcloudcert-fullchain"}],
            "rules": [
                {
                    "host": rb.HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": "inspectorgadget",
                                        "port": {"number": 8080},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
        },
    }


def parameters(execute=False):
    return {
        "image": rb.APPROVED_IMAGE,
        "expectedCurrentImage": OLD,
        "expectedDeploymentUid": deployment()["metadata"]["uid"],
        "expectedDeploymentSpecSha256": rb.fingerprint(deployment()["spec"]),
        "expectedIngressUid": ingress()["metadata"]["uid"],
        "expectedIngressSnapshotSha256": rb.fingerprint(rb.ingress_snapshot(ingress())),
        "expectedProductFabricSha256": "b" * 64,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": rb.ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


@pytest.fixture
def cluster(monkeypatch):
    state = {
        "deployment": deployment(),
        "ingress": ingress(),
        "service": {
            "metadata": {"uid": "service-id", "resourceVersion": "1"},
            "spec": {
                "selector": {"app": "gadget-portal"},
                "ports": [{"port": 80, "targetPort": 8080}],
            },
        },
    }
    patches = []

    def read(kind, name):
        assert (
            name
            == {
                "deployment": rb.DEPLOYMENT,
                "ingress": rb.INGRESS,
                "service": rb.SERVICE,
            }[kind]
        )
        return copy.deepcopy(state[kind])

    def patch(kind, name, before, after):
        assert name in (rb.DEPLOYMENT, rb.INGRESS)
        assert before["metadata"]["uid"] == state[kind]["metadata"]["uid"]
        assert (
            before["metadata"]["resourceVersion"]
            == state[kind]["metadata"]["resourceVersion"]
        )
        assert before["spec"] == state[kind]["spec"]
        state[kind] = copy.deepcopy(after)
        state[kind]["metadata"]["resourceVersion"] = str(
            int(before["metadata"]["resourceVersion"]) + 1
        )
        patches.append((kind, copy.deepcopy(after)))

    monkeypatch.setattr(rb, "resource", read)
    monkeypatch.setattr(
        rb, "command", Mock(return_value=json.dumps({"items": [ingress()]}))
    )
    monkeypatch.setattr(rb, "patch_resource", patch)
    monkeypatch.setattr(rb, "verify_dependencies", Mock())
    monkeypatch.setattr(rb, "verify_delivery", Mock())
    monkeypatch.setattr(rb, "verify_deployment", Mock())
    monkeypatch.setattr(rb, "verify_public", Mock())
    return state, patches, patch


def test_dry_run_never_patches_or_posts_notifications(cluster):
    assert rb.rollout(parameters(), CID) == {
        "status": "DRY_RUN_VALIDATED",
        "executed": False,
    }
    assert cluster[1] == []
    rb.verify_delivery.assert_not_called()


@pytest.mark.parametrize(
    "field,value",
    [
        ("image", "korenetsacr.azurecr.io/gadget-portal:latest"),
        ("image", "korenetsacr.azurecr.io/gadget-portal@sha256:" + "c" * 64),
        ("execute", "true"),
        ("namespace", "other"),
        ("expectedDeploymentUid", "invalid"),
        ("expectedIngressSnapshotSha256", "invalid"),
    ],
)
def test_invalid_parameters_fail_before_cluster_access(monkeypatch, field, value):
    read = Mock()
    monkeypatch.setattr(rb, "resource", read)
    payload = parameters()
    payload[field] = value
    with pytest.raises((rb.RunbookError, ValueError)):
        rb.rollout(payload, CID)
    read.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    ["uid", "image", "spec", "ingress", "helm", "replicas", "generation", "selector"],
)
def test_baseline_drift_and_unready_targets_fail_closed(cluster, fault):
    state = cluster[0]
    if fault == "uid":
        state["ingress"]["metadata"]["uid"] = "replacement"
    elif fault == "image":
        state["deployment"]["spec"]["template"]["spec"]["containers"][0][
            "image"
        ] = "changed"
    elif fault == "spec":
        state["deployment"]["spec"]["replicas"] = 3
    elif fault == "ingress":
        state["ingress"]["metadata"]["annotations"]["changed"] = "concurrent"
    elif fault == "helm":
        state["deployment"]["metadata"]["labels"] = {
            "app.kubernetes.io/managed-by": "Helm"
        }
    elif fault == "replicas":
        state["deployment"]["status"]["readyReplicas"] = 1
    elif fault == "generation":
        state["deployment"]["status"]["observedGeneration"] = 1
    else:
        state["service"]["spec"]["selector"] = {"app": "different"}
    with pytest.raises(rb.RunbookError):
        rb.rollout(parameters(True), CID)
    assert cluster[1] == []


def test_success_changes_only_portal_image_and_owned_http_ingress(cluster):
    state, patches, _ = cluster
    original = copy.deepcopy(state["ingress"])
    result = rb.rollout(parameters(True), CID)
    assert result["status"] == "ROLLED_OUT"
    assert [kind for kind, _ in patches] == ["deployment", "ingress"]
    assert rb.image(state["deployment"]) == rb.APPROVED_IMAGE
    assert state["ingress"]["spec"]["tls"] == original["spec"]["tls"]
    assert state["ingress"]["metadata"]["annotations"] == {
        "preserved-header": "existing"
    }
    rb.verify_delivery.assert_called_once_with(CID)
    rb.verify_public.assert_called_once()


def test_delivery_failure_prevents_any_workload_mutation(cluster):
    rb.verify_delivery.side_effect = rb.RunbookError("topic capacity exhausted")
    with pytest.raises(rb.RunbookError, match="capacity"):
        rb.rollout(parameters(True), CID)
    assert cluster[1] == []


def test_public_failure_restores_owned_ingress_and_image(cluster):
    state, patches, _ = cluster
    rb.verify_public.side_effect = rb.RunbookError("public route failed")
    with pytest.raises(
        rb.RunbookError, match="original deployment and ingress restored"
    ):
        rb.rollout(parameters(True), CID)
    assert rb.image(state["deployment"]) == OLD
    assert rb.ingress_snapshot(state["ingress"]) == rb.ingress_snapshot(ingress())
    assert [kind for kind, _ in patches] == [
        "deployment",
        "ingress",
        "ingress",
        "deployment",
    ]


def test_ambiguous_patch_result_is_read_back_and_recovered(cluster, monkeypatch):
    real_patch = cluster[2]
    first = True

    def ambiguous(*args):
        nonlocal first
        real_patch(*args)
        if first:
            first = False
            raise rb.RunbookError("response lost after patch")

    monkeypatch.setattr(rb, "patch_resource", ambiguous)
    with pytest.raises(
        rb.RunbookError, match="original deployment and ingress restored"
    ):
        rb.rollout(parameters(True), CID)
    assert rb.image(cluster[0]["deployment"]) == OLD


def test_rollback_refuses_concurrent_spec_changes_but_restores_owned_ingress(cluster):
    def fail():
        cluster[0]["deployment"]["spec"]["template"]["spec"]["containers"][0][
            "image"
        ] = "another-release"
        raise rb.RunbookError("public verification failed")

    rb.verify_public.side_effect = lambda _: fail()
    with pytest.raises(rb.RunbookError, match="rollback requires review"):
        rb.rollout(parameters(True), CID)
    assert rb.image(cluster[0]["deployment"]) == "another-release"
    assert rb.ingress_snapshot(cluster[0]["ingress"]) == rb.ingress_snapshot(ingress())


def test_already_applied_requires_a_fresh_signed_baseline(cluster):
    state = cluster[0]
    state["deployment"]["spec"]["template"]["spec"]["containers"][0][
        "image"
    ] = rb.APPROVED_IMAGE
    state["ingress"] = rb.target_ingress(state["ingress"])
    with pytest.raises(rb.RunbookError, match="baseline changed"):
        rb.rollout(parameters(True), CID)
    payload = parameters(True)
    payload.update(
        expectedCurrentImage=rb.APPROVED_IMAGE,
        expectedDeploymentSpecSha256=rb.fingerprint(state["deployment"]["spec"]),
        expectedIngressSnapshotSha256=rb.fingerprint(
            rb.ingress_snapshot(state["ingress"])
        ),
    )
    assert rb.rollout(payload, CID)["status"] == "ALREADY_APPLIED"
    assert cluster[1] == []


def test_duplicate_root_owner_is_not_deleted(monkeypatch):
    duplicate = ingress()
    duplicate["metadata"]["name"] = "old-http-owner"
    monkeypatch.setattr(
        rb, "command", Mock(return_value=json.dumps({"items": [ingress(), duplicate]}))
    )
    with pytest.raises(rb.RunbookError, match="Another ingress owns"):
        rb.unique_host_owner()


def test_patch_has_uid_resource_version_and_full_spec_compare_and_swap(monkeypatch):
    command = Mock(return_value="")
    monkeypatch.setattr(rb, "command", command)
    before = ingress()
    rb.patch_resource("ingress", rb.INGRESS, before, rb.target_ingress(before))
    arguments = command.call_args.args
    patch = json.loads(arguments[-1])
    assert arguments[:4] == ("patch", "ingress", "inspectorgadget", "-n")
    assert [(item["op"], item["path"]) for item in patch[:3]] == [
        ("test", "/metadata/uid"),
        ("test", "/metadata/resourceVersion"),
        ("test", "/spec"),
    ]
    assert patch[2]["value"] == before["spec"]


def test_dependency_configuration_is_not_treated_as_production_ready(monkeypatch):
    monkeypatch.setattr(
        rb,
        "http_json",
        Mock(
            side_effect=[
                {
                    "service": "omegaprime",
                    "status": "healthy",
                    "durable": True,
                    "mssqlConnected": True,
                    "eventBus": "stdout",
                },
                {"service": "korenet-prime", "trust": "ephemeral-keys"},
            ]
        ),
    )
    with pytest.raises(rb.RunbookError, match="Service Bus"):
        rb.verify_dependencies()


def test_error_delivery_attempts_both_sinks_and_rejects_error_shaped_receipts(
    monkeypatch,
):
    request = Mock(
        side_effect=[
            rb.RunbookError("HTTP 503"),
            {"status": "DELIVERY_FAILED", "message": {"delivered": False}},
        ]
    )
    monkeypatch.setattr(rb, "http_json", request)
    with pytest.raises(rb.RunbookError, match="EventBus:.*Teams:"):
        rb.verify_delivery(CID)
    assert request.call_count == 2


@pytest.mark.parametrize("unready", ["omegaprime", "korenet-prime", None])
def test_cutover_requires_actual_backend_readiness_not_just_configuration(
    monkeypatch, unready
):
    responses = [
        {
            "service": "omegaprime",
            "status": "healthy",
            "durable": True,
            "mssqlConnected": True,
            "eventBus": "service-bus",
        },
        {
            "service": "korenet-prime",
            "status": "healthy",
            "trust": "configured-keys",
            "registryBackend": "SqlBackend",
            "eventSinks": ["servicebus"],
            "memoryBackends": {
                scope: "SqlBackend" for scope in ("session", "agent", "org")
            },
            "memoryDegraded": False,
        },
        {"service": "omegaprime", "ready": unready != "omegaprime"},
        {"service": "korenet-prime", "ready": unready != "korenet-prime"},
    ]
    request = Mock(side_effect=responses)
    monkeypatch.setattr(rb, "http_json", request)
    if unready:
        with pytest.raises(rb.RunbookError, match="real production readiness"):
            rb.verify_dependencies()
    else:
        rb.verify_dependencies()
        assert request.call_count == 4


def test_public_verification_checks_bundle_fabric_and_authentication(monkeypatch):
    fabric = b'{"schema":"korenet.omegafinal-product-fabric/v1"}'
    html = b'<title>Inspector Gadget - OmegaFinal Global Audit</title><script type="module" src="/assets/index-test.js"></script>'
    replies = {
        rb.ORIGIN + "/": html,
        rb.ORIGIN + "/assets/index-test.js": b"Operator sign-in",
        rb.ORIGIN + "/product-fabric.json": fabric,
    }

    def request(url):
        if url in replies:
            return replies[url]
        cause = urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)
        raise rb.RunbookError("HTTP verification failed (401)") from cause

    monkeypatch.setattr(rb, "http_bytes", request)
    payload = parameters()
    payload["expectedProductFabricSha256"] = hashlib.sha256(fabric).hexdigest()
    rb.verify_public_once(payload)
    payload["expectedProductFabricSha256"] = "0" * 64
    with pytest.raises(rb.RunbookError, match="approved source"):
        rb.verify_public_once(payload)


def test_spec_is_inert_and_does_not_authorize_staging_or_gate_mutations():
    spec = yaml.safe_load(
        (ROOT / "config" / "runbooks" / f"{rb.RUNBOOK_ID}.yaml").read_text()
    )
    assert spec["status"] == "CANDIDATE"
    assert spec["contract"]["registered"] is False
    assert spec["contract"]["executable"] is False
    assert {"rbac", "runbookGates", "stagingResources", "financialState"} <= set(
        spec["forbiddenMutations"]
    )


def test_main_missing_confirmation_emits_failure_without_cluster_access(
    monkeypatch, capsys
):
    monkeypatch.setenv("KORENET_CORRELATION_ID", CID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rb.RUNBOOK_ID)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    read = Mock()
    monkeypatch.setattr(rb, "resource", read)
    assert rb.main() == 1
    event = json.loads(capsys.readouterr().out)
    assert event["status"] == "FAILED"
    assert event["correlationId"] == CID
    assert event["topic"] == "korenet-infrastructure-errors"
    read.assert_not_called()
