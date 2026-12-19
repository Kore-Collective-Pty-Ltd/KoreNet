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
