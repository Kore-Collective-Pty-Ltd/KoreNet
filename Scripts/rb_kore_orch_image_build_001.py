#!/usr/bin/env python3
"""Governed, fixed-recipe KoreOrch recovery image build; never deploys."""

from __future__ import annotations

import importlib.util
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

_spec = importlib.util.spec_from_file_location(
    "kore_orch_build_runner",
    Path(__file__).with_name("rb_globalpipelines_image_build_001.py"),
)
if _spec is None or _spec.loader is None:
    raise RuntimeError("Shared build runner unavailable")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

RUNBOOK_ID = "RB-KORE-ORCH-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/kore-orch-recovery@sha256:[a-f0-9]{64}$"
)
build.RUNBOOK_ID = RUNBOOK_ID
build.EXPECTED_PHRASE = EXPECTED_PHRASE
build.WORKFLOW_FILE = "kore-orch-image-build.yml"
build.WORKFLOW_TITLE_PREFIX = "KoreOrch recovery build"
build.EVENT_TYPE = "kore.orch.image.build"
build.BUILT_EVENT_TYPE = "kore.orch.image.built"
build.RECEIPT_ARTIFACT_PREFIX = "kore-orch-image-build-receipt"
build.RECEIPT_FILENAME = "kore-orch-image-build-receipt.json"
_load_shared_parameters = build.load_parameters


def load_parameters() -> dict[str, Any]:
    parameters = _load_shared_parameters()
    raw = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    if set(raw) - {"sourceSha", "executionIntentObject", "execute", "timeoutSeconds"}:
        raise build.RunbookError("Unsupported build parameter; recipe is fixed", 6)
    intent = parameters["executionIntentObject"]
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "BUILD_KORE_ORCH_RECOVERY_IMAGE"
        or intent.get("movesMoney") is not False
        or intent.get("deploymentPerformed") is not False
    ):
        raise build.RunbookError("Intent does not match the build-only contract", 6)
    return parameters


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    try:
        timestamp = datetime.fromisoformat(receipt.get("timestampUtc"))
    except (TypeError, ValueError) as error:
        raise build.RunbookError("Invalid build receipt timestamp", 14) from error
    if (
        receipt.get("eventType") != build.BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
        or receipt.get("dockerfile") != "KoreNet.API/Dockerfile"
        or receipt.get("hostProject") != "KoreNet.API/KoreNet.API.csproj"
    ):
        raise build.RunbookError("Build receipt does not match approved request", 14)
    images = receipt.get("images")
    if (
        not isinstance(images, dict)
        or set(images) != {"koreOrchRecovery"}
        or not isinstance(images["koreOrchRecovery"], str)
        or not IMAGE_RE.fullmatch(images["koreOrchRecovery"])
    ):
        raise build.RunbookError("Invalid recovery image map or digest", 14)
    return images


build.load_parameters = load_parameters
build.validate_receipt = validate_receipt

if __name__ == "__main__":
    raise SystemExit(build.main())