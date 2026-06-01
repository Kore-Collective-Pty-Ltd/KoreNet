#!/usr/bin/env python3
"""Build Teams app manifest .zip bundles for the korenet agent fleet.

Mirrors MSTeamsNotification.Module/Build-TeamsAppPackages.ps1 so the
bundles can be produced on a Linux host (no pwsh required). Each zip
contains manifest.json + color.png + outline.png (+ any
declarative-agent-manifest.json). Bot-id alignment is asserted before
packaging.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFESTS = ROOT / "TeamsAgentManifests"
MAIN_MANIFEST = ROOT / "TeamsAppManifest"
OUTPUT = ROOT / "TeamsAppPackages"
ICON_FALLBACK = MANIFESTS / "sentinel"
EXCLUDED_DIRS = {"production_zips"}

OUTPUT.mkdir(exist_ok=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--copilot-only", action="store_true")
    return parser.parse_args()


def assert_alignment(folder: str, manifest: dict) -> list[str]:
    issues: list[str] = []
    mid = manifest.get("id")
    bots = manifest.get("bots") or []
    if bots:
        bot_id = bots[0].get("botId")
        if mid != bot_id:
            issues.append(
                f"[{folder}] manifest.id != bots[0].botId ({mid} != {bot_id})"
            )
    wai = (manifest.get("webApplicationInfo") or {}).get("id")
    if wai and wai != mid:
        issues.append(
            f"[{folder}] manifest.id != webApplicationInfo.id ({mid} != {wai})"
        )
    return issues


def copy_missing_icons(target: Path) -> None:
    for icon in ("color.png", "outline.png"):
        dest = target / icon
        if not dest.exists():
            src = ICON_FALLBACK / icon
            if src.exists():
                shutil.copyfile(src, dest)


def normalize_app_manifest(
    folder: str, manifest: dict, has_declarative: bool, copilot_only: bool
) -> dict:
    normalized = dict(manifest)
    normalized.pop("packageName", None)
    if copilot_only and has_declarative:
        for key in (
            "bots",
            "staticTabs",
            "configurableTabs",
            "composeExtensions",
            "permissions",
            "validDomains",
            "webApplicationInfo",
            "authorization",
        ):
            normalized.pop(key, None)
    if has_declarative:
        normalized["copilotAgents"] = {
            "declarativeAgents": [
                {
                    "id": folder,
                    "file": "declarative-agent-manifest.json",
                }
            ]
        }
    else:
        normalized.pop("copilotAgents", None)
    return normalized


def normalize_declarative_manifest(manifest: dict) -> tuple[dict, list[str]]:
    normalized = dict(manifest)
    notes: list[str] = []

    raw_capabilities = manifest.get("capabilities")
    capabilities: list[dict] = []
    if isinstance(raw_capabilities, list):
        capabilities = [item for item in raw_capabilities if isinstance(item, dict)]
    elif isinstance(raw_capabilities, dict):
        web_search = raw_capabilities.get("web_search")
        if web_search is True or (
            isinstance(web_search, dict) and web_search.get("enabled")
        ):
            capabilities.append({"name": "WebSearch"})
        if "file_upload" in raw_capabilities:
            notes.append("removed unsupported file_upload capability")

    if capabilities:
        normalized["capabilities"] = capabilities
    else:
        normalized.pop("capabilities", None)

    raw_actions = manifest.get("actions")
    valid_actions = []
    if isinstance(raw_actions, list):
        valid_actions = [
            action
            for action in raw_actions
            if isinstance(action, dict) and action.get("id") and action.get("file")
        ]
        if len(valid_actions) != len(raw_actions):
            notes.append(
                "removed unsupported declarative actions without plugin manifest files"
            )

    if valid_actions:
        normalized["actions"] = valid_actions
    else:
        normalized.pop("actions", None)

    return normalized, notes


def build_zip(
    folder: Path, zip_path: Path, copilot_only: bool
) -> tuple[list[str], list[str]]:
    members = ["manifest.json", "color.png", "outline.png"]
    missing: list[str] = []
    notes: list[str] = []
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    declarative_path = folder / "declarative-agent-manifest.json"
    has_declarative = declarative_path.exists()
    packaged_manifest = normalize_app_manifest(
        folder.name, manifest, has_declarative, copilot_only
    )

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(packaged_manifest, indent=2) + "\n")
        for name in members:
            if name == "manifest.json":
                continue
            src = folder / name
            if not src.exists():
                missing.append(name)
                continue
            zf.write(src, arcname=name)
        if has_declarative:
            declarative_manifest = json.loads(
                declarative_path.read_text(encoding="utf-8-sig")
            )
            normalized_declarative, normalize_notes = normalize_declarative_manifest(
                declarative_manifest
            )
            notes.extend(f"[{folder.name}] {note}" for note in normalize_notes)
            zf.writestr(
                "declarative-agent-manifest.json",
                json.dumps(normalized_declarative, indent=2) + "\n",
            )
    return missing, notes


def main() -> int:
    args = parse_args()
    errors: list[str] = []
    built: list[tuple[str, Path, int]] = []

    # 1. Per-agent zips
    for folder in sorted(MANIFESTS.iterdir()):
        if not folder.is_dir():
            continue
        if folder.name in EXCLUDED_DIRS:
            continue
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            errors.append(f"[{folder.name}] missing manifest.json")
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[{folder.name}] invalid JSON: {exc}")
            continue
        errors.extend(assert_alignment(folder.name, manifest))
        copy_missing_icons(folder)
        version = manifest.get("version", "0.0.0")
        suffix = (
            "-copilot"
            if args.copilot_only
            and (folder / "declarative-agent-manifest.json").exists()
            else "-teams"
        )
        zip_path = OUTPUT / f"{folder.name}{suffix}-v{version}.zip"
        missing, notices = build_zip(folder, zip_path, args.copilot_only)
        errors.extend(notices)
        if missing:
            errors.append(f"[{folder.name}] missing: {missing}")
        size = zip_path.stat().st_size
        built.append((folder.name, zip_path, size))

    # 2. Main TeamsAppManifest fleet zip
    if (MAIN_MANIFEST / "manifest.json").exists():
        manifest = json.loads(
            (MAIN_MANIFEST / "manifest.json").read_text(encoding="utf-8-sig")
        )
        errors.extend(assert_alignment("TeamsAppManifest", manifest))
        copy_missing_icons(MAIN_MANIFEST)
        version = manifest.get("version", "0.0.0")
        suffix = (
            "-copilot"
            if args.copilot_only
            and (MAIN_MANIFEST / "declarative-agent-manifest.json").exists()
            else "-teams"
        )
        zip_path = OUTPUT / f"korenet-fleet{suffix}-v{version}.zip"
        build_zip(MAIN_MANIFEST, zip_path, args.copilot_only)
        built.append(("korenet-fleet", zip_path, zip_path.stat().st_size))

    print("\n=== Packaged ===")
    for name, path, size in built:
        print(f"  {name:30s} {size:>8d} bytes  {path}")
    print(f"\n{len(built)} packages written to {OUTPUT}")

    if errors:
        print("\n=== Issues ===")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nAll manifests validated and zipped cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
