from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_search_discovery_catalog_image_build_001.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("rb_search_image_build", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_workflow_is_dispatch_only_and_uses_repository_oidc_secrets():
    workflow = (ROOT / ".github/workflows/search-events-cicd.yml").read_text(
        encoding="utf-8"
    )
    assert "if: github.event_name == 'workflow_dispatch'" in workflow
    assert "secrets.AZURE_CLIENT_ID" in workflow
    assert "secrets.AZURE_TENANT_ID" in workflow
    assert "secrets.AZURE_SUBSCRIPTION_ID" in workflow
    assert "vars.AZURE_CLIENT_ID" not in workflow
    assert "${IMAGE_REPO}:latest" not in workflow
    assert "search-events-image-build-receipt-" in workflow


def test_parameters_require_exact_source_sha(monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"abc","executionIntentObject":{}}',
    )
    with pytest.raises(runbook.RunbookError, match="sourceSha"):
        runbook.load_parameters()

    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","executionIntentObject":{},"timeoutSeconds":true}',
    )
    with pytest.raises(runbook.RunbookError, match="timeoutSeconds"):
        runbook.load_parameters()


def test_receipt_is_bound_to_source_correlation_and_digest():
    source_sha = "a" * 40
    correlation_id = "11111111-1111-4111-8111-111111111111"
    image = "korenetsacr.azurecr.io/search-events@sha256:" + "b" * 64
    receipt = {
        "eventType": "search.discovery.catalog.image.built",
        "timestampUtc": "2026-08-10T21:00:00Z",
        "runbookId": runbook.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "image": image,
    }
    assert runbook.validate_receipt(receipt, source_sha, correlation_id) == image
    with pytest.raises(runbook.RunbookError, match="approved Search build"):
        runbook.validate_receipt(receipt, "c" * 40, correlation_id)


def test_executor_registers_and_packages_search_image_build():
    index = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert index.count(runbook.RUNBOOK_ID) >= 3
    assert "RUNBOOK_DISABLE_SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD" in index
    assert "Scripts/rb_search_discovery_catalog_image_build_001.py" in index
    assert "pnrPreflightRequired: true" in index
    assert "approvalEnvelopeRequired: true" in index
    manifest = (
        (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for script in (
        "Scripts/rb_search_discovery_catalog_image_build_001.py",
        "Scripts/rb_search_discovery_catalog_rollout_001.py",
    ):
        assert f"{script}|{script}" in manifest
