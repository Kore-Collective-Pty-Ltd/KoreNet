#!/usr/bin/env python3
"""Dispatch and verify the fixed-scope Search event infrastructure bootstrap."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import rb_globalpipelines_image_build_001 as github

RUNBOOK_ID = "RB-SEARCH-DISCOVERY-CATALOG-INFRA-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
WORKFLOW_FILE = "search-events-infrastructure.yml"
WORKFLOW_REF = "main"
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
EXPECTED_TOPIC = "search-events"
EXPECTED_IDENTITY = "uami-korenet-default-sb"
EXPECTED_FEDERATION = "fc-default-search-events"
EXPECTED_SUBJECT = "system:serviceaccount:default:search-events"


class RunbookError(RuntimeError):
    def __init__(self, message: str, exit_code: int = 10) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "search.discovery.catalog.infrastructure",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsIdentity": False,
                "createsRoleAssignment": False,
                **extra,
            },
            indent=2,
        )
    )


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    source_sha = parameters.get("sourceSha")
    bicep_sha256 = parameters.get("bicepSha256")
    if not isinstance(source_sha, str) or not COMMIT_RE.fullmatch(source_sha):
        raise RunbookError("sourceSha must be an exact lowercase commit SHA", 5)
    if not isinstance(bicep_sha256, str) or not SHA256_RE.fullmatch(bicep_sha256):
        raise RunbookError("bicepSha256 must be a lowercase SHA-256", 6)
    if not isinstance(parameters.get("executionIntentObject"), dict):
        raise RunbookError("executionIntentObject must be an object", 7)
    execute = parameters.get("execute", False)
    timeout_seconds = parameters.get("timeoutSeconds", 1800)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 8)
    if (
        not isinstance(timeout_seconds, int)
        or isinstance(timeout_seconds, bool)
        or not 60 <= timeout_seconds <= 3600
    ):
        raise RunbookError("timeoutSeconds must be from 60 through 3600", 9)
    return {
        "sourceSha": source_sha,
        "bicepSha256": bicep_sha256,
        "executionIntentObject": parameters["executionIntentObject"],
        "execute": execute,
        "timeoutSeconds": timeout_seconds,
    }


def workflow_title(source_sha: str, correlation_id: str) -> str:
    return f"Search Events infrastructure {source_sha} ({correlation_id})"


def find_workflow_run(
    token: str, source_sha: str, correlation_id: str
) -> dict[str, Any] | None:
    query = urllib.parse.urlencode(
        {"branch": WORKFLOW_REF, "event": "workflow_dispatch", "per_page": "50"}
    )
    response = github.github_json(
        "GET",
        f"/repos/{github.GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/runs?{query}",
        token,
    )
    runs = response.get("workflow_runs") if isinstance(response, dict) else None
    if not isinstance(runs, list):
        raise RunbookError("GitHub workflow-runs response was malformed", 12)
    expected_title = workflow_title(source_sha, correlation_id)
    return next(
        (
            run
            for run in runs
            if isinstance(run, dict)
            and run.get("display_title") == expected_title
            and run.get("head_branch") == WORKFLOW_REF
            and run.get("event") == "workflow_dispatch"
        ),
        None,
    )


def dispatch_workflow(
    token: str, source_sha: str, bicep_sha256: str, correlation_id: str
) -> None:
    github.github_request(
        "POST",
        f"/repos/{github.GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/dispatches",
        token,
        {
            "ref": WORKFLOW_REF,
            "inputs": {
                "sourceSha": source_sha,
                "bicepSha256": bicep_sha256,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
            },
        },
        expected_statuses=(204,),
    )


def wait_for_workflow(
    token: str,
    source_sha: str,
    bicep_sha256: str,
    correlation_id: str,
    timeout_seconds: int,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    if find_workflow_run(token, source_sha, correlation_id) is None:
        dispatch_workflow(token, source_sha, bicep_sha256, correlation_id)
    while time.monotonic() < deadline:
        run = find_workflow_run(token, source_sha, correlation_id)
        if run is not None and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                raise RunbookError(
                    f"Infrastructure workflow concluded {run.get('conclusion')}", 13
                )
            return run
        time.sleep(10)
    raise RunbookError("Timed out waiting for Search infrastructure workflow", 13)


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    response = github.github_json(
        "GET", f"/repos/{github.GITHUB_REPOSITORY}/actions/runs/{run_id}/artifacts", token
    )
    artifacts = response.get("artifacts") if isinstance(response, dict) else None
    expected_name = f"search-events-infrastructure-{correlation_id}"
    artifact = next(
        (
            item
            for item in artifacts or []
            if isinstance(item, dict)
            and item.get("name") == expected_name
            and item.get("expired") is False
        ),
        None,
    )
    if artifact is None or not isinstance(artifact.get("archive_download_url"), str):
        raise RunbookError("Search infrastructure receipt artifact is missing", 14)
    _, archive = github.github_request(
        "GET", artifact["archive_download_url"], token, expected_statuses=(200,)
    )
    try:
        with zipfile.ZipFile(BytesIO(archive)) as receipt_zip:
            return json.loads(
                receipt_zip.read("search-events-infrastructure-receipt.json").decode(
                    "utf-8"
                )
            )
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError, zipfile.BadZipFile) as error:
        raise RunbookError("Search infrastructure receipt is malformed", 14) from error


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, bicep_sha256: str, correlation_id: str
) -> None:
    if (
        receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("sourceSha") != source_sha
        or receipt.get("bicepSha256") != bicep_sha256
        or receipt.get("topic") != EXPECTED_TOPIC
        or receipt.get("identity") != EXPECTED_IDENTITY
        or receipt.get("federatedCredential") != EXPECTED_FEDERATION
        or receipt.get("serviceAccountSubject") != EXPECTED_SUBJECT
        or receipt.get("senderRoleVerified") is not True
        or receipt.get("serviceAccountAnnotationVerified") is not True
        or receipt.get("status") != "SUCCEEDED"
        or receipt.get("movesMoney") is not False
        or receipt.get("createsIdentity") is not False
        or receipt.get("createsRoleAssignment") is not False
    ):
        raise RunbookError("Receipt does not match the approved Search infrastructure", 14)


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "").lower()
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    if not github.CORRELATION_RE.fullmatch(correlation_id):
        emit("REJECTED", correlation_id, "Correlation ID must be a UUID")
        return 4
    try:
        parameters = load_parameters()
        plan = {
            "repository": github.GITHUB_REPOSITORY,
            "workflow": WORKFLOW_FILE,
            "ref": WORKFLOW_REF,
            "sourceSha": parameters["sourceSha"],
            "bicepSha256": parameters["bicepSha256"],
            "topic": EXPECTED_TOPIC,
            "identity": EXPECTED_IDENTITY,
            "federatedCredential": EXPECTED_FEDERATION,
            "serviceAccountSubject": EXPECTED_SUBJECT,
        }
        if parameters["execute"] is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "Search infrastructure dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        app_id, installation_id, private_key = github.require_github_app_credentials()
        token = github.mint_installation_token(app_id, installation_id, private_key)
        if github.resolve_current_main(token) != parameters["sourceSha"]:
            raise RunbookError("sourceSha is not exact current main", 15)
        workflow_run = wait_for_workflow(
            token,
            parameters["sourceSha"],
            parameters["bicepSha256"],
            correlation_id,
            parameters["timeoutSeconds"],
        )
        run_id = workflow_run.get("id")
        if not isinstance(run_id, int):
            raise RunbookError("Workflow run ID is malformed", 13)
        receipt = download_receipt(token, run_id, correlation_id)
        validate_receipt(
            receipt,
            parameters["sourceSha"],
            parameters["bicepSha256"],
            correlation_id,
        )
        emit(
            "COMPLETED",
            correlation_id,
            "Search event infrastructure bootstrap completed",
            mode="EXECUTE",
            plan=plan,
            workflowRunId=run_id,
            workflowRunUrl=workflow_run.get("html_url"),
            receipt=receipt,
        )
        return 0
    except (RunbookError, github.RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return getattr(error, "exit_code", 20)


if __name__ == "__main__":
    raise SystemExit(main())