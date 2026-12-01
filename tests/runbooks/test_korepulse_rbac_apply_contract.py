"""Focused contract tests for the governed KorePulse RBAC apply runbook."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts/rb_korepulse_rbac_apply_001.py"
SPEC = ROOT / "config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml"
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml"
WORKFLOW = ROOT / ".github/workflows/korepulse-rbac-apply.yml"
BOOTSTRAP = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"
INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"


def load_script():
    scripts = str(ROOT / "Scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("rb_korepulse_rbac_apply_001", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parameters(module, **overrides):
    value = {
        "sourceSha": "a" * 40,
        "manifestPath": module.MANIFEST_PATH.as_posix(),
        "manifestSha256": module.manifest_sha256(ROOT),
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "movesMoney": False,
            "scope": "korepulse-least-privilege-rbac",
        },
        "execute": False,
    }
    value.update(overrides)
    return value


def test_dry_run_is_hash_bound_and_non_financial(monkeypatch, capsys):
    module = load_script()
    correlation_id = "123e4567-e89b-42d3-a456-426614174000"
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation_id)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters(module)))

    assert module.main() == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "COMPLETED"
    assert receipt["mode"] == "DRY_RUN"
    assert receipt["movesMoney"] is False
    assert receipt["deploymentPerformed"] is False
    assert receipt["plan"]["manifestPath"] == module.MANIFEST_PATH.as_posix()


def test_rejects_manifest_path_and_hash_drift(monkeypatch):
    module = load_script()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(parameters(module, manifestPath="deploy/other.yaml")),
    )
    try:
        module.load_parameters()
    except module.RunbookError as error:
        assert "fixed KorePulse" in str(error)
    else:
        raise AssertionError("manifest path drift was accepted")

    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(parameters(module, manifestSha256="0" * 64)),
    )
    loaded = module.load_parameters()
    assert loaded["manifestSha256"] == "0" * 64


def test_receipt_requires_exact_permission_boundary():
    module = load_script()
    correlation_id = "123e4567-e89b-42d3-a456-426614174000"
    receipt = {
        "eventType": "korepulse.rbac.applied",
        "runbookId": module.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": "a" * 40,
        "manifestPath": module.MANIFEST_PATH.as_posix(),
        "manifestSha256": "b" * 64,
        "movesMoney": False,
        "permissions": {
            "patchDeployment": True,
            "patchService": True,
            "deleteLegacyIngress": True,
            "patchScopeSentinel": False,
        },
    }
    module.validate_receipt(receipt, "a" * 40, "b" * 64, correlation_id)
    receipt["permissions"]["patchScopeSentinel"] = True
    try:
        module.validate_receipt(receipt, "a" * 40, "b" * 64, correlation_id)
    except module.RunbookError as error:
        assert "does not match" in str(error)
    else:
        raise AssertionError("over-broad permission receipt was accepted")


def test_registry_packaging_workflow_and_rbac_are_consistent():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    rbac_documents = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    role = rbac_documents[0]
    workflow = WORKFLOW.read_text(encoding="utf-8")
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")
    index = INDEX.read_text(encoding="utf-8")
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    payload = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()

    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert spec["contract"]["movesMoney"] is False
    assert all("create" not in rule["verbs"] for rule in role["rules"])
    assert "ClusterRole" not in RBAC.read_text(encoding="utf-8")
    assert "Verify PNR armed and kill-switch clear" in workflow
    assert 'patchScopeSentinel": False' in workflow
    assert "rbac-korepulse-rollout.yaml" in bootstrap
    assert "RB-KOREPULSE-RBAC-APPLY-001" in index
    # The image copies its runtime payload from the manifest, not per-file COPYs.
    assert "runtime-payload-manifest.txt" in dockerfile
    for asset in (
        "Scripts/rb_korepulse_rbac_apply_001.py",
        "config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml",
    ):
        assert f"{asset}|{asset}" in payload
