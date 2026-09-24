#!/usr/bin/env python3
"""Merge provision-results.json into agents.yaml and regenerate fleet artifacts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
RESULTS = REPO_ROOT / "infra" / "agent-registry" / "provision-results.json"
APPSETTINGS = REPO_ROOT / "MSTeamsNotification.Module" / "appsettings.json"

STUB_ACCENTS = {
    "anna": "#7B2D8B",
    "bunny": "#FF69B4",
    "hummingbird": "#00B4D8",
    "korehq": "#C8A400",
    "krypto": "#F7931A",
    "livinci": "#1B4332",
    "sniff-sniff": "#556B2F",
}

STUB_DISPLAY = {
    "anna": "Anna",
    "bunny": "Bunny",
    "hummingbird": "Hummingbird",
    "korehq": "KoreHQ",
    "krypto": "Krypto",
    "livinci": "Livinci",
    "sniff-sniff": "Sniff Sniff",
}


def default_agent(slug: str, bot_id: str, display_name: str, accent: str) -> dict:
    return {
        "slug": slug,
        "tier": "production",
        "botId": bot_id,
        "displayName": display_name,
        "accentColor": accent,
        "errorTopics": ["korenet-infrastructure-errors"],
        "domainTopics": ["korenet-infrastructure-events"],
        "gtCode": None,
        "foundryUrl": f"https://build.nvidia.com/korenet/{slug}",
        "credentials": {
            "lickHmacKeyRef": f"agents/{slug}/lick-hmac-key",
            "azureClientIdRef": f"agents/{slug}/azure-client-id",
            "jwtAudience": "korenet-sovereign",
        },
        "channels": {
            "githubCopilot": slug not in STUB_DISPLAY or slug in STUB_DISPLAY,
            "teamsAgents365": True,
            "azureBotService": True,
        },
        "entraProvisionedAt": None,
    }


def main() -> int:
    if not RESULTS.exists():
        print(f"Missing {RESULTS}; run Provision-FleetEntraApps.ps1 first", file=sys.stderr)
        return 1

    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    provision = json.loads(RESULTS.read_text(encoding="utf-8"))
    by_slug = {a["slug"]: a for a in provision["agents"]}

    agents = data.get("agents", [])
    index = {a["slug"]: i for i, a in enumerate(agents)}

    for slug, prov in by_slug.items():
        bot_id = prov["appId"]
        if slug in index:
            agent = agents[index[slug]]
            agent["botId"] = bot_id
            agent.pop("botIdPendingEntra", None)
            agent.pop("notes", None)
            agent.setdefault("channels", {})["azureBotService"] = True
            agent["entraProvisionedAt"] = prov.get("provisionedAt")
        elif slug in STUB_DISPLAY:
            agents.append(
                default_agent(slug, bot_id, STUB_DISPLAY[slug], STUB_ACCENTS[slug])
            )

    data["agents"] = sorted(agents, key=lambda a: a["slug"])
    data["stubManifests"] = []
    data["counts"] = {
        "productionFleet": len(data["agents"]),
        "stubManifests": 0,
        "githubCopilotAgents": len(data["agents"]),
    }

    REGISTRY.write_text(yaml.dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"Updated {REGISTRY} - {data['counts']['productionFleet']} production agents")

    subprocess.check_call([sys.executable, str(REPO_ROOT / "Scripts" / "generate_agent_registry.py")])

    if APPSETTINGS.exists():
        import json as jsonlib

        settings = jsonlib.loads(APPSETTINGS.read_text(encoding="utf-8-sig"))
        bots = settings.setdefault("BotAgents", [])
        bot_index = {b["Name"]: i for i, b in enumerate(bots)}

        name_map = {
            "sovereign-cloud": "SovereignCloud",
            "korenet-fleet": "KoreNetFleet",
            "sniff-sniff": "SniffSniff",
            "korehq": "KoreHQ",
            "anna": "Anna",
            "bunny": "Bunny",
            "hummingbird": "Hummingbird",
            "krypto": "Krypto",
            "livinci": "Livinci",
        }

        for slug, prov in by_slug.items():
            name = name_map.get(slug, "".join(p.capitalize() for p in slug.split("-")))
            secret_env = f"BOT_SECRET_{name.upper().replace('-', '')}"
            entry = {"Name": name, "AppId": prov["appId"], "AppPassword": f"${{{secret_env}}}"}
            if name in bot_index:
                bots[bot_index[name]] = entry
            else:
                bots.append(entry)

        settings["BotAgents"] = sorted(bots, key=lambda b: b["Name"])
        APPSETTINGS.write_text(jsonlib.dumps(settings, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {APPSETTINGS} BotAgents ({len(bots)} entries)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
