"""Static governance tests for the GlobalPipelines build-only workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/globalpipelines-image-build.yml"
EXECUTOR_DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"


def test_workflow_is_manual_build_only_and_sha_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert "sourceSha" in workflow[True]["workflow_dispatch"]["inputs"]
    assert 'test "$(git rev-parse origin/main)" = "${SOURCE_SHA}"' in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert 'deploymentPerformed\\":false' in text


def test_workflow_builds_both_required_images_and_resolves_digests():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "korenet/globalpipelines:${SOURCE_SHA}" in text
    assert "mcp/runbook-executor:${SOURCE_SHA}" in text
    assert "deploy/globalpipelines/Dockerfile" in text
    assert "Tools/runbook-executor/Dockerfile" in text
    assert text.count("az acr repository show") == 2
    assert "sha256:[a-f0-9]{64}" in text


def test_workflow_materializes_required_inputs_from_validated_commit():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert 'git show "${SOURCE_SHA}:${path}" > "${path}"' in text
    assert "Scripts/deploy/stage_runbook_executor_context.py" in text
    assert "Scripts/deploy/validate_acr_build_context.py" in text


def test_executor_image_contains_globalpipelines_rollout_assets():
    text = EXECUTOR_DOCKERFILE.read_text(encoding="utf-8")
    assert (
        "COPY Scripts/rb_globalpipelines_rollout_001.py "
        "./Scripts/rb_globalpipelines_rollout_001.py"
    ) in text
    assert (
        "COPY deploy/k8s/globalpipelines/deployment.yaml "
        "./deploy/k8s/globalpipelines/deployment.yaml"
    ) in text
