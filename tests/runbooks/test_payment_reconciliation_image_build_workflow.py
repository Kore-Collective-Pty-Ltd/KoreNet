"""Static governance tests for the PaymentReconciliation build-only workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/payment-reconciliation-image-build.yml"
SPEC = ROOT / "config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml"


def test_workflow_is_manual_oidc_build_only_and_exact_sha_bound() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert workflow["jobs"]["build-only"]["runs-on"] == "ubuntu-latest"
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"' in text
    assert 'test "${CONFIRMATION_PHRASE}" = "${EXPECTED_CONFIRMATION}"' in text
    assert "azure/login@v2" in text
    assert "kubectl" not in text
    assert "az aks" not in text.lower()
    assert "helm " not in text
    assert "argocd" not in text.lower()
    assert '"deploymentPerformed": False' in text


def test_workflow_has_build_test_and_vulnerability_gates() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "dotnet restore PaymentReconciliation.Module.Tests/" in text
    assert "--locked-mode" in text
    assert "dotnet build PaymentReconciliation.Module.Tests/" in text
    assert "dotnet test PaymentReconciliation.Module.Tests/" in text
    assert "--vulnerable --include-transitive --format json" in text
    assert "--no-restore" in text
    assert "Vulnerable NuGet packages block PaymentReconciliation build" in text
    assert '--file PaymentReconciliation.Module/Dockerfile' in text
    assert '--image "paymentreconciliation:${SOURCE_SHA}"' in text


def test_receipt_is_correlation_bound_and_digest_only() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["build-only"]["steps"]
    resolve_step = next(
        step for step in steps if step.get("name") == "Resolve immutable digest and emit receipt"
    )
    run = resolve_step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)

    compile(embedded_python, "payment-reconciliation-build-receipt", "exec")
    assert '"causationId": os.environ["CORRELATION_ID"]' in run
    assert '"sourceSha": os.environ["SOURCE_SHA"]' in run
    assert "paymentreconciliation@" in run
    assert "sha256:[a-f0-9]{64}" in run


def test_spec_declares_strict_build_only_boundaries() -> None:
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))

    assert spec["contract"]["movesMoney"] is False
    assert spec["contract"]["deploysResources"] is False
    assert spec["contract"]["buildsImages"] is True
    assert spec["contract"]["sourceMustEqualMainHead"] is True
    assert spec["executionIntent"]["requestedAction"] == "BUILD_PAYMENT_RECONCILIATION_IMAGE"
    assert any("no Kubernetes" in boundary for boundary in spec["boundaries"])