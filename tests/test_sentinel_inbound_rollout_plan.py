import copy
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "sentinel_inbound_rollout_plan",
    Path(__file__).resolve().parents[1]
    / "Scripts/operations/sentinel_inbound_rollout_plan.py",
)
assert SPEC is not None and SPEC.loader is not None
planner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(planner)
IMAGE = "korenetsacr.azurecr.io/sentinel-inbound-worker@sha256:" + "a" * 64


@pytest.fixture
def deployment():
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": planner.DEPLOYMENT,
            "namespace": planner.NAMESPACE,
            "uid": "worker-uid",
            "resourceVersion": "12",
        },
        "spec": {
            "replicas": 2,
            "selector": {"matchLabels": {"app": "inbound"}},
            "template": {
                "metadata": {"labels": {"app": "inbound"}},
                "spec": {
                    "serviceAccountName": "existing-account",
                    "containers": [
                        {"name": "sidecar", "image": "existing-sidecar:1"},
                        {
                            "name": planner.CONTAINER,
                            "image": "existing-worker:1",
                            "readinessProbe": {"exec": {"command": ["test-readiness"]}},
                            "env": [{"name": "CONFIG", "value": "preserved"}],
                        },
                    ],
                },
            },
        },
    }


def make_plan(deployment, **overrides):
    parameters = {
        "image": IMAGE,
        "expected_uid": deployment["metadata"]["uid"],
        "expected_spec_sha256": planner.spec_digest(deployment["spec"]),
        "source_commit": "b" * 40,
        "correlation_id": "215983ae-2343-4b2b-b58d-10420e1770e7",
    }
    parameters.update(overrides)
    return planner.build_plan(deployment, **parameters)


def test_plan_is_image_only_and_does_not_mutate_snapshot(deployment):
    original = copy.deepcopy(deployment)
    plan = make_plan(deployment)
    assert deployment == original
    candidate = copy.deepcopy(original["spec"])
    candidate["template"]["spec"]["containers"][1]["image"] = IMAGE
    assert plan["candidateSpec"] == candidate
    assert plan["patch"][-1] == {
        "op": "replace",
        "path": "/spec/template/spec/containers/1/image",
        "value": IMAGE,
    }
    assert [operation["op"] for operation in plan["patch"]] == [
        "test",
        "test",
        "test",
        "replace",
    ]
    assert plan["execute"] is False
    assert plan["executionAuthorityGranted"] is False
    assert plan["registered"] is False
    assert plan["runtimeTransportImplemented"] is False
    assert plan["evidenceIndependentlyVerified"] is False
    assert len(plan["requiredExecutionEvidence"]) == 9


@pytest.mark.parametrize(
    "override",
    [
        {"image": "korenetsacr.azurecr.io/sentinel-inbound-worker:latest"},
        {"image": "korenetsacr.azurecr.io/korenet-api@sha256:" + "a" * 64},
        {"expected_uid": "different"},
        {"expected_spec_sha256": "c" * 64},
        {"source_commit": "main"},
        {"correlation_id": "invalid"},
    ],
)
def test_rejects_unbound_or_wrong_image_request(deployment, override):
    with pytest.raises(ValueError):
        make_plan(deployment, **override)


@pytest.mark.parametrize("field,value", [("namespace", "default"), ("name", "other")])
def test_rejects_other_targets(deployment, field, value):
    deployment["metadata"][field] = value
    with pytest.raises(ValueError):
        make_plan(deployment)


@pytest.mark.parametrize("replicas", [0, -1, True, "2"])
def test_rejects_dormant_or_invalid_replica_state(deployment, replicas):
    deployment["spec"]["replicas"] = replicas
    with pytest.raises(ValueError):
        make_plan(deployment)


def test_rejects_missing_readiness(deployment):
    del deployment["spec"]["template"]["spec"]["containers"][1]["readinessProbe"]
    with pytest.raises(ValueError, match="readiness"):
        make_plan(deployment)


@pytest.mark.parametrize(
    "probe",
    [
        True,
        {},
        {"unrelated": True},
        {"exec": {}},
        {"exec": {"command": ["check"]}, "httpGet": {"path": "/"}},
    ],
)
def test_rejects_malformed_readiness(deployment, probe):
    deployment["spec"]["template"]["spec"]["containers"][1]["readinessProbe"] = probe
    with pytest.raises(ValueError, match="readiness"):
        make_plan(deployment)


@pytest.mark.parametrize("state", ["deleting", "paused", "missing-version"])
def test_rejects_unsafe_target_state(deployment, state):
    if state == "deleting":
        deployment["metadata"]["deletionTimestamp"] = "2026-09-24T00:00:00Z"
    elif state == "paused":
        deployment["spec"]["paused"] = True
    else:
        del deployment["metadata"]["resourceVersion"]
    with pytest.raises(ValueError):
        make_plan(deployment)


def test_rollback_rejects_tampered_plan(deployment):
    plan = make_plan(deployment)
    current = copy.deepcopy(deployment)
    current["spec"] = copy.deepcopy(plan["candidateSpec"])
    plan["baselineSpec"]["replicas"] = 9
    with pytest.raises(ValueError, match="Rollback blocked"):
        planner.rollback_patch(plan, current)


def test_rejects_duplicate_containers(deployment):
    containers = deployment["spec"]["template"]["spec"]["containers"]
    containers.append(copy.deepcopy(containers[1]))
    with pytest.raises(ValueError, match="unique"):
        make_plan(deployment)


def test_rollback_is_guarded_image_only(deployment):
    plan = make_plan(deployment)
    current = copy.deepcopy(deployment)
    current["metadata"]["resourceVersion"] = "19"
    current["spec"] = copy.deepcopy(plan["candidateSpec"])
    patch = planner.rollback_patch(plan, current)
    assert patch[1]["value"] == "19"
    assert patch[2]["value"] == plan["candidateSpec"]
    assert patch[-1]["value"] == "existing-worker:1"
    assert patch[-1]["path"] == "/spec/template/spec/containers/1/image"


@pytest.mark.parametrize("change", ["uid", "replicas", "sidecar", "env", "image"])
def test_rollback_refuses_concurrent_changes(deployment, change):
    plan = make_plan(deployment)
    current = copy.deepcopy(deployment)
    current["spec"] = copy.deepcopy(plan["candidateSpec"])
    containers = current["spec"]["template"]["spec"]["containers"]
    if change == "uid":
        current["metadata"]["uid"] = "replacement"
    elif change == "replicas":
        current["spec"]["replicas"] = 3
    elif change == "sidecar":
        containers[0]["image"] = "changed-sidecar:2"
    elif change == "env":
        containers[1]["env"] = []
    else:
        containers[1]["image"] = "other-worker:2"
    with pytest.raises(ValueError, match="Rollback blocked"):
        planner.rollback_patch(plan, current)
