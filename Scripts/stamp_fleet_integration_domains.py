#!/usr/bin/env python3
"""Ensure every fleet agent Teams manifest declares integration validDomains."""
from __future__ import annotations

import codecs
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
MAIN_MANIFEST = ROOT / "MSTeamsNotification.Module" / "TeamsAppManifest" / "manifest.json"
TEAMS_VALID_DOMAINS_MAX_ITEMS = 16

# Wildcard entries expand coverage while staying within the Teams 16-item cap.
CANONICAL_VALID_DOMAINS = [
    "korenet.cloud",
    "*.korenet.cloud",
    "login.microsoftonline.com",
    # Required for the bot OAuthCard sign-in popup to complete in the Teams client.
    "token.botframework.com",
    "graph.microsoft.com",
    "management.azure.com",
    "portal.azure.com",
    "github.com",
    "*.github.com",
    "raw.githubusercontent.com",
    "api.githubcopilot.com",
    "copilotstudio.microsoft.com",
    "*.windows.net",
    "eventhubs.azure.net",
]

_KORENET_SUB = re.compile(r"(?<!\*)\.korenet\.cloud$")
_GITHUB_SUB = re.compile(r"(?<!\*)\.github\.com$")
_WINDOWS_SUB = re.compile(r"(?<!\*)\.windows\.net$")


def compress_domains(domains: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for domain in domains:
        if not domain or domain in seen:
            continue
        seen.add(domain)
        merged.append(domain)

    if "*.korenet.cloud" in seen:
        merged = [
            d
            for d in merged
            if d in {"korenet.cloud", "*.korenet.cloud"} or not _KORENET_SUB.search(d)
        ]
    if "*.github.com" in seen:
        merged = [
            d
            for d in merged
            if d in {"github.com", "*.github.com"} or not _GITHUB_SUB.search(d)
        ]
    if "*.windows.net" in seen:
        merged = [d for d in merged if d == "*.windows.net" or not _WINDOWS_SUB.search(d)]

    return merged


def merge_domains(domains: list[str]) -> list[str]:
    merged = compress_domains(CANONICAL_VALID_DOMAINS + list(domains))
    if len(merged) > TEAMS_VALID_DOMAINS_MAX_ITEMS:
        raise ValueError(
            f"validDomains count {len(merged)} exceeds Teams maximum "
            f"{TEAMS_VALID_DOMAINS_MAX_ITEMS}"
        )
    return merged


def patch_manifest(path: Path) -> bool:
    original = path.read_bytes()
    data = json.loads(original.decode("utf-8-sig"))
    before = list(data.get("validDomains") or [])
    after = merge_domains(before)
    if after == before:
        return False
    data["validDomains"] = after

    # Reproduce the file's existing encoding exactly. Path.write_text would
    # translate newlines to the host platform's, rewriting every line of an LF
    # manifest when this runs on Windows.
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if original.endswith(b"\n"):
        text += "\n"
    if b"\r\n" in original:
        text = text.replace("\n", "\r\n")
    encoded = text.encode("utf-8")
    if original.startswith(codecs.BOM_UTF8):
        encoded = codecs.BOM_UTF8 + encoded
    path.write_bytes(encoded)
    return True


def main() -> None:
    updated = 0
    if MAIN_MANIFEST.exists() and patch_manifest(MAIN_MANIFEST):
        print(f"updated {MAIN_MANIFEST.relative_to(ROOT)}")
        updated += 1

    for agent_dir in sorted(MANIFESTS.iterdir()):
        if not agent_dir.is_dir() or agent_dir.name == "production_zips":
            continue
        manifest = agent_dir / "manifest.json"
        if not manifest.exists():
            continue
        if patch_manifest(manifest):
            print(f"updated {manifest.relative_to(ROOT)}")
            updated += 1

    print(f"Done. {updated} manifest(s) patched.")


if __name__ == "__main__":
    main()
