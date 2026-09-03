#!/usr/bin/env python3
"""Deploy the digest-locked Bob MCP allocation agent package set."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zipfile import ZipFile

RUNBOOK_ID = "RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_VERSION = "114.0.0"
EXPECTED_TEAM_NAME = "KoreNet Docs"
EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_MCP_AGENTS_114_0_0"
EXPECTED_PACKAGES = (
    {
        "slug": "hardkore-team",
        "externalId": "84e5a88f-f0a9-418a-91a9-0a989221f761",
        "sha256": "23298684e03fb80ab9011605efe216051a5b1e633a2e01ccf0122f678fee46f4",
    },
    {
        "slug": "copilot-prime",
        "externalId": "6479bf13-bfc5-4524-ac92-229400f56156",
        "sha256": "cc74bbb5d143da34e03de3fd4e1ec3fcdbe7ab28441742af2fc2925606e3ee23",
    },
    {
        "slug": "benjii-prime",
        "externalId": "0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35",
        "sha256": "b2ec49a1e552227a980b8c7c97abb5fb94d4d3526ebbd2f92e7af2c7332ec2de",
    },
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bob.mcp.agent.catalog.deploy",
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


def fail(correlation_id: str, reason: str, code: int, **extra: object) -> int:
    emit("REJECTED", correlation_id, reason, **extra)
    return code


def parse_parameters() -> dict[str, Any]:
    parsed = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    if not isinstance(parsed, dict):
        raise ValueError("Parameters must be a JSON object")
    return parsed


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    expected = {
        "version": EXPECTED_VERSION,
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
    return None


def validate_package(repo_root: Path, package: dict[str, str]) -> Path:
    zip_path = (
        repo_root
        / "MSTeamsNotification.Module"
        / "TeamsAgentManifests"
        / "production_zips"
        / f"{package['slug']}-copilot-manifest-v{EXPECTED_VERSION}.zip"
    )
    if not zip_path.is_file():
        raise ValueError(f"Validated ZIP missing: {zip_path}")
    if hashlib.sha256(zip_path.read_bytes()).hexdigest() != package["sha256"]:
        raise ValueError(f"ZIP SHA-256 mismatch for {package['slug']}")
    with ZipFile(zip_path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    if manifest.get("version") != EXPECTED_VERSION:
        raise ValueError(f"Manifest version mismatch for {package['slug']}")
    if str(manifest.get("id", "")).lower() != package["externalId"]:
        raise ValueError(f"Manifest external ID mismatch for {package['slug']}")
    return zip_path


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(correlation_id, "Runbook ID mismatch", 2)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return fail(correlation_id, "Confirmation phrase mismatch", 3)
    try:
        parameters = parse_parameters()
    except (ValueError, json.JSONDecodeError) as exc:
        return fail(correlation_id, f"Invalid parameters: {exc}", 4)
    parameter_error = validate_parameters(parameters)
    if parameter_error:
        return fail(correlation_id, parameter_error, 5)

    repo_root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])).resolve()
    publisher = repo_root / "Scripts" / "Publish-And-Install-Agent.ps1"
    if not publisher.is_file():
        return fail(correlation_id, f"Approved publisher missing: {publisher}", 6)
    refresh_cache = Path(os.environ.get("TEMP", "")) / "fleet-deploy-refresh.dat"
    if not refresh_cache.is_file():
        return fail(correlation_id, "Delegated Graph refresh-token cache unavailable", 7)

    try:
        validated = [(package, validate_package(repo_root, package)) for package in EXPECTED_PACKAGES]
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        return fail(correlation_id, str(exc), 8)

    completed: list[str] = []
    for package, zip_path in validated:
        proc = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(publisher),
                "-Slug",
                package["slug"],
                "-TeamName",
                EXPECTED_TEAM_NAME,
                "-PackagePath",
                str(zip_path),
                "-ExpectedSha256",
                package["sha256"],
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
                f"Catalog publish/install failed for {package['slug']}",
                completed=completed,
                exitCode=proc.returncode,
                stdoutTail=proc.stdout[-4000:],
                stderrTail=proc.stderr[-3000:],
            )
            return 9
        completed.append(package["slug"])

    emit(
        "COMPLETED",
        correlation_id,
        "Bob MCP agent packages published and Teams installs reconciled",
        version=EXPECTED_VERSION,
        teamName=EXPECTED_TEAM_NAME,
        agents=completed,
        packageDigests={package["slug"]: package["sha256"] for package in EXPECTED_PACKAGES},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())