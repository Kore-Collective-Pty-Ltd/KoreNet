import copy
import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "korenation_rollout", ROOT / "Scripts" / "rb_korenation_rollout_001.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)

DEPLOYMENT_UID = "6f1f8a0e-6f43-4b55-a4cf-0c4d2f9b6e11"
SERVICE_UID = "0e2b3c4d-5e6f-4a1b-9c8d-7e6f5a4b3c2d"
CID = "04a43431-09ee-4fe2-8644-236081bdf60f"


def live_deployment():
    return {
        "metadata": {"name": "korenation", "uid": DEPLOYMENT_UID, "resourceVersion": "10", "generation": 3},
        "spec": {
            "replicas": 2,
            "selector": {"matchLabels": {"app": "korenation"}},
            "template": {
                "metadata": {"labels": {"app": "korenation"}},
                "spec": {
                    "containers": [
                        {
                            "name": "korenation",
                            "image": rb.LIVE_IMAGE,
                            "ports": [{"name": "http", "containerPort": 8080, "protocol": "TCP"}],
                        }
                    ]
                },
            },
        },
        "status": {"readyReplicas": 2, "updatedReplicas": 2, "availableReplicas": 2, "observedGeneration": 3},
    }


def live_service():
    return {
        "metadata": {"name": "korenation", "uid": SERVICE_UID, "resourceVersion": "20"},
        "spec": {
            "type": "ClusterIP",
            "selector": {"app": "korenation"},
            "ports": [
                {"name": "http", "port": 80, "targetPort": 8080, "protocol": "TCP"},
                {"name": "grpc", "port": 50051, "targetPort": 8080, "protocol": "TCP"},
            ],
        },
    }


def parameters(execute=False):
    return {
        "image": rb.TARGET_IMAGE,
        "expectedCurrentImage": rb.LIVE_IMAGE,
        "expectedDeploymentUid": DEPLOYMENT_UID,
        "expectedDeploymentSpecSha256": rb.fingerprint(live_deployment()["spec"]),
        "expectedServiceUid": SERVICE_UID,
        "expectedServiceSpecSha256": rb.fingerprint(live_service()["spec"]),
        "execute": execute,
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": rb.ACTION,
            "movesMoney": False,
            "setsCustomerVisible": False,
        },
    }


@pytest.fixture
def cluster(monkeypatch):
    state = {"deployment": live_deployment(), "service": live_service()}
    mutations = []
    monkeypatch.setattr(rb, "deployment", lambda: copy.deepcopy(state["deployment"]))
    monkeypatch.setattr(rb, "service", lambda: copy.deepcopy(state["service"]))

    def patch(kind, name, before, after):
        assert name == "korenation"
        assert before["spec"] == state[kind]["spec"], "CAS baseline mismatch"
        state[kind]["spec"] = copy.deepcopy(after["spec"])
        mutations.append((kind, copy.deepcopy(after["spec"])))

    monkeypatch.setattr(rb, "patch", patch)
    for name in ("verify_delivery", "verify_deployment", "verify_service", "verify_http_ready", "verify_grpc", "require_grpc_client"):
        monkeypatch.setattr(rb, name, Mock())
    return state, mutations


def test_dry_run_reports_plan_without_mutation(cluster):
    result = rb.rollout(parameters(), CID)
    assert result["status"] == "DRY_RUN_VALIDATED"
    assert result["deploymentChanged"] and result["serviceChanged"]
    assert not cluster[1]
    rb.verify_delivery.assert_not_called()


def test_success_sets_image_grpc_port_redis_secret_ref_and_service_target(cluster):
    result = rb.rollout(parameters(True), CID)
    assert result["status"] == "ROLLED_OUT"
    state, mutations = cluster
    assert [kind for kind, _ in mutations] == ["deployment", "service"]

    container = state["deployment"]["spec"]["template"]["spec"]["containers"][0]
    assert container["image"] == rb.TARGET_IMAGE
    assert {"name": "grpc", "containerPort": 50051, "protocol": "TCP"} in container["ports"]
    assert container["env"] == [
        {
            "name": "ConnectionStrings__Redis",
            "valueFrom": {"secretKeyRef": {"name": "korenet-secrets", "key": "ConnectionStrings__Redis", "optional": False}},
        }
    ]
    ports = {p["name"]: p["targetPort"] for p in state["service"]["spec"]["ports"]}
    assert ports == {"http": 8080, "grpc": 50051}
    rb.verify_grpc.assert_called_once_with(CID)
    rb.verify_http_ready.assert_called_once()


def test_only_owned_fields_change(cluster):
    rb.rollout(parameters(True), CID)
    after = cluster[0]["deployment"]["spec"]
    before = live_deployment()["spec"]
    after_container = after["template"]["spec"]["containers"][0]
    for key in ("image", "ports", "env"):
        after_container.pop(key)
        before["template"]["spec"]["containers"][0].pop(key, None)
    assert after == before


@pytest.mark.parametrize("gate", ["verify_http_ready", "verify_grpc", "verify_deployment"])
def test_failed_gate_restores_service_ports_and_live_image(cluster, gate):
    getattr(rb, gate).side_effect = [rb.RunbookError("gate failed"), None]
    with pytest.raises(rb.RunbookError, match="original deployment spec and Service ports restored"):
        rb.rollout(parameters(True), CID)
    state = cluster[0]
    assert state["deployment"]["spec"] == live_deployment()["spec"]
    assert state["service"]["spec"] == live_service()["spec"]
    assert rb.image(state["deployment"]) == rb.LIVE_IMAGE


def test_rollback_refuses_to_overwrite_concurrent_change(cluster):
    def concurrent(_cid):
        cluster[0]["service"]["spec"]["ports"][0]["targetPort"] = 9999
        raise rb.RunbookError("grpc failed")

    rb.verify_grpc.side_effect = concurrent
    with pytest.raises(rb.RunbookError, match="rollback requires review"):
        rb.rollout(parameters(True), CID)
    assert cluster[0]["service"]["spec"]["ports"][0]["targetPort"] == 9999


@pytest.mark.parametrize("fault", ["deployment-uid", "service-uid", "deployment-spec", "service-spec", "unready", "helm", "image"])
def test_baseline_drift_refuses_mutation(cluster, fault):
    state = cluster[0]
    if fault == "deployment-uid":
        state["deployment"]["metadata"]["uid"] = "11111111-1111-1111-1111-111111111111"
    elif fault == "service-uid":
        state["service"]["metadata"]["uid"] = "11111111-1111-1111-1111-111111111111"
    elif fault == "deployment-spec":
        state["deployment"]["spec"]["replicas"] = 3
    elif fault == "service-spec":
        state["service"]["spec"]["ports"][1]["targetPort"] = 9090
    elif fault == "unready":
        state["deployment"]["status"]["readyReplicas"] = 1
    elif fault == "helm":
        state["service"]["metadata"]["annotations"] = {"meta.helm.sh/release-name": "korenation"}
    else:
        state["deployment"]["spec"]["template"]["spec"]["containers"][0]["image"] = "korenet/korenation-module:latest"
    with pytest.raises(rb.RunbookError):
        rb.rollout(parameters(True), CID)
    assert not cluster[1]


@pytest.mark.parametrize(
    "key,value",
    [
        ("image", "korenetsacr.azurecr.io/korenet/korenation-module:latest"),
        ("expectedCurrentImage", rb.TARGET_IMAGE),
        ("execute", "true"),
        ("namespace", "default"),
        ("expectedDeploymentUid", "invalid"),
        ("expectedServiceSpecSha256", "bad"),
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


def test_intent_must_declare_no_money_movement(monkeypatch):
    p = parameters()
    p["executionIntentObject"]["movesMoney"] = True
    monkeypatch.setattr(rb, "deployment", Mock())
    with pytest.raises(rb.RunbookError):
        rb.rollout(p, CID)


def test_conflicting_redis_env_source_requires_review(cluster):
    cluster[0]["deployment"]["spec"]["template"]["spec"]["containers"][0]["env"] = [
        {"name": "REDIS_CONNECTION_STRING", "value": "inline"}
    ]
    p = parameters(True)
    p["expectedDeploymentSpecSha256"] = rb.fingerprint(cluster[0]["deployment"]["spec"])
    with pytest.raises(rb.RunbookError, match="Redis environment"):
        rb.rollout(p, CID)
    assert not cluster[1]


def test_delivery_or_grpc_client_failure_prevents_mutation(cluster):
    rb.require_grpc_client.side_effect = rb.RunbookError("grpcio is required")
    with pytest.raises(rb.RunbookError, match="grpcio"):
        rb.rollout(parameters(True), CID)
    rb.require_grpc_client.side_effect = None
    rb.verify_delivery.side_effect = rb.RunbookError("topic full")
    with pytest.raises(rb.RunbookError, match="topic full"):
        rb.rollout(parameters(True), CID)
    assert not cluster[1]


def test_already_applied_only_verifies(cluster):
    rb.rollout(parameters(True), CID)
    state, mutations = cluster
    p = parameters(True)
    p["expectedDeploymentSpecSha256"] = rb.fingerprint(state["deployment"]["spec"])
    p["expectedServiceSpecSha256"] = rb.fingerprint(state["service"]["spec"])
    assert rb.rollout(p, CID)["status"] == "ALREADY_APPLIED"
    assert len(mutations) == 2


def test_patch_is_full_spec_compare_and_swap(monkeypatch):
    command = Mock()
    monkeypatch.setattr(rb, "command", command)
    rb.patch("service", "korenation", live_service(), live_service())
    args = command.call_args.args
    assert args[:5] == ("patch", "service", "korenation", "-n", "default")
    operations = json.loads(args[-1])
    assert [(o["op"], o["path"]) for o in operations] == [
        ("test", "/metadata/uid"),
        ("test", "/metadata/resourceVersion"),
        ("test", "/spec"),
        ("replace", "/spec"),
    ]


def test_grpc_gate_requires_healthy_and_registry_not_found(monkeypatch):
    healthy = bytes([0x08, 0x01]) + rb.encode_string(2, "7.7.7")
    not_found = rb.encode_string(8, "Passport not found")
    calls = Mock(side_effect=[healthy, not_found])
    monkeypatch.setattr(rb, "grpc_unary", calls)
    rb.verify_grpc(CID)
    method, payload, _ = calls.call_args_list[1].args
    assert method == "ValidateGlobalPassport"
    assert rb.decode_fields(payload)[1] == [f"RB-KORENATION-PROBE-{CID}".encode()]

    monkeypatch.setattr(rb, "grpc_unary", Mock(return_value=rb.encode_string(2, "7.7.7")))
    with pytest.raises(rb.RunbookError, match="healthy"):
        rb.verify_grpc(CID)

    monkeypatch.setattr(rb, "grpc_unary", Mock(side_effect=[healthy, bytes([0x08, 0x01])]))
    with pytest.raises(rb.RunbookError, match="registry read probe"):
        rb.verify_grpc(CID)


def test_missing_confirmation_never_touches_cluster(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_CORRELATION_ID", CID)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rb.RUNBOOK_ID)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    read = Mock()
    monkeypatch.setattr(rb, "deployment", read)
    assert rb.main() == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"
    read.assert_not_called()


def test_runbook_contract_matches_script():
    runbook = yaml.safe_load((ROOT / "config/runbooks/RB-KORENATION-ROLLOUT-001.yaml").read_text())
    assert runbook["status"] == "CANDIDATE"
    assert runbook["contract"]["registered"] is False
    assert runbook["contract"]["movesMoney"] is False
    assert runbook["target"]["approvedImage"] == rb.TARGET_IMAGE
    assert runbook["target"]["rollbackImage"] == rb.LIVE_IMAGE
    assert runbook["rollback"]["restoreImage"] == rb.LIVE_IMAGE
    assert set(runbook["requiredParameters"]) == rb.REQUIRED
    assert runbook["executionIntent"]["requestedAction"] == rb.ACTION
    assert runbook["implementation"]["scriptPath"] == "Scripts/rb_korenation_rollout_001.py"


def test_rbac_proposal_is_least_privilege():
    documents = list(yaml.safe_load_all((ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korenation-rollout.yaml").read_text()))
    role = next(d for d in documents if d["kind"] == "Role")
    binding = next(d for d in documents if d["kind"] == "RoleBinding")
    assert role["metadata"]["namespace"] == "default"
    assert role["rules"] == [
        {"apiGroups": ["apps"], "resources": ["deployments"], "resourceNames": ["korenation"], "verbs": ["get", "patch", "watch"]},
        {"apiGroups": [""], "resources": ["services"], "resourceNames": ["korenation"], "verbs": ["get", "patch"]},
    ]
    assert binding["subjects"] == [{"kind": "ServiceAccount", "name": "mcp-runbook-executor-sa", "namespace": "korenet-copilot"}]
    assert binding["roleRef"]["name"] == role["metadata"]["name"]
    assert {d.get("kind") for d in documents} == {"Role", "RoleBinding"}
