"""Offline policy tests for RB-GLOBALPIPELINES-IMAGE-BUILD-001."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-GLOBALPIPELINES-IMAGE-BUILD-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SOURCE_SHA = "a" * 40
CORRELATION_ID = "00000000-0000-4000-8000-000000000001"


def load_runbook_module():
    path = ROOT / "Scripts/rb_globalpipelines_image_build_001.py"
    spec = importlib.util.spec_from_file_location("globalpipelines_image_build", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def invoke(
    parameters: dict,
    phrase: str = PHRASE,
    correlation_id: str = CORRELATION_ID,
) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": correlation_id,
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
    }
    env.pop("GITHUB_APP_ID", None)
    env.pop("GITHUB_APP_INSTALLATION_ID", None)
    env.pop("GITHUB_APP_PRIVATE_KEY", None)
    return subprocess.run(
        [sys.executable, "Scripts/rb_globalpipelines_image_build_001.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def valid_parameters(**overrides: object) -> dict:
    parameters = {
        "sourceSha": SOURCE_SHA,
        "executionIntentObject": {"intent": "BUILD_ONLY"},
        "execute": False,
    }
    parameters.update(overrides)
    return parameters


def valid_receipt() -> dict:
    return {
        "eventType": "globalpipelines.images.built",
        "runbookId": RUNBOOK_ID,
        "correlationId": CORRELATION_ID,
        "causationId": CORRELATION_ID,
        "timestampUtc": "2026-08-05T15:00:00+00:00",
        "sourceSha": SOURCE_SHA,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "globalpipelines": (
                "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:" + "a" * 64
            ),
            "runbookExecutor": (
                "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:" + "b" * 64
            ),
        },
    }


def test_dry_run_is_build_only_and_does_not_require_credentials():
    result = invoke(valid_parameters())

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "COMPLETED"
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["deploymentPerformed"] is False
    assert payload["plan"] == {
        "repository": "Kore-Collective-Pty-Ltd/KoreNet",
        "workflow": "globalpipelines-image-build.yml",
        "ref": "main",
        "sourceSha": SOURCE_SHA,
    }


def test_rejects_confirmation_phrase_mismatch():
    result = invoke(valid_parameters(), phrase="wrong")

    assert result.returncode == 3
    assert "Confirmation phrase mismatch" in result.stdout


def test_rejects_non_commit_source_sha():
    result = invoke(valid_parameters(sourceSha="main"))

    assert result.returncode == 5
    assert "40-character commit SHA" in result.stdout


def test_rejects_invalid_correlation_id():
    result = invoke(valid_parameters(), correlation_id="not-a-uuid")

    assert result.returncode == 4
    assert "Correlation ID must be a UUID" in result.stdout


def test_requires_explicit_execution_intent_object():
    parameters = valid_parameters()
    del parameters["executionIntentObject"]

    result = invoke(parameters)

    assert result.returncode == 6
    assert "executionIntentObject must be an object" in result.stdout


def test_execute_fails_closed_without_github_app_credentials():
    result = invoke(valid_parameters(execute=True))

    assert result.returncode == 11
    payload = json.loads(result.stdout)
    assert payload["status"] == "FAILED"
    assert "GitHub App credentials are not configured" in payload["reason"]


def test_run_lookup_survives_main_advancing_after_dispatch(monkeypatch):
    module = load_runbook_module()
    expected_run = {
        "id": 42,
        "display_title": module.workflow_title(SOURCE_SHA, CORRELATION_ID),
        "head_sha": "b" * 40,
        "head_branch": "main",
        "event": "workflow_dispatch",
    }
    monkeypatch.setattr(
        module,
        "github_json",
        lambda *args, **kwargs: {"workflow_runs": [expected_run]},
    )

    assert module.find_workflow_run("token", SOURCE_SHA, CORRELATION_ID) == expected_run


def test_receipt_validation_rejects_causation_tampering():
    module = load_runbook_module()
    receipt = valid_receipt()
    receipt["causationId"] = "00000000-0000-4000-8000-000000000002"

    with pytest.raises(module.RunbookError, match="approved request"):
        module.validate_receipt(receipt, SOURCE_SHA, CORRELATION_ID)


@pytest.mark.parametrize("timestamp", ["invalid", "2026-08-05T15:00:00"])
def test_receipt_validation_rejects_invalid_or_naive_timestamp(timestamp):
    module = load_runbook_module()
    receipt = valid_receipt()
    receipt["timestampUtc"] = timestamp

    with pytest.raises(module.RunbookError):
        module.validate_receipt(receipt, SOURCE_SHA, CORRELATION_ID)


@pytest.mark.parametrize(
    "digest",
    [
        "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:" + "a" * 63,
        "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:" + "A" * 64,
        "korenetsacr.azurecr.io/korenet/globalpipelines:latest",
    ],
)
def test_receipt_validation_rejects_nonimmutable_digest(digest):
    module = load_runbook_module()
    receipt = valid_receipt()
    receipt["images"]["globalpipelines"] = digest

    with pytest.raises(module.RunbookError, match="invalid image digests"):
        module.validate_receipt(receipt, SOURCE_SHA, CORRELATION_ID)
