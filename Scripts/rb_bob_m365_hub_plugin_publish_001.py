#!/usr/bin/env python3
"""Governed Bob The Builder M365 hub plugin publication dispatcher."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zipfile import ZipFile

RUNBOOK_ID = "RB-BOB-M365-HUB-PLUGIN-PUBLISH-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_SLUG = "bob-the-builder"
EXPECTED_VERSION = "90009.0.0"
EXPECTED_EXTERNAL_ID = "8c8a3bd1-bb93-45a6-a495-380783e62b49"
EXPECTED_TEAMS_APP_ID = "d25f6322-3790-4391-9488-02e681d9118a"
EXPECTED_ZIP_SHA256 = "236f5cf35f750b4ec957db594351b3e5d03fa9ea3ee01f5f0a6fb1ba2c363241"
EXPECTED_TEAM_NAME = "KoreNet Docs"
EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_M365_HUB_PLUGIN_90009_0_0"


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bob.m365.hub.plugin.publish",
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


def parse_parameters() -> dict[str, Any]:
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
    if intent.get("requestedAction") != EXPECTED_ACTION:
        return "executionIntentObject.requestedAction mismatch"
    if intent.get("zipSha256") != EXPECTED_ZIP_SHA256:
        return "executionIntentObject.zipSha256 mismatch"
    return None


def validate_package(zip_path: Path) -> str | None:
    if not zip_path.is_file():
        return f"Validated ZIP missing: {zip_path}"
    if hashlib.sha256(zip_path.read_bytes()).hexdigest() != EXPECTED_ZIP_SHA256:
        return "ZIP SHA-256 does not match registered digest"

    try:
        with ZipFile(zip_path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            declarative = json.loads(archive.read("declarative-agent-manifest.json"))
            plugin = json.loads(archive.read("korenet-tools-plugin.json"))
            openapi = json.loads(archive.read("korenet-tools-openapi.json"))
    except (KeyError, json.JSONDecodeError, OSError) as exc:
        return f"Package contract invalid: {exc}"

    if manifest.get("version") != EXPECTED_VERSION:
        return "Package manifest version mismatch"
    if str(manifest.get("id", "")).lower() != EXPECTED_EXTERNAL_ID:
        return "Package manifest identity mismatch"
    if "MCP tools from the hub" not in str(declarative.get("description", "")):
        return "Package is missing MCP hub discoverability text"

    runtimes = plugin.get("runtimes")
    runtime = runtimes[0] if isinstance(runtimes, list) and runtimes else {}
    auth = runtime.get("auth") if isinstance(runtime, dict) else {}
    if not isinstance(auth, dict) or auth.get("type") != "ApiKeyPluginVault":
        return "Package plugin must use ApiKeyPluginVault"
    if not str(auth.get("reference_id", "")).strip():
        return "Package plugin vault reference is missing"

    function_names = {
        item.get("name")
        for item in plugin.get("functions", [])
        if isinstance(item, dict)
    }
    run_for = (
        set(runtime.get("run_for_functions", []))
        if isinstance(runtime, dict)
        else set()
    )
    operations = {
        operation.get("operationId")
        for path_item in openapi.get("paths", {}).values()
        if isinstance(path_item, dict)
        for operation in path_item.values()
        if isinstance(operation, dict) and operation.get("operationId")
    }
    for required in ("listMcpServers", "invokeMcp"):
        if (
            required not in function_names
            or required not in run_for
            or required not in operations
        ):
            return f"Package hub function is not fully bound: {required}"
    return None


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(correlation_id, "Runbook ID mismatch", 2)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return fail(correlation_id, "Confirmation phrase mismatch", 3)

    try:
        parameters = parse_parameters()
    except ValueError as exc:
        return fail(correlation_id, str(exc), 4)
    parameter_error = validate_parameters(parameters)
    if parameter_error:
        return fail(correlation_id, parameter_error, 5)

    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()
    zip_path = (
        repo_root
        / "MSTeamsNotification.Module"
        / "TeamsAgentManifests"
        / "production_zips"
        / f"{EXPECTED_SLUG}-copilot-manifest-v{EXPECTED_VERSION}.zip"
    )
    package_error = validate_package(zip_path)
    if package_error:
        return fail(correlation_id, package_error, 6)

    refresh_cache = Path(os.environ.get("TEMP", "")) / "fleet-deploy-refresh.dat"
    if not refresh_cache.is_file():
        return fail(
            correlation_id, "Delegated Graph refresh-token cache unavailable", 7
        )
    publisher = repo_root / "Scripts" / "Publish-And-Install-Agent.ps1"
    if not publisher.is_file():
        return fail(correlation_id, "Approved publisher script unavailable", 8)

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
            "-PackagePath",
            str(zip_path),
            "-ExpectedSha256",
            EXPECTED_ZIP_SHA256,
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
            "Bob M365 hub plugin publish/install failed",
            exitCode=proc.returncode,
            stdoutTail=proc.stdout[-4000:],
            stderrTail=proc.stderr[-3000:],
        )
        return 9

    emit(
        "COMPLETED",
        correlation_id,
        "Bob M365 hub plugin published and Teams install reconciled",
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
