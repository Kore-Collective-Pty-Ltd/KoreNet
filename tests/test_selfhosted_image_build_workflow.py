import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "selfhosted-image-build.yml"


def test_executor_build_uses_validated_exact_context() -> None:
    workflow_text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)
    steps = workflow["jobs"]["build-only"]["steps"]
    validate = next(
        step
        for step in steps
        if step.get("name") == "Validate source SHA, confirmation and inputs"
    )
    stage = next(
        step
        for step in steps
        if step.get("name") == "Stage exact runbook-executor build context"
    )
    build = next(
        step
        for step in steps
        if step.get("name") == "Build image in ACR (server-side, build-only)"
    )

    assert validate["env"]["DOCKERFILE"] == "${{ inputs.dockerfile }}"
    assert 'test -f "${DOCKERFILE}"' in validate["run"]
    assert 'echo "DOCKERFILE=${DOCKERFILE}"' in validate["run"]
    assert steps.index(validate) < steps.index(stage) < steps.index(build)
    assert stage["if"] == "inputs.dockerfile == 'Tools/runbook-executor/Dockerfile'"
    assert "stage_runbook_executor_context.py" in stage["run"]
    assert "validate_acr_build_context.py" in stage["run"]
    assert 'echo "BUILD_CONTEXT=${STAGED_CONTEXT}"' in stage["run"]
    assert '--file "${DOCKERFILE}"' in build["run"]
    assert '"${BUILD_CONTEXT}"' in build["run"]


def test_workflow_is_manual_oidc_build_only_with_bound_title() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert set(workflow[True]) == {"workflow_dispatch"}
    assert workflow[True]["workflow_dispatch"]["inputs"]["correlationId"]["required"]
    assert workflow["run-name"] == (
        "Self-hosted image build ${{ inputs.sourceSha }} (${{ inputs.correlationId }})"
    )
    assert workflow["permissions"]["id-token"] == "write"
    assert "AZURE_CREDENTIALS" not in text
    for step in workflow["jobs"]["build-only"]["steps"]:
        if step.get("uses") == "azure/login@v2":
            assert set(step["with"]) == {"client-id", "tenant-id", "subscription-id"}
    assert 'test "$(git rev-parse origin/main)" = "${SOURCE_SHA}"' in text
    assert "relative_to(root)" in text
    assert "kubectl" not in text
    assert "helm " not in text


def test_workflow_receipt_python_executes_and_upload_contract_matches(
    tmp_path, monkeypatch
):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["build-only"]["steps"]
    expected_python_steps = {
        "Validate source SHA, confirmation and inputs",
        "Write build receipt",
    }
    python_blocks = {}
    for step in steps:
        script = step.get("run", "")
        embedded_blocks = re.findall(
            r"^python - <<'PY'\n(.*?)\nPY$", script, re.S | re.M
        )
        if step.get("name") in expected_python_steps or "python - <<" in script:
            assert len(embedded_blocks) == 1, step.get("name")
            python_blocks[step["name"]] = embedded_blocks[0]
            compile(embedded_blocks[0], step["name"], "exec")
    assert set(python_blocks) == expected_python_steps
    writer = next(step for step in steps if step.get("name") == "Write build receipt")
    code = python_blocks[writer["name"]]
    environment = {
        "CORRELATION_ID": "12345678-1234-4234-8234-123456789abc",
        "SOURCE_SHA": "a" * 40,
        "IMAGE": "mcp/runbook-executor:reviewed",
        "DOCKERFILE": "Tools/runbook-executor/Dockerfile",
        "REQUESTED_CONTEXT": ".",
        "REGISTRY": "korenetsacr.azurecr.io",
        "IMAGE_DIGEST": "sha256:" + "b" * 64,
    }
    for key, value in environment.items():
        monkeypatch.setenv(key, value)
    subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, check=True, capture_output=True
    )
    receipt = json.loads((tmp_path / "selfhosted-image-build-receipt.json").read_text())
    assert receipt["context"] == "."
    assert (
        receipt["correlationId"]
        == receipt["causationId"]
        == environment["CORRELATION_ID"]
    )
    assert receipt["images"] == {
        "image": "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:" + "b" * 64
    }
    assert receipt["movesMoney"] is False
    assert receipt["deploymentPerformed"] is False
    upload = next(
        step for step in steps if step.get("uses") == "actions/upload-artifact@v4"
    )
    assert (
        upload["with"]["name"]
        == "selfhosted-image-build-receipt-${{ inputs.correlationId }}"
    )
    assert upload["with"]["path"] == "selfhosted-image-build-receipt.json"
    assert upload["with"]["if-no-files-found"] == "error"


def test_real_executor_catalog_dispatch_and_packaging():
    executor = (REPO / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    assert executor.count("runbookId: SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID,") == 2
    start = executor.index(
        "} else if (runbookId === SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID)"
    )
    branch = executor[start : executor.index("} else if (", start + 1)]
    assert "await dispatchSimplePythonRunbookAsync(" in branch
    assert "path.join('Scripts', 'rb_selfhosted_image_build_001.py')" in branch
    assert "await publishAuditEvent(" in branch
    assert "korenet-infrastructure-errors" in branch
    dockerfile = (REPO / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert (
        "COPY Scripts/rb_selfhosted_image_build_001.py ./Scripts/rb_selfhosted_image_build_001.py"
    ) in dockerfile
    spec = yaml.safe_load(
        (REPO / "config/runbooks/RB-SELFHOSTED-IMAGE-BUILD-001.yaml").read_text()
    )
    assert spec["requiredParameters"] == [
        "sourceSha",
        "image",
        "dockerfile",
        "executionIntentObject",
    ]
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["dryRunByDefault"] is True
    assert (REPO / spec["implementation"]["scriptPath"]).is_file()
