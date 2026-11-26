#!/usr/bin/env python3
"""RB-KOREVAULTS-IMAGE-BUILD-001: governed KoreVaults build-only workflow."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from rb_globalpipelines_image_build_001 import create_build_engine

build = create_build_engine()

RUNBOOK_ID = "RB-KOREVAULTS-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MCP_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/mcp/korevaults@sha256:[a-f0-9]{64}$"
)

build.RUNBOOK_ID = RUNBOOK_ID
build.EXPECTED_PHRASE = EXPECTED_PHRASE
build.WORKFLOW_FILE = "korevaults-image-build.yml"
build.WORKFLOW_TITLE_PREFIX = "KoreVaults build"
build.EVENT_TYPE = "korevaults.image.build"
build.BUILT_EVENT_TYPE = "korevaults.image.built"
build.RECEIPT_ARTIFACT_PREFIX = "korevaults-image-build-receipt"
build.RECEIPT_FILENAME = "korevaults-image-build-receipt.json"

_load_shared_parameters = build.load_parameters


def load_parameters() -> dict[str, Any]:
    parameters = _load_shared_parameters()
    intent = parameters["executionIntentObject"]
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "BUILD_KOREVAULTS_MCP_IMAGE"
        or intent.get("movesMoney") is not False
        or intent.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "executionIntentObject does not match the KoreVaults build-only contract",
            6,
        )
    return parameters


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    timestamp = receipt.get("timestampUtc")
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as error:
        raise build.RunbookError(
            "Build workflow receipt has an invalid timestamp", 14
        ) from error
    workflow_run_id = receipt.get("workflowRunId")
    workflow_run_attempt = receipt.get("workflowRunAttempt")
    build_tag = receipt.get("buildTag")
    expected_tag_prefix = f"{source_sha}-{correlation_id}-"
    if (
        receipt.get("eventType") != build.BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
        or not isinstance(workflow_run_id, str)
        or not workflow_run_id.isdigit()
        or not isinstance(workflow_run_attempt, str)
        or not workflow_run_attempt.isdigit()
        or build_tag != f"{expected_tag_prefix}{workflow_run_id}-{workflow_run_attempt}"
    ):
        raise build.RunbookError(
            "Build workflow receipt does not match the approved request", 14
        )
    images = receipt.get("images")
    mcp = images.get("mcp") if isinstance(images, dict) else None
    if not isinstance(mcp, str) or not MCP_IMAGE_RE.fullmatch(mcp):
        raise build.RunbookError(
            "Build workflow receipt contains an invalid KoreVaults image digest", 14
        )
    return {"mcp": mcp}


build.load_parameters = load_parameters
build.validate_receipt = validate_receipt


if __name__ == "__main__":
    raise SystemExit(build.main())
