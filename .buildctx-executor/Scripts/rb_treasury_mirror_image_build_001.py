#!/usr/bin/env python3
"""RB-TREASURY-MIRROR-IMAGE-BUILD-001: governed Treasury image build."""

from __future__ import annotations

import json
import re
import zipfile
from datetime import datetime
from io import BytesIO
from typing import Any

import rb_globalpipelines_image_build_001 as governed

RUNBOOK_ID = "RB-TREASURY-MIRROR-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
WORKFLOW_FILE = "treasury-mirror-image-build.yml"
IMAGE_PATTERNS = {
    "koretreasury": re.compile(
        r"^korenetsacr\.azurecr\.io/koretreasury@sha256:[a-f0-9]{64}$"
    ),
    "treasuryOs": re.compile(
        r"^korenetsacr\.azurecr\.io/omega10-treasury-os@sha256:[a-f0-9]{64}$"
    ),
    "mcpTreasuryOs": re.compile(
        r"^korenetsacr\.azurecr\.io/mcp-treasury-os-server@sha256:[a-f0-9]{64}$"
    ),
    "runbookExecutor": re.compile(
        r"^korenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}$"
    ),
}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "treasury.mirror.images.build",
                "timestampUtc": datetime.now().astimezone().isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "deploymentPerformed": False,
                **extra,
            },
            indent=2,
        )
    )


def workflow_title(source_sha: str, correlation_id: str) -> str:
    return f"Treasury mirror build {source_sha} ({correlation_id})"


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    response = governed.github_json(
        "GET",
        f"/repos/{governed.GITHUB_REPOSITORY}/actions/runs/{run_id}/artifacts",
        token,
    )
    artifacts = response.get("artifacts") if isinstance(response, dict) else None
    if not isinstance(artifacts, list):
        raise governed.RunbookError(
            "GitHub workflow-artifacts response was malformed", 14
        )
    expected_name = f"treasury-mirror-image-build-receipt-{correlation_id}"
    artifact = next(
        (
            item
            for item in artifacts
            if isinstance(item, dict)
            and item.get("name") == expected_name
            and item.get("expired") is False
        ),
        None,
    )
    if artifact is None or not isinstance(artifact.get("archive_download_url"), str):
        raise governed.RunbookError("Build workflow receipt artifact is missing", 14)
    _, archive = governed.github_request(
        "GET", artifact["archive_download_url"], token, expected_statuses=(200,)
    )
    try:
        with zipfile.ZipFile(BytesIO(archive)) as receipt_zip:
            return json.loads(
                receipt_zip.read("treasury-mirror-image-build-receipt.json").decode(
                    "utf-8"
                )
            )
    except (
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
    ) as error:
        raise governed.RunbookError(
            "Build workflow receipt artifact is malformed", 14
        ) from error


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    timestamp = receipt.get("timestampUtc")
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as error:
        raise governed.RunbookError(
            "Build workflow receipt has an invalid timestamp", 14
        ) from error
    if (
        receipt.get("eventType") != "treasury.mirror.images.built"
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise governed.RunbookError(
            "Build workflow receipt does not match the approved request", 14
        )
    images = receipt.get("images")
    if not isinstance(images, dict) or set(images) != set(IMAGE_PATTERNS):
        raise governed.RunbookError(
            "Build workflow receipt has an invalid image map", 14
        )
    for key, pattern in IMAGE_PATTERNS.items():
        if not isinstance(images[key], str) or not pattern.fullmatch(images[key]):
            raise governed.RunbookError(
                "Build workflow receipt contains invalid image digests", 14
            )
    return images


def main() -> int:
    governed.RUNBOOK_ID = RUNBOOK_ID
    governed.EXPECTED_PHRASE = EXPECTED_PHRASE
    governed.WORKFLOW_FILE = WORKFLOW_FILE
    governed.emit = emit
    governed.workflow_title = workflow_title
    governed.download_receipt = download_receipt
    governed.validate_receipt = validate_receipt
    return governed.main()


if __name__ == "__main__":
    raise SystemExit(main())
