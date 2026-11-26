import copy
import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "Scripts" / "rb_inspectorgadget_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("inspectorgadget_rollout", SCRIPT)
rollout = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rollout)
UID = "8b90db54-5cd5-48d7-ad5a-9e252991b81d"
OLD_IMAGE = "korenetsacr.azurecr.io/inspectorgadget@sha256:" + "a" * 64
NEW_IMAGE = "korenetsacr.azurecr.io/inspectorgadget@sha256:" + "b" * 64


def test_backend_image_packages_transitive_contract_dependency():
    root = SCRIPT.parents[1]
    dockerfile = (root / "InspectorGadget.Module" / "Dockerfile").read_text()
    assert "COPY RailSync.Contracts/RailSync.Contracts.csproj RailSync.Contracts/" in dockerfile
    assert "COPY RailSync.Contracts/ RailSync.Contracts/" in dockerfile
    assert (root / "RailSync.Contracts" / "RailSync.Contracts.csproj").is_file()
    assert "COPY src/KoreNet.AzureSql/Protos/ src/KoreNet.AzureSql/Protos/" in dockerfile
    assert (root / "src" / "KoreNet.AzureSql" / "Protos" / "korenet_data.proto").is_file()


def parameters(execute=False):
    return {
        "image": NEW_IMAGE, "expectedCurrentImage": OLD_IMAGE,
        "expectedDeploymentUid": UID, "execute": execute,
        "executionIntentObject": {
            "runbookId": rollout.RUNBOOK_ID,
            "requestedAction": "ROLLOUT_INSPECTORGADGET_IMAGE",
            "movesMoney": False, "setsCustomerVisible": True,
        },
    }


def deployment():
    return {
        "metadata": {"uid": UID, "generation": 2},
        "spec": {"replicas": 2, "template": {"spec": {"containers": [
            {"name": "inspectorgadget", "image": OLD_IMAGE},
        ]}}},
        "status": {"readyReplicas": 2, "updatedReplicas": 2,
                   "availableReplicas": 2, "observedGeneration": 2},
    }


def test_dry_run_never_mutates():
    with patch.object(rollout, "current_deployment", return_value=deployment()), \
         patch.object(rollout, "set_image") as mutate:
        assert rollout.rollout(parameters())["executed"] is False
        mutate.assert_not_called()


@pytest.mark.parametrize("field,value", [("image", "inspectorgadget:latest"),
                                        ("execute", "true"), ("namespace", "other")])
def test_invalid_parameters_fail_before_cluster_access(field, value):
    payload = parameters()
    payload[field] = value
    with patch.object(rollout, "current_deployment") as read:
        with pytest.raises(ValueError):
            rollout.rollout(payload)
        read.assert_not_called()


@pytest.mark.parametrize("fault", ["uid", "image", "gitops", "replicas", "generation"])
def test_baseline_mismatch_never_mutates(fault):
    baseline = deployment()
    if fault == "uid":
        baseline["metadata"]["uid"] = "other"
    elif fault == "image":
        baseline["spec"]["template"]["spec"]["containers"][0]["image"] = "other"
    elif fault == "gitops":
        baseline["metadata"]["annotations"] = {"argocd.argoproj.io/tracking-id": "tracked"}
    elif fault == "replicas":
        baseline["status"]["readyReplicas"] = 1
    else:
        baseline["status"]["observedGeneration"] = 1
    with patch.object(rollout, "current_deployment", return_value=baseline), \
         patch.object(rollout, "set_image") as mutate:
        with pytest.raises(ValueError):
            rollout.rollout(parameters(True))
        mutate.assert_not_called()


def test_missing_routes_restore_previous_image():
    updated = copy.deepcopy(deployment())
    updated["spec"]["template"]["spec"]["containers"][0]["image"] = NEW_IMAGE
    with patch.object(rollout, "current_deployment", side_effect=[deployment(), deployment(), updated]), \
         patch.object(rollout, "set_image") as mutate, \
         patch.object(rollout, "verify_replicas"), \
         patch.object(rollout, "verify_routes", side_effect=RuntimeError("missing route")):
        with pytest.raises(RuntimeError, match="previous image restored"):
            rollout.rollout(parameters(True))
        assert [call.args[0] for call in mutate.call_args_list] == [NEW_IMAGE, OLD_IMAGE]


def test_success_verifies_routes_without_submitting_directive():
    with patch.object(rollout, "current_deployment", return_value=deployment()), \
         patch.object(rollout, "set_image") as mutate, \
         patch.object(rollout, "verify_replicas") as ready, \
         patch.object(rollout, "verify_routes") as routes:
        result = rollout.rollout(parameters(True))
        assert result["status"] == "ROLLED_OUT"
        mutate.assert_called_once_with(NEW_IMAGE)
        ready.assert_called_once_with(NEW_IMAGE)
        routes.assert_called_once()


@pytest.mark.parametrize("complete", [False, True])
def test_route_verification_requires_both_canonical_operations(complete):
    health = io.BytesIO(b"{}")
    health.status = 200
    paths = {path: {method: {}} for path, method in rollout.REQUIRED_ROUTES.items()}
    if not complete:
        paths.pop("/api/v1/integration/benjii-prime/status")
    schema = io.BytesIO(json.dumps({"paths": paths}).encode())
    with patch.object(rollout.urllib.request, "urlopen", side_effect=[health, schema]) as request:
        if complete:
            rollout.verify_routes()
        else:
            with pytest.raises(RuntimeError, match="missing a canonical"):
                rollout.verify_routes()
        assert [call.args[0] for call in request.call_args_list] == [
            rollout.ORIGIN + "/health", rollout.ORIGIN + "/swagger/v1/swagger.json",
        ]


def test_rollback_never_overwrites_concurrent_image_change():
    changed = deployment()
    changed["spec"]["template"]["spec"]["containers"][0]["image"] = "concurrent-image"
    with patch.object(rollout, "current_deployment", side_effect=[deployment(), deployment(), changed]), \
         patch.object(rollout, "set_image") as mutate, \
         patch.object(rollout, "verify_replicas", side_effect=RuntimeError("changed")):
        with pytest.raises(RuntimeError, match="rollback could not be verified"):
            rollout.rollout(parameters(True))
        mutate.assert_called_once_with(NEW_IMAGE)