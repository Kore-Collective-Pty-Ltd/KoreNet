#!/usr/bin/env python3
"""Governed ACR builds for the SA bank observer, bank MCP, and mTLS gateway."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-SA-BANK-EDGE-IMAGES-BUILD-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
ACR_API_VERSION = "2019-04-01"
REGISTRY_NAME = "korenetsacr"
REGISTRY_RESOURCE_GROUP = "KoreNet"
BUILD_VERSION_RE = re.compile(r"^7\.7\.8-[a-f0-9]{12}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
TERMINAL_STATUSES = {"Succeeded", "Failed", "Canceled", "Error", "Timeout"}


@dataclass(frozen=True)
class BuildSpec:
    name: str
    repository: str
    dockerfile: str
    context: Path


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.images.build",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "bankInstructionSent": False,
                **extra,
            },
            indent=2,
        )
    )


def validate_parameters(params: object) -> tuple[str, bool]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")
    allowed = {"buildVersion", "execute", "executionIntentObject"}
    unknown = set(params) - allowed
    if unknown:
        raise ValidationError(f"unsupported parameters: {sorted(unknown)}")
    build_version = params.get("buildVersion")
    if not isinstance(build_version, str) or not BUILD_VERSION_RE.fullmatch(
        build_version
    ):
        raise ValidationError("buildVersion must match 7.7.8-<12 lowercase hex>")
    return build_version, params.get("execute") is True


def _copy_edge_context(repo_root: Path, destination: Path) -> None:
    # EdgeNode.Service project references Common.Fabric (SettlementTruth
    # guards) which in turn references KoreNet.Common, Fabric.Data,
    # RailSync.Contracts and KoreNet.Sentinel.Contracts — all siblings of
    # the service directory in the repository layout.
    projects = [
        "EdgeNode.Service",
        "Common.Fabric",
        "KoreNet.Common",
        "Fabric.Data",
        "RailSync.Contracts",
        "KoreNet.Sentinel.Contracts",
    ]
    for name in projects:
        source = repo_root / name
        if not source.is_dir():
            raise RuntimeError(f"Edge build source project is absent: {name}")
        shutil.copytree(
            source,
            destination / name,
            ignore=shutil.ignore_patterns("bin", "obj", ".env*", "*.pfx", "*.key"),
        )
    # Repo-root build props carry ImplicitUsings/Nullable/LangVersion for all
    # projects; without them Fabric.Data and friends fail to compile.
    for props in ("Directory.Build.props", "Directory.Build.targets"):
        source = repo_root / props
        if source.is_file():
            shutil.copy2(source, destination / props)


def _copy_bank_context(repo_root: Path, destination: Path) -> None:
    source = repo_root / "Tools/mcp-bank-server"
    required = [
        "Dockerfile",
        "package.json",
        "package-lock.json",
        "tsconfig.json",
        "src",
    ]
    for name in required:
        path = source / name
        if not path.exists():
            raise RuntimeError(f"Bank MCP build source is absent: {path}")
        target = destination / name
        if path.is_dir():
            shutil.copytree(path, target)
        else:
            shutil.copy2(path, target)


def _copy_gateway_context(repo_root: Path, destination: Path) -> None:
    dockerfile = repo_root / "Infrastructure/edge-nodes/gateway/Dockerfile"
    if not dockerfile.is_file():
        raise RuntimeError("Gateway Dockerfile is absent")
    shutil.copy2(dockerfile, destination / "Dockerfile")


def prepare_build_contexts(repo_root: Path, root: Path) -> list[BuildSpec]:
    edge = root / "edge"
    bank = root / "bank"
    gateway = root / "gateway"
    for path in (edge, bank, gateway):
        path.mkdir(parents=True)
    _copy_edge_context(repo_root, edge)
    _copy_bank_context(repo_root, bank)
    _copy_gateway_context(repo_root, gateway)
    return [
        BuildSpec("edge", "korenet-edge", "EdgeNode.Service/Dockerfile", edge),
        BuildSpec("bank", "mcp/bank", "Dockerfile", bank),
        BuildSpec("gateway", "korenet-edge-gateway", "Dockerfile", gateway),
    ]


def create_deterministic_archive(context: Path, archive: Path) -> str:
    def normalize(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = 0
        info.gid = 0
        info.uname = ""
        info.gname = ""
        info.mtime = 0
        return info

    with archive.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(
                fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT
            ) as bundle:
                for path in sorted(context.rglob("*")):
                    if path.is_symlink():
                        raise RuntimeError(f"Build context contains a symlink: {path}")
                    bundle.add(
                        path,
                        arcname=path.relative_to(context),
                        recursive=False,
                        filter=normalize,
                    )
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def _request_json(
    request: Request,
    *,
    expected: set[int],
    attempts: int = 4,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=60) as response:
                status = response.status
                payload_bytes = response.read()
                payload = (
                    json.loads(payload_bytes.decode("utf-8")) if payload_bytes else {}
                )
                if status not in expected:
                    raise RuntimeError(f"Azure ARM returned unexpected HTTP {status}")
                return status, dict(response.headers.items()), payload
        except HTTPError as exc:
            if (
                exc.code not in {408, 429, 500, 502, 503, 504}
                or attempt == attempts - 1
            ):
                raise RuntimeError(
                    f"Azure ARM request failed with HTTP {exc.code}"
                ) from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            if attempt == attempts - 1:
                raise RuntimeError("Azure ARM request failed") from exc
        time.sleep(min(2**attempt, 8))
    raise RuntimeError("Azure ARM request exhausted retries")


def _registry_url(subscription_id: str, operation: str) -> str:
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription_id}"
        f"/resourceGroups/{REGISTRY_RESOURCE_GROUP}"
        "/providers/Microsoft.ContainerRegistry/registries/"
        f"{REGISTRY_NAME}/{operation}?api-version={ACR_API_VERSION}"
    )


def _arm_request(
    token: str,
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
) -> Request:
    return Request(
        url,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method=method,
    )


def upload_source(token: str, subscription_id: str, archive: Path) -> str:
    _, _, definition = _request_json(
        _arm_request(
            token,
            "POST",
            _registry_url(subscription_id, "listBuildSourceUploadUrl"),
            {},
        ),
        expected={200},
    )
    upload_url = definition.get("uploadUrl")
    relative_path = definition.get("relativePath")
    upload_host = urlparse(upload_url).hostname if isinstance(upload_url, str) else None
    if (
        not isinstance(upload_url, str)
        or not upload_url.startswith("https://")
        or not upload_host
        or not upload_host.endswith(".blob.core.windows.net")
    ):
        raise RuntimeError("ACR returned an invalid build source upload URL")
    if (
        not isinstance(relative_path, str)
        or not relative_path
        or "://" in relative_path
        or ".." in relative_path
    ):
        raise RuntimeError("ACR returned no build source relative path")
    request = Request(
        upload_url,
        data=archive.read_bytes(),
        headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "application/gzip"},
        method="PUT",
    )
    try:
        with urlopen(request, timeout=300) as response:
            if response.status not in {200, 201}:
                raise RuntimeError(
                    f"ACR source upload returned unexpected HTTP {response.status}"
                )
            response.read()
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError("ACR source upload failed") from exc
    return relative_path


def build_request(spec: BuildSpec, build_version: str, source: str) -> dict[str, Any]:
    return {
        "type": "DockerBuildRequest",
        "imageNames": [f"{spec.repository}:{build_version}"],
        "isPushEnabled": True,
        "noCache": False,
        "dockerFilePath": spec.dockerfile,
        "sourceLocation": source,
        "timeout": 3600,
        "platform": {"os": "Linux", "architecture": "amd64"},
    }


def schedule_build(
    token: str,
    subscription_id: str,
    spec: BuildSpec,
    build_version: str,
    source: str,
) -> str:
    _, headers, run = _request_json(
        _arm_request(
            token,
            "POST",
            _registry_url(subscription_id, "scheduleRun"),
            build_request(spec, build_version, source),
        ),
        expected={200, 202},
    )
    run_id = run.get("properties", {}).get("runId")
    if isinstance(run_id, str) and run_id:
        return run_id
    location = headers.get("Location") or headers.get("location")
    if not location:
        raise RuntimeError(f"ACR did not return a run ID for {spec.name}")
    for attempt in range(10):
        _, _, operation = _request_json(
            _arm_request(token, "GET", location), expected={200, 201, 202}
        )
        run_id = operation.get("properties", {}).get("runId") or operation.get("name")
        if isinstance(run_id, str) and run_id:
            return run_id
        time.sleep(min(2**attempt, 15))
    raise RuntimeError(f"ACR scheduling did not yield a run ID for {spec.name}")


def wait_for_build(
    token: str,
    subscription_id: str,
    spec: BuildSpec,
    run_id: str,
    timeout_seconds: int = 3600,
) -> dict[str, str]:
    deadline = time.monotonic() + timeout_seconds
    run_url = _registry_url(subscription_id, f"runs/{run_id}")
    while time.monotonic() < deadline:
        _, _, run = _request_json(_arm_request(token, "GET", run_url), expected={200})
        properties = run.get("properties", {})
        status = properties.get("status")
        if status in TERMINAL_STATUSES:
            if status != "Succeeded":
                message = str(properties.get("runErrorMessage") or "no ACR detail")
                raise RuntimeError(
                    f"ACR build {spec.name}/{run_id} ended {status}: {message}"
                )
            images = properties.get("outputImages")
            if not isinstance(images, list):
                raise RuntimeError(f"ACR build {spec.name}/{run_id} returned no images")
            match = next(
                (
                    image
                    for image in images
                    if isinstance(image, dict)
                    and image.get("repository") == spec.repository
                ),
                None,
            )
            digest = match.get("digest") if match else None
            if not isinstance(digest, str) or not DIGEST_RE.fullmatch(digest):
                raise RuntimeError(
                    f"ACR build {spec.name}/{run_id} returned no valid digest"
                )
            return {
                "name": spec.name,
                "runId": run_id,
                "tag": f"{REGISTRY_NAME}.azurecr.io/{spec.repository}:{match.get('tag')}",
                "image": f"{REGISTRY_NAME}.azurecr.io/{spec.repository}@{digest}",
                "digest": digest,
            }
        time.sleep(10)
    raise RuntimeError(f"ACR build {spec.name}/{run_id} timed out")


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        build_version, execute = validate_parameters(params)
    except (json.JSONDecodeError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd())).resolve()
    subscription_id = os.environ.get("AZURE_SUBSCRIPTION_ID", "").strip()
    with tempfile.TemporaryDirectory(prefix="sa-bank-edge-images-") as temporary:
        temp_root = Path(temporary)
        try:
            specs = prepare_build_contexts(repo_root, temp_root / "contexts")
            archives: list[tuple[BuildSpec, Path, str]] = []
            for spec in specs:
                archive = temp_root / f"{spec.name}.tar.gz"
                archive_sha256 = create_deterministic_archive(spec.context, archive)
                archives.append((spec, archive, archive_sha256))
            plan = [
                {
                    "name": spec.name,
                    "repository": spec.repository,
                    "tag": build_version,
                    "dockerfile": spec.dockerfile,
                    "sourceArchiveSha256": archive_sha256,
                }
                for spec, _, archive_sha256 in archives
            ]
            if not execute:
                emit(
                    "COMPLETED",
                    correlation_id,
                    "Three allowlisted ACR build contexts validated",
                    mode="PLAN_ONLY",
                    plan=plan,
                )
                return 0
            if not re.fullmatch(r"[0-9a-fA-F-]{36}", subscription_id):
                raise RuntimeError("AZURE_SUBSCRIPTION_ID is not configured")
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            )
            try:
                token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
                outputs = []
                for spec, archive, _ in archives:
                    source = upload_source(token, subscription_id, archive)
                    run_id = schedule_build(
                        token, subscription_id, spec, build_version, source
                    )
                    outputs.append(wait_for_build(token, subscription_id, spec, run_id))
            finally:
                credential.close()
        except Exception as exc:
            emit(
                "FAILED",
                correlation_id,
                "Governed ACR image build failed",
                error=str(exc)[:3000],
            )
            return 5

    emit(
        "COMPLETED",
        correlation_id,
        "Observer, bank MCP, and mTLS gateway images built with immutable digests",
        mode="EXECUTE",
        images=outputs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
