"""Behavioral tests for the KoreBank payroll image-build receipt gate."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts/rb_korebank_payroll_images_build_001.py"
SPEC = importlib.util.spec_from_file_location("korebank_images_build", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def receipt() -> dict[str, object]:
    correlation_id = "12345678-1234-4234-8234-123456789abc"
    source_sha = "a" * 40
    return {
        "eventType": "korebank.payroll.images.built",
        "runbookId": module.RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            key: f"korenetsacr.azurecr.io/{repository}@sha256:{index:064x}"
            for index, (key, repository) in enumerate(
                module.IMAGE_REPOSITORIES.items(), 1
            )
        },
    }


def parameters() -> dict[str, object]:
    return {
        "sourceSha": "a" * 40,
        "execute": False,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": module.REQUESTED_ACTION,
            "movesMoney": False,
            "deploymentPerformed": False,
        },
    }


def test_parameters_require_exact_build_only_intent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", module.base.json.dumps(parameters())
    )

    assert module.load_parameters()["executionIntentObject"]["movesMoney"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("runbookId", "RB-OTHER"),
        ("requestedAction", "DEPLOY_IMAGES"),
        ("movesMoney", True),
        ("deploymentPerformed", True),
    ],
)
def test_parameters_reject_intent_outside_build_only_contract(
    monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    candidate = parameters()
    intent = candidate["executionIntentObject"]
    assert isinstance(intent, dict)
    intent[field] = value
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", module.base.json.dumps(candidate))

    with pytest.raises(module.base.RunbookError, match="build-only contract"):
        module.load_parameters()


def test_valid_receipt_returns_exact_seven_image_map() -> None:
    value = receipt()
    images = module.validate_receipt(
        value, str(value["sourceSha"]), str(value["correlationId"])
    )

    assert set(images) == set(module.IMAGE_REPOSITORIES)


@pytest.mark.parametrize(
    "field,value", [("movesMoney", True), ("deploymentPerformed", True)]
)
def test_receipt_rejects_side_effect_claims(field: str, value: bool) -> None:
    candidate = receipt()
    candidate[field] = value

    with pytest.raises(module.base.RunbookError, match="does not match"):
        module.validate_receipt(
            candidate, str(candidate["sourceSha"]), str(candidate["correlationId"])
        )


def test_receipt_rejects_mutable_or_missing_image() -> None:
    candidate = receipt()
    images = candidate["images"]
    assert isinstance(images, dict)
    images["uma"] = "korenetsacr.azurecr.io/uma:latest"

    with pytest.raises(module.base.RunbookError, match="invalid image: uma"):
        module.validate_receipt(
            candidate, str(candidate["sourceSha"]), str(candidate["correlationId"])
        )


def banking_parameters(monkeypatch: pytest.MonkeyPatch) -> None:
    candidate = parameters()
    candidate["imageScope"] = "banking"
    candidate["executionIntentObject"]["imageScope"] = "banking"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", module.base.json.dumps(candidate))


def test_banking_scope_builds_only_dedicated_repository(monkeypatch) -> None:
    banking_parameters(monkeypatch)
    assert module.load_parameters()["imageScope"] == "banking"
    candidate = receipt()
    candidate["imageScope"] = "banking"
    candidate["images"] = {
        "korebank": f"korenetsacr.azurecr.io/korebank-portal@sha256:{'a' * 64}"
    }
    assert set(
        module.validate_receipt(
            candidate, candidate["sourceSha"], candidate["correlationId"]
        )
    ) == {"korebank"}


@pytest.mark.parametrize("scope", ["all", "", True, None, [], {}])
def test_rejects_unknown_build_scope(monkeypatch, scope) -> None:
    candidate = parameters()
    candidate["imageScope"] = scope
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", module.base.json.dumps(candidate))
    with pytest.raises(module.base.RunbookError, match="imageScope"):
        module.load_parameters()


def test_banking_scope_requires_matching_intent(monkeypatch) -> None:
    candidate = parameters()
    candidate["imageScope"] = "banking"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", module.base.json.dumps(candidate))
    with pytest.raises(module.base.RunbookError, match="imageScope mismatch"):
        module.load_parameters()


def test_banking_scope_rejects_payroll_receipt(monkeypatch) -> None:
    banking_parameters(monkeypatch)
    candidate = receipt()
    with pytest.raises(module.base.RunbookError, match="imageScope mismatch"):
        module.validate_receipt(
            candidate, candidate["sourceSha"], candidate["correlationId"]
        )
    candidate["imageScope"] = "banking"
    with pytest.raises(module.base.RunbookError, match="invalid image map"):
        module.validate_receipt(
            candidate, candidate["sourceSha"], candidate["correlationId"]
        )


def test_dispatch_preserves_approved_scope(monkeypatch) -> None:
    banking_parameters(monkeypatch)
    calls = []
    monkeypatch.setattr(
        module.base, "github_request", lambda *args, **kwargs: calls.append(args)
    )
    module.dispatch_workflow(
        "synthetic", "a" * 40, "12345678-1234-4234-8234-123456789abc"
    )
    assert calls[0][3]["inputs"]["imageScope"] == "banking"
