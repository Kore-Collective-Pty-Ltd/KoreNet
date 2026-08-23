"""Static governance tests for the CRM Portal build-only workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/deploy-crm-portal.yml"


def _workflow():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_workflow_is_manual_build_only_with_exact_confirmation():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = _workflow()

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    inputs = workflow[True]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"sourceSha", "confirmationPhrase"}
    assert "build-only" in workflow["jobs"]
    assert "CONFIRM BUILD ONLY: CRM-PORTAL" in text
    assert "uses: azure/login@v2" in text
    assert "id-token: write" in text


def test_source_sha_must_equal_current_origin_main_and_checkout():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "ref: ${{ inputs.sourceSha }}" in text
    assert "git fetch --no-tags origin main" in text
    assert 'CURRENT_MAIN_SHA="$(git rev-parse origin/main)"' in text
    assert 'CHECKED_OUT_SHA="$(git rev-parse HEAD)"' in text
    assert 'test "${SOURCE_SHA}" = "${CURRENT_MAIN_SHA}"' in text
    assert 'test "${CHECKED_OUT_SHA}" = "${SOURCE_SHA}"' in text


def test_build_uses_only_sha_tag_and_emits_immutable_digest_receipt():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert '--image "${IMAGE}:${SOURCE_SHA}"' in text
    assert ":latest" not in text
    assert text.count("az acr repository show") == 1
    assert "sha256:[a-f0-9]{64}" in text
    assert '"sourceSha": source_sha' in text
    assert "crm-portal@{digest}" in text
    assert '"deploymentPerformed": False' in text
    assert "actions/upload-artifact@v4" in text
    assert "retention-days: 90" in text


def test_workflow_has_no_cluster_or_deployment_surface():
    text = WORKFLOW.read_text(encoding="utf-8").lower()

    assert "kubectl" not in text
    assert "az aks" not in text
    assert "helm " not in text
    assert "argocd" not in text
    assert "flux reconcile" not in text
    assert "set image" not in text
    assert "rollout status" not in text


def test_embedded_receipt_python_compiles_after_yaml_parsing():
    steps = _workflow()["jobs"]["build-only"]["steps"]
    resolve_step = next(
        step
        for step in steps
        if step.get("name") == "Resolve immutable digest and emit receipt"
    )
    run = resolve_step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)

    compile(embedded_python, "crm-portal-build-receipt", "exec")
