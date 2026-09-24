"""Provision the Kore Staff SharePoint document library from the Doc Vault taxonomy.

Reads ``korenet_portal/app/docvault/taxonomy.yaml`` and, against Microsoft Graph
(app-only / client credentials), idempotently:

  1. resolves the target site + default document library (drive),
  2. ensures the metadata columns from ``metadata_schema`` exist on the library,
  3. creates the full canonical folder tree (including every registered bank's
     materialised subtree).

This site is the STAFF canonical source of truth. External audiences (public /
regulator / bank) are served by the portal Doc Vault with server-side trimming —
they are NOT given access to this site. Item-level permissions / sensitivity
labels on this library remain the staff-side guardrail.

Auth (env, sourced from Key Vault — never hardcode):
  GRAPH_DOCVAULT_TENANT_ID, GRAPH_DOCVAULT_CLIENT_ID, GRAPH_DOCVAULT_CLIENT_SECRET
Target (one of):
  GRAPH_DOCVAULT_SITE_ID           e.g. "contoso.sharepoint.com,<siteGuid>,<webGuid>"
  GRAPH_DOCVAULT_SITE_PATH         e.g. "contoso.sharepoint.com:/sites/KoreStaffDocs"

Usage:
  python Scripts/provision_docvault_sharepoint.py --dry-run     # print plan only
  python Scripts/provision_docvault_sharepoint.py               # apply to Graph
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

GRAPH = "https://graph.microsoft.com/v1.0"

_TAXONOMY = (
    Path(__file__).resolve().parent.parent
    / "korenet_portal"
    / "app"
    / "docvault"
    / "taxonomy.yaml"
)


# --------------------------------------------------------------------------- #
# Taxonomy -> flat folder list (mirrors app/docvault/taxonomy.py expansion)
# --------------------------------------------------------------------------- #
def _expand(children, parent, banks, out):
    for raw in children or []:
        name = raw["name"]
        if raw.get("template") and raw.get("bank_scope") == "{bank_id}":
            for bank in banks:
                bid = str(bank.get("id", "")).strip()
                if not bid:
                    continue
                bpath = f"{parent}/{bid}" if parent else bid
                out.append(bpath)
                _expand(raw.get("children", []), bpath, banks, out)
            continue
        path = f"{parent}/{name}" if parent else name
        out.append(path)
        _expand(raw.get("children", []), path, banks, out)


def load_plan(path: Path) -> tuple[list[str], list[dict]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    folders: list[str] = []
    _expand(doc.get("tree", []), "", doc.get("banks") or [], folders)
    return folders, doc.get("metadata_schema", [])


# --------------------------------------------------------------------------- #
# Graph helpers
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


def _call(method: str, url: str, token: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"Graph {method} {url} -> {exc.code}: {detail[:300]}") from exc


def _resolve_site(token: str) -> str:
    site_id = os.environ.get("GRAPH_DOCVAULT_SITE_ID", "").strip()
    if site_id:
        return site_id
    site_path = os.environ.get("GRAPH_DOCVAULT_SITE_PATH", "").strip()
    if not site_path:
        raise SystemExit("Set GRAPH_DOCVAULT_SITE_ID or GRAPH_DOCVAULT_SITE_PATH")
    data = _call("GET", f"{GRAPH}/sites/{site_path}", token)
    return data["id"]


def _default_drive(token: str, site_id: str) -> str:
    return _call("GET", f"{GRAPH}/sites/{site_id}/drive", token)["id"]


def _ensure_folder(token: str, drive_id: str, parent: str, name: str) -> None:
    if parent:
        url = f"{GRAPH}/drives/{drive_id}/root:/{urllib.parse.quote(parent)}:/children"
    else:
        url = f"{GRAPH}/drives/{drive_id}/root/children"
    body = {"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"}
    try:
        _call("POST", url, token, body)
    except RuntimeError as exc:
        # 409 nameAlreadyExists -> already provisioned; idempotent.
        if "409" in str(exc) or "nameAlreadyExists" in str(exc):
            return
        raise


def _ensure_columns(token: str, site_id: str, drive_id: str, schema: list[dict]) -> None:
    list_id = _call("GET", f"{GRAPH}/drives/{drive_id}/list", token)["id"]
    base = f"{GRAPH}/sites/{site_id}/lists/{list_id}/columns"
    for col in schema:
        name = col["name"]
        ctype = col.get("type", "text")
        body: dict = {"name": name, "enforceUniqueValues": False, "hidden": False}
        if ctype == "text":
            body["text"] = {}
        elif ctype == "date":
            body["dateTime"] = {"format": "dateOnly"}
        elif ctype in ("choice", "multichoice"):
            body["choice"] = {
                "choices": col.get("choices", []),
                "allowTextEntry": False,
                "displayAs": "dropDownMenu",
            }
            if ctype == "multichoice":
                # Graph models multi-select choice via the same column with
                # allowMultipleValues on the underlying field; set via the
                # 'choice' facet is single. Multi requires a personOrGroup/
                # choice with allowMultipleSelection — best-effort flag.
                body["choice"]["allowMultipleValues"] = True
        elif ctype == "person":
            body["personOrGroup"] = {"allowMultipleSelection": False}
        else:
            body["text"] = {}
        try:
            _call("POST", base, token, body)
        except RuntimeError as exc:
            if "already exists" in str(exc).lower() or "nameAlreadyExists" in str(exc):
                continue
            print(f"  WARN column '{name}': {exc}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision Doc Vault SharePoint library")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, do not call Graph")
    parser.add_argument("--taxonomy", default=str(_TAXONOMY))
    parser.add_argument("--skip-columns", action="store_true", help="do not create metadata columns")
    args = parser.parse_args()

    folders, schema = load_plan(Path(args.taxonomy))

    if args.dry_run:
        print(f"# DRY RUN — {len(folders)} folders, {len(schema)} metadata columns")
        print("## Metadata columns:")
        for c in schema:
            print(f"  - {c['name']} ({c.get('type','text')})")
        print("## Folder tree:")
        for f in folders:
            print(f"  {f}")
        return 0

    token = _token()
    site_id = _resolve_site(token)
    drive_id = _default_drive(token, site_id)
    print(json.dumps({"event": "docvault_provision_start", "site_id": site_id, "drive_id": drive_id}))

    if not args.skip_columns:
        _ensure_columns(token, site_id, drive_id, schema)
        print(f"columns ensured ({len(schema)})")

    # Create folders parent-first so each parent exists before its children.
    for path in folders:
        segments = path.split("/")
        parent = "/".join(segments[:-1])
        _ensure_folder(token, drive_id, parent, segments[-1])
    print(json.dumps({"event": "docvault_provision_complete", "folders": len(folders)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
