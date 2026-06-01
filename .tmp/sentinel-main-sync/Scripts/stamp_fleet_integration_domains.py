#!/usr/bin/env python3
"""Ensure every fleet agent Teams manifest declares integration validDomains."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
MAIN_MANIFEST = ROOT / "MSTeamsNotification.Module" / "TeamsAppManifest" / "manifest.json"

# Teams manifest 1.19 allows at most 16 validDomains entries.
CANONICAL_VALID_DOMAINS = [
    "teams-bot.korenet.cloud",
    "api.korenet.cloud",
    "admin.korenet.cloud",
    "korenet.cloud",
    "payments.korenet.cloud",
    "treasury.korenet.cloud",
    "portal.korenet.cloud",
    "crm.korenet.cloud",
    "banking.korenet.cloud",
    "login.microsoftonline.com",
    "graph.microsoft.com",
    "github.com",
    "api.github.com",
    "management.azure.com",
    "servicebus.windows.net",
    "eventhubs.azure.net",
]


def merge_domains(domains: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for d in CANONICAL_VALID_DOMAINS:
        if d not in seen:
            seen.add(d)
            merged.append(d)
    for d in domains:
        if d not in seen and len(merged) < 16:
            seen.add(d)
            merged.append(d)
    return merged[:16]


def patch_manifest(path: Path) -> bool:
    raw = path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    before = list(data.get("validDomains") or [])
    after = merge_domains(before)
    if after == before:
        return False
    data["validDomains"] = after
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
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
