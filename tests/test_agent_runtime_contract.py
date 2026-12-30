from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "Scripts" / "generate_agent_runtime_configmap.py"


def _generator():
    spec = importlib.util.spec_from_file_location("agent_runtime_generator", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generated_runtime_projection_matches_current_contract() -> None:
    generator = _generator()
    expected = generator.render_configmap(generator.build_runtime_registry())
    assert generator.DEFAULT_OUTPUT.read_text(encoding="utf-8") == expected


def test_runtime_contract_covers_every_manifest_without_fabricated_identity() -> None:
    runtime = _generator().build_runtime_registry()
    records = {agent["slug"]: agent for agent in runtime["agents"]}
    manifests = {
        path.name.removesuffix(".agent.md")
        for path in (REPO / ".github" / "agents").glob("*.agent.md")
    }

    contract = yaml.safe_load(
        (REPO / "config" / "fleet" / "agent-runtime-contract.v1.yaml").read_text(
            encoding="utf-8"
        )
    )
    candidates = {item["slug"]: item for item in contract["candidateAgents"]}
    assert len(candidates) == len(contract["candidateAgents"])
    assert runtime["productionCount"] == 56
    assert runtime["candidateCount"] == 34 == len(candidates)
    assert set(records) == manifests
    assert {
        slug for slug, record in records.items() if record["lifecycle"] == "candidate"
    } == set(candidates)
    assert {
        "builder-agent",
        "deployer-agent",
        "worker-swarm",
        "csob-sk-bank",
        "csob-sk-edge",
        "csob-sk-rail",
        "efg-lu-bank",
        "efg-lu-edge",
        "efg-lu-rail",
        "standardbank-za-bank",
        "standardbank-za-edge",
        "standardbank-za-rail",
    } <= set(candidates)
    for slug, candidate in candidates.items():
        assert candidate["identityProvisioned"] is False
        assert "agentId" not in candidate
        assert records[slug]["lifecycle"] == "candidate"
        assert records[slug]["identityRegistered"] is False
        assert records[slug]["governanceEmbedded"] is True
        assert "agentId" not in records[slug]


def test_module_and_control_plane_ownership_follows_shared_runtime_model() -> None:
    records = {
        agent["slug"]: agent
        for agent in _generator().build_runtime_registry()["agents"]
    }

    assert records["builder-agent"]["moduleOwnership"] == "none"
    assert records["builder-agent"]["controlPlaneOwnership"] == "none"
    for slug in {"csob-sk-bank", "csob-sk-edge", "csob-sk-rail"}:
        assert records[slug]["moduleOwnership"] == "none"
        assert records[slug]["controlPlaneOwnership"] == "none"
    assert records["deployer-agent"]["moduleOwnership"] == "governed-deployment-adapter"
    assert (
        records["deployer-agent"]["controlPlaneOwnership"]
        == "shared-runbook-control-plane"
    )
    assert records["worker-swarm"]["runtimeClass"] == "bounded-worker-pool"
    assert records["worker-swarm"]["controlPlaneOwnership"] == "coordinator-mcp"
    assert (
        records["benjii-prime"]["controlPlaneOwnership"] == "benjii-prime-control-plane"
    )
    assert records["emperor-satoshi"]["moduleOwnership"] == "EmperorSatoshi.Module"
    assert (
        records["emperor-satoshi"]["controlPlaneOwnership"]
        == "shared-settlement-control-plane"
    )
    assert (
        records["eternal-dragon-kingdom"]["moduleOwnership"] == "EternalDragon.Module"
    )
    assert (
        records["eternal-dragon-kingdom"]["controlPlaneOwnership"]
        == "shared-treasury-vault-control-plane"
    )
    assert records["emperor-satoshi"]["nodeIdentity"] == "fleet-agent"
    assert (
        records["emperor-satoshi"]["agentId"] == "5b8ec159-1e06-438a-92e2-66209e22f83e"
    )
    assert records["eternal-dragon-kingdom"]["nodeIdentity"] == "fleet-agent"
    assert (
        records["eternal-dragon-kingdom"]["agentId"]
        == "15d501a1-c147-40b5-b071-a9b8fb22d198"
    )


def test_sovereign_nodes_use_existing_fleet_identity() -> None:
    contract = yaml.safe_load(
        (REPO / "config" / "fleet" / "agent-runtime-contract.v1.yaml").read_text(
            encoding="utf-8"
        )
    )
    boundaries = contract["dedicatedBoundaries"]

    assert boundaries["emperor-satoshi"]["nodeIdentity"] == "fleet-agent"
    assert (
        boundaries["emperor-satoshi"]["agentId"]
        == "5b8ec159-1e06-438a-92e2-66209e22f83e"
    )
    assert boundaries["eternal-dragon-kingdom"]["nodeIdentity"] == "fleet-agent"
    assert (
        boundaries["eternal-dragon-kingdom"]["agentId"]
        == "15d501a1-c147-40b5-b071-a9b8fb22d198"
    )
    assert contract["operatorBindings"]["sovereign-cloud"]["moduleOwnership"] == "none"
    assert contract["operatorBindings"]["the-commander"]["moduleOwnership"] == "none"


def test_csob_graph_and_eventbus_grants_are_explicit_and_limited() -> None:
    expected = {
        "eventbus-mcp/eventbus_peek",
        "eventbus-mcp/eventbus_publish",
        "graph-mcp/msgraph_listSubscriptions",
        "graph-mcp/msgraph_postTeamsMessage",
    }
    for slug in ("csob-sk-bank", "csob-sk-edge", "csob-sk-rail"):
        text = (REPO / ".github/agents" / f"{slug}.agent.md").read_text(
            encoding="utf-8"
        )
        frontmatter = yaml.safe_load(text.split("---", 2)[1])
        grants = {
            tool
            for tool in frontmatter["tools"]
            if tool.startswith(("eventbus-mcp/", "graph-mcp/"))
        }
        assert grants == expected


def test_deployer_manifest_has_no_direct_infrastructure_mutation_grants() -> None:
    text = (REPO / ".github" / "agents" / "deployer-agent.agent.md").read_text(
        encoding="utf-8"
    )
    frontmatter = yaml.safe_load(text.split("---", 2)[1])
    tools = set(frontmatter["tools"])

    assert "runbook-mcp/*" in tools
    assert "kubernetes/*" not in tools
    assert "azure-mcp/*" not in tools
    assert "execute" not in tools


def test_princess_toadstool_has_only_owner_approved_graph_grants() -> None:
    text = (REPO / ".github/agents" / "princess-toadstool.agent.md").read_text(
        encoding="utf-8"
    )
    tools = set(yaml.safe_load(text.split("---", 2)[1])["tools"])
    graph_grants = {
        tool for tool in tools if tool == "graph-mcp" or tool.startswith("graph-mcp/")
    }
    assert graph_grants == {
        "graph-mcp/msgraph_listSubscriptions",
        "graph-mcp/msgraph_postTeamsMessage",
    }
    assert not any(
        tool == "runbook-mcp" or tool.startswith("runbook-mcp/") for tool in tools
    )
