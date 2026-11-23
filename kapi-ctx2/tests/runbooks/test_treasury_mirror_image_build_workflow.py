"""Static governance tests for the Treasury mirror build-only workflow."""

from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/treasury-mirror-image-build.yml"
LEGACY_WORKFLOW = ROOT / ".github/workflows/omega10-tos-cicd.yml"
ADAPTER = ROOT / "Scripts/rb_treasury_mirror_image_build_001.py"
EXECUTOR_INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
EXECUTOR_DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
EXECUTOR_PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"
BUILD_SPEC = ROOT / "config/runbooks/RB-TREASURY-MIRROR-IMAGE-BUILD-001.yaml"


def load_adapter():
    scripts = str(ROOT / "Scripts")
    import sys

    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("treasury_build", ADAPTER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_workflow_is_manual_build_only_and_sha_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert "sourceSha" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "correlationId" in workflow[True]["workflow_dispatch"]["inputs"]
    assert 'test "$(git rev-parse origin/main)" = "${SOURCE_SHA}"' in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert "argocd" not in text.lower()
    assert '"deploymentPerformed": False' in text


def test_workflow_builds_four_images_and_uploads_digest_receipt():
    text = WORKFLOW.read_text(encoding="utf-8")

    for image in (
        "koretreasury:${SOURCE_SHA}",
        "omega10-treasury-os:${SOURCE_SHA}",
        "mcp-treasury-os-server:${SOURCE_SHA}",
        "mcp/runbook-executor:${SOURCE_SHA}",
    ):
        assert image in text
    assert text.count("az acr repository show") == 4
    assert "actions/upload-artifact@v4" in text
    assert "treasury-mirror-image-build-receipt-${{ inputs.correlationId }}" in text
    assert "retention-days: 90" in text


def test_legacy_tos_workflow_is_ci_only():
    text = LEGACY_WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" not in workflow[True]
    assert workflow["permissions"] == {"contents": "read"}
    assert "az acr build" not in text
    assert "kubectl" not in text
    assert "deploy:" not in text
    assert "test-koretreasury:" in text


def test_embedded_receipt_python_compiles():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["build-only"]["steps"]
    resolve_step = next(
        step for step in steps if step.get("name") == "Resolve immutable digests"
    )
    run = resolve_step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)
    compile(embedded_python, "treasury-mirror-build-receipt", "exec")


def test_adapter_accepts_only_exact_receipt_contract():
    adapter = load_adapter()
    correlation_id = "00000000-0000-4000-8000-000000000002"
    source_sha = "f" * 40
    images = {
        "koretreasury": "korenetsacr.azurecr.io/koretreasury@sha256:" + "a" * 64,
        "treasuryOs": "korenetsacr.azurecr.io/omega10-treasury-os@sha256:" + "b" * 64,
        "mcpTreasuryOs": "korenetsacr.azurecr.io/mcp-treasury-os-server@sha256:"
        + "c" * 64,
        "runbookExecutor": "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:"
        + "d" * 64,
    }
    receipt = {
        "eventType": "treasury.mirror.images.built",
        "runbookId": adapter.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": images,
    }
    assert adapter.validate_receipt(receipt, source_sha, correlation_id) == images
    receipt["deploymentPerformed"] = True
    with pytest.raises(adapter.governed.RunbookError):
        adapter.validate_receipt(receipt, source_sha, correlation_id)


def test_executor_registers_dispatches_and_packages_build_adapter():
    index = EXECUTOR_INDEX.read_text(encoding="utf-8")
    dockerfile = EXECUTOR_DOCKERFILE.read_text(encoding="utf-8")
    spec = yaml.safe_load(BUILD_SPEC.read_text(encoding="utf-8"))

    assert "const TREASURY_MIRROR_IMAGE_BUILD_RUNBOOK_ID" in index
    assert "RUNBOOK_DISABLE_TREASURY_MIRROR_IMAGE_BUILD" in index
    assert "Scripts/rb_treasury_mirror_image_build_001.py" in index
    assert "CONFIRM RUNBOOK EXECUTION: RB-TREASURY-MIRROR-IMAGE-BUILD-001" in index
    manifest = EXECUTOR_PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    assert (
        "Scripts/rb_treasury_mirror_image_build_001.py"
        "|Scripts/rb_treasury_mirror_image_build_001.py"
    ) in manifest
    assert spec["contract"]["movesMoney"] is False
    assert spec["contract"]["deploysResources"] is False
    assert spec["implementation"]["workflowPath"] == (
        ".github/workflows/treasury-mirror-image-build.yml"
    )
