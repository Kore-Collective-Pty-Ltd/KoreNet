from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"
WORKFLOW = ROOT / ".github/workflows/missing-image-remediation.yml"


def test_workflow_is_manual_oidc_and_hash_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert "contractSha256" in workflow[True]["workflow_dispatch"]["inputs"]
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"' in text
    assert "sha256sum" in text
    assert "az aks get-credentials" in text
    assert "missing_image_remediation_worker.py" in text


def test_executor_registers_packages_and_dispatches_runbook():
    index = INDEX.read_text(encoding="utf-8")
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    assert "RB-MISSING-IMAGE-REMEDIATION-001" in index
    assert "RUNBOOK_DISABLE_MISSING_IMAGE_REMEDIATION" in index
    assert "rb_missing_image_remediation_001.py" in index
    assert "pnrPreflightRequired: true" in index
    assert "approvalEnvelopeRequired: true" in index
    # The runtime payload is staged from runtime-payload-manifest.txt through
    # one manifest-driven COPY (70b99662e1), not one COPY layer per file.
    assert "COPY payload-context/ /context/" in dockerfile
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    manifest = set(PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines())
    for path in (
        "Scripts/rb_missing_image_remediation_001.py",
        "Scripts/missing_image_remediation_worker.py",
        "config/releases/missing-image-remediation.v1.json",
        "config/releases/teams-approval-pod-template.v1.json",
        "config/releases/treasury-regional-pod-template.v1.json",
    ):
        assert f"{path}|{path}" in manifest
