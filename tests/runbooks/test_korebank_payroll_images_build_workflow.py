"""Static governance tests for the KoreBank payroll build-only workflow."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/korebank-payroll-images-build.yml"
EXECUTOR = ROOT / "Tools/runbook-executor/src/index.ts"
EXECUTOR_DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"


def test_workflow_is_manual_build_only_and_sha_bound() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert 'git merge-base --is-ancestor "${SOURCE_SHA}" origin/main' in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert "argocd" not in text.lower()
    assert '"deploymentPerformed": False' in text


def test_workflow_builds_exactly_seven_approved_repositories() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    expected = {
        "korenet/kcm1-frontend",
        "banking-portal",
        "compliance-dashboard",
        "treasury-dashboard",
        "settlements-dashboard",
        "kma",
        "uma",
    }

    assert text.count("az acr build ") == 8
    assert text.count("az acr repository show ") == 8
    for repository in expected:
        assert f'--image "{repository}:${{SOURCE_SHA}}"' in text
    assert "--build-arg PORTAL_VARIANT=kcm1" in text


def test_banking_branch_builds_one_repository_then_exits() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    inputs = workflow[True]["workflow_dispatch"]["inputs"]
    assert inputs["imageScope"]["options"] == ["payroll", "banking"]
    step = next(
        item
        for item in workflow["jobs"]["build-only"]["steps"]
        if item.get("name") == "Build seven release images in ACR"
    )
    branch = (
        step["run"]
        .split('if [ "${IMAGE_SCOPE}" = "banking" ]; then', 1)[1]
        .split("\nfi\n", 1)[0]
    )
    assert branch.count("az acr build ") == 1
    assert '--image "korebank-portal:${SOURCE_SHA}"' in branch
    assert "exit 0" in branch


def test_runbook_scope_is_optional_and_requires_matching_intent() -> None:
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-KOREBANK-PAYROLL-IMAGES-BUILD-001.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert "imageScope" in spec["optionalParameters"]
    assert spec["scope"]["imageScope"] == {
        "default": "payroll",
        "allowed": ["payroll", "banking"],
        "bankingRepository": "korebank-portal",
        "intentMustMatch": True,
    }
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True


def test_treasury_build_includes_shared_guard_in_bounded_context() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    dockerfile = (ROOT / "services/treasury-dashboard/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "WORKDIR /app/services/treasury-dashboard" in dockerfile
    assert "COPY services/treasury-dashboard/ ./" in dockerfile
    assert (
        "COPY services/shared/fabricated_write_guard.py /app/services/shared/"
        in dockerfile
    )
    assert (
        'cp services/shared/fabricated_write_guard.py "${treasury_context}/services/shared/"'
        in text
    )
    assert (
        '--file "${treasury_context}/services/treasury-dashboard/Dockerfile" "${treasury_context}"'
        in text
    )


def test_receipt_contains_exact_rollout_keys_and_compiles() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        item
        for item in workflow["jobs"]["build-only"]["steps"]
        if item.get("name") == "Resolve immutable digests and emit receipt"
    )
    run = step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)

    compile(embedded_python, "korebank-payroll-images-receipt", "exec")
    for key in (
        "kcm1",
        "korebank",
        "compliance",
        "treasury",
        "kma",
        "settlements",
        "uma",
    ):
        assert f'"{key}":' in embedded_python


def test_executor_uses_async_dispatch_for_long_running_build() -> None:
    executor = EXECUTOR.read_text(encoding="utf-8")
    dispatch_start = executor.index(
        "} else if (runbookId === KOREBANK_PAYROLL_IMAGES_BUILD_RUNBOOK_ID)"
    )
    dispatch_end = executor.index("} else if (", dispatch_start + 1)
    dispatch = executor[dispatch_start:dispatch_end]

    assert "await dispatchSimplePythonRunbookAsync(" in dispatch
    assert "const dispatched = dispatchSimplePythonRunbook(" not in dispatch


def test_executor_packages_script_within_runtime_layer_budget() -> None:
    dockerfile = EXECUTOR_DOCKERFILE.read_text(encoding="utf-8")
    stages = re.split(r"(?m)^FROM [^\n]+ AS ([\w-]+)\s*$", dockerfile)
    stage_contents = dict(zip(stages[1::2], stages[2::2]))
    runtime = stage_contents["runtime"]
    runtime_layers = [
        line
        for line in runtime.splitlines()
        if line.startswith(("RUN ", "COPY ", "ADD "))
    ]

    manifest = PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    script = "Scripts/rb_korebank_payroll_images_build_001.py"
    assert f"{script}|{script}" in manifest
    assert (
        "COPY Tools/runbook-executor/runtime-payload-manifest.txt"
        in stage_contents["payload-assembler"]
    )
    assert "COPY --from=payload-assembler /payload/ ./" in runtime
    assert len(runtime_layers) < 110
