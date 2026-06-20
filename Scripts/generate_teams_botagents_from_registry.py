#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Emit teams-integration botAgents.agents list from infra/agent-registry/agents.yaml."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"


def _teams_botagents_out() -> Path:
    """Resolve teams-integration chart path (case differs across checkouts)."""
    rel = Path("charts") / "teams-integration" / "values-botagents-fleet.generated.yaml"
    for helm_root in (
        REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella",
        REPO_ROOT / "Infrastructure" / "helm" / "KoreNet-umbrella",
        REPO_ROOT / "infrastructure" / "helm" / "KoreNet-umbrella",
    ):
        candidate = helm_root / rel
        if candidate.parent.is_dir():
            return candidate
    fallback = REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / rel
    fallback.parent.mkdir(parents=True, exist_ok=True)
    return fallback


OUT = _teams_botagents_out()

# Slugs with teams-bot-{slug}-secret in Key Vault (koreconfigsa). Regenerate this set when
# Provision-RegistryAgent creates a new bot password secret.
TEAMS_BOT_KV_SLUGS = frozenset(
    {
        "admiral-togo",
        "ananzi",
        "bob-the-builder",
        "bryan-fury",
        "captain-balto",
        "captain-benton",
        "copilot-prime",
        "eternal-dragon-kingdom",
        "frontliners",
        "general-benjii",
        "hachiko",
        "hardkore-team",
        "inspector-gadget",
        "king-kong",
        "koremesh",
        "lex",
        "livinci-codex",
        "mass",
        "quantum-satellite-mesh",
        "sentinel",
        "the-commander",
        "the-dominatrix",
        "the-jurist",
        "the-oracle",
        "the-scribe",
        "the-tart",
        "tokoloshe",
    }
)


def _needs_teams_bot_secret(agent: dict) -> bool:
    """True when this agent has a teams-bot-{slug}-secret provisioned in Key Vault."""
    channels = agent.get("channels") or {}
    if not channels.get("azureBotService"):
        return False
    return agent["slug"] in TEAMS_BOT_KV_SLUGS


def main() -> int:
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    agents = []
    for a in sorted(
        [x for x in data.get("agents", []) if x.get("tier") == "production"],
        key=lambda x: x["slug"],
    ):
        name = "".join(p.capitalize() for p in a["slug"].split("-"))
        agents.append(
            {
                "slug": a["slug"],
                "name": name,
                "appId": a["botId"],
                "teamsBotSecret": _needs_teams_bot_secret(a),
            }
        )
    fragment = {
        "botAgents": {
            "fleetSaib": {"enabled": True},
            "agents": agents,
        }
    }
    header = (
        "# AUTO-GENERATED - do not edit. Run:\n"
        "#   python Scripts/generate_teams_botagents_from_registry.py\n"
    )
    OUT.write_text(
        header + yaml.dump(fragment, default_flow_style=False, sort_keys=False),
        encoding="utf-8",
    )
    print(json.dumps({"wrote": str(OUT), "agentCount": len(agents)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
