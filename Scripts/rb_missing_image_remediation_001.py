#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Dispatch and attest the governed missing-image remediation workflow."""

from __future__ import annotations

import hashlib
import json
import os
import re
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

try:
    from Scripts.governed_workflow_dispatch import (
        current_main,
        dispatch_and_wait,
        installation_token,
    )
    from Scripts.rb_globalpipelines_image_build_001 import (
        RunbookError,
        github_json,
        github_request,
    )
except ModuleNotFoundError:
    from governed_workflow_dispatch import (  # type: ignore[no-redef]
        current_main,
        dispatch_and_wait,
        installation_token,
    )
    from rb_globalpipelines_image_build_001 import (  # type: ignore[no-redef]
        RunbookError,
        github_json,
        github_request,
    )

RUNBOOK_ID = "RB-MISSING-IMAGE-REMEDIATION-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "REMEDIATE_MISSING_IMAGES_WITH_CANONICAL_DIGESTS"
WORKFLOW = "missing-image-remediation.yml"
CONTRACT = Path("config/releases/missing-image-remediation.v1.json")
SHA = re.compile(r"^[a-f0-9]{40}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")
CORRELATION = re.compile(
    r"^[a-f0-9]{8}-[a-f0-9]{4}-[1-5][a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
)


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    if not isinstance(value, dict):
        raise RunbookError("Runbook parameters must be an object", 4)
    source_sha = value.get("sourceSha")
    contract_sha = value.get("contractSha256")
    intent = value.get("executionIntentObject")
    if not isinstance(source_sha, str) or not SHA.fullmatch(source_sha):
        raise RunbookError("sourceSha must be an exact lowercase commit SHA", 5)
    if not isinstance(contract_sha, str) or not SHA256.fullmatch(contract_sha):
        raise RunbookError("contractSha256 must be lowercase SHA-256", 6)
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
        or intent.get("movesMoney") is not False
        or intent.get("setsCustomerVisible") is not True
    ):
        raise RunbookError("executionIntentObject mismatch", 7)
    execute = value.get("execute", False)
    timeout = value.get("timeoutSeconds", 1500)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 8)
    if (
        not isinstance(timeout, int)
        or isinstance(timeout, bool)
        or not 60 <= timeout <= 1700
    ):
        raise RunbookError("timeoutSeconds must be an integer from 60 through 1700", 9)
    return {
        "sourceSha": source_sha,
        "contractSha256": contract_sha,
        "execute": execute,
        "timeoutSeconds": timeout,
        "executionIntentObject": intent,
    }


def bundled_contract_sha() -> str:
    root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    path = root / CONTRACT
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as error:
        raise RunbookError("bundled remediation contract is unavailable", 10) from error


def run_title(source_sha: str, correlation_id: str) -> str:
    return f"Missing image remediation {source_sha} ({correlation_id})"


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    response = github_json(
        "GET",
        f"/repos/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/{run_id}/artifacts",
        token,
    )
    artifacts = response.get("artifacts") if isinstance(response, dict) else None
    expected = f"missing-image-remediation-receipt-{correlation_id}"
    artifact = next(
        (
            item
            for item in artifacts or []
            if isinstance(item, dict)
            and item.get("name") == expected
            and item.get("expired") is False
        ),
        None,
    )
    if artifact is None or not isinstance(artifact.get("archive_download_url"), str):
        raise RunbookError("remediation receipt artifact is missing", 14)
    _, archive = github_request(
        "GET", artifact["archive_download_url"], token, expected_statuses=(200,)
    )
    try:
        with zipfile.ZipFile(BytesIO(archive)) as payload:
            return json.loads(payload.read("missing-image-remediation-receipt.json"))
    except (
        KeyError,
        json.JSONDecodeError,
        UnicodeDecodeError,
        zipfile.BadZipFile,
    ) as error:
        raise RunbookError("remediation receipt artifact is malformed", 14) from error


def validate_receipt(
    receipt: dict[str, Any], parameters: dict[str, Any], correlation_id: str
) -> None:
    try:
        timestamp = datetime.fromisoformat(receipt["timestampUtc"])
    except (KeyError, TypeError, ValueError) as error:
        raise RunbookError("remediation receipt timestamp is invalid", 14) from error
    changed = receipt.get("changedCount")
    already_current = receipt.get("alreadyCurrentCount")
    valid_counts = (
        isinstance(changed, int)
        and not isinstance(changed, bool)
        and isinstance(already_current, int)
        and not isinstance(already_current, bool)
        and changed >= 0
        and already_current >= 0
        and changed + already_current == 19
    )
    if (
        timestamp.tzinfo is None
        or receipt.get("eventType") != "missing_image.remediation.completed"
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or receipt.get("sourceSha") != parameters["sourceSha"]
        or receipt.get("contractSha256") != parameters["contractSha256"]
        or receipt.get("movesMoney") is not False
        or receipt.get("setsCustomerVisible") is not True
        or receipt.get("status") != "COMPLETED"
        or receipt.get("targetCount") != 19
        or receipt.get("rolledBack") is not False
        or not valid_counts
    ):
        raise RunbookError(
            "remediation receipt does not match the approved request", 14
        )


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "").lower()
    phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch", 2)
        if phrase != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch", 3)
        if not CORRELATION.fullmatch(correlation_id):
            raise RunbookError("Correlation ID must be a UUID", 4)
        parameters = load_parameters()
        actual_contract_sha = bundled_contract_sha()
        if parameters["contractSha256"] != actual_contract_sha:
            raise RunbookError("contractSha256 does not match the bundled contract", 10)
        plan = {
            "workflow": WORKFLOW,
            "ref": "main",
            "sourceSha": parameters["sourceSha"],
            "contractSha256": actual_contract_sha,
            "targetCount": 19,
        }
        if not parameters["execute"]:
            print(
                json.dumps(
                    {
                        "status": "COMPLETED_LOCAL",
                        "mode": "DRY_RUN",
                        "movesMoney": False,
                        "deploymentPerformed": False,
                        "plan": plan,
                    }
                )
            )
            return 0
        token = installation_token()
        if current_main(token) != parameters["sourceSha"]:
            raise RunbookError("sourceSha is not the current main commit", 11)
        run = dispatch_and_wait(
            token,
            WORKFLOW,
            run_title(parameters["sourceSha"], correlation_id),
            {
                "sourceSha": parameters["sourceSha"],
                "contractSha256": actual_contract_sha,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
            },
            parameters["timeoutSeconds"],
        )
        receipt = download_receipt(token, int(run["id"]), correlation_id)
        validate_receipt(receipt, parameters, correlation_id)
        print(
            json.dumps(
                {
                    "status": "COMPLETED_LOCAL",
                    "mode": "EXECUTED",
                    "movesMoney": False,
                    "deploymentPerformed": True,
                    "workflowUrl": run.get("html_url"),
                    "receipt": receipt,
                }
            )
        )
        return 0
    except RunbookError as error:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "reason": str(error),
                    "correlationId": correlation_id,
                }
            )
        )
        return error.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
