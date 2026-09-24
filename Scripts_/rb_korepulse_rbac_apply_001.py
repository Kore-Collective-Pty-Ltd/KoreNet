#!/usr/bin/env python3
"""Apply and verify the fixed-scope KorePulse rollout RBAC through GitHub OIDC."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from rb_globalpipelines_image_build_001 import (
    RunbookError,
    github_json,
    github_request,
    mint_installation_token,
    require_github_app_credentials,
    resolve_current_main,
)

RUNBOOK_ID = "RB-KOREPULSE-RBAC-APPLY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
GITHUB_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
WORKFLOW_FILE = "korepulse-rbac-apply.yml"
WORKFLOW_REF = "main"
MANIFEST_PATH = Path("deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
CORRELATION_RE = re.compile(
    r"^[a-f0-9]{8}-[a-f0-9]{4}-[1-5][a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "korepulse.rbac.apply",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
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


def manifest_sha256(repo_root: Path) -> str:
    manifest = repo_root / MANIFEST_PATH
    if not manifest.is_file():
        raise RunbookError("Reviewed KorePulse RBAC manifest is missing", 5)
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object", 4)
    allowed = {
        "sourceSha",
        "manifestPath",
        "manifestSha256",
        "executionIntentObject",
        "execute",
        "timeoutSeconds",
    }
    if set(parameters) - allowed:
        raise RunbookError("Runbook parameters contain unsupported fields", 4)
    source_sha = parameters.get("sourceSha")
    if not isinstance(source_sha, str) or not COMMIT_RE.fullmatch(source_sha):
        raise RunbookError("sourceSha must be an exact lowercase commit SHA", 5)
    manifest_path = parameters.get("manifestPath", MANIFEST_PATH.as_posix())
    if manifest_path != MANIFEST_PATH.as_posix():
        raise RunbookError("manifestPath must be the fixed KorePulse RBAC manifest", 5)
    manifest_hash = parameters.get("manifestSha256")
    if not isinstance(manifest_hash, str) or not SHA256_RE.fullmatch(manifest_hash):
        raise RunbookError("manifestSha256 must be a lowercase SHA-256", 5)
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject must bind the RBAC runbook", 6)
    if intent.get("movesMoney") is not False:
        raise RunbookError("executionIntentObject.movesMoney must be false", 6)
    if intent.get("scope") != "korepulse-least-privilege-rbac":
        raise RunbookError("executionIntentObject.scope is invalid", 6)
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 7)
    timeout_seconds = parameters.get("timeoutSeconds", 1800)
    if (
        not isinstance(timeout_seconds, int)
        or isinstance(timeout_seconds, bool)
        or not 60 <= timeout_seconds <= 3600
    ):
        raise RunbookError("timeoutSeconds must be from 60 through 3600", 8)
    return {
        "sourceSha": source_sha,
        "manifestPath": manifest_path,
        "manifestSha256": manifest_hash,
        "executionIntentObject": intent,
        "execute": execute,
        "timeoutSeconds": timeout_seconds,
    }


def workflow_title(source_sha: str, correlation_id: str) -> str:
    return f"KorePulse RBAC {source_sha} ({correlation_id})"


def find_workflow_run(
    token: str, source_sha: str, correlation_id: str
) -> dict[str, Any] | None:
    query = urllib.parse.urlencode(
        {"branch": WORKFLOW_REF, "event": "workflow_dispatch", "per_page": "50"}
    )
    response = github_json(
        "GET",
        f"/repos/{GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/runs?{query}",
        token,
    )
    runs = response.get("workflow_runs") if isinstance(response, dict) else None
    if not isinstance(runs, list):
        raise RunbookError("GitHub workflow-runs response was malformed", 12)
    expected = workflow_title(source_sha, correlation_id)
    return next(
        (
            run
            for run in runs
            if isinstance(run, dict)
            and run.get("display_title") == expected
            and run.get("head_branch") == WORKFLOW_REF
            and run.get("event") == "workflow_dispatch"
        ),
        None,
    )


def dispatch_workflow(
    token: str, source_sha: str, manifest_hash: str, correlation_id: str
) -> None:
    github_request(
        "POST",
        f"/repos/{GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/dispatches",
        token,
        {
            "ref": WORKFLOW_REF,
            "inputs": {
                "sourceSha": source_sha,
                "manifestSha256": manifest_hash,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
            },
        },
        expected_statuses=(204,),
    )


def wait_for_workflow(
    token: str,
    source_sha: str,
    manifest_hash: str,
    correlation_id: str,
    timeout_seconds: int,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    run = find_workflow_run(token, source_sha, correlation_id)
    if run is None:
        dispatch_workflow(token, source_sha, manifest_hash, correlation_id)
    while time.monotonic() < deadline:
        run = find_workflow_run(token, source_sha, correlation_id)
        if run is not None and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                raise RunbookError(
                    f"KorePulse RBAC workflow concluded {run.get('conclusion')}", 13
                )
            return run
        time.sleep(10)
    raise RunbookError("Timed out waiting for KorePulse RBAC workflow", 13)


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    response = github_json(
        "GET", f"/repos/{GITHUB_REPOSITORY}/actions/runs/{run_id}/artifacts", token
    )
    artifacts = response.get("artifacts") if isinstance(response, dict) else None
    if not isinstance(artifacts, list):
        raise RunbookError("GitHub workflow-artifacts response was malformed", 14)
    expected = f"korepulse-rbac-apply-receipt-{correlation_id}"
    artifact = next(
        (
            item
            for item in artifacts
            if isinstance(item, dict)
            and item.get("name") == expected
            and item.get("expired") is False
        ),
        None,
    )
    if artifact is None or not isinstance(artifact.get("archive_download_url"), str):
        raise RunbookError("KorePulse RBAC receipt artifact is missing", 14)
    _, archive = github_request(
        "GET", artifact["archive_download_url"], token, expected_statuses=(200,)
    )
    try:
        with zipfile.ZipFile(BytesIO(archive)) as receipt_zip:
            return json.loads(
                receipt_zip.read("korepulse-rbac-apply-receipt.json").decode("utf-8")
            )
    except (
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
    ) as error:
        raise RunbookError("KorePulse RBAC receipt is malformed", 14) from error


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, manifest_hash: str, correlation_id: str
) -> None:
    timestamp = receipt.get("timestampUtc")
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as error:
        raise RunbookError("KorePulse RBAC receipt timestamp is invalid", 14) from error
    expected_permissions = {
        "patchDeployment": True,
        "patchService": True,
        "deleteLegacyIngress": True,
        "patchScopeSentinel": False,
    }
    if (
        receipt.get("eventType") != "korepulse.rbac.applied"
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("manifestPath") != MANIFEST_PATH.as_posix()
        or receipt.get("manifestSha256") != manifest_hash
        or receipt.get("movesMoney") is not False
        or receipt.get("permissions") != expected_permissions
    ):
        raise RunbookError("KorePulse RBAC receipt does not match the request", 14)


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").lower()
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    if not CORRELATION_RE.fullmatch(correlation_id):
        emit("REJECTED", correlation_id, "Correlation ID must be a UUID")
        return 4
    try:
        parameters = load_parameters()
        repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
        actual_hash = manifest_sha256(repo_root)
        if parameters["manifestSha256"] != actual_hash:
            raise RunbookError("manifestSha256 does not match the packaged manifest", 9)
        plan = {
            "repository": GITHUB_REPOSITORY,
            "workflow": WORKFLOW_FILE,
            "ref": WORKFLOW_REF,
            "sourceSha": parameters["sourceSha"],
            "manifestPath": parameters["manifestPath"],
            "manifestSha256": actual_hash,
            "namespace": "korenet",
            "serviceAccount": "korenet-copilot/mcp-runbook-executor-sa",
        }
        if parameters["execute"] is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "KorePulse RBAC dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        app_id, installation_id, private_key = require_github_app_credentials()
        token = mint_installation_token(app_id, installation_id, private_key)
        if resolve_current_main(token) != parameters["sourceSha"]:
            raise RunbookError("sourceSha is not the exact current main commit", 15)
        run = wait_for_workflow(
            token,
            parameters["sourceSha"],
            actual_hash,
            correlation_id,
            parameters["timeoutSeconds"],
        )
        run_id = run.get("id")
        if not isinstance(run_id, int):
            raise RunbookError("GitHub workflow run ID is malformed", 13)
        validate_receipt(
            download_receipt(token, run_id, correlation_id),
            parameters["sourceSha"],
            actual_hash,
            correlation_id,
        )
        emit(
            "COMPLETED",
            correlation_id,
            "KorePulse rollout RBAC applied and verified",
            mode="EXECUTE",
            plan=plan,
            workflowRunId=run_id,
            workflowRunUrl=run.get("html_url"),
        )
        return 0
    except RunbookError as error:
        emit("FAILED", correlation_id, str(error))
        return error.exit_code
    except Exception as error:
        emit("FAILED", correlation_id, "Unexpected KorePulse RBAC failure")
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 20


if __name__ == "__main__":
    raise SystemExit(main())
