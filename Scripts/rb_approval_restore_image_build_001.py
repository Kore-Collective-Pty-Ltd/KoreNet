#!/usr/bin/env python3
"""Governed APPROVAL-RESTORE-001 candidate image build; never deploys."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from typing import Any

from rb_globalpipelines_image_build_001 import create_build_engine

build = create_build_engine()

RUNBOOK_ID = "RB-APPROVAL-RESTORE-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/approval-restore-api@sha256:[a-f0-9]{64}$"
)

build.RUNBOOK_ID = RUNBOOK_ID
build.EXPECTED_PHRASE = EXPECTED_PHRASE
build.WORKFLOW_FILE = "approval-restore-image-build.yml"
build.WORKFLOW_TITLE_PREFIX = "Approval restore build"
build.EVENT_TYPE = "approval.restore.image.build"
build.BUILT_EVENT_TYPE = "approval.restore.image.built"
build.RECEIPT_ARTIFACT_PREFIX = "approval-restore-image-build-receipt"
build.RECEIPT_FILENAME = "approval-restore-image-build-receipt.json"

_load_shared_parameters = build.load_parameters


def load_parameters() -> dict[str, Any]:
    parameters = _load_shared_parameters()
    supplied = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    if set(supplied) - {
        "sourceSha",
        "executionIntentObject",
        "execute",
        "timeoutSeconds",
    }:
        raise build.RunbookError("Unsupported build parameters", 6)
    if parameters["executionIntentObject"] != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "BUILD_APPROVAL_RESTORE_API_IMAGE",
        "movesMoney": False,
        "deploymentPerformed": False,
    } or any(
        parameters["executionIntentObject"].get(field) is not False
        for field in ("movesMoney", "deploymentPerformed")
    ):
        raise build.RunbookError("Intent does not match the build-only contract", 6)
    return parameters


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    if not isinstance(receipt, dict):
        raise build.RunbookError("Build receipt must be an object", 14)
    try:
        timestamp = datetime.fromisoformat(receipt.get("timestampUtc"))
    except (TypeError, ValueError) as error:
        raise build.RunbookError(
            "Build receipt has an invalid timestamp", 14
        ) from error
    if (
        timestamp.tzinfo is None
        or receipt.get("eventType") != build.BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or receipt.get("sourceSha") != source_sha
        or receipt.get("dockerfile") != "KoreNet.API/Dockerfile"
        or receipt.get("hostProject") != "KoreNet.API/KoreNet.API.csproj"
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "Build receipt does not match the approved request", 14
        )
    images = receipt.get("images")
    if not isinstance(images, dict) or set(images) != {"approvalRestoreApi"}:
        raise build.RunbookError("Build receipt has an invalid image map", 14)
    image = images["approvalRestoreApi"]
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        raise build.RunbookError("Build receipt has an invalid candidate digest", 14)
    return {"approvalRestoreApi": image}


build.load_parameters = load_parameters
build.validate_receipt = validate_receipt


if __name__ == "__main__":
    raise SystemExit(build.main())
