#!/usr/bin/env python3
"""Emit strategic-merge patch JSON for BotAgents env on msteams-notification."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml


def main() -> int:
    if len(sys.argv) < 4:
        print("usage: emit_teams_botagents_patch.py <repo-root> <namespace> <container-name>", file=sys.stderr)
        return 1
    root = Path(sys.argv[1])
    container = sys.argv[3]
    data = yaml.safe_load((root / "infra/agent-registry/agents.yaml").read_text(encoding="utf-8"))
    agents = sorted(
        [a for a in data.get("agents", []) if a.get("tier") == "production"],
        key=lambda a: a["slug"],
    )
    bot_env = []
    for i, agent in enumerate(agents):
        slug = agent["slug"]
        bot_env.append({"name": f"BotAgents__{i}__AppId", "value": agent["botId"]})
        bot_env.append(
            {
                "name": f"BotAgents__{i}__AppPassword",
                "valueFrom": {
                    "secretKeyRef": {
                        "name": "teams-bot-agents",
                        "key": f"{slug}-secret",
                        "optional": True,
                    }
                },
            }
        )
    patch = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": container,
                            "env": bot_env,
                        }
                    ]
                }
            }
        }
    }
    out = root / "deployments" / "fleet-registry-reconcile-patch.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(patch), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
