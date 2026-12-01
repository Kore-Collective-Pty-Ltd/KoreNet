#!/usr/bin/env python3
"""Stage the exact local inputs declared by the runbook-executor Dockerfile."""

from __future__ import annotations

import argparse
import glob
import json
import re
import shutil
from pathlib import Path

GLOBALPIPELINES_MANIFEST = Path("deploy/k8s/globalpipelines/deployment.yaml")
GLOBALPIPELINES_IMAGE_PLACEHOLDER = "GLOBALPIPELINES_IMAGE_PLACEHOLDER"
# The rollout pins this manifest to a digest, but parks it on an explicit sentinel
# whenever no digest is approved yet. Both are pin states this stager must flatten.
GLOBALPIPELINES_UNRESOLVED_DIGEST = "REPLACE_WITH_APPROVED_DIGEST"
GLOBALPIPELINES_IMAGE_PATTERN = re.compile(
    r"^(?P<prefix>\s*image:\s*)"
    r"korenetsacr\.azurecr\.io/korenet/globalpipelines@sha256:"
    rf"(?:[a-f0-9]{{64}}|{GLOBALPIPELINES_UNRESOLVED_DIGEST})"
    r"(?P<suffix>\s*)$",
    re.MULTILINE,
)


class StagingError(RuntimeError):
    """The Docker build context cannot be staged safely."""


def copy_sources(dockerfile: Path) -> list[str]:
    sources: list[str] = []
    for raw_line in dockerfile.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("COPY ") or "--from=" in line:
            continue
        body = line.removeprefix("COPY ").strip()
        if body.startswith("["):
            values = json.loads(body)
            if len(values) < 2 or not all(isinstance(value, str) for value in values):
                raise StagingError(f"Invalid JSON COPY instruction: {line}")
            sources.extend(values[:-1])
        else:
            parts = body.split()
            if len(parts) < 2:
                raise StagingError(f"Invalid COPY instruction: {line}")
            sources.extend(parts[:-1])
    return sources


def safe_relative_path(value: str) -> Path:
    path = Path(value)
    # A leading slash is absolute in Dockerfile semantics regardless of the
    # host platform: on Windows Path("/x").is_absolute() is False, which would
    # otherwise let a rooted source slip through as if context-relative.
    rooted = value.startswith(("/", "\\"))
    if path.is_absolute() or rooted or ".." in path.parts:
        raise StagingError(f"COPY source must stay inside the repository: {value}")
    return path


def copy_path(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, destination, dirs_exist_ok=True)
    elif source.is_file():
        shutil.copy2(source, destination)
    else:
        raise StagingError(f"COPY source is neither a file nor directory: {source}")


PAYLOAD_MANIFEST = Path("Tools/runbook-executor/runtime-payload-manifest.txt")


def stage_payload_context(repo_root: Path, stage_root: Path) -> None:
    """Materialize the virtual payload-context/ dir from the payload manifest.

    The executor Dockerfile assembles its runtime payload with a single RUN
    replaying runtime-payload-manifest.txt instead of hundreds of COPY
    layers. The manifest's src column lists repo-relative files; stage each
    one under stage_root/payload-context/ so `COPY payload-context/`
    reproduces the previous payload file set.
    """
    manifest = repo_root / PAYLOAD_MANIFEST
    if not manifest.is_file():
        return
    payload_root = stage_root / "payload-context"
    for raw_line in manifest.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip():
            continue
        src_value = raw_line.split("|", 1)[0].strip()
        source = repo_root / safe_relative_path(src_value)
        if not source.is_file():
            raise StagingError(
                f"Payload manifest source is not a file: {src_value}"
            )
        copy_path(source, payload_root / src_value)


def normalize_globalpipelines_manifest(stage_root: Path) -> None:
    manifest = stage_root / GLOBALPIPELINES_MANIFEST
    if not manifest.is_file():
        return

    with manifest.open("r", encoding="utf-8", newline="") as stream:
        content = stream.read()
    if content.count(GLOBALPIPELINES_IMAGE_PLACEHOLDER) == 1:
        return

    normalized, replacements = GLOBALPIPELINES_IMAGE_PATTERN.subn(
        rf"\g<prefix>{GLOBALPIPELINES_IMAGE_PLACEHOLDER}\g<suffix>", content
    )
    if replacements != 1:
        raise StagingError(
            "GlobalPipelines manifest must contain exactly one immutable image digest"
        )
    with manifest.open("w", encoding="utf-8", newline="") as stream:
        stream.write(normalized)


def stage_context(repo_root: Path, stage_root: Path, dockerfile_relative: Path) -> None:
    repo_root = repo_root.resolve()
    stage_root = stage_root.resolve()
    dockerfile = repo_root / safe_relative_path(dockerfile_relative.as_posix())
    if not dockerfile.is_file():
        raise StagingError(f"Dockerfile not found: {dockerfile_relative}")

    if stage_root.exists():
        shutil.rmtree(stage_root)
    stage_root.mkdir(parents=True)
    copy_path(dockerfile, stage_root / dockerfile_relative)

    for source_pattern in copy_sources(dockerfile):
        if source_pattern.rstrip('/') == 'payload-context':
            continue
        relative_pattern = safe_relative_path(source_pattern)
        matches = [
            Path(value) for value in glob.glob(str(repo_root / relative_pattern))
        ]
        if not matches:
            raise StagingError(
                f"Dockerfile COPY source matched nothing: {source_pattern}"
            )
        for source in matches:
            relative_source = source.resolve().relative_to(repo_root)
            copy_path(source, stage_root / relative_source)

    stage_payload_context(repo_root, stage_root)
    normalize_globalpipelines_manifest(stage_root)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--stage-root", type=Path, required=True)
    parser.add_argument(
        "--dockerfile",
        type=Path,
        default=Path("Tools/runbook-executor/Dockerfile"),
    )
    args = parser.parse_args()

    try:
        stage_context(args.repo_root, args.stage_root, args.dockerfile)
    except (OSError, ValueError, json.JSONDecodeError, StagingError) as error:
        print(f"staging failed: {error}")
        return 1
    print(args.stage_root.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
