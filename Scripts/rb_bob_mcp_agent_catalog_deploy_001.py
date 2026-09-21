#!/usr/bin/env python3
"""Deploy the digest-locked Bob MCP allocation agent package set."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import urllib.error
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zipfile import ZipFile

RUNBOOK_ID = "RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_VERSION = "90014.0.0"
EXPECTED_TEAM_NAME = "KoreNet Docs"
EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_MCP_AGENTS_90014_0_0"
EXPECTED_PACKAGES = (
    {
        "slug": "hardkore-team",
        "externalId": "84e5a88f-f0a9-418a-91a9-0a989221f761",
        "sha256": "9b90447dd1b58c82c0ceafc2c311beb49c54dd63309773a50abb8e136fdc87ba",
    },
    {
        "slug": "copilot-prime",
        "externalId": "6479bf13-bfc5-4524-ac92-229400f56156",
        "sha256": "073288790c7ea2697c4dbf130430df0fb4a58800aca172933d2d10f13cdc684c",
    },
    {
        "slug": "benjii-prime",
        "externalId": "0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35",
        "sha256": "71dccec66055357667a27bc76f4abab592dd6414f8cce15b2c17b48ba9f18047",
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
                "causationId": correlation_id,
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


def _publisher_module():
    path = Path(__file__).with_name("rb_bob_m365_hub_plugin_publish_001.py")
    spec = importlib.util.spec_from_file_location("bob_catalog_transport", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Catalog transport unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def publish_packages(validated: list[tuple[dict[str, str], Path]]) -> list[str]:
    payloads = []
    for package, zip_path in validated:
        content = zip_path.read_bytes()
        if hashlib.sha256(content).hexdigest() != package["sha256"]:
            raise ValueError("Package changed after validation")
        with ZipFile(io.BytesIO(content)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        if (
            manifest.get("version") != EXPECTED_VERSION
            or manifest.get("id", "").lower() != package["externalId"]
        ):
            raise ValueError("Package identity changed after validation")
        payloads.append((package, content))
    transport = _publisher_module()
    with transport.DefaultAzureCredential() as credential:
        token = transport._get_graph_token(credential)
    root = "https://graph.microsoft.com/v1.0"

    def request(url, **kwargs):
        return transport._request_json(url, token=token, **kwargs)[1]

    def collection(url):
        response = request(url)
        if response.get("@odata.nextLink") or not isinstance(
            response.get("value"), list
        ):
            raise RuntimeError("Ambiguous or incomplete Graph collection")
        return response["value"]

    query = urllib.parse.urlencode(
        {
            "$filter": f"displayName eq '{EXPECTED_TEAM_NAME}'",
            "$select": "id,displayName,resourceProvisioningOptions",
        }
    )
    teams = [
        item
        for item in collection(f"{root}/groups?{query}")
        if item.get("displayName") == EXPECTED_TEAM_NAME
        and "Team" in item.get("resourceProvisioningOptions", [])
    ]
    if len(teams) != 1 or not teams[0].get("id"):
        raise RuntimeError("Expected exactly one target Team")
    team_id = urllib.parse.quote(teams[0]["id"], safe="")
    installed_url = f"{root}/teams/{team_id}/installedApps?$expand=teamsApp"
    completed = []
    for package, content in payloads:
        query = urllib.parse.urlencode(
            {
                "$filter": f"externalId eq '{package['externalId']}'",
                "$expand": "appDefinitions",
            }
        )
        catalog_url = f"{root}/appCatalogs/teamsApps?{query}"

        def catalog_app():
            apps = collection(catalog_url)
            if len(apps) > 1 or (
                apps
                and (
                    apps[0].get("externalId") != package["externalId"]
                    or not apps[0].get("id")
                )
            ):
                raise RuntimeError("Ambiguous catalog identity")
            return apps[0] if apps else None

        def published(app):
            return app is not None and any(
                item.get("version") == EXPECTED_VERSION
                and item.get("publishingState") == "published"
                for item in app.get("appDefinitions", [])
            )

        app = catalog_app()
        if app:
            expected_version = tuple(int(part) for part in EXPECTED_VERSION.split("."))
            for definition in app.get("appDefinitions", []):
                if (
                    tuple(int(part) for part in definition["version"].split("."))
                    > expected_version
                ):
                    raise RuntimeError("Refusing catalog version downgrade")
        if not published(app):
            endpoint = f"{root}/appCatalogs/teamsApps"
            if app:
                endpoint += (
                    "/" + urllib.parse.quote(app["id"], safe="") + "/appDefinitions"
                )
            try:
                request(
                    endpoint,
                    method="POST",
                    body=content,
                    content_type="application/zip",
                )
            except urllib.error.HTTPError as exc:
                if exc.code != 409:
                    raise
            app = catalog_app()
            if not published(app):
                raise RuntimeError("Catalog publication is not verified")
        app_id = app["id"]

        def installed():
            return any(
                item.get("teamsApp", {}).get("id") == app_id
                for item in collection(installed_url)
            )

        if not installed():
            body = json.dumps(
                {
                    "teamsApp@odata.bind": f"{root}/appCatalogs/teamsApps/{urllib.parse.quote(app_id, safe='')}"
                }
            ).encode()
            try:
                request(
                    f"{root}/teams/{team_id}/installedApps",
                    method="POST",
                    body=body,
                    content_type="application/json",
                )
            except urllib.error.HTTPError as exc:
                if exc.code != 409:
                    raise
            if not installed():
                raise RuntimeError("Team installation is not verified")
        completed.append(package["slug"])
    return completed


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

    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()
    try:
        validated = [
            (package, validate_package(repo_root, package))
            for package in EXPECTED_PACKAGES
        ]
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        return fail(correlation_id, str(exc), 8)

    try:
        completed = publish_packages(validated)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Catalog publication or installation is not verified",
            exceptionType=type(exc).__name__,
        )
        return 9

    emit(
        "COMPLETED",
        correlation_id,
        "Bob MCP agent packages published and Teams installs reconciled",
        version=EXPECTED_VERSION,
        teamName=EXPECTED_TEAM_NAME,
        agents=completed,
        packageDigests={
            package["slug"]: package["sha256"] for package in EXPECTED_PACKAGES
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
