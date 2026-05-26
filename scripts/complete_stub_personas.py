#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Complete KoreNet stub personas: manifests, Copilot agents, SAIB, Key Vault."""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_YAML = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
STUB_PERSONAS = REPO_ROOT / "infra" / "agent-registry" / "stub-personas.json"
MANIFESTS_ROOT = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
AGENTS_MD = REPO_ROOT / "AGENTS.md"
GITHUB_AGENTS = REPO_ROOT / ".github" / "agents"
SHARED_OPENAPI = MANIFESTS_ROOT / "korenet-tools-openapi.json"
SHARED_PLUGIN = MANIFESTS_ROOT / "korenet-tools-plugin.json"
MANIFEST_VERSION = "80.0.0"
STUB_SLUGS = ["anna", "bunny", "hummingbird", "korehq", "krypto", "livinci", "sniff-sniff"]

VALID_DOMAINS = [
    "teams-bot.korenet.cloud",
    "api.korenet.cloud",
    "admin.korenet.cloud",
    "payments.korenet.cloud",
    "treasury.korenet.cloud",
    "korenet.cloud",
    "eventbus.korenet.cloud",
    "portal.korenet.cloud",
    "ncd.korenet.cloud",
    "crm.korenet.cloud",
    "cards.korenet.cloud",
    "banking.korenet.cloud",
    "superadmin.korenet.cloud",
    "github.com",
    "api.github.com",
    "raw.githubusercontent.com",
    "api.githubcopilot.com",
    "copilotstudio.microsoft.com",
    "login.microsoftonline.com",
    "portal.azure.com",
    "management.azure.com",
    "graph.microsoft.com",
    "servicebus.windows.net",
    "eventhubs.azure.net",
]

STATIC_TABS = [
    {
        "entityId": "payments-dashboard",
        "name": "Payments Dashboard",
        "contentUrl": "https://api.korenet.cloud/payments-dashboard.html",
        "websiteUrl": "https://api.korenet.cloud/payments-dashboard.html",
        "scopes": ["personal", "team"],
    },
    {
        "entityId": "monitoring-dashboard",
        "name": "Monitoring",
        "contentUrl": "https://api.korenet.cloud/monitoring-dashboard.html",
        "websiteUrl": "https://api.korenet.cloud/monitoring-dashboard.html",
        "scopes": ["personal", "team"],
    },
    {
        "entityId": "eventbus-dashboard",
        "name": "EventBus",
        "contentUrl": "https://api.korenet.cloud/eventbus-dashboard.html",
        "websiteUrl": "https://api.korenet.cloud/eventbus-dashboard.html",
        "scopes": ["personal", "team"],
    },
    {
        "entityId": "admin-portal",
        "name": "Admin Portal",
        "contentUrl": "https://admin.korenet.cloud",
        "websiteUrl": "https://admin.korenet.cloud",
        "scopes": ["personal", "team"],
    },
]

STANDARD_RSC = [
    {"name": "ChannelMessage.Read.Group", "type": "Application"},
    {"name": "ChannelMessage.Send.Group", "type": "Application"},
    {"name": "TeamsActivity.Send.Group", "type": "Application"},
    {"name": "TeamMember.Read.Group", "type": "Application"},
    {"name": "ChatMessage.Read.Chat", "type": "Delegated"},
    {"name": "ChatMessage.Send.Chat", "type": "Delegated"},
    {"name": "OnlineMeeting.ReadWrite.Chat", "type": "Delegated"},
    {"name": "Sites.ReadWrite.All.Group", "type": "Application"},
    {"name": "Files.Read.Group", "type": "Delegated"},
]

STANDARD_ACTIVITIES = {
    "activityTypes": [
        {
            "type": "agentResponse",
            "description": "KoreNet agent response with EventBus routing",
            "templateText": "{actor} agent responded to {trigger}",
        },
        {
            "type": "errorEvent",
            "description": "Error routed to KoreNet EventBus",
            "templateText": "{component} error: {errorCode} - {message}",
        },
        {
            "type": "runtimeAccessPosture",
            "description": "Admin-consented Entra, Agents 365, GitHub, and cluster/runtime access posture changed",
            "templateText": "{agent} access posture: {status}",
        },
        {
            "type": "trainingComplete",
            "description": "Agent persona training contract and tool readiness are complete",
            "templateText": "{agent} training complete for {capabilitySet}",
        },
    ]
}

OPERATIONAL_MCP = """  - mcp: korenet-mcp
    tool: korenet.getSettlementTotals
  - mcp: korenet-mcp
    tool: korenet.getPendingSettlements
  - mcp: korenet-mcp
    tool: korenet.getReconciliationSummary
  - mcp: korenet-mcp
    tool: korenet.getExceptionSummary
  - mcp: korenet-mcp
    tool: korenet.getSlaStatus
  - mcp: eventbus-mcp
    tool: eventbus.publish
  - mcp: graph-mcp
    tool: msgraph.postTeamsMessage
  - mcp: memory
  - mcp: sequential-thinking
  - mcp: fabric-proxy-mcp"""

ENGINEERING_MCP = """
  - mcp: azure-mcp
  - mcp: github
  - mcp: kubernetes
  - mcp: docker
  - mcp: foundry-mcp"""

COMPLIANCE_MCP = """
  - mcp: filesystem
  - mcp: runbook-mcp
    tool: runbooks.listRunbooks"""

COMMAND_MCP = """
  - mcp: runbook-mcp
    tool: runbooks.execute
  - mcp: runbook-mcp
    tool: runbooks.listRunbooks"""


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _write_png(path: Path, width: int, height: int, rgb: tuple[int, int, int]) -> None:
    r, g, b = rgb
    raw_rows = [b"\x00" + bytes([r, g, b]) * width for _ in range(height)]
    compressed = zlib.compress(b"".join(raw_rows), 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.write_bytes(png)


def load_registry_agent(slug: str) -> dict:
    data = yaml.safe_load(REGISTRY_YAML.read_text(encoding="utf-8"))
    for agent in data.get("agents", []):
        if agent.get("slug") == slug:
            return agent
    raise KeyError(slug)


def build_teams_manifest(agent: dict, persona: dict) -> dict:
    bot_id = agent["botId"]
    commands = list(persona["commands"])
    for extra in (
        {"title": "eventbus", "description": "Query EventBus status"},
        {"title": "errors", "description": "Show recent errors from EventBus"},
    ):
        if not any(c["title"] == extra["title"] for c in commands):
            commands.append(extra)
    seen: set[str] = set()
    unique_commands = []
    for cmd in commands:
        if cmd["title"] in seen:
            continue
        seen.add(cmd["title"])
        unique_commands.append(cmd)

    return {
        "$schema": "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json",
        "manifestVersion": "1.19",
        "version": MANIFEST_VERSION,
        "id": bot_id,
        "developer": {
            "name": "Kore Collective Pty Ltd",
            "websiteUrl": "https://korenet.cloud",
            "privacyUrl": "https://korenet.cloud/privacy",
            "termsOfUseUrl": "https://korenet.cloud/terms",
        },
        "name": {"short": persona["displayName"], "full": persona["fullTitle"]},
        "description": {
            "short": persona["shortDescription"],
            "full": persona["fullDescription"],
        },
        "icons": {"color": "color.png", "outline": "outline.png"},
        "accentColor": agent.get("accentColor", "#1E3A5F"),
        "bots": [
            {
                "botId": bot_id,
                "scopes": ["team", "personal", "groupChat"],
                "supportsFiles": True,
                "isNotificationOnly": False,
                "commandLists": [
                    {"scopes": ["team", "personal", "groupChat"], "commands": unique_commands}
                ],
            }
        ],
        "staticTabs": STATIC_TABS,
        "webApplicationInfo": {
            "id": bot_id,
            "resource": f"api://teams-bot.korenet.cloud/{bot_id}",
        },
        "permissions": ["identity", "messageTeamMembers"],
        "validDomains": VALID_DOMAINS,
        "authorization": {"permissions": {"resourceSpecific": STANDARD_RSC}},
        "configurableTabs": [
            {
                "configurationUrl": "https://api.korenet.cloud/agent-config.html",
                "canUpdateConfiguration": True,
                "scopes": ["team", "groupChat"],
                "context": ["channelTab", "privateChatTab"],
            }
        ],
        "copilotAgents": {
            "declarativeAgents": [
                {"id": f"da-{bot_id}", "file": "declarative-agent-manifest.json"}
            ]
        },
        "activities": STANDARD_ACTIVITIES,
    }


def build_declarative_manifest(persona: dict, existing: dict | None) -> dict:
    base = (
        f"You are {persona['displayName']}, a KoreNet sovereign fleet agent. "
        f"{persona['role']} "
        "Route all database writes and execute operations through fabric-proxy-mcp (Fabric gateway). "
        "Use queryFleet and routeToAgent for inter-agent collaboration. "
        "Include correlationId on every tool call. Never silently swallow errors; publish to EventBus."
    )
    instructions = base
    if existing and existing.get("instructions"):
        legacy = existing["instructions"]
        if "Training completion requirements:" in legacy:
            instructions = legacy.split("Training completion requirements:")[0].strip()
        elif persona["displayName"] in legacy[:120]:
            instructions = legacy.strip()

    return {
        "$schema": "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json",
        "version": "v1.6",
        "name": persona["displayName"],
        "description": (
            f"KoreNet sovereign fleet agent {persona['displayName']}. "
            "Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
        ),
        "instructions": instructions,
        "conversation_starters": persona["conversationStarters"],
        "actions": [{"id": "korenet-orchestration-tools", "file": "korenet-tools-plugin.json"}],
        "capabilities": [
            {"name": "WebSearch"},
            {"name": "OneDriveAndSharePoint"},
            {"name": "TeamsMessages"},
            {"name": "Email"},
            {"name": "Meetings"},
            {"name": "GraphConnectors", "connections": []},
        ],
    }


def github_agent_md(persona: dict) -> str:
    profile = persona.get("mcpProfile", "operational")
    extra = ""
    if profile == "engineering":
        extra = ENGINEERING_MCP
    elif profile == "compliance":
        extra = COMPLIANCE_MCP
    elif profile == "command":
        extra = COMMAND_MCP

    return f"""---
name: {persona['displayName']}
description: >
  {persona['fullDescription']}
model: gpt-5.4
tools:
  - type: vscode
    tool: codebase
  - type: vscode
    tool: editFiles
  - type: vscode
    tool: runInTerminal
  - type: vscode
    tool: problems
  - type: vscode
    tool: search
{OPERATIONAL_MCP}{extra}
---

## Role

You are **{persona['displayName']}** on the KoreNet sovereign fleet. {persona['role']}

## Responsibilities

- Observe settlement, payment, and infrastructure signals via KoreNet MCP tools
- Publish structured errors to Azure Service Bus with correlationId
- Post operational alerts to Teams via Graph MCP
- Route writes and executes through Fabric gateway only

## Constraints

- Do not execute payments or settlements without gated runbook confirmation
- Do not log secrets or PII
- Report uncertainty; never guess financial values
"""


def update_agents_md(personas: dict[str, dict]) -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    rows = []
    for slug in sorted(personas):
        p = personas[slug]
        row = f"| {p['displayName']} | `.github/agents/{slug}.agent.md` | {p['role']} |"
        if row not in text:
            rows.append(row)
    if not rows:
        return
    out: list[str] = []
    inserted = False
    for line in text.splitlines():
        out.append(line)
        if not inserted and line.strip().startswith("| The Tart |"):
            out.extend(rows)
            inserted = True
    if not inserted:
        raise RuntimeError("AGENTS.md insertion point not found")
    AGENTS_MD.write_text("\n".join(out) + "\n", encoding="utf-8")


def complete_persona(slug: str, persona: dict) -> None:
    agent = load_registry_agent(slug)
    agent_dir = MANIFESTS_ROOT / slug
    agent_dir.mkdir(parents=True, exist_ok=True)

    rgb = _hex_to_rgb(agent.get("accentColor", "#1E3A5F"))
    _write_png(agent_dir / "color.png", 192, 192, rgb)
    _write_png(agent_dir / "outline.png", 32, 32, rgb)

    if SHARED_OPENAPI.exists():
        shutil.copy2(SHARED_OPENAPI, agent_dir / "korenet-tools-openapi.json")
    if SHARED_PLUGIN.exists():
        shutil.copy2(SHARED_PLUGIN, agent_dir / "korenet-tools-plugin.json")

    da_path = agent_dir / "declarative-agent-manifest.json"
    existing_da = None
    if da_path.exists():
        existing_da = json.loads(da_path.read_text(encoding="utf-8-sig"))

    (agent_dir / "manifest.json").write_text(
        json.dumps(build_teams_manifest(agent, persona), indent=2) + "\n",
        encoding="utf-8",
    )
    da_path.write_text(
        json.dumps(build_declarative_manifest(persona, existing_da), indent=2) + "\n",
        encoding="utf-8",
    )

    stub_md = agent_dir / "STUB.md"
    if stub_md.exists():
        stub_md.unlink()

    (GITHUB_AGENTS / f"{slug}.agent.md").write_text(github_agent_md(persona), encoding="utf-8")
    print(json.dumps({"level": "INFO", "slug": slug, "message": "persona scaffolded"}))


def build_production_zips() -> None:
    zip_dir = MANIFESTS_ROOT / "production_zips"
    zip_dir.mkdir(parents=True, exist_ok=True)
    required = [
        "manifest.json",
        "declarative-agent-manifest.json",
        "korenet-tools-plugin.json",
        "korenet-tools-openapi.json",
        "color.png",
        "outline.png",
        "README.md",
    ]
    for slug in STUB_SLUGS:
        agent_dir = MANIFESTS_ROOT / slug
        zip_path = zip_dir / f"{slug}-copilot-manifest-v{MANIFEST_VERSION}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in required:
                path = agent_dir / name
                if path.exists():
                    zf.write(path, arcname=name)
        print(json.dumps({"level": "INFO", "message": "production zip", "slug": slug, "zip": str(zip_path)}))


def main() -> int:
    personas: dict[str, Any] = json.loads(STUB_PERSONAS.read_text(encoding="utf-8"))["personas"]

    for slug in STUB_SLUGS:
        complete_persona(slug, personas[slug])

    update_agents_md(personas)

    subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_agent_registry.py")],
        cwd=REPO_ROOT,
        check=True,
    )
    subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_teams_botagents_from_registry.py")],
        cwd=REPO_ROOT,
        check=True,
    )

    build_production_zips()

    missing = [
        s
        for s in STUB_SLUGS
        if not (REPO_ROOT / "infra" / "agent-identity" / "bundles" / s / "manifest.json").exists()
    ]
    if missing:
        subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "Scripts" / "provision_fleet_saib_parallel.py"),
                "--workers",
                "7",
            ],
            cwd=REPO_ROOT,
            check=False,
        )

    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "Scripts" / "push_fleet_saib_keyvault.py"),
            "--workers",
            "7",
            "--only",
            ",".join(STUB_SLUGS),
        ],
        cwd=REPO_ROOT,
        check=False,
    )

    print(json.dumps({"level": "INFO", "message": "stub personas complete", "slugs": STUB_SLUGS}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
