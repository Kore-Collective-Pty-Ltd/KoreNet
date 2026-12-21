import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "kore_orch_build", ROOT / "Scripts/rb_kore_orch_image_build_001.py"
)
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)
SOURCE = "a" * 40
CORRELATION = "07d89486-d6e7-49f9-8900-a566cfcb16bd"


def parameters():
    return {
        "sourceSha": SOURCE,
        "executionIntentObject": {
            "runbookId": adapter.RUNBOOK_ID,
            "requestedAction": "BUILD_KORE_ORCH_RECOVERY_IMAGE",
            "movesMoney": False,
            "deploymentPerformed": False,
        },
    }


def receipt():
    return {
        "eventType": "kore.orch.image.built",
        "runbookId": adapter.RUNBOOK_ID,
        "sourceSha": SOURCE,
        "correlationId": CORRELATION,
        "causationId": CORRELATION,
        "timestampUtc": "2026-09-12T00:00:00+00:00",
        "movesMoney": False,
        "deploymentPerformed": False,
        "dockerfile": "KoreNet.API/Dockerfile",
        "hostProject": "KoreNet.API/KoreNet.API.csproj",
        "images": {
            "koreOrchRecovery": "korenetsacr.azurecr.io/korenet/kore-orch-recovery@sha256:"
            + "b" * 64
        },
    }


def test_defaults_to_dry_run(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters()))
    assert adapter.load_parameters()["execute"] is False


@pytest.mark.parametrize("key,value", [
    ("sourceSha", "main"), ("execute", "true"), ("timeoutSeconds", True),
    ("dockerfile", "other/Dockerfile"), ("image", "other:latest"),
    ("context", "/tmp"), ("deploy", True),
])
def test_rejects_invalid_or_override_parameters(monkeypatch, key, value):
    payload = parameters()
    payload[key] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    with pytest.raises(adapter.build.RunbookError):
        adapter.load_parameters()


@pytest.mark.parametrize("key,value", [
    ("runbookId", "other"), ("requestedAction", "DEPLOY"),
    ("movesMoney", True), ("deploymentPerformed", True),
])
def test_rejects_incorrect_intent(monkeypatch, key, value):
    payload = parameters()
    payload["executionIntentObject"][key] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    with pytest.raises(adapter.build.RunbookError):
        adapter.load_parameters()


def test_accepts_exact_receipt():
    assert adapter.validate_receipt(receipt(), SOURCE, CORRELATION) == receipt()["images"]


@pytest.mark.parametrize("key,value", [
    ("eventType", "other"), ("runbookId", "other"), ("sourceSha", "c" * 40),
    ("correlationId", "other"), ("causationId", "other"),
    ("timestampUtc", "2026-09-12T00:00:00"), ("timestampUtc", None),
    ("movesMoney", True), ("deploymentPerformed", True),
    ("dockerfile", "other"), ("hostProject", "other"),
    ("images", {}), ("images", {"koreOrchRecovery": "repo:latest"}),
    ("images", {"koreOrchRecovery": "korenetsacr.azurecr.io/other@sha256:" + "b" * 64}),
])
def test_rejects_mismatched_receipt(key, value):
    payload = receipt()
    payload[key] = value
    with pytest.raises(adapter.build.RunbookError):
        adapter.validate_receipt(payload, SOURCE, CORRELATION)