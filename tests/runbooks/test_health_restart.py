import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_health_restart_001.py"
EXECUTOR = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
RBAC = ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-health-restart.yaml"
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"

SPEC = importlib.util.spec_from_file_location("health_restart", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def resource(kind):
    if kind == "statefulset":
        return {
            "metadata": {"resourceVersion": "123"},
            "spec": {
                "template": {"spec": {"containers": [{"image": runbook.LEGACY_IMAGE}]}},
                "updateStrategy": {"type": "RollingUpdate"},
            },
            "status": {"currentRevision": "old", "updateRevision": "old"},
        }
    if kind == "pod":
        return {
            "metadata": {
                "uid": "pod-old",
                "labels": {"controller-revision-hash": "stale"},
            },
            "spec": {"containers": [{"image": runbook.LEGACY_IMAGE}]},
            "status": {
                "containerStatuses": [
                    {"state": {"waiting": {"reason": "CreateContainerConfigError"}}}
                ]
            },
        }
    return {
        "metadata": {"uid": "pvc-uid"},
        "status": {"phase": "Bound"},
        "spec": {"volumeName": "pv-name"},
    }


def test_preflight_is_fixed_scope_and_preserves_pvc(monkeypatch):
    monkeypatch.setattr(runbook, "get_resource", lambda kind, _name: resource(kind))
    evidence = runbook.preflight(
        {"serviceId": runbook.SERVICE_ID, "reason": "stale pod"}
    )
    assert evidence["resourceVersion"] == "123"
    assert evidence["pvcUid"] == "pvc-uid"
    assert evidence["volumeName"] == "pv-name"


def test_preflight_rejects_other_services(monkeypatch):
    monkeypatch.setattr(runbook, "get_resource", lambda kind, _name: resource(kind))
    try:
        runbook.preflight({"serviceId": "other", "reason": "no"})
    except runbook.RunbookError as error:
        assert "serviceId must be exactly" in str(error)
    else:
        raise AssertionError("other service was accepted")


def test_preflight_accepts_known_legacy_image_crashloop(monkeypatch):
    crashing_pod = resource("pod")
    crashing_pod["status"]["containerStatuses"][0]["state"]["waiting"][
        "reason"
    ] = "CrashLoopBackOff"
    monkeypatch.setattr(
        runbook,
        "get_resource",
        lambda kind, _name: crashing_pod if kind == "pod" else resource(kind),
    )

    evidence = runbook.preflight(
        {"serviceId": runbook.SERVICE_ID, "reason": "legacy image crash"}
    )

    assert evidence["waitingReason"] == "CrashLoopBackOff"
    assert evidence["podImage"] == runbook.LEGACY_IMAGE


def test_preflight_accepts_post_release_stale_revision(monkeypatch):
    statefulset = resource("statefulset")
    statefulset["spec"]["template"]["spec"]["containers"][0][
        "image"
    ] = runbook.DESIRED_IMAGE
    statefulset["status"]["updateRevision"] = "desired-revision"
    pod = resource("pod")
    pod["spec"]["containers"][0]["image"] = runbook.DESIRED_IMAGE
    pod["status"]["containerStatuses"][0]["state"]["waiting"][
        "reason"
    ] = "CrashLoopBackOff"
    monkeypatch.setattr(
        runbook,
        "get_resource",
        lambda kind, _name: (
            statefulset
            if kind == "statefulset"
            else pod if kind == "pod" else resource(kind)
        ),
    )

    evidence = runbook.preflight(
        {"serviceId": runbook.SERVICE_ID, "reason": "stale released revision"}
    )

    assert evidence["podRevision"] == "stale"
    assert evidence["updateRevision"] == "desired-revision"
    assert evidence["podImage"] == runbook.DESIRED_IMAGE


def test_preflight_rejects_unrelated_crashloop(monkeypatch):
    crashing_pod = resource("pod")
    crashing_pod["spec"]["containers"][0]["image"] = "example.invalid/unrelated:latest"
    crashing_pod["status"]["containerStatuses"][0]["state"]["waiting"][
        "reason"
    ] = "CrashLoopBackOff"
    monkeypatch.setattr(
        runbook,
        "get_resource",
        lambda kind, _name: crashing_pod if kind == "pod" else resource(kind),
    )

    try:
        runbook.preflight(
            {"serviceId": runbook.SERVICE_ID, "reason": "unrelated crash"}
        )
    except runbook.RunbookError as error:
        assert "recognized Bitcoin recovery state" in str(error)
    else:
        raise AssertionError("unrelated crash was accepted")


def test_delete_is_bound_to_preflighted_pod_uid(monkeypatch, tmp_path):
    root = tmp_path / "serviceaccount"
    root.mkdir()
    (root / "token").write_text("test-token", encoding="utf-8")
    (root / "ca.crt").write_text("test-ca", encoding="utf-8")
    captured = {}

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(runbook, "SERVICE_ACCOUNT_ROOT", root)
    monkeypatch.setattr(
        runbook.ssl, "create_default_context", lambda **_kwargs: object()
    )

    def open_request(request, **_kwargs):
        captured["request"] = request
        return Response()

    monkeypatch.setattr(runbook.urllib.request, "urlopen", open_request)
    runbook.delete_pod_with_uid("pod-old")
    body = json.loads(captured["request"].data)
    assert captured["request"].method == "DELETE"
    assert body["preconditions"] == {"uid": "pod-old"}
    assert body["propagationPolicy"] == "Foreground"


def test_patch_is_bound_to_resource_version_image_and_strategy(monkeypatch, tmp_path):
    root = tmp_path / "serviceaccount"
    root.mkdir()
    (root / "token").write_text("test-token", encoding="utf-8")
    (root / "ca.crt").write_text("test-ca", encoding="utf-8")
    captured = {}

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(runbook, "SERVICE_ACCOUNT_ROOT", root)
    monkeypatch.setattr(
        runbook.ssl, "create_default_context", lambda **_kwargs: object()
    )

    def open_request(request, **_kwargs):
        captured["request"] = request
        return Response()

    monkeypatch.setattr(runbook.urllib.request, "urlopen", open_request)
    runbook.patch_statefulset("123", runbook.DESIRED_IMAGE, "OnDelete")
    body = json.loads(captured["request"].data)
    assert captured["request"].method == "PATCH"
    assert body["metadata"] == {"resourceVersion": "123"}
    assert body["spec"]["updateStrategy"] == {
        "type": "OnDelete",
        "rollingUpdate": None,
    }
    assert body["spec"]["template"]["spec"]["containers"] == [
        {"name": "bitcoin-node", "image": runbook.DESIRED_IMAGE}
    ]


def test_executor_and_rbac_are_bounded_and_packaged():
    executor = EXECUTOR.read_text(encoding="utf-8")
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    payload = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    workflow = WORKFLOW.read_text(encoding="utf-8")
    role, binding = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    assert runbook.RUNBOOK_ID in executor
    assert "rb_health_restart_001.py" in executor
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    assert (
        "Scripts/rb_health_restart_001.py|Scripts/rb_health_restart_001.py" in payload
    )
    assert (
        "config/runbooks/RB-HEALTH-RESTART-001.yaml|"
        "config/runbooks/RB-HEALTH-RESTART-001.yaml"
    ) in payload
    assert "rbac-health-restart.yaml" in workflow
    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "korenet"
    assert role["rules"][0]["resourceNames"] == [runbook.STATEFULSET]
    assert role["rules"][0]["verbs"] == ["get", "patch"]
    assert role["rules"][1]["resourceNames"] == [runbook.POD]
    assert role["rules"][1]["verbs"] == ["get", "delete"]
    assert binding["subjects"][0]["namespace"] == "korenet-copilot"
