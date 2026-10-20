"""Migrate tracked generated documents to the KoreNet Docs SharePoint library."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import urllib.parse
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

GRAPH = "https://graph.microsoft.com/v1.0"
DOCS_PORTAL = "https://docs.korenet.cloud"
ALLOWED_ROOTS = {
    "artifacts": "06-Kore-Corpus/Artifacts",
    "evidence": "06-Kore-Corpus/Evidence",
    "deliverables": "06-Kore-Corpus/Deliverables",
}
SIMPLE_UPLOAD_MAX = 4 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024


@dataclass(frozen=True)
class MigrationItem:
    source: str
    destination: str
    sha256: str
    bytes: int
    sharepoint_item_id: str
    sharepoint_web_url: str


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


EXCLUDED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
EXCLUDED_SUFFIXES = {".tmp", ".part", ".lock", ".pyc"}


def tracked_generated_paths(root: Path) -> list[PurePosixPath]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", *ALLOWED_ROOTS],
        check=True,
        capture_output=True,
    )
    return sorted(
        PurePosixPath(value.decode("utf-8"))
        for value in result.stdout.split(b"\0")
        if value
    )


def all_generated_paths(root: Path) -> list[PurePosixPath]:
    """Every file under the allowed roots, tracked or not (build outputs included)."""
    resolved_root = root.resolve()
    paths: list[PurePosixPath] = []
    for tree in ALLOWED_ROOTS:
        base = resolved_root / tree
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(resolved_root)
            if any(part in EXCLUDED_DIRS for part in rel.parts):
                continue
            if path.suffix.lower() in EXCLUDED_SUFFIXES or path.name.startswith("."):
                continue
            paths.append(PurePosixPath(*rel.parts))
    return paths


def tracked_blob_bytes(root: Path, paths: Iterable[PurePosixPath]) -> int:
    path_list = list(paths)
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-tree",
            "-rl",
            "HEAD",
            "--",
            *ALLOWED_ROOTS,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    sizes: list[int] = []
    for row in result.stdout.splitlines():
        metadata, _path = row.split("\t", 1)
        fields = metadata.split()
        if len(fields) != 4 or fields[1] != "blob":
            continue
        sizes.append(int(fields[3]))
    if len(sizes) != len(path_list):
        raise RuntimeError("Git blob inventory count mismatch")
    return sum(sizes)


def destination_for(relative_path: PurePosixPath) -> str:
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError(f"path escapes repository root: {relative_path}")
    if len(relative_path.parts) < 2 or relative_path.parts[0] not in ALLOWED_ROOTS:
        raise ValueError(f"path is outside generated-document scope: {relative_path}")
    return str(
        PurePosixPath(ALLOWED_ROOTS[relative_path.parts[0]], *relative_path.parts[1:])
    )


def build_plan(
    root: Path, paths: Iterable[PurePosixPath]
) -> list[tuple[Path, PurePosixPath, str]]:
    resolved_root = root.resolve()
    plan: list[tuple[Path, PurePosixPath, str]] = []
    for relative_path in paths:
        source = (resolved_root / Path(*relative_path.parts)).resolve()
        if not source.is_relative_to(resolved_root) or not source.is_file():
            raise FileNotFoundError(
                f"tracked generated document is missing: {relative_path}"
            )
        plan.append((source, relative_path, destination_for(relative_path)))
    return plan


def _request_json(
    url: str,
    token: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    request = urllib.request.Request(url, data=data, method=method)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read()
    if not payload:
        raise RuntimeError(f"Microsoft Graph returned an empty body for {method} {url}")
    parsed = json.loads(payload)
    if not isinstance(parsed, dict):
        raise RuntimeError("Microsoft Graph response was not an object")
    return parsed


def _access_token() -> str:
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential().get_token(
        "https://graph.microsoft.com/.default"
    ).token


def _drive_id(token: str) -> str:
    site_id = os.environ.get("GRAPH_DOCVAULT_SITE_ID", "").strip()
    if not site_id:
        site_path = os.environ.get("GRAPH_DOCVAULT_SITE_PATH", "").strip()
        if not site_path:
            raise RuntimeError(
                "GRAPH_DOCVAULT_SITE_ID or GRAPH_DOCVAULT_SITE_PATH is required"
            )
        site_id = str(
            _request_json(f"{GRAPH}/sites/{site_path}", token).get("id") or ""
        )
    drive_id = str(
        _request_json(f"{GRAPH}/sites/{site_id}/drive", token).get("id") or ""
    )
    if not drive_id:
        raise RuntimeError("SharePoint default document library did not return an id")
    return drive_id


def _encoded_path(destination: str) -> str:
    return urllib.parse.quote(destination, safe="/")


def _upload(
    token: str, drive_id: str, destination: str, source: Path
) -> dict[str, Any]:
    encoded = _encoded_path(destination)
    if source.stat().st_size <= SIMPLE_UPLOAD_MAX:
        return _request_json(
            f"{GRAPH}/drives/{drive_id}/root:/{encoded}:/content",
            token,
            method="PUT",
            data=source.read_bytes(),
            headers={"Content-Type": "application/octet-stream"},
        )
    session = _request_json(
        f"{GRAPH}/drives/{drive_id}/root:/{encoded}:/createUploadSession",
        token,
        method="POST",
        data=json.dumps(
            {"item": {"@microsoft.graph.conflictBehavior": "replace"}}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    upload_url = str(session.get("uploadUrl") or "")
    if not upload_url:
        raise RuntimeError(f"SharePoint upload session missing URL: {destination}")
    size = source.stat().st_size
    final: dict[str, Any] = {}
    with source.open("rb") as stream:
        start = 0
        while start < size:
            block = stream.read(UPLOAD_CHUNK_SIZE)
            end = start + len(block) - 1
            final = _request_json(
                upload_url,
                "",
                method="PUT",
                data=block,
                headers={
                    "Content-Length": str(len(block)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                },
                timeout=300,
            )
            start = end + 1
    return final


def _verify(
    token: str, drive_id: str, destination: str, expected_size: int
) -> dict[str, Any]:
    item = _request_json(
        f"{GRAPH}/drives/{drive_id}/root:/{_encoded_path(destination)}", token
    )
    if (
        not item.get("id")
        or not item.get("webUrl")
        or int(item.get("size", -1)) != expected_size
    ):
        raise RuntimeError(f"SharePoint verification failed for {destination}")
    return item


def migrate(
    plan: list[tuple[Path, PurePosixPath, str]], token: str, drive_id: str
) -> list[MigrationItem]:
    migrated: list[MigrationItem] = []
    for source, relative_path, destination in plan:
        _upload(token, drive_id, destination, source)
        remote = _verify(token, drive_id, destination, source.stat().st_size)
        migrated.append(
            MigrationItem(
                source=str(relative_path),
                destination=destination,
                sha256=_sha256(source),
                bytes=source.stat().st_size,
                sharepoint_item_id=str(remote["id"]),
                sharepoint_web_url=str(remote["webUrl"]),
            )
        )
    return migrated


def _receipt_path(value: str, root: Path) -> Path:
    path = Path(value).resolve()
    if path.is_relative_to(root.resolve()):
        raise ValueError("migration receipt must be outside the repository")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--generated-only", action="store_true", required=True)
    parser.add_argument(
        "--include-untracked",
        action="store_true",
        help="upload every file under the allowed roots, not only git-tracked ones",
    )
    parser.add_argument("--receipt")
    parser.add_argument(
        "--root", default=str(Path(__file__).resolve().parent.parent)
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    tracked_paths = (
        all_generated_paths(root)
        if args.include_untracked
        else tracked_generated_paths(root)
    )
    for relative_path in tracked_paths:
        destination_for(relative_path)
    if args.include_untracked:
        total_bytes = sum(
            (root / Path(*p.parts)).stat().st_size for p in tracked_paths
        )
    else:
        total_bytes = tracked_blob_bytes(root, tracked_paths)
    correlation_id = str(uuid.uuid4())
    summary = {
        "eventType": "docs.sharepoint.migration.plan",
        "correlationId": correlation_id,
        "files": len(tracked_paths),
        "bytes": total_bytes,
        "sourceTrees": sorted(ALLOWED_ROOTS),
        "includeUntracked": bool(args.include_untracked),
        "dryRun": args.dry_run,
    }
    print(json.dumps(summary, sort_keys=True))
    if args.dry_run:
        return 0
    if not args.receipt:
        raise ValueError("--receipt is required for execution")

    plan = build_plan(root, tracked_paths)
    receipt_path = _receipt_path(args.receipt, root)
    token = _access_token()
    drive_id = _drive_id(token)
    migrated = migrate(plan, token, drive_id)
    receipt = {
        **summary,
        "eventType": "docs.sharepoint.migration.completed",
        "dryRun": False,
        "completedAtUtc": datetime.now(timezone.utc).isoformat(),
        "docsPortal": DOCS_PORTAL,
        "zeroFailedUploads": True,
        "documents": [asdict(item) for item in migrated],
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "eventType": receipt["eventType"],
                "correlationId": correlation_id,
                "files": len(migrated),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
