#!/usr/bin/env python3
"""Dispatch and verify the governed OMEGA control-plane image build."""

from __future__ import annotations

import hashlib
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

RUNBOOK_ID = "RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
WORKFLOW_FILE = "omega-control-plane-image-build.yml"
WORKFLOW_REF = "main"
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
IMAGE_PATTERNS = {
    "orchestratorImage": re.compile(
        r"^korenetsacr\.azurecr\.io/koreorchestrator@sha256:[a-f0-9]{64}$"
    ),
    "auditImage": re.compile(
        r"^korenetsacr\.azurecr\.io/koreaudit@sha256:[a-f0-9]{64}$"
    ),
}


class RunbookError(RuntimeError):
    def __init__(self, message: str, exit_code: int = 10) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "omega.control-plane.image.build",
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


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    source_sha = parameters.get("sourceSha")
    if not isinstance(source_sha, str) or not COMMIT_RE.fullmatch(source_sha):
        raise RunbookError("sourceSha must be an exact lowercase commit SHA", 5)
    if not isinstance(parameters.get("executionIntentObject"), dict):
        raise RunbookError("executionIntentObject must be an object", 6)
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 7)
    timeout_seconds = parameters.get("timeoutSeconds", 3600)
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, int)
        or not 60 <= timeout_seconds <= 7200
    ):
        raise RunbookError("timeoutSeconds must be from 60 through 7200", 8)
    return {**parameters, "execute": execute, "timeoutSeconds": timeout_seconds}


def workflow_title(source_sha: str, correlation_id: str) -> str:
    return f"OMEGA control plane build {source_sha} ({correlation_id})"


def require_source_is_current_main(token: str, source_sha: str) -> None:
    if github.resolve_current_main(token) != source_sha:
        raise RunbookError("sourceSha is not exact current main", 15)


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


def dispatch_workflow(token: str, source_sha: str, correlation_id: str) -> None:
    github.github_request(
        "POST",
        f"/repos/{github.GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/dispatches",
        token,
        {
            "ref": WORKFLOW_REF,
            "inputs": {
                "sourceSha": source_sha,
                "confirmationPhrase": EXPECTED_PHRASE,
                "correlationId": correlation_id,
            },
        },
        expected_statuses=(204,),
    )


def wait_for_workflow(
    token: str, source_sha: str, correlation_id: str, timeout_seconds: int
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    if find_workflow_run(token, source_sha, correlation_id) is None:
        dispatch_workflow(token, source_sha, correlation_id)
    while time.monotonic() < deadline:
        run = find_workflow_run(token, source_sha, correlation_id)
        if run is not None and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                raise RunbookError(
                    f"Build workflow concluded {run.get('conclusion')}", 13
                )
            return run
        time.sleep(10)
    raise RunbookError("Timed out waiting for OMEGA image build", 13)


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    response = github.github_json(
        "GET",
        f"/repos/{github.GITHUB_REPOSITORY}/actions/runs/{run_id}/artifacts",
        token,
    )
    artifacts = response.get("artifacts") if isinstance(response, dict) else None
    expected = f"omega-control-plane-image-build-receipt-{correlation_id}"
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
        raise RunbookError("OMEGA image-build receipt artifact is missing", 14)
    _, archive = github.github_request(
        "GET", artifact["archive_download_url"], token, expected_statuses=(200,)
    )
    try:
        with zipfile.ZipFile(BytesIO(archive)) as receipt_zip:
            receipt = json.loads(
                receipt_zip.read("omega-control-plane-image-build-receipt.json").decode(
                    "utf-8"
                )
            )
            supply_chain = receipt.get("supplyChain")
            if not isinstance(supply_chain, dict):
                raise RunbookError(
                    "OMEGA image-build supply-chain evidence is missing", 14
                )
            for component, expected_path in (
                ("orchestrator", "koreorchestrator.spdx.json"),
                ("audit", "koreaudit.spdx.json"),
            ):
                evidence = supply_chain.get(component)
                sbom = evidence.get("sbom") if isinstance(evidence, dict) else None
                if not isinstance(sbom, dict) or sbom.get("path") != expected_path:
                    raise RunbookError(
                        f"Receipt {component} SBOM metadata is invalid", 14
                    )
                sbom_bytes = receipt_zip.read(expected_path)
                if hashlib.sha256(sbom_bytes).hexdigest() != sbom.get("sha256"):
                    raise RunbookError(f"Receipt {component} SBOM hash mismatch", 14)
                provenance = evidence.get("provenance")
                verification_path = (
                    provenance.get("verificationPath")
                    if isinstance(provenance, dict)
                    else None
                )
                if not isinstance(verification_path, str):
                    raise RunbookError(
                        f"Receipt {component} provenance verification is missing", 14
                    )
                verification_bytes = receipt_zip.read(verification_path)
                if hashlib.sha256(verification_bytes).hexdigest() != provenance.get(
                    "verificationSha256"
                ):
                    raise RunbookError(
                        f"Receipt {component} provenance verification hash mismatch",
                        14,
                    )
            return receipt
    except (
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
    ) as error:
        raise RunbookError("OMEGA image-build receipt is malformed", 14) from error


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, Any]:
    if not isinstance(source_sha, str) or not COMMIT_RE.fullmatch(source_sha):
        raise RunbookError("Receipt source must be an exact lowercase commit SHA", 14)
    if not isinstance(correlation_id, str) or not github.CORRELATION_RE.fullmatch(correlation_id):
        raise RunbookError("Receipt correlation must be a UUID", 14)
    try:
        timestamp = datetime.fromisoformat(
            receipt["timestampUtc"].replace("Z", "+00:00")
        )
    except (KeyError, AttributeError, TypeError, ValueError) as error:
        raise RunbookError("Receipt timestamp is invalid", 14) from error
    images = receipt.get("images")
    supply_chain = receipt.get("supplyChain")
    if (
        receipt.get("eventType") != "omega.control-plane.images.built"
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or receipt.get("sourceSha") != source_sha
        or timestamp.tzinfo is None
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
        or not isinstance(images, dict)
        or not isinstance(supply_chain, dict)
    ):
        raise RunbookError("Receipt does not match the approved OMEGA build", 14)
    for name, pattern in IMAGE_PATTERNS.items():
        if not isinstance(images.get(name), str) or not pattern.fullmatch(images[name]):
            raise RunbookError(f"Receipt {name} is not an immutable approved image", 14)
    for component, expected_path in (
        ("orchestrator", "koreorchestrator.spdx.json"),
        ("audit", "koreaudit.spdx.json"),
    ):
        evidence = supply_chain.get(component)
        sbom = evidence.get("sbom") if isinstance(evidence, dict) else None
        provenance = evidence.get("provenance") if isinstance(evidence, dict) else None
        if (
            not isinstance(sbom, dict)
            or sbom.get("format") != "spdx-json"
            or sbom.get("path") != expected_path
            or not isinstance(sbom.get("sha256"), str)
            or not SHA256_RE.fullmatch(sbom["sha256"])
        ):
            raise RunbookError(f"Receipt {component} SBOM metadata is invalid", 14)
        if (
            not isinstance(provenance, dict)
            or provenance.get("provider") != "github-artifact-attestations"
            or not isinstance(provenance.get("attestationId"), str)
            or not provenance["attestationId"]
            or not isinstance(provenance.get("url"), str)
            or not provenance["url"].startswith("https://github.com/")
            or provenance.get("verified") is not True
            or provenance.get("verificationPath")
            != f"kore{component}.provenance-verification.json"
            or not isinstance(provenance.get("verificationSha256"), str)
            or not SHA256_RE.fullmatch(provenance["verificationSha256"])
        ):
            raise RunbookError(f"Receipt {component} provenance is invalid", 14)
    return {
        "images": {name: images[name] for name in IMAGE_PATTERNS},
        "supplyChain": supply_chain,
        "gitopsValues": {
            chart: {
                "image": {
                    "repository": images[image_key].split("@", 1)[0],
                    "digest": images[image_key].split("@", 1)[1],
                    "tag": source_sha,
                }
            }
            for chart, image_key in (
                ("koreorchestrator", "orchestratorImage"),
                ("koreaudit", "auditImage"),
            )
        },
    }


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
        }
        if parameters["execute"] is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "OMEGA image-build dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        app_id, installation_id, private_key = github.require_github_app_credentials()
        token = github.mint_installation_token(app_id, installation_id, private_key)
        require_source_is_current_main(token, parameters["sourceSha"])
        workflow_run = wait_for_workflow(
            token,
            parameters["sourceSha"],
            correlation_id,
            parameters["timeoutSeconds"],
        )
        run_id = workflow_run.get("id")
        if not isinstance(run_id, int):
            raise RunbookError("Workflow run ID is malformed", 13)
        evidence = validate_receipt(
            download_receipt(token, run_id, correlation_id),
            parameters["sourceSha"],
            correlation_id,
        )
        emit(
            "COMPLETED",
            correlation_id,
            "OMEGA image build completed",
            mode="EXECUTE",
            plan=plan,
            workflowRunId=run_id,
            workflowRunUrl=workflow_run.get("html_url"),
            sourceSha=parameters["sourceSha"],
            images=evidence["images"],
            supplyChain=evidence["supplyChain"],
            gitopsValues=evidence["gitopsValues"],
        )
        return 0
    except (RunbookError, github.RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return getattr(error, "exit_code", 20)


if __name__ == "__main__":
    raise SystemExit(main())
