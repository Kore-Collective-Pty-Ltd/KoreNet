#!/usr/bin/env python3
"""RB-ADO-MCP-FLEET-PIPELINE-SETUP-001: idempotently register the MCP build pipeline."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-ADO-MCP-FLEET-PIPELINE-SETUP-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
ORGANIZATION = "KoreNet"
PROJECT = "KoreNet"
PIPELINE_NAME = "mcp-fleet-go-live-deploy"
REPOSITORY_NAME = "Kore-Collective-Pty-Ltd/KoreNet"
REPOSITORY_URL = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet"
GITHUB_SERVICE_CONNECTION_ID = "f517c49e-d034-427f-83cb-90fef408b392"
YAML_PATH = "pipelines/go-live-mcp-fleet.yml"
ADO_SCOPE = "499b84ac-1321-427f-aa17-267ca6975798/.default"
API_VERSION = "7.1"


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(json.dumps({
        "eventType": "ado.mcp.fleet.pipeline.setup",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "status": status,
        "reason": reason,
        "movesMoney": False,
        "setsCustomerVisible": False,
        **extra,
    }, indent=2))


def api_request(method: str, path: str, token: str, body: dict | None = None) -> dict:
    url = f"https://dev.azure.com/{ORGANIZATION}/{PROJECT}/_apis/{path}"
    separator = "&" if "?" in url else "?"
    url = f"{url}{separator}api-version={API_VERSION}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode() or "{}")


def pipeline_matches(definition: dict) -> bool:
    process = definition.get("process") or {}
    repository = definition.get("repository") or {}
    properties = repository.get("properties") or {}
    return (
        definition.get("name") == PIPELINE_NAME
        and process.get("yamlFilename") == YAML_PATH
        and repository.get("name") == REPOSITORY_NAME
        and repository.get("url") == REPOSITORY_URL
        and repository.get("type") == "GitHub"
        and repository.get("defaultBranch") in {"main", "refs/heads/main"}
        and properties.get("connectedServiceId") == GITHUB_SERVICE_CONNECTION_ID
    )


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}")
    except json.JSONDecodeError as exc:
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4
    if not isinstance(parameters, dict):
        emit("FAILED", correlation_id, "Parameters must be a JSON object")
        return 4
    execute = parameters.get("execute") is True

    plan = {
        "organization": ORGANIZATION,
        "project": PROJECT,
        "pipelineName": PIPELINE_NAME,
        "sourceProvider": "GitHub",
        "repository": REPOSITORY_NAME,
        "repositoryUrl": REPOSITORY_URL,
        "githubServiceConnectionId": GITHUB_SERVICE_CONNECTION_ID,
        "yamlPath": YAML_PATH,
        "allowPipelineDeployDefault": False,
    }
    if not execute:
        emit("COMPLETED", correlation_id, "Pipeline setup dry-run completed", mode="DRY_RUN", plan=plan)
        return 0

    try:
        token = DefaultAzureCredential().get_token(ADO_SCOPE).token
        query = urllib.parse.urlencode({"name": PIPELINE_NAME})
        listing = api_request("GET", f"build/definitions?{query}", token)
        existing = listing.get("value") or []
        if len(existing) > 1:
            emit("REJECTED", correlation_id, "Multiple pipeline definitions use the required name", count=len(existing))
            return 5
        if existing:
            definition = api_request("GET", f"build/definitions/{existing[0]['id']}", token)
            if not pipeline_matches(definition):
                emit("REJECTED", correlation_id, "Existing pipeline conflicts with required repository or YAML", pipelineId=definition.get("id"))
                return 6
            emit("COMPLETED", correlation_id, "Pipeline already registered with the required configuration", mode="IDEMPOTENT_NOOP", pipelineId=definition.get("id"), plan=plan)
            return 0

        payload = {
            "name": PIPELINE_NAME,
            "path": "\\",
            "type": "build",
            "queueStatus": "enabled",
            "process": {"type": 2, "yamlFilename": YAML_PATH},
            "repository": {
                "type": "GitHub",
                "name": REPOSITORY_NAME,
                "url": REPOSITORY_URL,
                "defaultBranch": "main",
                "clean": "true",
                "checkoutSubmodules": False,
                "properties": {
                    "apiUrl": f"https://api.github.com/repos/{REPOSITORY_NAME}",
                    "connectedServiceId": GITHUB_SERVICE_CONNECTION_ID,
                    "defaultBranch": "main",
                },
            },
        }
        created = api_request("POST", "build/definitions", token, payload)
        if not pipeline_matches(created) or not created.get("id"):
            emit("FAILED", correlation_id, "Azure DevOps returned an invalid pipeline definition")
            return 7
        emit("COMPLETED", correlation_id, "Pipeline registered", mode="EXECUTE", pipelineId=created["id"], plan=plan)
        return 0
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[-3000:]
        emit("FAILED", correlation_id, f"Azure DevOps HTTP {exc.code}", innerError=detail)
        return 8
    except Exception as exc:
        emit("FAILED", correlation_id, str(exc), innerError=repr(exc.__cause__) if exc.__cause__ else None)
        return 9


if __name__ == "__main__":
    raise SystemExit(main())