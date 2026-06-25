"""Migrate repo static files into the Kore Staff SharePoint document library.

Walks the repo, classifies each static file via ``static_mapping.yaml`` into a
taxonomy folder, and uploads it to the SharePoint library (Graph app-only).
Files land in the SAME canonical tree the provisioner created, so they inherit
that folder's audience posture (staff-only for the Kore Corpus). Large files use
an upload session; small files use a simple PUT. Idempotent via
``conflictBehavior=replace``.

ACCESS NOTE: these uploads go to the STAFF site. "Everyone has access" is honored
on the Kore side because every staff member can read the staff library. Files are
NOT exposed to public/regulator/bank by this script — confidential corpus folders
(KYCs, Accounts, Proof-of-Funds, Sovereign-Documents) stay staff-only.

Auth env (Key Vault sourced — never hardcode):
  GRAPH_DOCVAULT_TENANT_ID / _CLIENT_ID / _CLIENT_SECRET
  GRAPH_DOCVAULT_SITE_ID or GRAPH_DOCVAULT_SITE_PATH

Usage:
  python Scripts/migrate_static_to_sharepoint.py --dry-run            # plan only
  python Scripts/migrate_static_to_sharepoint.py --dry-run --report plan.csv
  python Scripts/migrate_static_to_sharepoint.py --limit 50           # upload first 50
  python Scripts/migrate_static_to_sharepoint.py                      # full upload
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

GRAPH = "https://graph.microsoft.com/v1.0"
_REPO_ROOT = Path(__file__).resolve().parent.parent
_MAPPING = _REPO_ROOT / "korenet_portal" / "app" / "docvault" / "static_mapping.yaml"
_SIMPLE_UPLOAD_MAX = 4 * 1024 * 1024  # 4 MiB — Graph simple PUT ceiling


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #
def load_mapping(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def classify(rel_path: str, mapping: dict) -> str | None:
    posix = rel_path.replace("\\", "/")
    for frag in mapping.get("exclude_fragments", []):
        if frag in f"/{posix}":
            return None
    lower = posix.lower()
    doc_exts = tuple(mapping.get("document_extensions", []))
    code_exts = tuple(mapping.get("code_config_extensions", []))
    is_doc = bool(doc_exts) and lower.endswith(doc_exts)
    is_code = bool(code_exts) and lower.endswith(code_exts)
    if not (is_doc or is_code):
        return None
    # Specific rules apply to both document and code/config files.
    for rule in mapping.get("rules", []):
        if fnmatch.fnmatch(posix, rule["source"]):
            return rule["target"]
    # Code/config files are NEVER swept into the default target — only a
    # specific rule may place them. This keeps the source tree out of the
    # document library.
    if is_code:
        return None
    if mapping.get("skip_unmatched"):
        return None
    return mapping.get("default_target")


def build_plan(root: Path, mapping: dict) -> list[tuple[Path, str]]:
    plan: list[tuple[Path, str]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune excluded dirs early for speed.
        rel_dir = os.path.relpath(dirpath, root).replace("\\", "/")
        if any(frag.strip("/") in rel_dir.split("/") for frag in mapping.get("exclude_fragments", [])):
            dirnames[:] = []
            continue
        for fn in filenames:
            full = Path(dirpath) / fn
            rel = os.path.relpath(full, root)
            target = classify(rel, mapping)
            if target:
                plan.append((full, target))
    return plan


# --------------------------------------------------------------------------- #
# Graph
# --------------------------------------------------------------------------- #
def _token() -> str:
    tid = os.environ["GRAPH_DOCVAULT_TENANT_ID"]
    data = urllib.parse.urlencode(
        {
            "client_id": os.environ["GRAPH_DOCVAULT_CLIENT_ID"],
            "client_secret": os.environ["GRAPH_DOCVAULT_CLIENT_SECRET"],
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }
    ).encode()
    req = urllib.request.Request(
        f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token", data=data
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())["access_token"]


def _drive_id(token: str) -> str:
    site_id = os.environ.get("GRAPH_DOCVAULT_SITE_ID", "").strip()
    if not site_id:
        site_path = os.environ.get("GRAPH_DOCVAULT_SITE_PATH", "").strip()
        if not site_path:
            raise SystemExit("Set GRAPH_DOCVAULT_SITE_ID or GRAPH_DOCVAULT_SITE_PATH")
        req = urllib.request.Request(f"{GRAPH}/sites/{site_path}")
        req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=30) as resp:
            site_id = json.loads(resp.read())["id"]
    req = urllib.request.Request(f"{GRAPH}/sites/{site_id}/drive")
    req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())["id"]


def _upload_small(token: str, drive_id: str, dest: str, data: bytes) -> None:
    url = (
        f"{GRAPH}/drives/{drive_id}/root:/"
        f"{urllib.parse.quote(dest)}:/content?@microsoft.graph.conflictBehavior=replace"
    )
    req = urllib.request.Request(url, data=data, method="PUT")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/octet-stream")
    with urllib.request.urlopen(req, timeout=120) as resp:
        resp.read()


def _upload_large(token: str, drive_id: str, dest: str, path: Path) -> None:
    url = f"{GRAPH}/drives/{drive_id}/root:/{urllib.parse.quote(dest)}:/createUploadSession"
    body = json.dumps(
        {"item": {"@microsoft.graph.conflictBehavior": "replace", "name": path.name}}
    ).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as resp:
        upload_url = json.loads(resp.read())["uploadUrl"]

    size = path.stat().st_size
    chunk = 8 * 1024 * 1024  # 8 MiB aligned chunks
    with open(path, "rb") as fh:
        start = 0
        while start < size:
            block = fh.read(chunk)
            end = start + len(block) - 1
            put = urllib.request.Request(upload_url, data=block, method="PUT")
            put.add_header("Content-Length", str(len(block)))
            put.add_header("Content-Range", f"bytes {start}-{end}/{size}")
            with urllib.request.urlopen(put, timeout=300) as resp:
                resp.read()
            start = end + 1


def upload(token: str, drive_id: str, target_folder: str, path: Path) -> None:
    dest = f"{target_folder}/{path.name}"
    if path.stat().st_size <= _SIMPLE_UPLOAD_MAX:
        _upload_small(token, drive_id, dest, path.read_bytes())
    else:
        _upload_large(token, drive_id, dest, path)


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate static files to SharePoint Doc Vault")
    parser.add_argument("--dry-run", action="store_true", help="print plan, do not upload")
    parser.add_argument("--report", default=None, help="write the full plan to a CSV file")
    parser.add_argument("--limit", type=int, default=0, help="upload at most N files (0 = all)")
    parser.add_argument("--root", default=str(_REPO_ROOT), help="repo root to scan")
    parser.add_argument("--mapping", default=str(_MAPPING))
    args = parser.parse_args()

    mapping = load_mapping(Path(args.mapping))
    plan = build_plan(Path(args.root), mapping)

    # Summary by target folder.
    by_target: dict[str, int] = {}
    total_bytes = 0
    for full, target in plan:
        by_target[target] = by_target.get(target, 0) + 1
        try:
            total_bytes += full.stat().st_size
        except OSError:
            pass

    print(json.dumps({"event": "static_migration_plan", "files": len(plan),
                      "total_mb": round(total_bytes / 1024 / 1024, 1),
                      "folders": len(by_target)}))
    for target in sorted(by_target):
        print(f"  {by_target[target]:5d}  {target}")

    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write("source,target\n")
            for full, target in plan:
                rel = os.path.relpath(full, args.root).replace("\\", "/")
                fh.write(f'"{rel}","{target}/{full.name}"\n')
        print(f"plan written to {args.report}")

    if args.dry_run:
        return 0

    token = _token()
    drive_id = _drive_id(token)
    uploaded = 0
    for full, target in plan:
        if args.limit and uploaded >= args.limit:
            break
        try:
            upload(token, drive_id, target, full)
            uploaded += 1
        except (urllib.error.HTTPError, urllib.error.URLError, OSError) as exc:
            print(json.dumps({"event": "upload_failed", "severity": "MEDIUM",
                              "file": str(full), "error": str(exc)}), file=sys.stderr)
    print(json.dumps({"event": "static_migration_complete", "uploaded": uploaded}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
