"""Regression guard for G-P2-007: agent tool grants must not widen silently.

The binding between a manifest's declared grant and the tools the MCP hub will
serve is declarative, so a grant can widen without any gate change. These tests
pin the validator's behaviour on the real fleet and prove the ratchet actually
fires on a synthetic widening - a validator that only ever passes is not a gate.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "Scripts" / "validate_agent_tool_grants.py"

_spec = importlib.util.spec_from_file_location("validate_agent_tool_grants", SCRIPT)
assert _spec and _spec.loader
grants = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(grants)

# The drift recorded when this guard was written. It may only shrink: lowering
# it means a grant was revoked or AGENTS.md was extended under the gate.
RECORDED_DRIFT = 171


def test_validator_passes_on_the_real_fleet():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "no unauthorised widening" in proc.stdout


def test_recorded_drift_may_only_decrease():
    total = sum(len(v) for v in grants.DRIFT_BASELINE.values())
    assert total <= RECORDED_DRIFT, (
        f"recorded drift grew {RECORDED_DRIFT} -> {total}; widening an agent's "
        "authority is an always-gated change under AGENTS.md"
    )


def test_every_gated_write_surface_named_in_agents_md_is_covered():
    covered = {tool for s in grants.GATED_SURFACES for tool in s.tools}
    for tool in (
        "msgraph_subscribeToChannel",
        "msgraph_subscribeToOpsMailbox",
        "msgraph_renewSubscription",
        "msgraph_deleteSubscription",
        "eventbus_receive",
        "eventbus_complete",
        "eventbus_abandon",
        "eventbus_deadletter",
        "github_commentOnIssue",
        "devin_createSession",
        "devin_postMessage",
        "golive_proposeRolloutRunbook",
    ):
        assert tool in covered, f"gated write tool not checked by the validator: {tool}"
    assert "runbook-mcp" in grants.UNGOVERNED_GATED_SERVERS


def test_each_gated_surface_server_is_registered_in_the_hub():
    hub = json.loads((REPO / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
    for surface in grants.GATED_SURFACES:
        assert surface.server in hub["servers"], (
            f"{surface.key}: AGENTS.md governs '{surface.server}' but the hub does "
            "not register it"
        )


def test_server_id_keeps_slashes_inside_the_id():
    assert grants.server_id("graph-mcp/*") == "graph-mcp"
    assert grants.server_id("microsoft/playwright-mcp") == "microsoft/playwright-mcp"


def test_explicit_tool_resolves_against_longest_known_server():
    servers = {"microsoft", "microsoft/playwright-mcp", "graph-mcp"}
    assert (
        grants.server_id("graph-mcp/msgraph_listSubscriptions", servers) == "graph-mcp"
    )
    assert (
        grants.server_id("microsoft/playwright-mcp", servers)
        == "microsoft/playwright-mcp"
    )
    assert (
        grants.server_id("microsoft/playwright-mcp/browser_snapshot", servers)
        == "microsoft/playwright-mcp"
    )
    assert grants.server_id("graph-mcp/nested/*", servers) == "graph-mcp/nested"


def test_authorised_list_names_must_resolve_to_a_manifest():
    failures: list[str] = []
    resolved = grants.authorised_agents(
        "### Authorized Demo\n\n- Sentinel — security.\n- Ghost Agent — nobody.\n\n## next\n",
        "Authorized Demo",
        {"sentinel": "sentinel"},
        failures,
    )
    assert resolved == {"sentinel"}
    assert any("Ghost Agent" in f for f in failures)


@pytest.fixture
def fleet(tmp_path):
    """A two-agent fixture fleet the validator can be pointed at."""
    agents_dir = tmp_path / "agents"
    agents_dir.mkdir()

    def manifest(slug: str, tools: list[str]) -> None:
        (agents_dir / f"{slug}.agent.md").write_text(
            "---\nname: X\ntools: [" + ", ".join(f"'{t}'" for t in tools) + "]\n---\n",
            encoding="utf-8",
        )

    manifest("sentinel", ["read", "graph-mcp/*"])
    manifest("morrison", ["read"])

    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text(
        "| Sentinel | `.github/agents/sentinel.agent.md` | guard |\n"
        "| Morrison | `.github/agents/morrison.agent.md` | data |\n"
        "\n### Authorized Graph Subscription Managers\n\n- Sentinel — security.\n\n## end\n",
        encoding="utf-8",
    )

    hub = tmp_path / "mcp.json"
    hub.write_text(
        json.dumps({"servers": {"graph-mcp": {"type": "http"}}}), encoding="utf-8"
    )
    watchdog = tmp_path / "watchdog.json"
    watchdog.write_text(json.dumps({"servers": []}), encoding="utf-8")

    return {
        "dir": agents_dir,
        "manifest": manifest,
        "AGENTS_MD": agents_md,
        "HUB": hub,
        "WATCHDOG": watchdog,
    }


@pytest.fixture
def run_against(fleet, monkeypatch):
    surface = grants.Surface(
        "graph-subscriptions",
        "graph-mcp",
        "Authorized Graph Subscription Managers",
        ("msgraph_subscribeToChannel",),
    )

    def run(baseline: frozenset[str] = frozenset()) -> int:
        monkeypatch.setattr(grants, "AGENTS_DIR", fleet["dir"])
        monkeypatch.setattr(grants, "AGENTS_MD", fleet["AGENTS_MD"])
        monkeypatch.setattr(grants, "HUB", fleet["HUB"])
        monkeypatch.setattr(grants, "WATCHDOG", fleet["WATCHDOG"])
        monkeypatch.setattr(grants, "GATED_SURFACES", (surface,))
        monkeypatch.setattr(grants, "UNGOVERNED_GATED_SERVERS", ())
        monkeypatch.setattr(grants, "DRIFT_BASELINE", {"graph-subscriptions": baseline})
        return grants.main()

    return run


def test_fixture_fleet_is_clean_when_grants_match_agents_md(run_against):
    assert run_against() == 0


def test_granting_a_gated_server_to_an_unauthorised_agent_fails(fleet, run_against):
    fleet["manifest"]("morrison", ["read", "graph-mcp/*"])
    assert run_against() == 1


@pytest.mark.parametrize(
    "tool", ["msgraph_listSubscriptions", "msgraph_postTeamsMessage"]
)
def test_explicit_non_gated_graph_tool_does_not_grant_subscription_writes(
    fleet, run_against, tool
):
    fleet["manifest"]("morrison", ["read", f"graph-mcp/{tool}"])
    assert run_against() == 0


@pytest.mark.parametrize(
    "tool,expected",
    [
        ("fabric-proxy-mcp/fabric_health", 0),
        ("fabric-proxy-mcp/fabric_query", 1),
        ("fabric-proxy-mcp/*", 1),
        ("fabric-proxy-mcp", 1),
    ],
)
def test_fabric_grants_cannot_expand(fleet, run_against, tool, expected, monkeypatch):
    hub = json.loads(fleet["HUB"].read_text(encoding="utf-8"))
    hub["servers"]["fabric-proxy-mcp"] = {"type": "http"}
    fleet["HUB"].write_text(json.dumps(hub), encoding="utf-8")
    fleet["manifest"]("morrison", ["read", tool])
    # Use a synthetic fleet with no historical grants.
    empty = {key: frozenset() for key in grants.FABRIC_GRANT_CEILING}
    monkeypatch.setattr(grants, "FABRIC_GRANT_CEILING", empty)
    assert run_against() == expected


@pytest.mark.parametrize(
    "tool",
    [
        "fabric_execute",
        "fabric_confirmRoute",
        "fabric_sqlExecute",
        "fabric_repair",
        "fabric.execute",
        "unknown_tool",
    ],
)
def test_fabric_write_and_unverified_explicit_grants_remain_rejected(
    fleet, run_against, capsys, tool
):
    hub = json.loads(fleet["HUB"].read_text(encoding="utf-8"))
    hub["servers"]["fabric-proxy-mcp"] = {"type": "http"}
    fleet["HUB"].write_text(json.dumps(hub), encoding="utf-8")
    fleet["manifest"]("morrison", ["read", f"fabric-proxy-mcp/{tool}"])
    assert run_against() == 1
    assert "unknown explicit tool grant" in capsys.readouterr().out


def test_explicit_subscription_write_still_requires_authorisation(fleet, run_against):
    fleet["manifest"]("morrison", ["read", "graph-mcp/msgraph_subscribeToChannel"])
    assert run_against() == 1


def test_explicit_subscription_write_is_usable_by_authorised_agent(fleet, run_against):
    fleet["manifest"]("sentinel", ["read", "graph-mcp/msgraph_subscribeToChannel"])
    assert run_against() == 0


def test_read_grant_does_not_satisfy_authorised_write_requirement(fleet, run_against):
    fleet["manifest"]("sentinel", ["read", "graph-mcp/msgraph_listSubscriptions"])
    assert run_against() == 1


def test_read_grant_does_not_keep_a_stale_write_baseline(fleet, run_against):
    fleet["manifest"]("morrison", ["read", "graph-mcp/msgraph_listSubscriptions"])
    assert run_against(frozenset({"morrison"})) == 1


@pytest.mark.parametrize("tool", ["unknown_write", "msgraph.subscribeToChannel"])
def test_unknown_explicit_tool_fails_closed(fleet, run_against, capsys, tool):
    fleet["manifest"]("morrison", ["read", f"graph-mcp/{tool}"])
    assert run_against() == 1
    assert "unknown explicit tool grant" in capsys.readouterr().out


def test_eventbus_explicit_reads_do_not_grant_consumer_operations():
    surface = next(
        item for item in grants.GATED_SURFACES if item.key == "eventbus-consume"
    )
    assert not grants.grants_surface(
        ["eventbus-mcp/eventbus_peek", "eventbus-mcp/eventbus_publish"], surface
    )
    for tool in surface.tools:
        assert grants.grants_surface([f"eventbus-mcp/{tool}"], surface)
    assert grants.grants_surface(["eventbus-mcp/*"], surface)


def test_a_recorded_holder_is_tolerated_until_the_grant_is_revoked(fleet, run_against):
    fleet["manifest"]("morrison", ["read", "graph-mcp/*"])
    assert run_against(frozenset({"morrison"})) == 0


def test_a_stale_baseline_entry_fails(run_against):
    assert run_against(frozenset({"morrison"})) == 1


def test_a_grant_the_hub_does_not_register_fails(fleet, run_against):
    fleet["manifest"]("morrison", ["read", "ghost-mcp/*"])
    assert run_against() == 1


def test_an_authorised_agent_without_the_grant_fails(fleet, run_against):
    fleet["manifest"]("sentinel", ["read"])
    assert run_against() == 1


@pytest.mark.parametrize(
    "manifest",
    [
        "tools: ['read']\n",
        "---\nname: X\n---\ntools: ['read']\n",
        "---\ntools: ['read']\n",
        "---\ntools: ['read']\ntools: ['graph-mcp/*']\n---\n",
        "---\ntools: ['read']\n\"tools\": ['graph-mcp/*']\n---\n",
        "---\ntools: ['read'] trailing\n---\n",
        "---\ntools: ['read]\n---\n",
        "---\ntools: [read,,]\n---\n",
        "---\ntools: [read, read]\n---\n",
        "---\ntools: [read, null]\n---\n",
        "---\ntools: [read, {graph-mcp: '*'}]\n---\n",
        "---\ntools: read\n---\n",
        "---\ntools: !custom [read]\n---\n",
    ],
    ids=[
        "no-frontmatter",
        "body-only-tools",
        "unclosed-frontmatter",
        "duplicate-tools",
        "quoted-duplicate-tools",
        "trailing-garbage",
        "unmatched-quote",
        "empty-item",
        "duplicate-grant",
        "null-item",
        "mapping-item",
        "scalar-tools",
        "custom-tag",
    ],
)
def test_invalid_manifest_cannot_hide_grants(manifest, fleet, run_against, capsys):
    (fleet["dir"] / "morrison.agent.md").write_text(manifest, encoding="utf-8")
    assert grants.parse_tools(manifest) is None
    assert run_against() == 1
    assert "morrison: missing, malformed or ambiguous" in capsys.readouterr().out


@pytest.mark.parametrize(
    "tool",
    [
        "",
        " read ",
        "*",
        "graph-*/*",
        "graph-mcp/**",
        "graph-mcp/msgraph_*",
        "read/../graph-mcp/*",
    ],
)
def test_invalid_tool_names_and_wildcard_scopes_fail_closed(tool, fleet, run_against):
    fleet["manifest"]("morrison", ["read", tool])
    text = (fleet["dir"] / "morrison.agent.md").read_text(encoding="utf-8")
    assert grants.parse_tools(text) is None
    assert run_against() == 1


@pytest.mark.parametrize(
    "declaration",
    [
        "tools: ['read', 'graph-mcp/*']",
        "tools:\n  - read\n  - graph-mcp/*",
        '"tools": [read, "graph-mcp\\u002f*"]',
    ],
)
def test_yaml_tool_lists_cannot_hide_widening(declaration, fleet, run_against, capsys):
    manifest = f"---\nname: X\n{declaration}\n---\n"
    (fleet["dir"] / "morrison.agent.md").write_text(manifest, encoding="utf-8")
    assert grants.parse_tools(manifest) == ["read", "graph-mcp/*"]
    assert run_against() == 1
    assert "UNAUTHORISED WIDENING" in capsys.readouterr().out


def test_only_frontmatter_grants_are_parsed():
    assert grants.parse_tools(
        "\ufeff---\r\nname: X\r\ntools: [read, microsoft/playwright-mcp, graph-mcp/*,]\r\n"
        "---\r\ntools: ['ignored-mcp/*']\r\n"
    ) == ["read", "microsoft/playwright-mcp", "graph-mcp/*"]


def test_explicit_empty_tools_is_not_missing_tools():
    assert grants.parse_tools("---\ntools: []\n---\n") == []
