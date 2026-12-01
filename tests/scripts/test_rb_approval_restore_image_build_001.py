from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CORRELATION = "11111111-1111-4111-8111-111111111111"
SOURCE = "a" * 40


@pytest.fixture
def runbook(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "Scripts"))
    sys.modules.pop("rb_globalpipelines_image_build_001", None)
    spec = importlib.util.spec_from_file_location(
        "approval_restore_build",
        REPO / "Scripts/rb_approval_restore_image_build_001.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("rb_globalpipelines_image_build_001", None)


@pytest.fixture
def parameters(runbook):
    return {
        "sourceSha": SOURCE,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "BUILD_APPROVAL_RESTORE_API_IMAGE",
            "movesMoney": False,
            "deploymentPerformed": False,
        },
    }


@pytest.fixture
def receipt(runbook):
    return {
        "eventType": "approval.restore.image.built",
        "runbookId": runbook.RUNBOOK_ID,
        "correlationId": CORRELATION,
        "causationId": CORRELATION,
        "timestampUtc": "2026-09-12T00:00:00+00:00",
        "sourceSha": SOURCE,
        "dockerfile": "KoreNet.API/Dockerfile",
        "hostProject": "KoreNet.API/KoreNet.API.csproj",
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "approvalRestoreApi": "korenetsacr.azurecr.io/korenet/approval-restore-api@sha256:"
            + "b" * 64
        },
    }


def test_dry_run_never_contacts_github(runbook, parameters, monkeypatch, capsys):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)

    def forbidden(*args, **kwargs):
        pytest.fail("Dry run attempted a network or credential operation")

    monkeypatch.setattr(runbook.build, "require_github_app_credentials", forbidden)
    monkeypatch.setattr(runbook.build, "github_request", forbidden)
    assert runbook.build.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "DRY_RUN"
    assert result["deploymentPerformed"] is False
    assert result["plan"]["workflow"] == "approval-restore-image-build.yml"


@pytest.mark.parametrize(
    "field,value",
    [
        ("sourceSha", "main"),
        ("sourceSha", "A" * 40),
        ("execute", "true"),
        ("timeoutSeconds", True),
        ("timeoutSeconds", 59),
        ("timeoutSeconds", 7201),
        ("dockerfile", "other/Dockerfile"),
        ("image", "other:latest"),
    ],
)
def test_invalid_parameters_rejected(runbook, parameters, monkeypatch, field, value):
    parameters[field] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    with pytest.raises(runbook.build.RunbookError):
        runbook.load_parameters()


@pytest.mark.parametrize(
    "field,value",
    [
        ("runbookId", "OTHER"),
        ("requestedAction", "DEPLOY"),
        ("movesMoney", True),
        ("deploymentPerformed", True),
        ("movesMoney", 0),
        ("deploymentPerformed", 0),
        ("deploy", True),
    ],
)
def test_invalid_intent_rejected(runbook, parameters, monkeypatch, field, value):
    parameters["executionIntentObject"][field] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    with pytest.raises(runbook.build.RunbookError, match="build-only contract"):
        runbook.load_parameters()


def test_receipt_accepts_exact_candidate(runbook, receipt):
    assert runbook.validate_receipt(receipt, SOURCE, CORRELATION) == receipt["images"]


def test_execute_returns_bound_receipt_without_live_calls(
    runbook, parameters, receipt, monkeypatch, capsys
):
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    monkeypatch.setattr(
        runbook.build,
        "require_github_app_credentials",
        lambda: ("app", "install", "test-only"),
    )
    monkeypatch.setattr(
        runbook.build, "mint_installation_token", lambda *args: "test-only"
    )
    monkeypatch.setattr(runbook.build, "resolve_current_main", lambda *args: SOURCE)

    def workflow(token, source, correlation, timeout):
        assert source == SOURCE and correlation == CORRELATION and timeout == 3600
        return {"id": 123, "html_url": "https://github.com/test/actions/runs/123"}

    monkeypatch.setattr(runbook.build, "wait_for_workflow", workflow)
    monkeypatch.setattr(runbook.build, "download_receipt", lambda *args: receipt)
    assert runbook.build.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["images"] == receipt["images"]
    assert result["workflowRunId"] == 123
    assert result["deploymentPerformed"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("sourceSha", "c" * 40),
        ("correlationId", "wrong"),
        ("causationId", "wrong"),
        ("runbookId", "OTHER"),
        ("eventType", "other.built"),
        ("movesMoney", True),
        ("deploymentPerformed", True),
        ("dockerfile", "other/Dockerfile"),
        ("hostProject", "other.csproj"),
        ("timestampUtc", None),
        ("timestampUtc", "2026-09-12T00:00:00"),
        ("images", {}),
        (
            "images",
            {
                "approvalRestoreApi": "korenetsacr.azurecr.io/korenet/approval-restore-api:latest"
            },
        ),
        (
            "images",
            {"approvalRestoreApi": "korenetsacr.azurecr.io/other@sha256:" + "b" * 64},
        ),
    ],
)
def test_mismatched_receipt_rejected(runbook, receipt, field, value):
    receipt[field] = value
    with pytest.raises(runbook.build.RunbookError):
        runbook.validate_receipt(receipt, SOURCE, CORRELATION)


def test_stale_main_never_dispatches(runbook, parameters, monkeypatch, capsys):
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    monkeypatch.setattr(
        runbook.build,
        "require_github_app_credentials",
        lambda: ("app", "install", "test-only"),
    )
    monkeypatch.setattr(
        runbook.build, "mint_installation_token", lambda *args: "test-only"
    )
    monkeypatch.setattr(runbook.build, "resolve_current_main", lambda *args: "c" * 40)

    def forbidden(*args):
        pytest.fail("Stale approval dispatched a workflow")

    monkeypatch.setattr(runbook.build, "wait_for_workflow", forbidden)
    assert runbook.build.main() == 15
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"


def test_workflow_is_fixed_build_only_and_receipt_matches_adapter(
    runbook, receipt, monkeypatch, tmp_path
):
    import yaml

    workflow = yaml.load(
        (REPO / ".github/workflows/approval-restore-image-build.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    assert set(workflow["on"]) == {"workflow_dispatch"}
    assert set(workflow["on"]["workflow_dispatch"]["inputs"]) == {
        "sourceSha",
        "confirmationPhrase",
        "correlationId",
    }
    assert set(workflow["jobs"]) == {"build-only"}
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    environment = workflow["env"]
    assert "AZURE_CONFIG_DIR" not in environment
    assert environment["DOCKERFILE"] == "KoreNet.API/Dockerfile"
    assert environment["IMAGE_REPOSITORY"] == "korenet/approval-restore-api"
    steps = workflow["jobs"]["build-only"]["steps"]
    scripts = "\n".join(step.get("run", "") for step in steps)
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"' in scripts
    assert 'test "${CONFIRMATION_PHRASE}" = "${EXPECTED_CONFIRMATION}"' in scripts
    assert "${SOURCE_SHA}-${CORRELATION_ID}" in scripts
    for forbidden in (
        "kubectl",
        "helm upgrade",
        "az aks",
        "az deployment",
        ":latest",
        "dotnet ef",
    ):
        assert forbidden not in scripts
    login = next(step for step in steps if step.get("uses") == "azure/login@v2")
    azure_steps = [step for step in steps if "AZURE_CONFIG_DIR" in step.get("env", {})]
    assert len(azure_steps) == 3
    assert all(
        step["env"]["AZURE_CONFIG_DIR"] == login["env"]["AZURE_CONFIG_DIR"]
        for step in azure_steps
    )
    assert "runner.temp" in login["env"]["AZURE_CONFIG_DIR"]
    assert "creds" not in login["with"]
    assert all("vars.AZURE_" in value for value in login["with"].values())
    receipt_step = next(
        step["run"]
        for step in steps
        if step.get("name") == "Resolve digest and write source-bound receipt"
    )
    embedded = receipt_step.split("python - <<'PY'\n", 1)[1].split("\nPY", 1)[0]
    output = tmp_path / "receipt.json"
    for key in ("REGISTRY", "IMAGE_REPOSITORY", "DOCKERFILE", "HOST_PROJECT"):
        monkeypatch.setenv(key, environment[key])
    monkeypatch.setenv("CORRELATION_ID", CORRELATION)
    monkeypatch.setenv("SOURCE_SHA", SOURCE)
    monkeypatch.setenv("IMAGE_DIGEST", "sha256:" + "b" * 64)
    monkeypatch.setenv("RECEIPT_PATH", str(output))
    exec(compile(embedded, "workflow-receipt", "exec"), {})
    assert (
        runbook.validate_receipt(json.loads(output.read_text()), SOURCE, CORRELATION)
        == receipt["images"]
    )


def test_python_stager_discovers_recovery_inputs():
    spec = importlib.util.spec_from_file_location(
        "recovery_stager", REPO / "Scripts/deploy/stage_runbook_executor_context.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sources = module.copy_sources(REPO / "Tools/runbook-executor/Dockerfile")
    # The runtime payload is staged from the curated manifest into
    # payload-context/, not through one COPY per file.
    assert "payload-context/" in sources
    assert module.PAYLOAD_MANIFEST.as_posix() in sources
    staged = {
        line.split("|", 1)[0].strip()
        for line in (REPO / module.PAYLOAD_MANIFEST)
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    }
    for source in (
        "Scripts/rb_approval_restore_image_build_001.py",
        "Scripts/rb_globalpipelines_image_build_001.py",
        "config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml",
    ):
        assert source in staged
        assert (REPO / source).is_file()
