#!/usr/bin/env python3
"""Governed Bob The Builder M365 hub plugin publication dispatcher."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-BOB-M365-HUB-PLUGIN-PUBLISH-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_SLUG = "bob-the-builder"
EXPECTED_VERSION = "90013.0.0"
EXPECTED_EXTERNAL_ID = "8c8a3bd1-bb93-45a6-a495-380783e62b49"
EXPECTED_TEAMS_APP_ID = "d25f6322-3790-4391-9488-02e681d9118a"
EXPECTED_ZIP_SHA256 = "47e9e0885bf09cb7fb4933229404efb06aa04bff074ca60e0ab0eb700690e742"
EXPECTED_TEAM_NAME = "KoreNet Docs"
EXPECTED_ACTION = "PUBLISH_AND_INSTALL_BOB_M365_HUB_PLUGIN_90013_0_0"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net"
PUBLISHER_APP_ID_SECRET = "KORENET-AGENT-CATALOG-PUBLISHER-APP-ID"
PUBLISHER_CLIENT_SECRET = "KORENET-AGENT-CATALOG-PUBLISHER-CLIENT-SECRET"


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
    if not str(declarative.get("description", "")).strip():
        return "Package declarative-agent description is missing"
    namespace = plugin.get("namespace")
    if not isinstance(namespace, str) or not namespace.isalnum():
        return "Package plugin namespace is missing or invalid"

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
    if not operations:
        return "Package OpenAPI exposes no operations"
    required_hub_operations = {"listMcpServers", "invokeMcp"}
    if not required_hub_operations.issubset(operations):
        return "Package is missing MCP hub discovery or invocation operations"
    missing_functions = sorted(operations - function_names)
    if missing_functions:
        return "Package operations missing plugin functions: " + ", ".join(
            missing_functions
        )
    missing_runtime_bindings = sorted(operations - run_for)
    if missing_runtime_bindings:
        return "Package operations missing runtime bindings: " + ", ".join(
            missing_runtime_bindings
        )
    unknown_functions = sorted(function_names - operations)
    if unknown_functions:
        return "Package plugin functions missing OpenAPI operations: " + ", ".join(
            unknown_functions
        )
    unknown_runtime_bindings = sorted(run_for - operations)
    if unknown_runtime_bindings:
        return "Package runtime bindings missing OpenAPI operations: " + ", ".join(
            unknown_runtime_bindings
        )
    return None


def _request_json(
    url: str,
    *,
    token: str | None = None,
    method: str = "GET",
    body: bytes | None = None,
    content_type: str | None = None,
) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()
        return response.status, json.loads(payload) if payload else {}


def _get_secret(credential: DefaultAzureCredential, name: str) -> str:
    token = credential.get_token("https://vault.azure.net/.default").token
    _, payload = _request_json(
        f"{KEY_VAULT_URL}/secrets/{urllib.parse.quote(name)}?api-version=7.4",
        token=token,
    )
    value = payload.get("value")
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError(f"Key Vault secret is missing or empty: {name}")
    return value.strip()


def _get_graph_token(credential: DefaultAzureCredential) -> str:
    client_id = _get_secret(credential, PUBLISHER_APP_ID_SECRET)
    client_secret = _get_secret(credential, PUBLISHER_CLIENT_SECRET)
    body = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }
    ).encode()
    _, payload = _request_json(
        f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
        method="POST",
        body=body,
        content_type="application/x-www-form-urlencoded",
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("Catalog publisher did not receive a Graph access token")
    return token


def _get_catalog_app(graph_token: str) -> dict[str, Any]:
    query = urllib.parse.urlencode(
        {
            "$filter": f"externalId eq '{EXPECTED_EXTERNAL_ID}'",
            "$expand": "appDefinitions",
        }
    )
    _, payload = _request_json(
        f"https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?{query}",
        token=graph_token,
    )
    apps = payload.get("value")
    if not isinstance(apps, list) or len(apps) != 1:
        raise RuntimeError("Expected exactly one Bob The Builder catalog app")
    app = apps[0]
    if not isinstance(app, dict) or app.get("id") != EXPECTED_TEAMS_APP_ID:
        raise RuntimeError("Bob catalog app ID does not match the registered value")
    return app


def _version_is_published(app: dict[str, Any]) -> bool:
    definitions = app.get("appDefinitions")
    if not isinstance(definitions, list):
        return False
    return any(
        isinstance(item, dict)
        and item.get("version") == EXPECTED_VERSION
        and item.get("publishingState") == "published"
        for item in definitions
    )


def publish_package(zip_path: Path) -> str:
    credential = DefaultAzureCredential()
    graph_token = _get_graph_token(credential)
    app = _get_catalog_app(graph_token)
    if _version_is_published(app):
        return "already-published"

    endpoint = (
        "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/"
        f"{EXPECTED_TEAMS_APP_ID}/appDefinitions"
        "?@microsoft.graph.requireReview=false"
    )
    try:
        _request_json(
            endpoint,
            token=graph_token,
            method="POST",
            body=zip_path.read_bytes(),
            content_type="application/zip",
        )
    except urllib.error.HTTPError as exc:
        if exc.code != 409 or not _version_is_published(_get_catalog_app(graph_token)):
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(
                f"Graph catalog publish failed with HTTP {exc.code}: {detail}"
            ) from exc
        return "already-published"

    if not _version_is_published(_get_catalog_app(graph_token)):
        raise RuntimeError("Graph accepted the package but version is not published")
    return "published"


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

    try:
        publish_status = publish_package(zip_path)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Bob M365 hub plugin publish failed",
            error=str(exc),
        )
        return 7

    emit(
        "COMPLETED",
        correlation_id,
        "Bob M365 hub plugin catalog definition published; existing installation preserved",
        slug=EXPECTED_SLUG,
        version=EXPECTED_VERSION,
        externalId=EXPECTED_EXTERNAL_ID,
        teamsAppId=EXPECTED_TEAMS_APP_ID,
        zipSha256=EXPECTED_ZIP_SHA256,
        teamName=EXPECTED_TEAM_NAME,
        publishStatus=publish_status,
        existingInstallationPreserved=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
