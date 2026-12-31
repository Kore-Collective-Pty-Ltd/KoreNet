"""Cross-surface Option-3 fleet and communication-fabric contract tests."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "infra" / "agent-registry" / "agents.yaml"
AGENT_ROOT = REPO / ".github" / "agents"
MANIFEST_ROOT = REPO / "MSTeamsNotification.Module" / "TeamsAgentManifests"
RUNTIME_CONTRACT = REPO / "config" / "fleet" / "agent-runtime-contract.v1.yaml"

SHARED_RUNTIME_GRANTS = {
    "eventbus-mcp/*",
    "fabric-proxy-mcp/*",
    "graph-mcp/*",
}

SHARED_PLUGIN_FUNCTIONS = {
    "queryFleet",
    "getAgentStatus",
    "routeToAgent",
    "publishDomainEvent",
    "publishError",
    "sendTeamsMessage",
    "postAdaptiveCard",
    "publishFanOut",
    "subscribeToTopic",
    "receiveMessages",
    "acknowledgeMessage",
    "listMcpServers",
    "invokeMcp",
}

REQUIRED_REPORTS = {
    "Deployment Verification Report",
    "Publication Verification Report",
    "Search Catalog Export",
    "Search Index Health Report",
    "Search Result Validator Report",
    "Platform Replacement Validation Report",
}


def load_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict), f"{path} must contain a YAML object"
    return value


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    assert isinstance(value, dict), f"{path} must contain a JSON object"
    return value


def production_agents() -> list[dict[str, Any]]:
    return [
        agent
        for agent in load_yaml(REGISTRY).get("agents", [])
        if agent.get("tier") == "production"
    ]


def agent_frontmatter(slug: str) -> dict[str, Any]:
    path = AGENT_ROOT / f"{slug}.agent.md"
    parts = path.read_text(encoding="utf-8").split("---", 2)
    assert len(parts) == 3, f"{path} must contain YAML frontmatter"
    value = yaml.safe_load(parts[1])
    assert isinstance(value, dict), f"{path} frontmatter must be an object"
    return value


def operation_ids(openapi: dict[str, Any]) -> set[str]:
    return {
        str(operation["operationId"])
        for path_item in openapi.get("paths", {}).values()
        for operation in path_item.values()
        if isinstance(operation, dict) and operation.get("operationId")
    }


def test_canonical_fleet_identity_is_exactly_synchronized() -> None:
    registry = load_yaml(REGISTRY)
    agents = production_agents()
    slugs = {agent["slug"] for agent in agents}
    agent_files = {
        path.name.removesuffix(".agent.md") for path in AGENT_ROOT.glob("*.agent.md")
    }
    fleet_json = load_json(REPO / "MSTeamsNotification.Module" / "fleet-registry.json")
    mesh = load_yaml(
        REPO / "config" / "fleet" / "quantum-sovereign-mesh-topology.option3.yaml"
    )
    benjii = load_yaml(
        REPO
        / "config"
        / "fleet"
        / "benjii-prime-control-plane-integration.option3.yaml"
    )
    quorum = load_yaml(
        REPO / "config" / "fleet" / "production-orchestration-quorum.yaml"
    )
    policy = (REPO / "AGENTS.md").read_text(encoding="utf-8")

    assert len(agents) == 56
    assert registry["counts"] == {
        "productionFleet": 56,
        "stubManifests": 1,
        "githubCopilotAgents": 56,
        "serviceAgents": 2,
        "fleetLiveness": 58,
    }
    # The separate communications service app is not a production agent.
    service_apps = registry["stubManifests"]
    assert {app["slug"] for app in service_apps} == {"koreops-comms"}
    assert len(service_apps) == registry["counts"]["stubManifests"]
    assert "koreops-comms" not in slugs
    service_manifest = load_json(MANIFEST_ROOT / "koreops-comms" / "manifest.json")
    assert not service_manifest.get("bots")
    assert not service_manifest.get("copilotAgents")
    candidate_slugs = {
        agent["slug"] for agent in load_yaml(RUNTIME_CONTRACT)["candidateAgents"]
    }
    assert slugs | candidate_slugs == agent_files
    assert slugs.isdisjoint(candidate_slugs)
    assert {agent["folder"] for agent in fleet_json["agents"]} == slugs
    assert {agent["folder"]: agent["botId"] for agent in fleet_json["agents"]} == {
        agent["slug"]: agent["botId"] for agent in agents
    }
    assert fleet_json["agentCount"] == 56
    assert mesh["fleet"]["count"] == 56
    assert benjii["fleet"]["discovery"]["expectedAgents"] == 56
    assert quorum["expectedAgentCount"] == 56
    assert "benjii" not in slugs and "general-benjii" not in slugs

    missing_policy = [
        slug
        for slug in sorted(slugs)
        if f".github/agents/{slug}.agent.md" not in policy
    ]
    assert not missing_policy, f"AGENTS.md omissions: {missing_policy}"

    for agent in agents:
        assert agent["gtCode"].startswith("GT-L0-")
        assert agent["channels"] == {
            "githubCopilot": True,
            "teamsAgents365": True,
            "azureBotService": True,
        }
        tools = set(agent_frontmatter(agent["slug"]).get("tools", []))
        assert SHARED_RUNTIME_GRANTS <= tools, (
            f"{agent['slug']} missing shared runtime grants: "
            f"{sorted(SHARED_RUNTIME_GRANTS - tools)}"
        )


def test_every_agent_has_complete_two_way_m365_package() -> None:

    for agent in production_agents():
        slug = agent["slug"]
        package = MANIFEST_ROOT / slug
        required_files = {
            "manifest.json",
            "declarative-agent-manifest.json",
            "korenet-tools-plugin.json",
            "korenet-tools-openapi.json",
            "color.png",
            "outline.png",
            "README.md",
        }
        assert required_files <= {path.name for path in package.iterdir()}, slug

        manifest = load_json(package / "manifest.json")
        declarative = load_json(package / "declarative-agent-manifest.json")
        plugin = load_json(package / "korenet-tools-plugin.json")
        openapi = load_json(package / "korenet-tools-openapi.json")
        readme = (package / "README.md").read_text(encoding="utf-8")
        functions = {item["name"] for item in plugin["functions"]}
        shared_runtime = next(
            runtime
            for runtime in plugin["runtimes"]
            if runtime.get("spec", {}).get("url") == "korenet-tools-openapi.json"
        )

        expected_bot_id = agent.get("teamsBotRegistrationId") or agent["botId"]
        assert manifest["id"] == agent["botId"]
        assert manifest["bots"][0]["botId"] == expected_bot_id
        assert manifest["bots"][0]["supportsFiles"] is True
        assert manifest["copilotAgents"]["declarativeAgents"]
        assert manifest["webApplicationInfo"]["id"] == expected_bot_id
        assert manifest["activities"]["activityTypes"]
        assert any(
            capability.get("name") == "TeamsMessages"
            for capability in declarative["capabilities"]
        )
        assert any(
            action.get("file") == "korenet-tools-plugin.json"
            for action in declarative["actions"]
        )
        assert (
            SHARED_PLUGIN_FUNCTIONS <= functions
        ), f"{slug} missing functions: {sorted(SHARED_PLUGIN_FUNCTIONS - functions)}"
        assert SHARED_PLUGIN_FUNCTIONS <= set(shared_runtime["run_for_functions"])
        assert SHARED_PLUGIN_FUNCTIONS <= operation_ids(openapi)
        assert "**Generated from**: `infra/agent-registry/agents.yaml`" in readme
        assert not re.search(r"\*\*Generated\*\*: \d{8}_\d{6}", readme)


def test_mesh_fabric_fanout_and_control_planes_are_closed() -> None:
    mesh = load_yaml(
        REPO / "config" / "fleet" / "quantum-sovereign-mesh-topology.option3.yaml"
    )
    shared = load_yaml(
        REPO / "config" / "fleet" / "hybrid-shared-contract.option3.yaml"
    )
    comms = load_yaml(REPO / "config" / "fleet" / "communication-fabric.v777.yaml")
    mcp = load_json(REPO / ".vscode" / "mcp.json")["servers"]
    watchdog = load_json(REPO / "infra" / "mcp-watchdog" / "mcp-servers.json")
    watchdog_names = {server["name"] for server in watchdog["servers"]}

    assert all(
        channel["direction"] == "two-way" for channel in mesh["commsFabric"]["channels"]
    )
    assert mesh["persistenceFabric"]["discipline"] == {
        "writePath": "fabric-proxy-mcp",
        "failClosed": True,
    }
    assert mesh["eventingSurfaces"]["graph"]["inboundTopic"] == "korenet-graph-events"
    assert mesh["governance"]["stateChangeGate"]["failClosed"] is True
    assert len(mesh["controlPlanes"]) >= 6
    assert any(item["key"] == "runbook-executor" for item in mesh["orchestrators"])

    shared_core = shared["sharedCore"]
    assert shared_core["communications"]["direction"] == "two-way"
    assert shared_core["communications"]["eventBusFanOut"] == "required"
    assert shared_core["communications"]["responsiveCards"] == {
        "schemaMinimum": "1.5",
        "textWrapRequired": True,
        "stretchColumnsRequired": True,
        "fixedPixelWidthForbidden": True,
        "actionCallbacksRequired": True,
    }
    assert shared_core["dataFlow"]["downstreamWrites"] == "fabric-proxy-mcp"
    assert shared_core["dataFlow"]["directPostgresMutationForbidden"] is True
    assert set(shared_core["verificationReports"]["required"]) == REQUIRED_REPORTS
    assert shared_core["verificationReports"]["missingOrUnknownIsSuccess"] is False

    assert len(comms["communicationPatterns"]) == 20
    assert comms["governance"]["noSilos"]["orphanReferencesPermitted"] is False
    assert comms["channelTopicMap"]["syncDirection"] == "two-way"
    assert all(
        item.get("cardTemplate") for item in comms["channelTopicMap"]["mappings"]
    )
    assert comms["dataSources"]["writePath"] == "fabric-proxy-mcp"
    assert all(
        plane["reportsTo"] == "benjii-prime"
        for plane in comms["controlPlanes"]["planes"]
    )

    required_servers = {
        "verification-mcp",
        "bob-mcp",
        "eventbus-mcp",
        "fabric-proxy-mcp",
        "graph-mcp",
        "korenet-fleet-topology-mcp",
        "runbook-mcp",
    }
    assert required_servers <= set(mcp)
    assert mcp["verification-mcp"]["type"] == "stdio"
    assert {
        "eventbus-mcp",
        "fabric-proxy-mcp",
        "graph-mcp",
        "runbook-mcp",
    } <= watchdog_names
    assert watchdog["watchdog"]["publishToEventBus"] is True


def test_adaptive_cards_wrap_and_have_action_callbacks() -> None:
    message_factory = (
        REPO / "MSTeamsNotification.Module" / "Services" / "KoreNetMessageFactory.cs"
    ).read_text(encoding="utf-8")
    invoke_handler = (
        REPO / "MSTeamsNotification.Module" / "Services" / "KoreNetTeamsBot.cs"
    ).read_text(encoding="utf-8")
    card_builder = (
        REPO / "MSTeamsNotification.Module" / "Services" / "NcdIssuanceCardBuilder.cs"
    ).read_text(encoding="utf-8")

    assert "wrap = true" in message_factory
    assert "Action.Execute" in invoke_handler
    assert '["wrap"] = true' in card_builder
    assert '"Action.Execute"' in card_builder

    for agent in production_agents():
        plugin = load_json(MANIFEST_ROOT / agent["slug"] / "korenet-tools-plugin.json")
        serialized = json.dumps(plugin)
        assert '"postAdaptiveCard"' in serialized
        assert '"wrap": true' in serialized


def test_verification_suite_and_omegafinal_cover_requested_reports() -> None:
    verification_source = (
        REPO / "Tools" / "mcp-verification-server" / "src" / "index.ts"
    ).read_text(encoding="utf-8")
    bob_source = (REPO / "Tools" / "mcp-bob-server" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    runner = (REPO / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )
    omegafinal = (AGENT_ROOT / "autonomous-operator.agent.md").read_text(
        encoding="utf-8"
    )

    operation_names = {
        "verify.deploymentVerificationReport",
        "verify.publicationVerificationReport",
        "verify.searchCatalogExport",
        "verify.searchIndexHealthReport",
        "verify.searchResultValidatorReport",
        "verify.platformReplacementValidationReport",
        "verify.treasuryStatus",
        "verify.settlementValidation",
        "verify.escrowValidation",
        "verify.getReceipt",
    }
    assert all(name in verification_source for name in operation_names)
    assert all(name.replace(".", "_") in omegafinal for name in operation_names)

    requested_labels = {
        "Deployment Verification",
        "Publication Verification",
        "DNS / SSL Verification",
        "Site Health",
        "API Health",
        "Search Catalog Export",
        "Search Index Health",
        "Search Result Validator",
        "Fabric Workspace Health",
        "Pipeline Health",
        "Treasury Status Tool",
        "Settlement Validation",
        "Escrow Validation",
        "queryFleet",
        "getAgentStatus",
        "routeToAgent",
        "fabric-proxy-mcp",
        "runbook-executor",
        "EventBus",
        "Platform Replacement Validation",
        "Receipt / Audit / Correlation tracking tools",
    }
    combined = bob_source + runner
    assert all(label in combined for label in requested_labels)
    assert "missingOrUnknownIsSuccess: false" in (
        REPO / "config" / "fleet" / "hybrid-shared-contract.option3.yaml"
    ).read_text(encoding="utf-8")


def test_prime_engineering_agents_have_ten_role_specific_enhancements() -> None:
    expected = {
        "benjii-prime": [
            "Governed delegation envelopes",
            "Required verification-report matrix",
            "OmegaFinal acceptance orchestration",
            "Normalized MCP capability discovery",
            "Receipt and evidence lineage",
            "Responsive Teams decision cards",
            "Training and evaluation promotion gate",
            "Unified topology and control-plane snapshot",
            "Bounded delivery and recovery",
            "Machine-checkable readiness gate",
        ],
        "copilot-prime": [
            "Evidence-first engineering protocol",
            "Deterministic build provenance",
            "Source-to-runtime drift control",
            "Parallel worker task graph",
            "Verification-report consumption",
            "Deployment proposal safety",
            "Pull-request governance gate",
            "Responsive Teams engineering cards",
            "MCP discovery, authority, and failover",
            "Measurable definition of done",
        ],
        "bob-the-builder": [
            "Build-to-release verification quorum",
            "Inventory-driven publication matrix",
            "Strict DNS and TLS evidence",
            "Immutable SBOM and provenance bundle",
            "Rollback assurance evidence",
            "Capacity and readiness admission gate",
            "Full platform-replacement acceptance",
            "Deterministic M365 package generation",
            "Responsive Teams card conformance",
            "Fail-closed runbook proposal envelope",
        ],
        "bryan-fury": [
            "Architecture decision evidence",
            "Zero-downtime rollout proposals",
            "GPU and capacity engineering",
            "Resilience rehearsal architecture",
            "Multi-region continuity proof",
            "Performance and efficiency budgets",
            "Supply-chain and artifact integrity",
            "Financial-platform boundary",
            "Correlated incident command",
            "Responsive operational acceptance cards",
        ],
    }
    required_role_controls = {
        "benjii-prime": ["56 agents", "all six V777 control planes", "NOT READY"],
        "copilot-prime": [
            "immutable digest",
            "overlapping write scopes",
            "Given/When/Then",
        ],
        "bob-the-builder": [
            "TLS 1.3+",
            "byte-identical package SHA-256",
            "executed:false",
        ],
        "bryan-fury": ["RTO/RPO", "p50/p95/p99", "within 10 minutes"],
    }
    m365_summary_controls = {
        "benjii-prime": [
            "governed delegation envelopes",
            "machine-checkable readiness gate",
        ],
        "copilot-prime": [
            "evidence-first engineering",
            "measurable definition of done",
        ],
        "bob-the-builder": [
            "build-to-release verification quorum",
            "approval-required runbook proposal envelopes",
        ],
        "bryan-fury": [
            "architecture decision evidence",
            "responsive operational acceptance cards",
        ],
    }

    for slug, titles in expected.items():
        source = (AGENT_ROOT / f"{slug}.agent.md").read_text(encoding="utf-8")
        section = source.split("## Top 10 Enhancements (v777)", 1)[1].split("\n## ", 1)[
            0
        ]
        headings = re.findall(r"^### ([0-9]+)[.] (.+)$", section, re.MULTILINE)
        declarative = load_json(
            MANIFEST_ROOT / slug / "declarative-agent-manifest.json"
        )
        instructions = declarative["instructions"]

        assert [int(number) for number, _title in headings] == list(range(1, 11))
        assert [title for _number, title in headings] == titles
        assert "CONFIRM RUNBOOK EXECUTION" in source
        assert "PNR" in section
        assert all(control in section for control in required_role_controls[slug])
        assert instructions.count("Top 10 enhancements (v777):") == 1
        assert all(control in instructions for control in m365_summary_controls[slug])
        assert len(instructions) <= 8000


def test_generated_csharp_registry_has_all_agents() -> None:
    source = (
        REPO / "KoreNet.API" / "Services" / "Fleet" / "FleetRegistry.cs"
    ).read_text(encoding="utf-8")
    entries = re.findall(r'^\s*new\("[0-9a-f-]+", "([a-z0-9-]+)"', source, re.MULTILINE)
    registry = load_yaml(REGISTRY)
    expected_slugs = {agent["slug"] for agent in production_agents()} | {
        agent["slug"] for agent in registry.get("serviceAgents", [])
    }
    assert set(entries) == expected_slugs


def test_liveness_registry_contains_service_agents_without_teams_conflation() -> None:
    liveness = load_json(REPO / "KoreNet.API" / "fleet-liveness-registry.json")
    teams = load_json(REPO / "MSTeamsNotification.Module" / "fleet-registry.json")
    liveness_by_folder = {agent["folder"]: agent for agent in liveness["agents"]}

    assert liveness["agentCount"] == 58
    assert teams["agentCount"] == 56
    assert {"omegaprime", "kalef"} <= set(liveness_by_folder)
    assert "omegaprime" not in {agent["folder"] for agent in teams["agents"]}
    assert "kalef" not in {agent["folder"] for agent in teams["agents"]}
    assert liveness_by_folder["omegaprime"]["lickHmacKeyRef"] == "agents/omegaprime/lick-hmac-key"
    assert liveness_by_folder["kalef"]["lickHmacKeyRef"] == "agents/kalef/lick-hmac-key"

    json_loader = (
        REPO / "KoreNet.API" / "Services" / "Fleet" / "JsonFleetRegistry.cs"
    ).read_text(encoding="utf-8")
    liveness_candidate = json_loader.index('Path.Combine(AppContext.BaseDirectory, "fleet-liveness-registry.json")')
    teams_candidate = json_loader.index('Path.Combine(AppContext.BaseDirectory, "fleet-registry.json")')
    assert liveness_candidate < teams_candidate

    program = (REPO / "KoreNet.API" / "Program.cs").read_text(encoding="utf-8")
    assert "string.Equals(a.ShortName, signerId, StringComparison.OrdinalIgnoreCase)" in program
    assert 'fleet-{agent.ShortName}-lick-hmac-key' in program


def test_conversational_runtime_does_not_use_retired_assistants_api() -> None:
    module = REPO / "MSTeamsNotification.Module"
    offenders = [
        str(path.relative_to(REPO))
        for path in module.rglob("*.cs")
        if "/bin/" not in path.as_posix()
        and "/obj/" not in path.as_posix()
        and "/openai/threads" in path.read_text(encoding="utf-8", errors="ignore")
    ]
    assert (
        not offenders
    ), f"Assistants API (retired, HTTP 410) still called from: {offenders}"
