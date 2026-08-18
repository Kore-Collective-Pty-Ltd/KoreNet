from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_omega_control_plane_image_build_001.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("omega_control_plane_image_build", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_workflow_is_manual_build_only_and_digest_bound():
    path = ROOT / ".github" / "workflows" / "omega-control-plane-image-build.yml"
    text = path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert "kubectl" not in text
    assert "helm " not in text
    assert "koreorchestrator:${SOURCE_SHA}" in text
    assert "koreaudit:${SOURCE_SHA}" in text
    assert text.count("az acr repository show") == 2
    assert "@${ORCHESTRATOR_DIGEST}" in text
    assert "@${AUDIT_DIGEST}" in text
    assert '"deploymentPerformed": False' in text


def test_parameters_fail_closed(monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"abc","executionIntentObject":{}}',
    )
    with pytest.raises(runbook.RunbookError, match="sourceSha"):
        runbook.load_parameters()


def test_receipt_requires_both_immutable_images():
    source_sha = "a" * 40
    correlation_id = "11111111-1111-4111-8111-111111111111"
    receipt = {
        "eventType": "omega.control-plane.images.built",
        "timestampUtc": "2026-08-18T15:00:00Z",
        "runbookId": runbook.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "orchestratorImage": "korenetsacr.azurecr.io/koreorchestrator@sha256:"
            + "b" * 64,
            "auditImage": "korenetsacr.azurecr.io/koreaudit@sha256:" + "c" * 64,
        },
    }
    assert runbook.validate_receipt(receipt, source_sha, correlation_id) == receipt[
        "images"
    ]
    receipt["images"].pop("auditImage")
    with pytest.raises(runbook.RunbookError, match="auditImage"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)


def test_executor_binds_and_packages_build_only_runbook():
    index = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    freeze = (
        ROOT / "Tools" / "runbook-executor" / "src" / "changeFreeze.ts"
    ).read_text(encoding="utf-8")
    assert "RUNBOOK_DISABLE_OMEGA_CONTROL_PLANE_IMAGE_BUILD" in index
    assert "Scripts/rb_omega_control_plane_image_build_001.py" in index
    assert "COPY Scripts/rb_omega_control_plane_image_build_001.py" in dockerfile
    assert runbook.RUNBOOK_ID in freeze