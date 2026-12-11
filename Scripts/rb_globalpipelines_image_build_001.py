#!/usr/bin/env python3
"""RB-GLOBALPIPELINES-IMAGE-BUILD-001: dispatch one governed build-only workflow."""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

RUNBOOK_ID = "RB-GLOBALPIPELINES-IMAGE-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
GITHUB_API_BASE = "https://api.github.com"
GITHUB_API_VERSION = "2022-11-28"
GITHUB_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
WORKFLOW_FILE = "globalpipelines-image-build.yml"
WORKFLOW_REF = "main"
WORKFLOW_TITLE_PREFIX = "GlobalPipelines build"
EVENT_TYPE = "globalpipelines.images.build"
BUILT_EVENT_TYPE = "globalpipelines.images.built"
RECEIPT_ARTIFACT_PREFIX = "globalpipelines-image-build-receipt"
RECEIPT_FILENAME = "globalpipelines-image-build-receipt.json"
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
CORRELATION_RE = re.compile(
    r"^[a-f0-9]{8}-[a-f0-9]{4}-[1-5][a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
)
DIGEST_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/(?:korenet/globalpipelines|mcp/runbook-executor)"
    r"@sha256:[a-f0-9]{64}$"
)


class RunbookError(RuntimeError):
    def __init__(self, message: str, exit_code: int = 10) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def create_build_engine():
    """Create private configuration state for one specialized build runbook."""
    spec = importlib.util.spec_from_file_location("_isolated_build_engine", __file__)
    if spec is None or spec.loader is None:
        raise RuntimeError("Build engine loader is unavailable")
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    return engine


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": EVENT_TYPE,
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
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object", 4)

    source_sha = parameters.get("sourceSha")
    if not isinstance(source_sha, str) or not COMMIT_RE.fullmatch(source_sha):
        raise RunbookError(
            "sourceSha must be an exact lowercase 40-character commit SHA", 5
        )
    if not isinstance(parameters.get("executionIntentObject"), dict):
        raise RunbookError("executionIntentObject must be an object", 6)
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 7)
    timeout_seconds = parameters.get("timeoutSeconds", 3600)
    if (
        not isinstance(timeout_seconds, int)
        or isinstance(timeout_seconds, bool)
        or not 60 <= timeout_seconds <= 7200
    ):
        raise RunbookError("timeoutSeconds must be an integer from 60 through 7200", 8)
    return {
        "sourceSha": source_sha,
        "executionIntentObject": parameters["executionIntentObject"],
        "execute": execute,
        "timeoutSeconds": timeout_seconds,
    }


def base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def create_github_app_jwt(app_id: str, private_key_pem: str) -> str:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        private_key = serialization.load_pem_private_key(
            private_key_pem.encode("utf-8"), password=None
        )
    except (ImportError, TypeError, ValueError) as error:
        raise RunbookError("GitHub App signing configuration is invalid", 11) from error

    issued_at = int(time.time())
    header = base64url(
        json.dumps(
            {"alg": "RS256", "typ": "JWT"}, separators=(",", ":"), sort_keys=True
        ).encode("utf-8")
    )
    payload = base64url(
        json.dumps(
            {"exp": issued_at + 540, "iat": issued_at - 60, "iss": app_id},
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = private_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    return f"{header}.{payload}.{base64url(signature)}"


def require_github_app_credentials() -> tuple[str, str, str]:
    app_id = os.getenv("GITHUB_APP_ID", "").strip()
    installation_id = os.getenv("GITHUB_APP_INSTALLATION_ID", "").strip()
    private_key = os.getenv("GITHUB_APP_PRIVATE_KEY", "")
    if not app_id.isdigit() or not installation_id.isdigit() or not private_key.strip():
        raise RunbookError("GitHub App credentials are not configured", 11)
    return app_id, installation_id, private_key


def github_request(
    method: str,
    path_or_url: str,
    bearer_token: str,
    payload: dict[str, Any] | None = None,
    expected_statuses: tuple[int, ...] = (200,),
) -> tuple[int, bytes]:
    if path_or_url.startswith("/"):
        url = f"{GITHUB_API_BASE}{path_or_url}"
    elif path_or_url.startswith(f"{GITHUB_API_BASE}/"):
        url = path_or_url
    else:
        raise RunbookError("GitHub API returned an untrusted URL", 12)
    body = None
    if payload is not None:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
            "utf-8"
        )
    request = urllib.request.Request(url, data=body, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("Authorization", f"Bearer {bearer_token}")
    request.add_header("User-Agent", "korenet-runbook-executor")
    request.add_header("X-GitHub-Api-Version", GITHUB_API_VERSION)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    retryable_codes = {429, 500, 502, 503, 504}
    last_error: Exception | None = None
    for attempt in range(1, 7):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                response_body = response.read()
                if response.status not in expected_statuses:
                    if response.status in retryable_codes and attempt < 6:
                        time.sleep(min(30 * attempt, 120))
                        continue
                    raise RunbookError(
                        f"GitHub API returned unexpected HTTP {response.status}", 12
                    )
                return response.status, response_body
        except urllib.error.HTTPError as error:
            if error.code in retryable_codes and attempt < 6:
                last_error = error
                time.sleep(min(30 * attempt, 120))
                continue
            raise RunbookError(f"GitHub API returned HTTP {error.code}", 12) from error
        except urllib.error.URLError as error:
            if attempt < 6:
                last_error = error
                time.sleep(min(30 * attempt, 120))
                continue
            raise RunbookError("GitHub API request failed", 12) from error
    raise RunbookError("GitHub API request failed", 12) from last_error


def github_json(
    method: str,
    path: str,
    bearer_token: str,
    payload: dict[str, Any] | None = None,
    expected_statuses: tuple[int, ...] = (200,),
) -> Any:
    _, body = github_request(
        method, path, bearer_token, payload, expected_statuses=expected_statuses
    )
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RunbookError("GitHub API returned malformed JSON", 12) from error


def mint_installation_token(app_id: str, installation_id: str, private_key: str) -> str:
    response = github_json(
        "POST",
        f"/app/installations/{installation_id}/access_tokens",
        create_github_app_jwt(app_id, private_key),
        {},
        expected_statuses=(201,),
    )
    token = response.get("token") if isinstance(response, dict) else None
    if not isinstance(token, str) or len(token) < 20:
        raise RunbookError("GitHub installation-token response was malformed", 12)
    return token


def resolve_current_main(token: str) -> str:
    response = github_json(
        "GET", f"/repos/{GITHUB_REPOSITORY}/git/ref/heads/{WORKFLOW_REF}", token
    )
    try:
        commit = response["object"]["sha"]
    except (KeyError, TypeError):
        raise RunbookError("GitHub main-ref response was malformed", 12) from None
    if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        raise RunbookError("GitHub main-ref response contained an invalid commit", 12)
    return commit


def workflow_title(source_sha: str, correlation_id: str) -> str:
    return f"{WORKFLOW_TITLE_PREFIX} {source_sha} ({correlation_id})"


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
    expected_title = workflow_title(source_sha, correlation_id)
    for run in runs:
        if (
            isinstance(run, dict)
            and run.get("display_title") == expected_title
            and run.get("head_branch") == WORKFLOW_REF
            and run.get("event") == "workflow_dispatch"
        ):
            return run
    return None


def dispatch_workflow(token: str, source_sha: str, correlation_id: str) -> None:
    github_request(
        "POST",
        f"/repos/{GITHUB_REPOSITORY}/actions/workflows/{WORKFLOW_FILE}/dispatches",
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
    run = find_workflow_run(token, source_sha, correlation_id)
    if run is None:
        dispatch_workflow(token, source_sha, correlation_id)
    while time.monotonic() < deadline:
        run = find_workflow_run(token, source_sha, correlation_id)
        if run is not None and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                raise RunbookError(
                    f"Build workflow completed with conclusion {run.get('conclusion')}",
                    13,
                )
            return run
        time.sleep(10)
    raise RunbookError("Timed out waiting for the build workflow", 13)


def wait_for_run_artifact_url(
    token: str,
    run_id: int,
    artifact_name: str,
    missing_message: str,
    error_code: int = 14,
    timeout_seconds: int = 300,
) -> str:
    """Return an artifact's archive_download_url, tolerating post-run upload lag."""
    deadline = time.monotonic() + timeout_seconds
    while True:
        response = github_json(
            "GET",
            f"/repos/{GITHUB_REPOSITORY}/actions/runs/{run_id}/artifacts",
            token,
        )
        artifacts = response.get("artifacts") if isinstance(response, dict) else None
        if not isinstance(artifacts, list):
            raise RunbookError(
                "GitHub workflow-artifacts response was malformed", error_code
            )
        artifact = next(
            (
                item
                for item in artifacts
                if isinstance(item, dict)
                and item.get("name") == artifact_name
                and item.get("expired") is False
            ),
            None,
        )
        if artifact is not None and isinstance(
            artifact.get("archive_download_url"), str
        ):
            return artifact["archive_download_url"]
        if time.monotonic() >= deadline:
            raise RunbookError(missing_message, error_code)
        time.sleep(10)


def download_receipt(token: str, run_id: int, correlation_id: str) -> dict[str, Any]:
    expected_name = f"{RECEIPT_ARTIFACT_PREFIX}-{correlation_id}"
    archive_url = wait_for_run_artifact_url(
        token, run_id, expected_name, "Build workflow receipt artifact is missing"
    )
    _, archive = github_request("GET", archive_url, token, expected_statuses=(200,))
    try:
        with zipfile.ZipFile(BytesIO(archive)) as receipt_zip:
            receipt = json.loads(receipt_zip.read(RECEIPT_FILENAME).decode("utf-8"))
    except (
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
    ) as error:
        raise RunbookError(
            "Build workflow receipt artifact is malformed", 14
        ) from error
    return receipt


def validate_receipt(
    receipt: dict[str, Any], source_sha: str, correlation_id: str
) -> dict[str, str]:
    timestamp = receipt.get("timestampUtc")
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as error:
        raise RunbookError(
            "Build workflow receipt has an invalid timestamp", 14
        ) from error
    if (
        receipt.get("eventType") != BUILT_EVENT_TYPE
        or receipt.get("runbookId") != RUNBOOK_ID
        or receipt.get("correlationId") != correlation_id
        or receipt.get("causationId") != correlation_id
        or parsed_timestamp.tzinfo is None
        or receipt.get("sourceSha") != source_sha
        or receipt.get("movesMoney") is not False
        or receipt.get("deploymentPerformed") is not False
    ):
        raise RunbookError(
            "Build workflow receipt does not match the approved request", 14
        )
    images = receipt.get("images")
    if not isinstance(images, dict):
        raise RunbookError("Build workflow receipt has no image map", 14)
    globalpipelines = images.get("globalpipelines")
    executor = images.get("runbookExecutor")
    if (
        not isinstance(globalpipelines, str)
        or not DIGEST_IMAGE_RE.fullmatch(globalpipelines)
        or "/korenet/globalpipelines@" not in globalpipelines
        or not isinstance(executor, str)
        or not DIGEST_IMAGE_RE.fullmatch(executor)
        or "/mcp/runbook-executor@" not in executor
    ):
        raise RunbookError("Build workflow receipt contains invalid image digests", 14)
    return {"globalpipelines": globalpipelines, "runbookExecutor": executor}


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
        plan = {
            "repository": GITHUB_REPOSITORY,
            "workflow": WORKFLOW_FILE,
            "ref": WORKFLOW_REF,
            "sourceSha": parameters["sourceSha"],
        }
        if parameters["execute"] is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "Image-build dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        app_id, installation_id, private_key = require_github_app_credentials()
        token = mint_installation_token(app_id, installation_id, private_key)
        current_main = resolve_current_main(token)
        if current_main != parameters["sourceSha"]:
            raise RunbookError(
                "sourceSha is not the exact current main commit; rebuild approval is required",
                15,
            )
        run = wait_for_workflow(
            token,
            parameters["sourceSha"],
            correlation_id,
            parameters["timeoutSeconds"],
        )
        run_id = run.get("id")
        if not isinstance(run_id, int):
            raise RunbookError("GitHub workflow run ID is malformed", 13)
        images = validate_receipt(
            download_receipt(token, run_id, correlation_id),
            parameters["sourceSha"],
            correlation_id,
        )
        emit(
            "COMPLETED",
            correlation_id,
            "Build-only workflow completed",
            mode="EXECUTE",
            plan=plan,
            workflowRunId=run_id,
            workflowRunUrl=run.get("html_url"),
            images=images,
        )
        return 0
    except RunbookError as error:
        emit("FAILED", correlation_id, str(error))
        return error.exit_code
    except Exception as error:
        emit("FAILED", correlation_id, "Unexpected image-build runbook failure")
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 20


if __name__ == "__main__":
    raise SystemExit(main())
