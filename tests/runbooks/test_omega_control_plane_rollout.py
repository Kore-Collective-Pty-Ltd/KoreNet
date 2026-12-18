from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "config" / "releases" / "omega-control-plane-production.v1.yaml"
SPEC = ROOT / "config" / "runbooks" / "RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml"


def test_manifest_fixes_scope_and_rollback_order():
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["namespace"] == "korenet"
    assert manifest["context"] == "akskoreneet"
    assert (
        manifest["targets"]["orchestrator"]["deployment"]
        == "korenet-akskoreneet-koreorchestrator"
    )
    assert manifest["targets"]["audit"]["deployment"] == "korenet-akskoreneet-koreaudit"
    assert manifest["ingress"]["duplicate"] == "koreorchestrator"
    assert manifest["rollback"]["order"] == ["ingress", "orchestrator", "audit"]


def test_rollout_spec_requires_digest_images_but_grants_no_execution_path():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    assert spec["status"] == "REGISTERED_DISABLED"
    assert spec["contract"]["immutableImagesRequired"] is True
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert spec["implementation"]["executionPath"] == "registration-only"
    assert "GitOps" in spec["implementation"]["disabledReason"]


def test_executor_packages_manifest_but_keeps_direct_rollout_disabled():
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    index = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    payload = (
        ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    relative = "config/releases/omega-control-plane-production.v1.yaml"
    assert f"{relative}|{relative}" in payload.splitlines()
    assert "runbookId: OMEGA_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID" in index
    assert "direct Kubernetes image mutation is prohibited" in index
    assert "path.join('Scripts', 'rb_omega_control_plane_rollout_001.py')" not in index
    assert not (ROOT / "Scripts" / "rb_omega_control_plane_rollout_001.py").exists()
