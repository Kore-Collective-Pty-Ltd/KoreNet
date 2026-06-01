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
OUT = (
    REPO_ROOT
    / "Infrastructure"
    / "helm"
    / "KoreNet-umbrella"
    / "charts"
    / "teams-integration"
    / "values-botagents-fleet.generated.yaml"
)

# Slugs with teams-bot-{slug}-secret in Key Vault (koreconfigsa). Fleet SAIB covers all production agents.
TEAMS_BOT_KV_SLUGS = frozenset(
    {
        "general-benjii",
        "admiral-togo",
        "captain-benton",
        "king-kong",
        "hachiko",
        "sentinel",
        "koremesh",
        "mass",
        "ananzi",
        "the-dominatrix",
        "the-oracle",
        "inspector-gadget",
        "the-jurist",
        "bob-the-builder",
        "lex",
        "bryan-fury",
    }
)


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
                "teamsBotSecret": a["slug"] in TEAMS_BOT_KV_SLUGS,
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
