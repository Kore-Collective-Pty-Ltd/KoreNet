#!/usr/bin/env python3
"""Dispatch the governed single-image build without deployment capabilities."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from rb_globalpipelines_image_build_001 import create_build_engine

build = create_build_engine()
RUNBOOK_ID = "RB-SELFHOSTED-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BUILD_SINGLE_IMAGE"
IMAGE_RE = re.compile(
    r"[a-z0-9]+(?:[._-][a-z0-9]+)*(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*"
    r":[a-zA-Z0-9_][a-zA-Z0-9._-]{0,127}"
)

build.RUNBOOK_ID = RUNBOOK_ID
build.EXPECTED_PHRASE = EXPECTED_PHRASE
build.WORKFLOW_FILE = "selfhosted-image-build.yml"
build.WORKFLOW_TITLE_PREFIX = "Self-hosted image build"
build.EVENT_TYPE = "selfhosted.image.build"
build.BUILT_EVENT_TYPE = "selfhosted.image.built"
build.RECEIPT_ARTIFACT_PREFIX = "selfhosted-image-build-receipt"
build.RECEIPT_FILENAME = "selfhosted-image-build-receipt.json"
_load_shared_parameters = build.load_parameters


def build_inputs() -> dict[str, str]:
    raw = build.json.loads(build.os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    image = raw.get("image")
    if (
        not isinstance(image, str)
        or not IMAGE_RE.fullmatch(image)
        or "korenetsacr.azurecr.io" in image
        or image.rsplit(":", 1)[1] in ("latest", "7.7.7")
    ):
        raise build.RunbookError("image must be a non-stub repository:tag", 6)
    result = {"image": image}
    for field, default in (("dockerfile", None), ("context", ".")):
        value = raw.get(field, default)
        if (
            not isinstance(value, str)
            or not value
            or re.fullmatch(r"[a-zA-Z0-9_./-]+", value) is None
            or value.startswith(("/", "-"))
            or ".." in PurePosixPath(value).parts
            or str(PurePosixPath(value)) != value
        ):
            raise build.RunbookError(f"{field} must be a repository-relative path", 6)
        result[field] = value
    return result


def load_parameters() -> dict[str, Any]:
    parameters = _load_shared_parameters()
    inputs = build_inputs()
    intent = parameters["executionIntentObject"]
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "sourceSha": parameters["sourceSha"],
        **inputs,
    }
    if (
        any(intent.get(key) != value for key, value in expected.items())
        or intent.get("movesMoney") is not False
        or intent.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "executionIntentObject build-only contract mismatch", 6
        )
    parameters.update(inputs)
    return parameters


def dispatch_workflow(token: str, source_sha: str, correlation_id: str) -> None:
    build.github_request(
        "POST",
        f"/repos/{build.GITHUB_REPOSITORY}/actions/workflows/{build.WORKFLOW_FILE}/dispatches",
        token,
        {
            "ref": build.WORKFLOW_REF,
            "inputs": {
                "sourceSha": source_sha,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
                **build_inputs(),
            },
        },
        expected_statuses=(204,),
    )


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    if not isinstance(receipt, dict):
        raise build.RunbookError("Build receipt must be an object", 14)
    try:
        timestamp = datetime.fromisoformat(receipt.get("timestampUtc"))
    except (TypeError, ValueError) as error:
        raise build.RunbookError("Build receipt timestamp is invalid", 14) from error
    expected = {
        "eventType": build.BUILT_EVENT_TYPE,
        "runbookId": RUNBOOK_ID,
        "sourceSha": source_sha,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        **build_inputs(),
    }
    if (
        any(receipt.get(key) != value for key, value in expected.items())
        or timestamp.tzinfo is None
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "Build receipt does not match the approved request", 14
        )
    repository = expected["image"].rsplit(":", 1)[0]
    images = receipt.get("images")
    if (
        not isinstance(images, dict)
        or set(images) != {"image"}
        or not isinstance(images["image"], str)
        or not re.fullmatch(
            rf"korenetsacr\.azurecr\.io/{re.escape(repository)}@sha256:[a-f0-9]{{64}}",
            images["image"],
        )
    ):
        raise build.RunbookError(
            "Build receipt must contain the exact immutable image", 14
        )
    return images


build.load_parameters = load_parameters
build.dispatch_workflow = dispatch_workflow
build.validate_receipt = validate_receipt


if __name__ == "__main__":
    raise SystemExit(build.main())
