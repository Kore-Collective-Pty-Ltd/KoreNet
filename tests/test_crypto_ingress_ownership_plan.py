from copy import deepcopy
import hashlib

import pytest

from Scripts.operations import crypto_ingress_ownership_plan as planner


@pytest.fixture(autouse=True)
def reviewed_test_chart(monkeypatch):
    monkeypatch.setattr(planner, "CHART_SHA256", hashlib.sha256(b"reviewed-test-artifact").hexdigest())


def resource(kind, name):
    return {"apiVersion": "networking.k8s.io/v1" if kind == "Ingress" else "v1",
            "kind": kind, "metadata": {"name": name, "namespace": "korenet"},
            "spec": {"preserve": True}}


def inputs():
    application = {
        "metadata": {"name": "korenet-akskoreneet", "namespace": "argocd",
                     "uid": planner.APPLICATION_UID, "resourceVersion": "123"},
        "spec": {"source": {
            "repoURL": "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git",
            "path": "Infrastructure/helm/korenet-umbrella", "targetRevision": planner.REVISION,
            "helm": {"valueFiles": planner.VALUE_FILES.copy(),
                     "parameters": [{"name": "other.image.tag", "value": "keep"}]}},
            "destination": {"namespace": "korenet", "server": "https://kubernetes.default.svc"},
            "syncPolicy": {"automated": {"selfHeal": True}}},
        "status": {"sync": {"revision": planner.REVISION, "status": "Synced"},
               "health": {"status": "Healthy"},
               "resources": [{"kind": "Service", "name": "unchanged", "status": "Synced"}]},
    }
    kept = resource("Service", "unchanged")
    release = {"name": "cryptohostservice", "namespace": "korenet", "revision": 2,
               "status": "deployed", "chart": "cryptohostservice", "version": "7.7.7"}
    helm_before = [deepcopy(kept), resource("Ingress", "cryptohostservice")]
    return {"application": application,
            "argo_before": [deepcopy(kept), *[resource("Ingress", name) for name in sorted(planner.ARGO_TARGETS)]],
            "argo_after": [deepcopy(kept)], "release": release,
            "release_manifest": deepcopy(helm_before), "helm_before": helm_before,
            "helm_after": [deepcopy(kept)], "chart": b"reviewed-test-artifact",
            "expected_chart_sha256": hashlib.sha256(b"reviewed-test-artifact").hexdigest()}


def test_plan_preserves_owner_configuration_and_inputs():
    values = inputs()
    original = deepcopy(values)
    plan = planner.build_plan(**values)
    assert values == original
    assert plan["executionAuthorityGranted"] is False
    patch = plan["argoPatch"]
    assert [entry["op"] for entry in patch] == ["test", "test", "test", "add"]
    assert patch[2]["value"] == values["application"]["spec"]
    assert patch[-1]["value"][0] == {"name": "other.image.tag", "value": "keep"}
    assert patch[-1]["value"][1:] == [
        {"name": f"{name}.ingress.enabled", "value": "false"} for name in planner.COMPONENTS]


@pytest.mark.parametrize("field,value", [("targetRevision", "main"), ("path", "other"),
                                         ("repoURL", "https://other.example/repo")])
def test_source_drift_is_rejected(field, value):
    values = inputs()
    values["application"]["spec"]["source"][field] = value
    with pytest.raises(planner.PlanError, match="source changed"):
        planner.build_plan(**values)


@pytest.mark.parametrize("field", ["values", "valuesObject", "fileParameters"])
def test_unreviewed_value_sources_are_rejected(field):
    values = inputs()
    values["application"]["spec"]["source"]["helm"][field] = {"unexpected": True}
    with pytest.raises(planner.PlanError, match="value source"):
        planner.build_plan(**values)


@pytest.mark.parametrize("side", ["argo", "helm"])
@pytest.mark.parametrize("mutation", ["changed", "added", "extra-removal", "duplicate"])
def test_unrelated_render_differences_are_rejected(side, mutation):
    values = inputs()
    before, after = values[f"{side}_before"], values[f"{side}_after"]
    if mutation == "changed":
        after[0]["spec"]["preserve"] = False
    elif mutation == "added":
        after.append(resource("Service", "extra"))
    elif mutation == "extra-removal":
        before.append(resource("Service", "extra"))
    else:
        after.append(deepcopy(after[0]))
    with pytest.raises(planner.PlanError):
        planner.build_plan(**values)


def test_chart_provenance_and_release_baseline_are_required():
    values = inputs()
    values["chart"] = b"different-chart"
    with pytest.raises(planner.PlanError, match="artifact hash"):
        planner.build_plan(**values)
    values = inputs()
    values["release_manifest"][0]["spec"]["preserve"] = False
    with pytest.raises(planner.PlanError, match="installed release"):
        planner.build_plan(**values)


def test_matching_but_unapproved_chart_hash_is_rejected():
    values = inputs()
    values["chart"] = b"unapproved-chart"
    values["expected_chart_sha256"] = hashlib.sha256(values["chart"]).hexdigest()
    with pytest.raises(planner.PlanError, match="artifact hash"):
        planner.build_plan(**values)


@pytest.mark.parametrize("change", ["out-of-sync", "progressing", "missing-health", "unknown-resource",
                                    "pruning", "missing-resources", "running", "terminating"])
def test_controller_activity_or_unrelated_drift_refuses_plan(change):
    values = inputs()
    status = values["application"]["status"]
    if change == "out-of-sync":
        status["sync"]["status"] = "OutOfSync"
    elif change == "progressing":
        status["health"]["status"] = "Progressing"
    elif change == "missing-health":
        status.pop("health")
    elif change == "unknown-resource":
        status["resources"][0].pop("status")
    elif change == "pruning":
        status["resources"][0]["requiresPruning"] = True
    elif change == "missing-resources":
        status.pop("resources")
    else:
        status["operationState"] = {"phase": change.title()}
    with pytest.raises(planner.PlanError):
        planner.build_plan(**values)


@pytest.mark.parametrize("change", ["uid", "operation", "revision", "duplicate-parameter", "existing-override"])
def test_owner_drift_and_inflight_work_are_rejected(change):
    values = inputs()
    application = values["application"]
    if change == "uid":
        application["metadata"]["uid"] = "replacement"
    elif change == "operation":
        application["operation"] = {"sync": {}}
    elif change == "revision":
        values["release"]["revision"] = 3
    elif change == "duplicate-parameter":
        application["spec"]["source"]["helm"]["parameters"] *= 2
    else:
        application["spec"]["source"]["helm"]["parameters"].append(
            {"name": "crypto.ingress.enabled", "value": "false"})
    with pytest.raises(planner.PlanError):
        planner.build_plan(**values)