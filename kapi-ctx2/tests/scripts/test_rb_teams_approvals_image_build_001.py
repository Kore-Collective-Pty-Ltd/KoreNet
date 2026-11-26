from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"
SCRIPT = SCRIPTS / "rb_teams_approvals_image_build_001.py"


def load_runbook():
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location("teams_approvals_image_build", SCRIPT)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.modules.pop("rb_globalpipelines_image_build_001", None)
        sys.path.remove(str(SCRIPTS))


def test_dry_run_requires_exact_build_only_intent(monkeypatch: pytest.MonkeyPatch) -> None:
    runbook = load_runbook()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-TEAMS-APPROVALS-IMAGE-BUILD-001",'
        '"requestedAction":"BUILD_KORENET_APPROVALS_HOST_IMAGE",'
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
        '"executionIntentObject":{"runbookId":"RB-TEAMS-APPROVALS-PREREQUISITES-001",'
        '"requestedAction":"BUILD_KORENET_APPROVALS_HOST_IMAGE",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )

    with pytest.raises(runbook.build.RunbookError, match="build-only contract"):
        runbook.load_parameters()


def test_receipt_accepts_only_exact_immutable_repository() -> None:
    runbook = load_runbook()
    correlation_id = "11111111-1111-4111-8111-111111111111"
    source_sha = "a" * 40
    receipt = {
        "eventType": "teams.approvals.image.built",
        "runbookId": "RB-TEAMS-APPROVALS-IMAGE-BUILD-001",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "approvalsHost": (
                f"korenetsacr.azurecr.io/korenet/approvals-host@sha256:{'b' * 64}"
            )
        },
    }

    assert runbook.validate_receipt(receipt, source_sha, correlation_id) == receipt["images"]

    receipt["images"]["approvalsHost"] = (
        f"korenetsacr.azurecr.io/koreoracle@sha256:{'b' * 64}"
    )
    with pytest.raises(runbook.build.RunbookError, match="invalid approvals-host image"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)