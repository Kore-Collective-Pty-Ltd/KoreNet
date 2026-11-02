#!/usr/bin/env python3
"""Dispatch the governed payroll or banking-only image build workflow."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any


def _load_base() -> Any:
    path = Path(__file__).with_name("rb_globalpipelines_image_build_001.py")
    spec = importlib.util.spec_from_file_location("globalpipelines_build_base", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load governed build dispatcher")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = _load_base()
RUNBOOK_ID = "RB-KOREBANK-PAYROLL-IMAGES-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BUILD_KOREBANK_PAYROLL_RELEASE_IMAGES"
IMAGE_REPOSITORIES = {
    "kcm1": "korenet/kcm1-frontend",
    "korebank": "banking-portal",
    "compliance": "compliance-dashboard",
    "treasury": "treasury-dashboard",
    "kma": "kma",
    "settlements": "settlements-dashboard",
    "uma": "uma",
}

base.RUNBOOK_ID = RUNBOOK_ID
base.EXPECTED_PHRASE = EXPECTED_PHRASE
base.WORKFLOW_FILE = "korebank-payroll-images-build.yml"
base.WORKFLOW_TITLE_PREFIX = "KoreBank payroll images build"
base.EVENT_TYPE = "korebank.payroll.images.build"
base.BUILT_EVENT_TYPE = "korebank.payroll.images.built"
base.RECEIPT_ARTIFACT_PREFIX = "korebank-payroll-images-build-receipt"
base.RECEIPT_FILENAME = "korebank-payroll-images-build-receipt.json"
base_load_parameters = base.load_parameters


def requested_scope() -> str:
    raw = base.json.loads(base.os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    scope = raw.get("imageScope", "payroll")
    if scope not in ("payroll", "banking"):
        raise base.RunbookError("imageScope must be payroll or banking", 6)
    return scope


def load_parameters() -> dict[str, Any]:
    parameters = base_load_parameters()
    scope = requested_scope()
    intent = parameters["executionIntentObject"]
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
        or intent.get("movesMoney") is not False
        or intent.get("deploymentPerformed") is not False
    ):
        raise base.RunbookError(
            "executionIntentObject does not match the build-only contract", 6
        )
    if intent.get("imageScope", "payroll") != scope:
        raise base.RunbookError("executionIntentObject.imageScope mismatch", 6)
    parameters["imageScope"] = scope
    return parameters


def dispatch_workflow(token: str, source_sha: str, correlation_id: str) -> None:
    base.github_request(
        "POST",
        f"/repos/{base.GITHUB_REPOSITORY}/actions/workflows/{base.WORKFLOW_FILE}/dispatches",
        token,
        {
            "ref": base.WORKFLOW_REF,
            "inputs": {
                "sourceSha": source_sha,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
                "imageScope": requested_scope(),
            },
        },
        expected_statuses=(204,),
    )


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    timestamp = receipt.get("timestampUtc")
    try:
        parsed_timestamp = base.datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as error:
        raise base.RunbookError(
            "Build workflow receipt has an invalid timestamp", 14
        ) from error
    if (
        receipt.get("eventType") != base.BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise base.RunbookError(
            "Build workflow receipt does not match the approved request", 14
        )
    scope = requested_scope()
    if receipt.get("imageScope", "payroll") != scope:
        raise base.RunbookError("Build workflow receipt imageScope mismatch", 14)
    repositories = (
        {"korebank": "korebank-portal"} if scope == "banking" else IMAGE_REPOSITORIES
    )
    images = receipt.get("images")
    if not isinstance(images, dict) or set(images) != set(repositories):
        raise base.RunbookError("Build workflow receipt has an invalid image map", 14)
    validated: dict[str, str] = {}
    for key, repository in repositories.items():
        image = images.get(key)
        pattern = (
            rf"^korenetsacr\.azurecr\.io/{re.escape(repository)}@sha256:[a-f0-9]{{64}}$"
        )
        if not isinstance(image, str) or re.fullmatch(pattern, image) is None:
            raise base.RunbookError(
                f"Build workflow receipt has invalid image: {key}", 14
            )
        validated[key] = image
    return validated


base.validate_receipt = validate_receipt
base.load_parameters = load_parameters
base.dispatch_workflow = dispatch_workflow


if __name__ == "__main__":
    raise SystemExit(base.main())
