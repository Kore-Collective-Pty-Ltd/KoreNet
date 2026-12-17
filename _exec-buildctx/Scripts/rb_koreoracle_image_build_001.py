#!/usr/bin/env python3
"""RB-KOREORACLE-IMAGE-BUILD-001: governed KoreOracle build-only workflow."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from rb_globalpipelines_image_build_001 import create_build_engine

build = create_build_engine()

RUNBOOK_ID = "RB-KOREORACLE-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
BACKEND_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/koreoracle@sha256:[a-f0-9]{64}$"
)
MCP_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/mcp/koreoracle@sha256:[a-f0-9]{64}$"
)

build.RUNBOOK_ID = RUNBOOK_ID
build.EXPECTED_PHRASE = EXPECTED_PHRASE
build.WORKFLOW_FILE = "koreoracle-image-build.yml"
build.WORKFLOW_TITLE_PREFIX = "KoreOracle build"
build.EVENT_TYPE = "koreoracle.images.build"
build.BUILT_EVENT_TYPE = "koreoracle.images.built"
build.RECEIPT_ARTIFACT_PREFIX = "koreoracle-image-build-receipt"
build.RECEIPT_FILENAME = "koreoracle-image-build-receipt.json"

_load_shared_parameters = build.load_parameters


def load_parameters() -> dict[str, Any]:
    parameters = _load_shared_parameters()
    intent = parameters["executionIntentObject"]
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction")
        != "BUILD_KOREORACLE_BACKEND_AND_MCP_IMAGES"
        or intent.get("movesMoney") is not False
        or intent.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "executionIntentObject does not match the KoreOracle build-only contract",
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
        raise build.RunbookError("Build workflow receipt has an invalid timestamp", 14) from error
    if (
        receipt.get("eventType") != build.BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError(
            "Build workflow receipt does not match the approved request", 14
        )
    images = receipt.get("images")
    if not isinstance(images, dict):
        raise build.RunbookError("Build workflow receipt has no image map", 14)
    backend = images.get("backend")
    mcp = images.get("mcp")
    if (
        not isinstance(backend, str)
        or not BACKEND_IMAGE_RE.fullmatch(backend)
        or not isinstance(mcp, str)
        or not MCP_IMAGE_RE.fullmatch(mcp)
    ):
        raise build.RunbookError(
            "Build workflow receipt contains invalid KoreOracle image digests", 14
        )
    return {"backend": backend, "mcp": mcp}


build.load_parameters = load_parameters
build.validate_receipt = validate_receipt


if __name__ == "__main__":
    raise SystemExit(build.main())