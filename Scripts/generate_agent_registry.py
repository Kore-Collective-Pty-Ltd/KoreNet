#!/usr/bin/env python3
"""Generate FleetRegistry.cs and fleet JSON from infra/agent-registry/agents.yaml."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_YAML = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
FLEET_CS = REPO_ROOT / "KoreNet.API" / "Services" / "Fleet" / "FleetRegistry.cs"
FLEET_JSON = REPO_ROOT / "MSTeamsNotification.Module" / "fleet-registry.json"
FLEET_LIVENESS_JSON = REPO_ROOT / "KoreNet.API" / "fleet-liveness-registry.json"


def load_registry() -> dict:
    if not REGISTRY_YAML.exists():
        raise FileNotFoundError(f"Missing canonical registry: {REGISTRY_YAML}")
    with REGISTRY_YAML.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def production_agents(data: dict) -> list[dict]:
    return [a for a in data.get("agents", []) if a.get("tier") == "production"]


def service_agents(data: dict) -> list[dict]:
    """Runtime service identities counted in fleet liveness.

    These are deliberately kept out of the conversational production-fleet
    list: they have no Teams/Agents 365 bot registration or declarative-agent
    package, but they emit first-party signed heartbeats and therefore belong
    in the API liveness denominator.
    """
    return [a for a in data.get("serviceAgents", []) if a.get("tier") == "production"]


def liveness_agents(data: dict) -> list[dict]:
    production = production_agents(data)
    services = service_agents(data)
    production_slugs = {a["slug"] for a in production}
    duplicate_slugs = production_slugs & {a["slug"] for a in services}
    if duplicate_slugs:
        raise ValueError(f"serviceAgents duplicate production fleet slugs: {sorted(duplicate_slugs)}")
    return production + services


def render_fleet_registry_cs(agents: list[dict]) -> str:
    lines = []
    for agent in sorted(agents, key=lambda a: a["slug"]):
        errs = ",".join(f'"{t}"' for t in agent.get("errorTopics", []))
        doms = ",".join(f'"{t}"' for t in agent.get("domainTopics") or ["korenet-infrastructure-events"])
        lines.append(
            f'            new("{agent["botId"]}", "{agent["slug"]}", "{agent["displayName"]}", '
            f"new[]{{{errs}}}, new[]{{{doms}}}),"
        )
    agent_block = "\n".join(lines)
    return f"""using System.Collections.Generic;

namespace KoreNet.API.Services.Fleet
{{
    public interface IFleetRegistry
    {{
        IReadOnlyList<FleetAgentEntry> Agents {{ get; }}
    }}

    public sealed record FleetAgentEntry(
        string AgentId,
        string ShortName,
        string DisplayName,
        string[] ErrorTopics,
        string[] DomainTopics)
    {{
        public string Status {{ get; init; }} = "active";
    }}

    /// <summary>
    /// Canonical fleet agent registry - auto-generated from infra/agent-registry/agents.yaml.
    /// Do not edit manually; run Scripts/generate_agent_registry.py to regenerate.
    /// </summary>
    public sealed class FleetRegistry : IFleetRegistry
    {{
        public IReadOnlyList<FleetAgentEntry> Agents {{ get; }} = new List<FleetAgentEntry>
        {{
{agent_block}
        }};
    }}
}}
"""


def write_fleet_json(data: dict, agents: list[dict], output_path: Path) -> None:
    payload = {
        "generatedAt": data.get("generatedAt"),
        "version": data.get("manifestVersion", "80.0.0"),
        "agentCount": len(agents),
        "agents": [
            {
                "folder": a["slug"],
                "botId": a["botId"],
                "shortName": a["displayName"],
                "accentColor": a.get("accentColor"),
                "errorTopics": a.get("errorTopics", []),
                "domainTopics": a.get("domainTopics") or ["korenet-infrastructure-events"],
                "gtCode": a.get("gtCode"),
                "lickHmacKeyRef": a.get("credentials", {}).get("lickHmacKeyRef"),
            }
            for a in sorted(agents, key=lambda x: x["slug"])
        ],
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def export_fleet_for_powershell() -> None:
    """Print fleet entries as JSON for Build-AgentManifests.ps1."""
    data = load_registry()
    agents = production_agents(data)
    out = []
    for a in sorted(agents, key=lambda x: x["slug"]):
        out.append(
            {
                "Folder": a["slug"],
                "BotId": a["botId"],
                "Short": a["displayName"],
                "Accent": a.get("accentColor", "#1E3A5F"),
                "ErrorTopics": a.get("errorTopics", []),
                "DomainTopics": a.get("domainTopics") or [],
                "NvidiaFoundryUrl": a.get("foundryUrl"),
                "GtCode": a.get("gtCode"),
                "TeamsBotRegistrationId": a.get("teamsBotRegistrationId") or a["botId"],
                "LickHmacKeyRef": a.get("credentials", {}).get("lickHmacKeyRef"),
                "AzureClientIdRef": a.get("credentials", {}).get("azureClientIdRef"),
                "KoreNetJwtAudience": a.get("credentials", {}).get("jwtAudience", "korenet-sovereign"),
                "AccessTier": a.get("accessTier", "operational"),
            }
        )
    print(json.dumps({"agents": out, "stubFolders": [s["slug"] for s in data.get("stubManifests", [])]}))


def sync_manifest_bot_ids(agents: list[dict]) -> int:
    """Align Teams manifest botId with canonical agents.yaml botId."""
    manifests_root = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
    updated = 0
    by_slug = {a["slug"]: a for a in agents}
    for slug, agent in sorted(by_slug.items()):
        manifest_path = manifests_root / slug / "manifest.json"
        if not manifest_path.exists():
            continue
        data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not data.get("bots"):
            continue
        canonical = agent["botId"]
        # Teams app id (manifest.id) and the registered Bot Service AAD app may
        # differ. bots[0].botId + webApplicationInfo MUST use the real bot
        # registration id; manifest.id stays the installed Teams app id.
        bot_reg = agent.get("teamsBotRegistrationId") or canonical
        if data["bots"][0].get("botId") == bot_reg and data.get("id") == canonical:
            continue
        data["id"] = canonical
        data["bots"][0]["botId"] = bot_reg
        if "webApplicationInfo" in data:
            data["webApplicationInfo"]["id"] = bot_reg
            data["webApplicationInfo"]["resource"] = f"api://teams-bot.korenet.cloud/{bot_reg}"
        manifest_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        updated += 1
    return updated


def _pascal_slug(slug: str) -> str:
    return "".join(part.capitalize() for part in slug.split("-"))


def sync_appsettings_bot_agents(agents: list[dict]) -> None:
    """Rewrite MSTeamsNotification.Module/appsettings.json BotAgents from registry."""
    appsettings_path = REPO_ROOT / "MSTeamsNotification.Module" / "appsettings.json"
    data = json.loads(appsettings_path.read_text(encoding="utf-8"))
    data["BotAgents"] = [
        {
            "Name": _pascal_slug(a["slug"]),
            "AppId": a["botId"],
            "AppPassword": f"${{BOT_SECRET_{_pascal_slug(a['slug']).upper()}}}",
        }
        for a in sorted(agents, key=lambda x: x["slug"])
    ]
    appsettings_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate KoreNet fleet registry artifacts")
    parser.add_argument(
        "--print-fleet-json",
        action="store_true",
        help="Print fleet JSON for PowerShell manifest builder",
    )
    args = parser.parse_args()

    if args.print_fleet_json:
        export_fleet_for_powershell()
        return 0

    data = load_registry()
    agents = production_agents(data)
    liveness = liveness_agents(data)
    FLEET_CS.write_text(render_fleet_registry_cs(liveness), encoding="utf-8")
    write_fleet_json(data, agents, FLEET_JSON)
    write_fleet_json(data, liveness, FLEET_LIVENESS_JSON)
    manifest_updates = sync_manifest_bot_ids(agents)
    sync_appsettings_bot_agents(agents)
    print(f"Wrote {FLEET_CS} ({len(liveness)} liveness agents)")
    print(f"Wrote {FLEET_JSON} ({len(agents)} conversational fleet agents)")
    print(f"Wrote {FLEET_LIVENESS_JSON} ({len(liveness)} liveness agents)")
    print(f"Synced {manifest_updates} manifest(s) botId from agents.yaml")
    print(f"Synced MSTeamsNotification.Module/appsettings.json BotAgents ({len(agents)} agents)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
