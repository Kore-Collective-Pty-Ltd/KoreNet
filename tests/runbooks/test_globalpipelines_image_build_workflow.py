"""Static governance tests for the GlobalPipelines build-only workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/globalpipelines-image-build.yml"
SCRIPT = ROOT / "Scripts/rb_globalpipelines_image_build_001.py"
EXECUTOR_DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
EXECUTOR_PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"
EXECUTOR_INDEX = ROOT / "Tools/runbook-executor/src/index.ts"


def test_workflow_is_manual_build_only_and_sha_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert "pull_request" not in workflow[True]
    assert "sourceSha" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "correlationId" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "run-name: GlobalPipelines build" in text
    assert 'git merge-base --is-ancestor "${SOURCE_SHA}" origin/main' in text
    assert 'behind="$(git rev-list --count "${SOURCE_SHA}..origin/main")"' in text
    assert "kubectl" not in text
    assert "helm " not in text
    assert "argocd" not in text.lower()
    assert "flux reconcile" not in text.lower()
    assert '"deploymentPerformed": False' in text


def test_authenticated_human_build_dispatch_does_not_require_confirmation_phrase():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    inputs = workflow[True]["workflow_dispatch"]["inputs"]

    assert inputs["confirmationPhrase"]["required"] is False
    assert inputs["correlationId"]["required"] is False
    assert "DISPATCH_ACTOR_TYPE: ${{ github.event.sender.type }}" in text
    assert '[ "${DISPATCH_ACTOR_TYPE}" = "User" ]' in text
    assert 'INVOCATION_MODE="AUTHENTICATED_HUMAN"' in text
    assert "CORRELATION_ID=\"$(python -c 'import uuid; print(uuid.uuid4())')\"" in text


def test_automated_build_dispatch_remains_confirmation_bound():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert 'test "${CONFIRMATION_PHRASE}" = "${EXPECTED_CONFIRMATION}"' in text
    assert 'INVOCATION_MODE="GOVERNED_AUTOMATION"' in text
    assert '"invocationMode": os.environ["INVOCATION_MODE"]' in text
    assert '"dispatchActor": os.environ["DISPATCH_ACTOR"]' in text


def test_workflow_builds_both_required_images_and_resolves_digests():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "korenet/globalpipelines:${SOURCE_SHA}" in text
    assert "mcp/runbook-executor:${SOURCE_SHA}" in text
    assert "deploy/globalpipelines/Dockerfile" in text
    assert "Tools/runbook-executor/Dockerfile" in text
    assert text.count("az acr repository show") == 2
    assert "sha256:[a-f0-9]{64}" in text
    assert "actions/upload-artifact@v4" in text
    assert "globalpipelines-image-build-receipt-${{ inputs.correlationId }}" in text
    assert '"causationId": os.environ["CORRELATION_ID"]' in text
    assert '"timestampUtc": datetime.now(timezone.utc).isoformat()' in text
    assert "retention-days: 90" in text


def test_workflow_refreshes_oidc_after_builds_before_digest_resolution():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["build-only"]["steps"]
    names = [step.get("name") for step in steps]
    resolve_index = names.index("Resolve immutable digests")
    original = steps[names.index("Azure login (OIDC)")]
    refresh = steps[resolve_index - 1]

    assert names.index("Build GlobalPipelines image in ACR") < resolve_index - 1
    assert names.index("Build runbook executor image in ACR") < resolve_index - 1
    assert refresh["uses"] == original["uses"] == "azure/login@v2"
    assert refresh["with"] == original["with"]
    assert refresh["env"] == original["env"] == steps[resolve_index]["env"]
    assert not refresh.get("continue-on-error", False)
    assert "if" not in refresh


def test_workflow_embedded_receipt_python_compiles_after_yaml_parsing():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["build-only"]["steps"]
    resolve_step = next(
        step for step in steps if step.get("name") == "Resolve immutable digests"
    )
    run = resolve_step["run"]
    _, after_marker = run.split("python - <<'PY'\n", 1)
    embedded_python, _ = after_marker.split("\nPY\n", 1)

    compile(embedded_python, "globalpipelines-build-receipt", "exec")


def test_confirmation_phrase_is_consistent_across_all_enforcement_points():
    expected = "CONFIRM RUNBOOK EXECUTION: RB-GLOBALPIPELINES-IMAGE-BUILD-001"
    workflow = WORKFLOW.read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")
    executor = EXECUTOR_INDEX.read_text(encoding="utf-8")

    assert f"EXPECTED_CONFIRMATION: '{expected}'" in workflow
    assert 'EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"' in script
    assert f"confirmationPhrase: '{expected}'" in executor


def test_workflow_materializes_required_inputs_from_validated_commit():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert 'git show "${SOURCE_SHA}:${path}" > "${path}"' in text
    assert "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml" in text
    assert '"${GLOBALPIPELINES_CONTEXT}/config/releases"' in text
    assert "config/treasury/pipeline-project-treasury.proposal.yaml" in text
    assert "config/treasury/treasury-accounts-global.yaml" in text
    assert '"${GLOBALPIPELINES_CONTEXT}/config/treasury"' in text
    assert "Scripts/deploy/stage_runbook_executor_context.py" in text
    assert "Scripts/deploy/validate_acr_build_context.py" in text


def test_executor_image_contains_globalpipelines_rollout_assets():
    import shlex

    text = EXECUTOR_DOCKERFILE.read_text(encoding="utf-8")
    manifest = EXECUTOR_PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines()
    copies = [
        shlex.split(line)[1:]
        for line in text.replace("\\\n", " ").splitlines()
        if line.startswith("COPY ")
    ]
    for script in (
        "Scripts/rb_globalpipelines_image_build_001.py",
        "Scripts/rb_globalpipelines_rollout_001.py",
    ):
        assert [script, f"/payload/{script}"] in copies
    for path in (
        "Scripts/rb_globalpipelines_image_build_001.py",
        "Scripts/rb_globalpipelines_rollout_001.py",
        "deploy/k8s/globalpipelines/deployment.yaml",
    ):
        assert f"{path}|{path}" in manifest
    assert ["--from=payload-assembler", "/payload/", "./"] in copies


def test_executor_registers_gated_build_separately_from_rollout():
    text = EXECUTOR_INDEX.read_text(encoding="utf-8")

    assert "const GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID" in text
    assert "RUNBOOK_DISABLE_GLOBALPIPELINES_IMAGE_BUILD" in text
    assert "Scripts/rb_globalpipelines_image_build_001.py" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "No deployment API is available" in text
