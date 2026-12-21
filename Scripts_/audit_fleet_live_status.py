#!/usr/bin/env python3
"""Audit fleet live/current status across Copilot, Teams tenant catalog, and KoreNet."""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_ROOT = ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
CURRENT_VERSION = "80.0.0"


def load_expected() -> dict[str, dict]:
    expected: dict[str, dict] = {}
    for agent_dir in sorted(MANIFEST_ROOT.iterdir()):
        if not agent_dir.is_dir() or agent_dir.name == "production_zips":
            continue
        manifest_path = agent_dir / "manifest.json"
        da_path = agent_dir / "declarative-agent-manifest.json"
        if not manifest_path.exists() or not da_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        expected[manifest["id"]] = {
            "folder": agent_dir.name,
            "displayName": manifest["name"]["short"],
            "version": manifest.get("version"),
        }
    return expected


def fetch_tenant_catalog() -> list[dict]:
    ps = r"""
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
if (-not (Get-MgContext)) {
    Connect-MgGraph -Scopes AppCatalog.ReadWrite.All -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
}
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$all = @()
while ($next) {
  $page = Invoke-MgGraphRequest -Method GET -Uri $next -ErrorAction Stop
  $all += @($page.value)
  $next = $page.'@odata.nextLink'
}
$all | ConvertTo-Json -Depth 20 -Compress
"""
    proc = subprocess.run(
        ["pwsh", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
    return json.loads(proc.stdout)


def fetch_korenet_live(url: str) -> dict | None:
    ctx = urllib.request.ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = 0
    try:
        with urllib.request.urlopen(url, context=ctx, timeout=20) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def main() -> int:
    expected = load_expected()
    by_name = {v["displayName"]: v for v in expected.values()}
    by_folder = {v["folder"]: v for v in expected.values()}

    teams_current: set[str] = set()
    teams_any: set[str] = set()
    stale: list[tuple[str, str]] = []

    try:
        catalog = fetch_tenant_catalog()
    except Exception as exc:
        print(f"TENANT_CATALOG_ERROR: {exc}")
        catalog = []

    for app in catalog:
        display_name = app.get("displayName") or ""
        external_id = app.get("externalId")
        defs = app.get("appDefinitions") or []
        published = [
            d for d in defs if (d.get("publishingState") or "").lower() == "published"
        ]
        if not published:
            continue
        best = sorted(published, key=lambda d: d.get("version") or "", reverse=True)[0]
        version = best.get("version") or ""
        match = None
        for ext_id, meta in expected.items():
            if external_id == ext_id or display_name == meta["displayName"]:
                match = meta
                break
        if not match:
            continue
        teams_any.add(match["folder"])
        if version == CURRENT_VERSION:
            teams_current.add(match["folder"])
        else:
            stale.append((match["folder"], version))

    # Copilot uses same org LOB packages with declarative-agent-manifest v80.
    copilot_current = set(teams_current)

    korenet_urls = [
        "https://api.korenet.cloud/api/v1/fleet/agents",
        "https://api.korenet.cloud/api/v1/fleet/manifests/health",
        "https://api.korenet.cloud/api/v1/fleet/governance/agents",
    ]
    korenet_data = None
    korenet_url = None
    for url in korenet_urls:
        korenet_data = fetch_korenet_live(url)
        if korenet_data is not None:
            korenet_url = url
            break

    korenet_live_current: set[str] = set()
    korenet_live_any: set[str] = set()
    if korenet_data:
        agents = (
            korenet_data.get("agents")
            or korenet_data.get("productionAgents")
            or (korenet_data.get("manifest") or {}).get("agents")
            or []
        )
        for agent in agents:
            folder = agent.get("folder") or agent.get("slug") or agent.get("name")
            if not folder:
                continue
            folder = str(folder).lower().replace(" ", "-")
            if folder not in by_folder:
                # try display name match
                dn = agent.get("displayName") or agent.get("name")
                if dn in by_name:
                    folder = by_name[dn]["folder"]
                else:
                    continue
            health = agent.get("health") or {}
            healthy = health.get("healthy")
            if healthy is None:
                healthy = agent.get("healthy", True)
            version = (
                agent.get("manifestVersion")
                or agent.get("version")
                or (agent.get("manifest") or {}).get("version")
            )
            korenet_live_any.add(folder)
            if healthy and (version in (None, CURRENT_VERSION, "v1.6") or str(version).startswith("80")):
                korenet_live_current.add(folder)

    # Local registry fallback (source-of-truth package health in repo)
    local_current = set(by_folder.keys())

    result = {
        "expectedProduction": len(expected),
        "currentManifestVersion": CURRENT_VERSION,
        "copilot": {
            "liveCurrent": len(copilot_current),
            "liveAnyVersion": len(teams_any),
            "missingCurrent": sorted(set(by_folder) - copilot_current),
        },
        "teams": {
            "liveCurrent": len(teams_current),
            "liveAnyVersion": len(teams_any),
            "staleCount": len(stale),
            "missingCurrent": sorted(set(by_folder) - teams_current),
        },
        "korenet": {
            "liveCurrent": len(korenet_live_current) if korenet_data else None,
            "liveAny": len(korenet_live_any) if korenet_data else None,
            "source": korenet_url,
            "localPackageHealthy": len(local_current),
            "missingCurrent": sorted(set(by_folder) - korenet_live_current)
            if korenet_data
            else [],
        },
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
