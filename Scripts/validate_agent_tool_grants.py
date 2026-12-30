"""Validate agent tool grants against the AGENTS.md authorisation tables and the MCP hub.

Read-only. Exits non-zero on any unauthorised widening.

Widening an agent's tool grant is an ALWAYS-GATED change under AGENTS.md
("Agent manifests, tool grants, RBAC scope"), but the binding between a
manifest's declared grant and what the hub will serve is purely declarative.
This validator turns that binding into an assertion:

1. Every server a manifest grants must be loadable from the hub
   (``.vscode/mcp.json``) or be a builtin / extension-contributed surface.
   A grant pointing at nothing is a dead grant.
2. Every gated WRITE surface named in AGENTS.md carries an explicit
   authorised-agent list. An agent holding that server without being on the
   list has authority AGENTS.md never granted it.

Wildcard grants (``graph-mcp/*``) imply all gated tools on that server. Explicit
grants are checked against known tool names and their individual write surfaces.
Unknown explicit tools fail closed. Existing wildcard drift is recorded in ``DRIFT_BASELINE`` as a
ratchet that may only shrink. A new holder fails the build; a holder removed
from a manifest without being removed from the baseline also fails, so the
baseline cannot go stale.

Closing an entry is a governance change, not an engineering one: it means
either revoking the grant or adding the agent to the AGENTS.md list. This
script only reports; it never edits a manifest or a governance file.

    python Scripts/validate_agent_tool_grants.py
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Iterable

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
AGENTS_DIR = REPO / ".github" / "agents"
AGENTS_MD = REPO / "AGENTS.md"
HUB = REPO / ".vscode" / "mcp.json"
WATCHDOG = REPO / "infra" / "mcp-watchdog" / "mcp-servers.json"

# Client-provided tool groups. They are not MCP hub servers and never appear in
# .vscode/mcp.json.
BUILTIN_TOOLS = frozenset(
    {
        "vscode",
        "execute",
        "read",
        "agent",
        "edit",
        "search",
        "web",
        "browser",
        "todo",
        "memory",
        "kubernetes",
        "docker",
        "playwright",
        "sequential-thinking",
        "filesystem",
    }
)

# Contributed by a VS Code extension rather than the hub registry. Legitimately
# absent from .vscode/mcp.json - do not report these as dead grants.
EXTENSION_CONTRIBUTED = frozenset(
    {
        "bicep",
        "fabriciq",
        "m365mcpserver",
        "pylance-mcp-server",
        "com.microsoft/azure",
        "microsoft/playwright-mcp",
    }
)


class Surface:
    """A gated write surface: the hub server that exposes it and its AGENTS.md list."""

    def __init__(self, key: str, server: str, section: str, tools: tuple[str, ...]):
        self.key = key
        self.server = server
        self.section = section
        self.tools = tools


# Every gated write surface AGENTS.md names with an explicit authorised-agent
# list. `server` is the hub id that exposes the tools (verified against the
# server source under Tools/); `section` is the AGENTS.md heading that holds
# the authoritative list.
GATED_SURFACES = (
    Surface(
        "graph-subscriptions",
        "graph-mcp",
        "Authorized Graph Subscription Managers",
        (
            "msgraph_subscribeToChannel",
            "msgraph_subscribeToOpsMailbox",
            "msgraph_renewSubscription",
            "msgraph_deleteSubscription",
        ),
    ),
    Surface(
        "eventbus-consume",
        "eventbus-mcp",
        "Authorized Consumer Agents (eventbus_receive / complete / abandon / deadletter)",
        (
            "eventbus_receive",
            "eventbus_complete",
            "eventbus_abandon",
            "eventbus_deadletter",
        ),
    ),
    Surface(
        "golive-propose",
        "golive-mcp",
        "Authorized Go-Live Orchestration Agents",
        ("golive_proposeRolloutRunbook",),
    ),
    Surface(
        "github-write",
        "github-mcp",
        "Authorized GitHub Write Agents",
        ("github_commentOnIssue",),
    ),
    Surface(
        "devin-sessions",
        "devin-mcp",
        "Authorized Devin Automation Agents",
        ("devin_createSession", "devin_postMessage"),
    ),
)

# The runbook executor is the state-change gate itself. AGENTS.md publishes no
# per-agent authorised list for it - every holder is bounded by the
# confirmation phrase + PNR preflight instead. Inventing a list here would be
# amending governance, so this is tracked as a holder census that may only
# shrink, never as an authorisation check.
UNGOVERNED_GATED_SERVERS = ("runbook-mcp",)

# Freeze existing declarations by agent AND grant type. This is a ceiling
# on manifest drift, not approval to access any transaction. New holders,
# bare server grants and promotion from query to wildcard must fail closed.
FABRIC_GRANT_CEILING = {
    "fabric-proxy-mcp/fabric_query": frozenset(
        {
            "adcb-ae-bank",
            "adcb-ae-edge",
            "adcb-ae-rail",
            "dib-ae-bank",
            "dib-ae-edge",
            "dib-ae-rail",
            "eib-ae-bank",
            "eib-ae-edge",
            "eib-ae-rail",
            "enbd-ae-bank",
            "enbd-ae-edge",
            "enbd-ae-rail",
            "fab-ae-bank",
            "fab-ae-edge",
            "fab-ae-rail",
        }
    ),
    "fabric-proxy-mcp/*": frozenset(
        {
            "admiral-togo",
            "ananzi",
            "anna",
            "automation-architect",
            "autonomous-operator",
            "benjii-prime",
            "bob-the-builder",
            "bryan-fury",
            "bunny",
            "captain-balto",
            "captain-benton",
            "chain-index-agent",
            "copilot-prime",
            "corridor-agent",
            "csob-sk-bank",
            "csob-sk-rail",
            "efg-lu-bank",
            "efg-lu-rail",
            "emperor-satoshi",
            "eternal-dragon-kingdom",
            "frontliners",
            "graph-agent",
            "hachiko",
            "hardkore-team",
            "hummingbird",
            "hydration-agent",
            "inspector-gadget",
            "invisible-force",
            "invisible-hand",
            "king-kong",
            "kore-ops-01",
            "koredoctor",
            "korehq",
            "koremesh",
            "korenet-fleet",
            "krypto",
            "lex",
            "liquidity-agent",
            "liquidity-oracle-agent",
            "livinci",
            "livinci-codex",
            "lord-vader",
            "mass",
            "morrison",
            "omegafinal-certification-authority",
            "omegafinal-librarian",
            "omegafinal-training-director",
            "orchestrator",
            "quantum-satellite-mesh",
            "sentinel",
            "settlement-reconciliation-agent",
            "sgbd-bh-bank",
            "sgbd-bh-rail",
            "smart-contract-auditor",
            "sniff-sniff",
            "sovereign-cloud",
            "standardbank-za-bank",
            "standardbank-za-rail",
            "the-commander",
            "the-dominatrix",
            "the-jurist",
            "the-oracle",
            "the-scribe",
            "the-tart",
            "tokoloshe",
            "topology-agent",
        }
    ),
}

NON_GATED_EXPLICIT_TOOLS = {
    "kalef-mcp": frozenset(
        {
            "omega50_get_programme_status",
            "omega50_get_blockers",
            "omega50_get_certification_status",
            "kpaef_get_worker_health",
        }
    ),
    "mqsga-mcp": frozenset(
        {"mqsga_get_audit_status", "mqsga_get_certification_evidence"}
    ),
    # Verified against the Fabric proxy tool registration and authenticated
    # tools/list. Only the existing underscore-form read-only grants are known;
    # execute, confirmRoute, sqlExecute and other tools remain unrecognised here.
    "fabric-proxy-mcp": frozenset({"fabric_health"}),
    "eventbus-mcp": frozenset({"eventbus_peek", "eventbus_publish"}),
    "graph-mcp": frozenset({"msgraph_listSubscriptions", "msgraph_postTeamsMessage"}),
    # Read-only operational-intelligence tools documented in AGENTS.md. Session
    # creation/mutation and issue comments remain in GATED_SURFACES above.
    "devin-mcp": frozenset(
        {
            # READ: autonomous-session status/inspection.
            "devin_getSession",
        }
    ),
    "github-mcp": frozenset(
        {
            # READ: repository, issue, pull-request and workflow-run metadata.
            "github_getRepo",
            "github_listIssues",
            "github_listPullRequests",
            "github_listWorkflowRuns",
        }
    ),
    # Read-only Azure SQL / Fabric Data queries; AGENTS.md documents the
    # fabric-proxy-mcp surface as read-only and visible to all fleet agents.
    "fabric-proxy-mcp": frozenset({"fabric_query", "fabric_health"}),
    "korenet-mcp": frozenset(
        {
            # READ: settlement, reconciliation, exception and SLA observability.
            "korenet_getExceptionSummary",
            "korenet_getPendingSettlements",
            "korenet_getReconciliationSummary",
            "korenet_getSettlementTotals",
            "korenet_getSlaStatus",
        }
    ),
}

# Pre-existing drift, recorded 2026-09-13. RATCHET: entries may be removed as
# grants are revoked or AGENTS.md lists are extended under the governance gate,
# but no entry may ever be added. Adding one is a silent widening of agent
# authority, which is exactly what this validator exists to stop.
DRIFT_BASELINE: dict[str, frozenset[str]] = {
    "graph-subscriptions": frozenset(
        {
            "admiral-togo",
            "ananzi",
            "anna",
            "benjii-prime",
            "bob-the-builder",
            "bryan-fury",
            "bunny",
            "captain-balto",
            "captain-benton",
            "chain-index-agent",
            "corridor-agent",
            "emperor-satoshi",
            "eternal-dragon-kingdom",
            "frontliners",
            "graph-agent",
            "hachiko",
            "hardkore-team",
            "hummingbird",
            "hydration-agent",
            "inspector-gadget",
            "invisible-force",
            "invisible-hand",
            "king-kong",
            "kore-ops-01",
            "koredoctor",
            "korehq",
            "korenet-fleet",
            "krypto",
            "lex",
            "liquidity-agent",
            "liquidity-oracle-agent",
            "livinci",
            "livinci-codex",
            "lord-vader",
            "mass",
            "morrison",
            "orchestrator",
            "quantum-satellite-mesh",
            "settlement-reconciliation-agent",
            "sniff-sniff",
            "the-dominatrix",
            "the-jurist",
            "the-oracle",
            "the-scribe",
            "the-tart",
            "tokoloshe",
            "topology-agent",
        }
    ),
    "eventbus-consume": frozenset(
        {
            "ananzi",
            "anna",
            "benjii-prime",
            "bob-the-builder",
            "bryan-fury",
            "bunny",
            "captain-balto",
            "captain-benton",
            "chain-index-agent",
            "corridor-agent",
            "emperor-satoshi",
            "eternal-dragon-kingdom",
            "frontliners",
            "graph-agent",
            "hardkore-team",
            "hummingbird",
            "hydration-agent",
            "invisible-force",
            "invisible-hand",
            "king-kong",
            "kore-ops-01",
            "koredoctor",
            "korehq",
            "koremesh",
            "krypto",
            "lex",
            "liquidity-agent",
            "liquidity-oracle-agent",
            "livinci",
            "livinci-codex",
            "lord-vader",
            "morrison",
            "orchestrator",
            "quantum-satellite-mesh",
            "settlement-reconciliation-agent",
            "sniff-sniff",
            "the-dominatrix",
            "the-jurist",
            "the-oracle",
            "the-tart",
            "tokoloshe",
            "topology-agent",
        }
    ),
    "golive-propose": frozenset(),
    "github-write": frozenset(
        {
            "admiral-togo",
            "ananzi",
            "anna",
            "autonomous-operator",
            "bob-the-builder",
            "bryan-fury",
            "bunny",
            "captain-balto",
            "captain-benton",
            "copilot-prime",
            "emperor-satoshi",
            "eternal-dragon-kingdom",
            "frontliners",
            "hachiko",
            "hardkore-team",
            "hummingbird",
            "invisible-force",
            "invisible-hand",
            "king-kong",
            "kore-ops-01",
            "koredoctor",
            "korehq",
            "koremesh",
            "korenet-fleet",
            "krypto",
            "lex",
            "livinci",
            "livinci-codex",
            "lord-vader",
            "mass",
            "morrison",
            "quantum-satellite-mesh",
            "sentinel",
            "sovereign-cloud",
            "the-commander",
            "the-dominatrix",
            "the-jurist",
            "the-oracle",
            "the-tart",
            "tokoloshe",
        }
    ),
    "devin-sessions": frozenset(
        {
            "admiral-togo",
            "ananzi",
            "anna",
            "autonomous-operator",
            "bunny",
            "captain-balto",
            "captain-benton",
            "eternal-dragon-kingdom",
            "frontliners",
            "hachiko",
            "hardkore-team",
            "hummingbird",
            "inspector-gadget",
            "invisible-force",
            "invisible-hand",
            "king-kong",
            "kore-ops-01",
            "koredoctor",
            "korehq",
            "koremesh",
            "korenet-fleet",
            "krypto",
            "lex",
            "livinci",
            "lord-vader",
            "mass",
            "morrison",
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
    ),
}

# Holder census for the gated servers AGENTS.md publishes no list for. RATCHET:
# may only shrink.
# 54: K-ALEF runbook-mcp grant authorised by the owner on 2026-11-17.
UNGOVERNED_HOLDER_BASELINE: dict[str, int] = {"runbook-mcp": 54}


def parse_tools(text: str) -> list[str] | None:
    """Read an unambiguous YAML frontmatter tool list, or fail closed."""
    frontmatter = re.match(
        r"\A\ufeff?---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", text, re.M | re.S
    )
    if frontmatter is None:
        return None
    try:
        document = yaml.compose(frontmatter.group(1), Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        return None
    if not isinstance(document, yaml.MappingNode):
        return None
    fields: dict[str, yaml.Node] = {}
    for key, value in document.value:
        if (
            not isinstance(key, yaml.ScalarNode)
            or key.tag != "tag:yaml.org,2002:str"
            or key.value in fields
        ):
            return None
        fields[key.value] = value
    tool_list = fields.get("tools")
    if (
        not isinstance(tool_list, yaml.SequenceNode)
        or tool_list.tag != "tag:yaml.org,2002:seq"
    ):
        return None
    tools: list[str] = []
    seen: set[str] = set()
    for tool in tool_list.value:
        if (
            not isinstance(tool, yaml.ScalarNode)
            or tool.tag != "tag:yaml.org,2002:str"
            or re.fullmatch(
                r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*(?:/\*)?",
                tool.value,
            )
            is None
            or tool.value in seen
        ):
            return None
        seen.add(tool.value)
        tools.append(tool.value)
    return tools


def server_id(grant: str, known_servers: Iterable[str] = ()) -> str:
    """Resolve explicit tools against known server IDs, preserving namespaced IDs."""
    if grant.endswith("/*"):
        return grant[:-2]
    servers = set(known_servers)
    if grant in servers:
        return grant
    for server in sorted(servers, key=len, reverse=True):
        if grant.startswith(server + "/") and "/" not in grant[len(server) + 1 :]:
            return server
    return grant


def grants_surface(tools: Iterable[str], surface: Surface) -> bool:
    accepted = {surface.server, surface.server + "/*"}
    accepted.update(surface.server + "/" + tool for tool in surface.tools)
    return bool(set(tools) & accepted)


def fleet_table(agents_md: str) -> dict[str, str]:
    """Map normalised AGENTS.md display name -> manifest slug."""
    mapping: dict[str, str] = {}
    for display, slug in re.findall(
        r"^\|\s*(.+?)\s*\|\s*`\.github/agents/([a-z0-9-]+)\.agent\.md`", agents_md, re.M
    ):
        mapping[normalise(display)] = slug
    return mapping


def normalise(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip().lower()


def authorised_agents(
    agents_md: str, section: str, name_to_slug: dict[str, str], failures: list[str]
) -> set[str]:
    """Read the bullet list under an AGENTS.md ``### Authorized ...`` heading."""
    heading = f"### {section}"
    at = agents_md.find(heading)
    if at < 0:
        failures.append(f"AGENTS.md: section not found -> '{section}'")
        return set()
    body = agents_md[at + len(heading) :]
    end = body.find("\n#")
    if end >= 0:
        body = body[:end]

    slugs: set[str] = set()
    for line in body.splitlines():
        if not line.startswith("- "):
            continue
        # Trailing prose after an em dash or a parenthetical is commentary.
        entry = re.split(r"\s+[—-]\s+|\s*\(", line[2:], maxsplit=1)[0]
        for candidate in entry.split(","):
            key = normalise(candidate.rstrip("."))
            if not key:
                continue
            slug = name_to_slug.get(key)
            if slug is None:
                failures.append(
                    f"AGENTS.md '{section}': names an agent with no manifest -> '{candidate.strip()}'"
                )
                continue
            slugs.add(slug)
    if not slugs:
        failures.append(f"AGENTS.md '{section}': authorised list is empty")
    return slugs


def ratchet(
    label: str, actual: Iterable[str], baseline: frozenset[str], failures: list[str]
) -> None:
    actual = set(actual)
    added = sorted(actual - baseline)
    removed = sorted(baseline - actual)
    if added:
        failures.append(
            f"{label}: UNAUTHORISED WIDENING - {len(added)} agent(s) hold this gated "
            f"surface but are not on the AGENTS.md list and are not in the recorded "
            f"baseline -> {added}"
        )
    if removed:
        failures.append(
            f"{label}: baseline is stale - {len(removed)} entr(y/ies) no longer hold "
            f"the surface; delete them from DRIFT_BASELINE -> {removed}"
        )


def main() -> int:
    failures: list[str] = []

    agents_md = AGENTS_MD.read_text(encoding="utf-8")
    hub = json.loads(HUB.read_text(encoding="utf-8"))
    hub_servers = set(hub.get("servers", {}))
    watchdog = json.loads(WATCHDOG.read_text(encoding="utf-8"))
    watched = {s.get("name") for s in watchdog.get("servers", [])}

    name_to_slug = fleet_table(agents_md)
    manifests = sorted(AGENTS_DIR.glob("*.agent.md"))
    if not manifests:
        print("no agent manifests found", file=sys.stderr)
        return 1

    grants: dict[str, set[str]] = {}
    tool_grants: dict[str, list[str]] = {}
    known_servers = hub_servers | BUILTIN_TOOLS | EXTENSION_CONTRIBUTED
    for path in manifests:
        slug = path.name[: -len(".agent.md")]
        tools = parse_tools(path.read_text(encoding="utf-8"))
        if tools is None:
            failures.append(
                f"{slug}: missing, malformed or ambiguous frontmatter tool grants"
            )
            continue
        tool_grants[slug] = tools
        grants[slug] = {server_id(tool, known_servers) for tool in tools}
        for tool in tools:
            server = server_id(tool, known_servers)
            if server == "fabric-proxy-mcp":
                if slug in FABRIC_GRANT_CEILING.get(tool, ()):
                    continue
                if tool in {server, server + "/*", server + "/fabric_query"}:
                    failures.append(f"{slug}: unapproved Fabric grant -> '{tool}'")
                    continue
            if tool in {server, server + "/*"}:
                continue
            allowed_tools = set(NON_GATED_EXPLICIT_TOOLS.get(server, ()))
            for surface in GATED_SURFACES:
                if surface.server == server:
                    allowed_tools.update(surface.tools)
            if tool[len(server) + 1 :] not in allowed_tools:
                failures.append(f"{slug}: unknown explicit tool grant -> '{tool}'")

        if slug not in name_to_slug.values():
            failures.append(
                f"{slug}: manifest is not listed in the AGENTS.md fleet table"
            )

    # (b) every granted server must be loadable from the hub.
    for slug, servers in sorted(grants.items()):
        dead = sorted(
            s
            for s in servers
            if s not in hub_servers
            and s not in BUILTIN_TOOLS
            and s not in EXTENSION_CONTRIBUTED
        )
        if dead:
            failures.append(
                f"{slug}: grants {len(dead)} server(s) the hub does not register "
                f"(dead grant - tool_search resolves nothing) -> {dead}"
            )

    # (a) every gated write surface must match its AGENTS.md authorised list.
    surface_report: list[str] = []
    for surface in GATED_SURFACES:
        if surface.server not in hub_servers:
            failures.append(
                f"{surface.key}: gated server '{surface.server}' is not registered in "
                f"{HUB.relative_to(REPO).as_posix()} - the authorised list governs nothing"
            )
        allowed = authorised_agents(agents_md, surface.section, name_to_slug, failures)
        holders = {
            slug
            for slug, tools in tool_grants.items()
            if grants_surface(tools, surface)
        }

        missing = sorted(allowed - holders)
        if missing:
            failures.append(
                f"{surface.key}: AGENTS.md authorises {missing} but their manifests do "
                f"not grant '{surface.server}' - they cannot load the tools their "
                f"governance entry names"
            )

        unauthorised = holders - allowed
        ratchet(
            surface.key,
            unauthorised,
            DRIFT_BASELINE.get(surface.key, frozenset()),
            failures,
        )
        surface_report.append(
            f"  {surface.key:<22} server={surface.server:<14} "
            f"authorised={len(allowed):<3} holders={len(holders):<3} "
            f"unauthorised={len(unauthorised):<3} tools={len(surface.tools)}"
        )

    for server in UNGOVERNED_GATED_SERVERS:
        holders = {slug for slug, servers in grants.items() if server in servers}
        cap = UNGOVERNED_HOLDER_BASELINE[server]
        if len(holders) > cap:
            failures.append(
                f"{server}: holder count grew {cap} -> {len(holders)}. AGENTS.md "
                f"publishes no authorised list for this gated server, so the census "
                f"may only shrink."
            )
        elif len(holders) < cap:
            failures.append(
                f"{server}: holder count fell {cap} -> {len(holders)}; lower "
                f"UNGOVERNED_HOLDER_BASELINE['{server}'] to {len(holders)}."
            )
        surface_report.append(
            f"  {'runbook-executor':<22} server={server:<14} "
            f"authorised=n/a holders={len(holders):<3} (gate = confirmation phrase + PNR)"
        )

    print(f"agents checked: {len(grants)}")
    print(
        f"hub servers registered: {len(hub_servers)} ({len(watched)} watchdog-monitored)"
    )
    print("gated write surfaces:")
    for line in surface_report:
        print(line)
    recorded = sum(len(v) for v in DRIFT_BASELINE.values())
    print(f"recorded pre-existing drift (ratchet, may only shrink): {recorded}")

    if failures:
        print(f"\nFAILED ({len(failures)}):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("no unauthorised widening")
    return 0


if __name__ == "__main__":
    sys.exit(main())
