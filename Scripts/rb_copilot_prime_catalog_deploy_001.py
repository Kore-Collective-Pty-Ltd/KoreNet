#!/usr/bin/env python3
"""Governed Copilot Prime catalog update and Teams install dispatcher."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-COPILOT-PRIME-CATALOG-DEPLOY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_SLUG = "copilot-prime"
EXPECTED_VERSION = "111.1.3"
EXPECTED_EXTERNAL_ID = "6479bf13-bfc5-4524-ac92-229400f56156"
EXPECTED_TEAMS_APP_ID = "a058afb0-287f-45ba-8f85-82e4b841d54b"
EXPECTED_ZIP_SHA256 = "30396e5d8ca7f61abc7694a3d9f01abc2ab7cd65fe977a00fa013bb7f09dc806"
EXPECTED_TEAM_NAME = "KoreNet Docs"


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "copilot.prime.catalog.deploy",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        )
    )


def fail(correlation_id: str, reason: str, code: int) -> int:
    emit("REJECTED", correlation_id, reason)
    return code


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parsed = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid parameters JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Parameters must be a JSON object")
    return parsed


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    expected = {
        "slug": EXPECTED_SLUG,
        "version": EXPECTED_VERSION,
        "externalId": EXPECTED_EXTERNAL_ID,
        "teamsAppId": EXPECTED_TEAMS_APP_ID,
        "zipSha256": EXPECTED_ZIP_SHA256,
        "teamName": EXPECTED_TEAM_NAME,
        "install": True,
        "execute": True,
        "executionFlag": True,
    }
    for key, expected_value in expected.items():
        if parameters.get(key) != expected_value:
            return f"Parameter {key} must equal the registered value"

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required"
    if intent.get("runbookId") != RUNBOOK_ID:
        return "executionIntentObject.runbookId mismatch"
    if intent.get("requestedAction") != "PUBLISH_AND_INSTALL_COPILOT_PRIME_111_1_3":
        return "executionIntentObject.requestedAction mismatch"
    if intent.get("zipSha256") != EXPECTED_ZIP_SHA256:
        return "executionIntentObject.zipSha256 mismatch"
    return None


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(correlation_id, "Runbook ID mismatch", 2)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return fail(correlation_id, "Confirmation phrase mismatch", 3)

    try:
        parameters = parse_parameters(correlation_id)
    except ValueError as exc:
        return fail(correlation_id, str(exc), 4)
    parameter_error = validate_parameters(parameters)
    if parameter_error:
        return fail(correlation_id, parameter_error, 5)

    repo_root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])).resolve()
    zip_path = (
        repo_root
        / "MSTeamsNotification.Module"
        / "TeamsAgentManifests"
        / "production_zips"
        / f"{EXPECTED_SLUG}-copilot-manifest-v{EXPECTED_VERSION}.zip"
    )
    if not zip_path.is_file():
        return fail(correlation_id, f"Validated ZIP missing: {zip_path}", 6)
    actual_digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if actual_digest != EXPECTED_ZIP_SHA256:
        return fail(correlation_id, "ZIP SHA-256 does not match registered digest", 7)

    refresh_cache = Path(os.environ.get("TEMP", "")) / "fleet-deploy-refresh.dat"
    if not refresh_cache.is_file():
        return fail(correlation_id, "Delegated Graph refresh-token cache unavailable", 8)

    publisher = repo_root / "Scripts" / "Publish-And-Install-Agent.ps1"
    if not publisher.is_file():
        return fail(correlation_id, "Approved publisher script unavailable", 9)

    proc = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(publisher),
            "-Slug",
            EXPECTED_SLUG,
            "-TeamName",
            EXPECTED_TEAM_NAME,
        ],
        cwd=repo_root,
        text=True,
        capture_output=True,
        timeout=600,
        check=False,
    )
    if proc.returncode != 0:
        emit(
            "FAILED",
            correlation_id,
            "Catalog publish/install failed",
            exitCode=proc.returncode,
            stdoutTail=proc.stdout[-4000:],
            stderrTail=proc.stderr[-3000:],
        )
        return 10

    emit(
        "COMPLETED",
        correlation_id,
        "Copilot Prime catalog definition published and Teams install reconciled",
        slug=EXPECTED_SLUG,
        version=EXPECTED_VERSION,
        externalId=EXPECTED_EXTERNAL_ID,
        teamsAppId=EXPECTED_TEAMS_APP_ID,
        zipSha256=EXPECTED_ZIP_SHA256,
        teamName=EXPECTED_TEAM_NAME,
        publisherOutputTail=proc.stdout[-4000:],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())