from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts/rb_benjii_dashboard_rollout_001.py"
EXECUTOR_INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
EXECUTOR_DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"
PYTHON_STAGER = ROOT / "Scripts/deploy/stage_runbook_executor_context.py"
POWERSHELL_STAGER = ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1"
BOOTSTRAP_WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"
RUNBOOK_SPEC = ROOT / "config/runbooks/RB-BENJII-DASHBOARD-ROLLOUT-001.yaml"
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/benjii-dashboard-rollout-rbac.yaml"
SPEC = importlib.util.spec_from_file_location("benjii_rollout", SCRIPT)
assert SPEC and SPEC.loader
rollout = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rollout)

OLD_IMAGE = "korenetsacr.azurecr.io/korenet-api:20260429-live1"
NEW_IMAGE = "korenetsacr.azurecr.io/korenet/benjii-dashboard@sha256:" + "a" * 64
REVISION = "c" * 40


def application(ignore=None, options=None):
    spec = {
        "source": {"targetRevision": REVISION},
        "syncPolicy": {"automated": {"prune": True, "selfHeal": True}},
    }
    if ignore is not None:
        spec["ignoreDifferences"] = ignore
    if options is not None:
        spec["syncPolicy"]["syncOptions"] = options
    return {"spec": spec}


def deployment(image, ready=True):
    desired = 1
    status = {
        "observedGeneration": 3,
        "updatedReplicas": desired if ready else 0,
        "readyReplicas": desired if ready else 0,
        "availableReplicas": desired if ready else 0,
    }
    return {
        "metadata": {"generation": 3},
        "spec": {
            "replicas": desired,
            "template": {
                "spec": {"containers": [{"name": "benjii-dashboard", "image": image}]}
            },
        },
        "status": status,
    }


def configure(monkeypatch, *, execute):
    params = {
        "image": NEW_IMAGE,
        "expectedCurrentImage": OLD_IMAGE,
        "expectedArgoRevision": REVISION,
        "executionIntentObject": {"action": "launch-benjii-search"},
        "execute": execute,
    }
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rollout.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-001")
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", rollout.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
    monkeypatch.setattr(rollout.time, "sleep", lambda _seconds: None)


def test_argo_settings_preserve_existing_rules_and_options():
    existing = [
        {"group": "apps", "kind": "StatefulSet", "jsonPointers": ["/spec/replicas"]}
    ]
    ignores, options = rollout.desired_argo_settings(
        application(existing, ["CreateNamespace=true"])
    )

    assert ignores[0] == existing[0]
    benjii = next(rule for rule in ignores if rule.get("name") == "benjii-dashboard")
    assert benjii["jqPathExpressions"] == [rollout.IGNORE_EXPRESSION]
    assert options == ["CreateNamespace=true", "RespectIgnoreDifferences=true"]


def test_dry_run_reads_live_state_but_performs_no_mutation(monkeypatch, capsys):
    configure(monkeypatch, execute=False)
    monkeypatch.setattr(
        rollout,
        "get_json",
        lambda resource, _name, _namespace: (
            application()
            if resource == rollout.ARGO_RESOURCE
            else deployment(OLD_IMAGE)
        ),
    )
    monkeypatch.setattr(
        rollout, "patch_argo", lambda *_args: pytest.fail("patched Argo")
    )
    monkeypatch.setattr(rollout, "set_image", lambda *_args: pytest.fail("set image"))

    assert rollout.main() == 0
    body = json.loads(capsys.readouterr().out)
    assert body["status"] == "COMPLETED"
    assert body["mode"] == "DRY_RUN"
    assert body["movesMoney"] is False


def test_execute_verifies_health_and_stabilization(monkeypatch, capsys):
    configure(monkeypatch, execute=True)
    deployments = iter(
        [deployment(OLD_IMAGE), deployment(NEW_IMAGE), deployment(NEW_IMAGE)]
    )
    monkeypatch.setattr(
        rollout,
        "get_json",
        lambda resource, _name, _namespace: (
            application() if resource == rollout.ARGO_RESOURCE else next(deployments)
        ),
    )
    patches = []
    images = []
    monkeypatch.setattr(
        rollout,
        "patch_argo",
        lambda ignores, options: patches.append((ignores, options)),
    )
    monkeypatch.setattr(rollout, "set_image", images.append)
    monkeypatch.setattr(rollout, "health_check", lambda: "HTTP 200")

    assert rollout.main() == 0
    body = json.loads(capsys.readouterr().out)
    assert body["status"] == "COMPLETED"
    assert body["stabilization"] == "passed"
    assert images == [NEW_IMAGE]
    assert len(patches) == 1


def test_health_failure_restores_image_and_exact_argo_arrays(monkeypatch, capsys):
    configure(monkeypatch, execute=True)
    original_ignores = [
        {"group": "batch", "kind": "Job", "jsonPointers": ["/spec/suspend"]}
    ]
    original_options = ["CreateNamespace=true"]
    app = application(original_ignores, original_options)
    deployments = iter(
        [deployment(OLD_IMAGE), deployment(NEW_IMAGE), deployment(OLD_IMAGE)]
    )
    monkeypatch.setattr(
        rollout,
        "get_json",
        lambda resource, _name, _namespace: (
            app if resource == rollout.ARGO_RESOURCE else next(deployments)
        ),
    )
    patches = []
    images = []
    monkeypatch.setattr(
        rollout,
        "patch_argo",
        lambda ignores, options: patches.append((ignores, options)),
    )
    monkeypatch.setattr(rollout, "set_image", images.append)
    monkeypatch.setattr(
        rollout,
        "health_check",
        lambda: (_ for _ in ()).throw(RuntimeError("health down")),
    )

    assert rollout.main() == 7
    body = json.loads(capsys.readouterr().out)
    assert body["status"] == "FAILED"
    assert images == [NEW_IMAGE, OLD_IMAGE]
    assert patches[-1] == (original_ignores, original_options)
    assert "deployment-image-restored" in body["rollback"]
    assert "argo-settings-restored" in body["rollback"]


def test_rejects_live_state_race(monkeypatch, capsys):
    configure(monkeypatch, execute=True)
    monkeypatch.setattr(
        rollout,
        "get_json",
        lambda resource, _name, _namespace: (
            application()
            if resource == rollout.ARGO_RESOURCE
            else deployment("unexpected:image")
        ),
    )

    assert rollout.main() == 6
    body = json.loads(capsys.readouterr().out)
    assert body["status"] == "REJECTED"
    assert "Current image mismatch" in body["reason"]


def test_executor_registration_packaging_and_bootstrap_contract():
    index = EXECUTOR_INDEX.read_text(encoding="utf-8")
    dockerfile = EXECUTOR_DOCKERFILE.read_text(encoding="utf-8")
    payload_manifest = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    powershell_stager = POWERSHELL_STAGER.read_text(encoding="utf-8")
    workflow = BOOTSTRAP_WORKFLOW.read_text(encoding="utf-8")
    spec = RUNBOOK_SPEC.read_text(encoding="utf-8")
    rbac = RBAC.read_text(encoding="utf-8")

    assert index.count("BENJII_DASHBOARD_ROLLOUT_RUNBOOK_ID") >= 4
    assert "RUNBOOK_DISABLE_BENJII_DASHBOARD_ROLLOUT" in index
    assert "Scripts/rb_benjii_dashboard_rollout_001.py" in index
    assert "COPY payload-context/ /context/" in dockerfile
    assert (
        "Scripts/rb_benjii_dashboard_rollout_001.py|"
        "Scripts/rb_benjii_dashboard_rollout_001.py"
    ) in payload_manifest
    assert "Scripts/rb_benjii_dashboard_rollout_001.py" in powershell_stager
    assert "benjii-dashboard-rollout-rbac.yaml" in workflow
    assert "applications.argoproj.io" in workflow
    assert "kubectl auth can-i patch deployments.apps/benjii-dashboard" in workflow
    assert "directArgoRevisionAdvance: prohibited" in spec
    assert 'resourceNames: ["korenet-akskoreneet"]' in rbac
    assert 'resourceNames: ["benjii-dashboard"]' in rbac


def test_python_stager_discovers_benjii_script_from_payload_manifest():
    stager_spec = importlib.util.spec_from_file_location(
        "executor_stager", PYTHON_STAGER
    )
    assert stager_spec and stager_spec.loader
    stager = importlib.util.module_from_spec(stager_spec)
    stager_spec.loader.exec_module(stager)

    assert "payload-context/" in stager.copy_sources(EXECUTOR_DOCKERFILE)
    payload_manifest = ROOT / stager.PAYLOAD_MANIFEST
    sources = [
        line.split("|", 1)[0].strip()
        for line in payload_manifest.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert "Scripts/rb_benjii_dashboard_rollout_001.py" in sources
