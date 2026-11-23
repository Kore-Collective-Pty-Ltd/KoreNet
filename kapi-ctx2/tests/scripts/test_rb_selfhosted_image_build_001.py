"""Single-image build intent, dispatch and immutable receipt contract."""

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Scripts"))
SPEC = importlib.util.spec_from_file_location(
    "selfhosted_image_build", ROOT / "Scripts/rb_selfhosted_image_build_001.py"
)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)
CORRELATION = "12345678-1234-4234-8234-123456789abc"
SOURCE = "a" * 40


@pytest.fixture
def parameters(monkeypatch):
    inputs = {
        "sourceSha": SOURCE,
        "image": f"mcp/runbook-executor:{SOURCE}",
        "dockerfile": "Tools/runbook-executor/Dockerfile",
        "context": ".",
    }
    candidate = {
        **inputs,
        "executionIntentObject": {
            **inputs,
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": module.REQUESTED_ACTION,
            "movesMoney": False,
            "deploymentPerformed": False,
        },
    }
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(candidate))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION)
    return candidate


def receipt(parameters):
    return {
        **parameters["executionIntentObject"],
        "eventType": "selfhosted.image.built",
        "correlationId": CORRELATION,
        "causationId": CORRELATION,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "images": {
            "image": f"korenetsacr.azurecr.io/mcp/runbook-executor@sha256:{'b' * 64}"
        },
    }


def test_dry_run_never_contacts_github(parameters, monkeypatch, capsys):
    def forbidden():
        pytest.fail("Dry run attempted GitHub authentication")

    monkeypatch.setattr(module.build, "require_github_app_credentials", forbidden)
    assert module.build.main() == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "DRY_RUN"


@pytest.mark.parametrize("field", ["image", "dockerfile", "context", "sourceSha"])
def test_intent_binds_build_inputs(parameters, monkeypatch, field):
    parameters["executionIntentObject"][field] = "other"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    with pytest.raises(module.build.RunbookError, match="contract mismatch"):
        module.load_parameters()


@pytest.mark.parametrize(
    "field,value",
    [
        ("image", "mcp/runbook-executor:latest"),
        ("image", "mcp/runbook-executor:7.7.7"),
        ("image", "--malicious:tag"),
        ("dockerfile", "../Dockerfile"),
        ("dockerfile", "/etc/passwd"),
        ("context", "--remote"),
        ("context", "a\nEVIL=value"),
    ],
)
def test_rejects_unsafe_inputs(parameters, monkeypatch, field, value):
    parameters[field] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    with pytest.raises(module.build.RunbookError):
        module.load_parameters()


def test_dispatch_fixed_workflow_with_approved_inputs(parameters, monkeypatch):
    calls = []
    monkeypatch.setattr(
        module.build, "github_request", lambda *args, **kwargs: calls.append(args)
    )
    module.dispatch_workflow("synthetic", SOURCE, CORRELATION)
    assert calls[0][1].endswith("/selfhosted-image-build.yml/dispatches")
    assert calls[0][3] == {
        "ref": "main",
        "inputs": {
            **{key: parameters[key] for key in ("image", "dockerfile", "context")},
            "sourceSha": SOURCE,
            "correlationId": CORRELATION,
            "confirmationPhrase": module.EXPECTED_PHRASE,
        },
    }


def test_receipt_exact_single_immutable_image(parameters):
    candidate = receipt(parameters)
    assert (
        module.validate_receipt(candidate, SOURCE, CORRELATION) == candidate["images"]
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("correlationId", "wrong"),
        ("sourceSha", "c" * 40),
        ("dockerfile", "Other/Dockerfile"),
        ("context", "Other"),
        ("image", "other:tag"),
        ("movesMoney", True),
        ("deploymentPerformed", True),
        ("timestampUtc", "2026-10-25T00:00:00"),
        ("images", {"image": "korenetsacr.azurecr.io/mcp/runbook-executor:latest"}),
        ("images", {"image": f"korenetsacr.azurecr.io/other@sha256:{'b' * 64}"}),
    ],
)
def test_rejects_unbound_receipt(parameters, field, value):
    candidate = receipt(parameters)
    candidate[field] = value
    with pytest.raises(module.build.RunbookError):
        module.validate_receipt(candidate, SOURCE, CORRELATION)


def test_execute_waits_for_success_and_verified_receipt(
    parameters, monkeypatch, capsys
):
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setattr(
        module.build, "require_github_app_credentials", lambda: ("1", "2", "synthetic")
    )
    monkeypatch.setattr(
        module.build, "mint_installation_token", lambda *args: "synthetic"
    )
    monkeypatch.setattr(module.build, "resolve_current_main", lambda token: SOURCE)
    calls = []
    monkeypatch.setattr(
        module.build,
        "wait_for_workflow",
        lambda *args: calls.append(args)
        or {"id": 123, "html_url": "https://example.invalid/123"},
    )
    monkeypatch.setattr(
        module.build, "download_receipt", lambda *args: receipt(parameters)
    )
    assert module.build.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["mode"] == "EXECUTE"
    assert output["workflowRunId"] == 123
    assert output["images"] == receipt(parameters)["images"]
    assert calls[0][1:3] == (SOURCE, CORRELATION)


def test_stale_main_rejects_before_dispatch(parameters, monkeypatch):
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setattr(
        module.build, "require_github_app_credentials", lambda: ("1", "2", "synthetic")
    )
    monkeypatch.setattr(
        module.build, "mint_installation_token", lambda *args: "synthetic"
    )
    monkeypatch.setattr(module.build, "resolve_current_main", lambda token: "c" * 40)
    monkeypatch.setattr(
        module.build,
        "wait_for_workflow",
        lambda *args: pytest.fail("Unapproved build dispatched"),
    )
    assert module.build.main() == 15
