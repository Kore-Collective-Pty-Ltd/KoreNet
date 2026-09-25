#!/usr/bin/env python3
"""RB-MCP-BOB-FIRST-DEPLOY-001: deploy Bob's fixed, reviewed MCP package."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any

try:
    from Scripts.governed_workflow_dispatch import (
        RunbookError,
        current_main,
        dispatch_and_wait,
        installation_token,
    )
except ModuleNotFoundError:
    from governed_workflow_dispatch import (  # type: ignore[no-redef]
        RunbookError,
        current_main,
        dispatch_and_wait,
        installation_token,
    )

RUNBOOK_ID = "RB-MCP-BOB-FIRST-DEPLOY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
WORKFLOW = "mcp-bob-first-deploy.yml"
SHA_RE = re.compile(r"^[a-f0-9]{40}$")
DIGEST_RE = re.compile(r"^[a-f0-9]{64}$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(json.dumps({
        "eventType": "mcp.bob.first-deploy",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "status": status,
        "reason": reason,
        "movesMoney": False,
        "deploymentTarget": "korenet-copilot/mcp-bob",
        **extra,
    }, indent=2))


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object", 4)
    allowed = {"sourceSha", "manifestSha256", "executionIntentObject", "execute", "timeoutSeconds"}
    unknown = sorted(set(parameters) - allowed)
    if unknown:
        raise RunbookError(f"Unsupported parameters: {', '.join(unknown)}", 5)
    source_sha = parameters.get("sourceSha")
    manifest_sha = parameters.get("manifestSha256")
    intent = parameters.get("executionIntentObject")
    if not isinstance(source_sha, str) or not SHA_RE.fullmatch(source_sha):
        raise RunbookError("sourceSha must be a lowercase 40-character Git SHA", 5)
    if not isinstance(manifest_sha, str) or not DIGEST_RE.fullmatch(manifest_sha):
        raise RunbookError("manifestSha256 must be a lowercase SHA-256 digest", 5)
    if not isinstance(intent, dict) or intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "DEPLOY_MCP_BOB_FIRST_RELEASE",
        "movesMoney": False,
    }:
        raise RunbookError("executionIntentObject does not match the fixed Bob deployment", 6)
    execute = parameters.get("execute", False)
    timeout = parameters.get("timeoutSeconds", 1800)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 7)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 60 <= timeout <= 3600:
        raise RunbookError("timeoutSeconds must be an integer from 60 through 3600", 7)
    return {"sourceSha": source_sha, "manifestSha256": manifest_sha, "execute": execute, "timeoutSeconds": timeout}


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "").lower()
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    if not UUID_RE.fullmatch(correlation_id):
        emit("REJECTED", correlation_id, "Correlation ID must be a UUID")
        return 4
    try:
        parameters = load_parameters()
        plan = {"workflow": WORKFLOW, "sourceSha": parameters["sourceSha"], "manifestSha256": parameters["manifestSha256"]}
        if parameters["execute"] is not True:
            emit("COMPLETED", correlation_id, "Bob first-deploy dry-run completed", mode="DRY_RUN", plan=plan)
            return 0
        token = installation_token()
        if current_main(token) != parameters["sourceSha"]:
            raise RunbookError("sourceSha is not the exact current main commit", 15)
        run_name = f"Bob MCP first deploy {parameters['sourceSha']} ({correlation_id})"
        run = dispatch_and_wait(token, WORKFLOW, run_name, {
            "sourceSha": parameters["sourceSha"],
            "manifestSha256": parameters["manifestSha256"],
            "confirmationPhrase": EXPECTED_PHRASE,
            "correlationId": correlation_id,
        }, parameters["timeoutSeconds"])
        emit("COMPLETED", correlation_id, "Bob MCP first deployment verified", mode="EXECUTE", plan=plan, workflowRunId=run.get("id"), workflowRunUrl=run.get("html_url"))
        return 0
    except RunbookError as error:
        emit("FAILED", correlation_id, str(error))
        return error.exit_code
    except Exception as error:
        emit("FAILED", correlation_id, "Unexpected Bob deployment failure")
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 20


if __name__ == "__main__":
    raise SystemExit(main())