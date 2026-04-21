#!/usr/bin/env python3
"""Build Teams app manifest .zip bundles for the korenet agent fleet.

Mirrors MSTeamsNotification.Module/Build-TeamsAppPackages.ps1 so the
bundles can be produced on a Linux host (no pwsh required). Each zip
contains manifest.json + color.png + outline.png (+ any
declarative-agent-manifest.json). Bot-id alignment is asserted before
packaging.
"""
from __future__ import annotations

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


def build_zip(folder: Path, zip_path: Path) -> list[str]:
    members = ["manifest.json", "color.png", "outline.png"]
    optional = ["declarative-agent-manifest.json"]
    missing: list[str] = []
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in members:
            src = folder / name
            if not src.exists():
                missing.append(name)
                continue
            zf.write(src, arcname=name)
        for name in optional:
            src = folder / name
            if src.exists():
                zf.write(src, arcname=name)
    return missing


def main() -> int:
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
            manifest = json.loads(manifest_path.read_text())
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[{folder.name}] invalid JSON: {exc}")
            continue
        errors.extend(assert_alignment(folder.name, manifest))
        copy_missing_icons(folder)
        version = manifest.get("version", "0.0.0")
        zip_path = OUTPUT / f"{folder.name}-teams-v{version}.zip"
        missing = build_zip(folder, zip_path)
        if missing:
            errors.append(f"[{folder.name}] missing: {missing}")
        size = zip_path.stat().st_size
        built.append((folder.name, zip_path, size))

    # 2. Main TeamsAppManifest fleet zip
    if (MAIN_MANIFEST / "manifest.json").exists():
        manifest = json.loads((MAIN_MANIFEST / "manifest.json").read_text())
        errors.extend(assert_alignment("TeamsAppManifest", manifest))
        copy_missing_icons(MAIN_MANIFEST)
        version = manifest.get("version", "0.0.0")
        zip_path = OUTPUT / f"korenet-fleet-teams-v{version}.zip"
        build_zip(MAIN_MANIFEST, zip_path)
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
