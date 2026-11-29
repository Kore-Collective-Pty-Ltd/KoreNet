from __future__ import annotations

from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("redis_rollout", ROOT / "Scripts/rb_mcp_redis_rollout_001.py")
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)
PATCH_IMAGE = runbook.patch_image
OLD = "korenetsacr.azurecr.io/mcp/redis:77.7.8@sha256:" + "1" * 64
NEW = "korenetsacr.azurecr.io/mcp/redis@sha256:" + "2" * 64


@pytest.fixture
def setup(monkeypatch):
    uid = str(uuid4())
    parameters = {"image": NEW, "sourceSha": "a" * 40, "verificationReceiptSha256": "b" * 64,
                  "expectedCurrentImage": OLD, "expectedDeploymentUid": uid, "expectedGeneration": 29,
                  "executionIntentObject": {"runbookId": runbook.RUNBOOK_ID,
                      "requestedAction": "ROLLOUT_MCP_REDIS_IMAGE", "movesMoney": False, "setsCustomerVisible": True}}
    deployment = {"metadata": {"name": "mcp-redis", "namespace": "korenet-copilot", "uid": uid,
                              "generation": 29, "resourceVersion": "100"},
                  "spec": {"replicas": 2, "template": {"spec": {"containers": [
                      {"name": "sidecar", "image": "unchanged"}, {"name": "mcp-redis", "image": OLD}]}}},
                  "status": {"observedGeneration": 29, "replicas": 2, "readyReplicas": 2,
                             "updatedReplicas": 2, "availableReplicas": 2}}
    mutations = []
    monkeypatch.setattr(runbook, "current_deployment", lambda: deepcopy(deployment))
    monkeypatch.setattr(runbook, "verify_public", lambda: None)

    def patch(snapshot, image):
        assert snapshot["metadata"] == deployment["metadata"]
        assert runbook.container_image(snapshot) == runbook.container_image(deployment)
        mutations.append(image)
        deployment["spec"]["template"]["spec"]["containers"][1]["image"] = image
        deployment["metadata"]["generation"] += 1
        deployment["metadata"]["resourceVersion"] = str(int(deployment["metadata"]["resourceVersion"]) + 1)
        deployment["status"]["observedGeneration"] = deployment["metadata"]["generation"]

    monkeypatch.setattr(runbook, "patch_image", patch)
    monkeypatch.setattr(runbook, "command", lambda *args: "")
    return parameters, deployment, mutations


@pytest.mark.parametrize("overrides", [
    {"namespace": "default"}, {"deployment": "other"}, {"image": "korenetsacr.azurecr.io/mcp/redis:latest"},
    {"image": "korenetsacr.azurecr.io/mcp/graph@sha256:" + "2" * 64},
    {"expectedCurrentImage": "mutable:latest"}, {"sourceSha": "bad"},
    {"verificationReceiptSha256": "bad"}, {"expectedGeneration": True}, {"execute": "true"},
    {"executionIntentObject": {"runbookId": runbook.RUNBOOK_ID}},
])
def test_invalid_parameters_never_read_or_mutate(setup, monkeypatch, overrides):
    monkeypatch.setattr(runbook, "current_deployment", lambda: pytest.fail("must validate before accessing Kubernetes"))
    with pytest.raises(ValueError):
        runbook.rollout({**setup[0], **overrides})


def test_dry_run_does_not_mutate_or_probe_public_endpoints(setup, monkeypatch):
    monkeypatch.setattr(runbook, "verify_public", lambda: pytest.fail("dry run must not probe"))
    assert runbook.rollout(setup[0]) == {"status": "DRY_RUN_VALIDATED", "executed": False}
    assert setup[2] == []


@pytest.mark.parametrize("field,value", [("uid", "ffbd8fe9-d208-4763-af38-803c3e247179"), ("generation", 30), ("namespace", "default")])
def test_changed_baseline_is_rejected(setup, field, value):
    setup[1]["metadata"][field] = value
    with pytest.raises(ValueError):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == []


def test_gitops_owner_is_not_bypassed(setup):
    setup[1]["metadata"]["labels"] = {"argocd.argoproj.io/instance": "redis"}
    with pytest.raises(ValueError, match="GitOps"):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == []


def test_rollout_changes_only_named_container_and_replay_is_idempotent(setup):
    parameters = {**setup[0], "execute": True}
    assert runbook.rollout(parameters)["status"] == "ROLLED_OUT"
    assert runbook.rollout(parameters)["status"] == "ALREADY_CURRENT"
    assert setup[2] == [NEW]
    assert setup[1]["spec"]["template"]["spec"]["containers"][0]["image"] == "unchanged"


def test_public_failure_restores_previous_image(setup, monkeypatch):
    def fail():
        raise RuntimeError("Synthetic protocol failure")
    monkeypatch.setattr(runbook, "verify_public", fail)
    with pytest.raises(RuntimeError, match="previous image restored"):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == [NEW, OLD]


@pytest.mark.parametrize("concurrent", ["image", "uid", "generation"])
def test_rollback_never_overwrites_concurrent_change(setup, monkeypatch, concurrent):
    def fail():
        if concurrent == "image":
            setup[1]["spec"]["template"]["spec"]["containers"][1]["image"] = "concurrent-image"
        elif concurrent == "uid":
            setup[1]["metadata"]["uid"] = str(uuid4())
        else:
            setup[1]["metadata"]["generation"] += 1
        raise RuntimeError("Synthetic concurrent change")
    monkeypatch.setattr(runbook, "verify_public", fail)
    with pytest.raises(RuntimeError, match="reconcile rollback state"):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == [NEW]


def test_json_patch_has_identity_version_generation_and_image_preconditions(setup, monkeypatch):
    calls = []
    monkeypatch.setattr(runbook, "command", lambda *args: calls.append(args))
    PATCH_IMAGE(setup[1], NEW)
    arguments = calls[0]
    assert arguments[:5] == ("patch", "deployment", "mcp-redis", "-n", "korenet-copilot")
    patch = json.loads(arguments[-1])
    assert [entry["path"] for entry in patch if entry["op"] == "test"] == [
        "/metadata/uid", "/metadata/resourceVersion", "/metadata/generation",
        "/spec/template/spec/containers/1/name", "/spec/template/spec/containers/1/image"]
    assert patch[-1] == {"op": "replace", "path": "/spec/template/spec/containers/1/image", "value": NEW}


def test_failed_patch_with_unchanged_baseline_does_not_mutate(setup, monkeypatch):
    def fail(snapshot, image):
        raise RuntimeError("Synthetic failed patch")
    monkeypatch.setattr(runbook, "patch_image", fail)
    with pytest.raises(RuntimeError, match="baseline unchanged"):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == []


def test_lost_patch_response_is_reconciled_before_rollback(setup, monkeypatch):
    apply = runbook.patch_image
    def uncertain(snapshot, image):
        apply(snapshot, image)
        if image == NEW:
            raise RuntimeError("Synthetic response loss after apply")
    monkeypatch.setattr(runbook, "patch_image", uncertain)
    with pytest.raises(RuntimeError, match="previous image restored"):
        runbook.rollout({**setup[0], "execute": True})
    assert setup[2] == [NEW, OLD]


def test_registration_packaging_and_existing_gates_are_wired():
    import yaml

    executor = ROOT / "Tools/runbook-executor"
    index = (executor / "src/index.ts").read_text(encoding="utf-8")
    mapping = (executor / "src/scriptRunbookRegistry.ts").read_text(encoding="utf-8")
    dockerfile = (executor / "Dockerfile").read_text(encoding="utf-8")
    staging = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(encoding="utf-8")
    spec = yaml.safe_load((ROOT / f"config/runbooks/{runbook.RUNBOOK_ID}.yaml").read_text(encoding="utf-8"))
    assert spec["fixedTarget"]["namespace"] == runbook.NAMESPACE
    assert spec["fixedTarget"]["deployment"] == runbook.DEPLOYMENT
    assert spec["contract"]["dryRunByDefault"] is True
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert index.count(f"runbookId: '{runbook.RUNBOOK_ID}'") == 2
    assert f"runbookId === '{runbook.RUNBOOK_ID}'" in index
    assert "const dispatched = await dispatchSimplePythonRunbookAsync(\n        'Scripts/rb_mcp_redis_rollout_001.py'" in index
    assert f"'{runbook.RUNBOOK_ID}': 'Scripts/rb_mcp_redis_rollout_001.py'" in mapping
    for artifact in ("Scripts/rb_mcp_redis_rollout_001.py", f"config/runbooks/{runbook.RUNBOOK_ID}.yaml"):
        assert artifact in dockerfile
        assert artifact in staging
    assert runbook.RUNBOOK_ID not in (executor / "src/changeFreeze.ts").read_text(encoding="utf-8")


@pytest.mark.parametrize("fault,value", [("KORENET_CONFIRMATION_PHRASE", "yes please"),
    ("KORENET_RUNBOOK_ID", "other"), ("KORENET_CORRELATION_ID", "invalid")])
def test_main_requires_exact_confirmation_and_valid_identity(setup, monkeypatch, capsys, fault, value):
    correlation = str(uuid4())
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", f"CONFIRM RUNBOOK EXECUTION: {runbook.RUNBOOK_ID}")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(setup[0]))
    monkeypatch.setenv(fault, value)
    monkeypatch.setattr(runbook, "rollout", lambda _: pytest.fail("invalid context must not dispatch"))
    assert runbook.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "FAILED"
    assert result["errorTopic"] == "korenet-infrastructure-errors"
    assert result["severity"] == "HIGH"


@pytest.mark.parametrize("event_stream", [False, True])
def test_http_parser_accepts_json_and_complete_sse_responses(monkeypatch, event_stream):
    payload = {"jsonrpc": "2.0", "id": 2, "result": {"tools": []}}
    encoded = json.dumps(payload)
    response = io.BytesIO((f"event: message\ndata: {encoded}\n\n" if event_stream else encoded).encode())
    response.status = 200
    response.headers = {"Content-Type": "text/event-stream" if event_stream else "application/json"}
    calls = []
    def request(operation, timeout):
        calls.append(operation)
        assert timeout == 20
        return response
    monkeypatch.setattr(runbook.urllib.request, "urlopen", request)
    body = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    assert runbook.read_http("/mcp", body) == payload
    assert calls[0].full_url == runbook.ORIGIN + "/mcp"
    assert calls[0].get_method() == "POST"
    assert json.loads(calls[0].data) == body


def test_session_bearing_response_is_rejected(monkeypatch):
    response = io.BytesIO(b"{}")
    response.status = 200
    response.headers = {"Content-Type": "application/json", "Mcp-Session-Id": "old-session"}
    monkeypatch.setattr(runbook.urllib.request, "urlopen", lambda *args, **kwargs: response)
    with pytest.raises(RuntimeError, match="protocol response mismatch"):
        runbook.read_http("/mcp", {})


@pytest.mark.parametrize("stage", ["health", "readyz", "initialize", "tools"])
def test_public_verification_fails_closed_at_each_gate(monkeypatch, stage):
    def read(path, body=None):
        if path == "/health":
            return {"status": "failed" if stage == "health" else "healthy"}
        if path == "/readyz":
            return {"status": "failed" if stage == "readyz" else "ready"}
        if body["method"] == "initialize":
            return {"id": 1, "result": {"serverInfo": {"name": "other" if stage == "initialize" else "mcp-redis-server"}}}
        return {"id": 2, "result": {"tools": []}}
    monkeypatch.setattr(runbook, "read_http", read)
    with pytest.raises(RuntimeError):
        runbook.verify_public()