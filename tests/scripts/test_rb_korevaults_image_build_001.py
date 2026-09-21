from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"
SCRIPT = SCRIPTS / "rb_korevaults_image_build_001.py"


def load_runbook():
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location("korevaults_image_build", SCRIPT)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.modules.pop("rb_globalpipelines_image_build_001", None)
        sys.path.remove(str(SCRIPTS))


def test_dry_run_requires_exact_build_only_intent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runbook = load_runbook()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-KOREVAULTS-IMAGE-BUILD-001",'
        '"requestedAction":"BUILD_KOREVAULTS_MCP_IMAGE",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )

    parameters = runbook.load_parameters()

    assert parameters["execute"] is False
    assert parameters["sourceSha"] == "a" * 40


def test_wrong_intent_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    runbook = load_runbook()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-KOREVAULTS-ROLLOUT-001",'
        '"requestedAction":"BUILD_KOREVAULTS_MCP_IMAGE",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )

    with pytest.raises(runbook.build.RunbookError, match="build-only contract"):
        runbook.load_parameters()


def test_other_build_wrappers_cannot_mutate_loaded_engine(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    runbook = load_runbook()
    engine = runbook.build
    parser = engine.load_parameters
    for name in ("koreoracle", "payment_reconciliation", "teams_approvals", "approval_restore"):
        path = SCRIPTS / f"rb_{name}_image_build_001.py"
        spec = importlib.util.spec_from_file_location(f"isolated_test_{name}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.build is not engine
        assert engine.RUNBOOK_ID == runbook.RUNBOOK_ID
        assert engine.load_parameters is parser
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-KOREVAULTS-IMAGE-BUILD-001",'
        '"requestedAction":"BUILD_KOREVAULTS_MCP_IMAGE",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )
    assert engine.load_parameters()["execute"] is False


def test_receipt_accepts_only_exact_immutable_repository() -> None:
    runbook = load_runbook()
    correlation_id = "11111111-1111-4111-8111-111111111111"
    source_sha = "a" * 40
    receipt = {
        "eventType": "korevaults.image.built",
        "runbookId": "RB-KOREVAULTS-IMAGE-BUILD-001",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "workflowRunId": "12345",
        "workflowRunAttempt": "1",
        "buildTag": f"{source_sha}-{correlation_id}-12345-1",
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {"mcp": f"korenetsacr.azurecr.io/mcp/korevaults@sha256:{'b' * 64}"},
    }

    assert (
        runbook.validate_receipt(receipt, source_sha, correlation_id)
        == receipt["images"]
    )

    receipt["images"][
        "mcp"
    ] = f"korenetsacr.azurecr.io/mcp/koreoracle@sha256:{'b' * 64}"
    with pytest.raises(runbook.build.RunbookError, match="invalid KoreVaults image"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)


def test_receipt_rejects_uncorrelated_build_tag() -> None:
    runbook = load_runbook()
    correlation_id = "11111111-1111-4111-8111-111111111111"
    source_sha = "a" * 40
    receipt = {
        "eventType": "korevaults.image.built",
        "runbookId": "RB-KOREVAULTS-IMAGE-BUILD-001",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "workflowRunId": "12345",
        "workflowRunAttempt": "1",
        "buildTag": f"{source_sha}-wrong-correlation-12345-1",
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {"mcp": f"korenetsacr.azurecr.io/mcp/korevaults@sha256:{'b' * 64}"},
    }

    with pytest.raises(runbook.build.RunbookError, match="approved request"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)
