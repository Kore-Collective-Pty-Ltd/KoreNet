import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MCP_URL = "https://mcp-bank.korenet.cloud/mcp"
M365_SERVER_LIST = "korenet, eventbus, graph, runbook, payments, bank, settlement"
# Tools/mcp-mtls-proxy/proxy.js: http://127.0.0.1:8787/<host>/<path> forwards to
# https://<host>.korenet.cloud/<path> with the client certificate attached.
MTLS_PROXY_ROUTE = re.compile(
    r"^http://127\.0\.0\.1:8787/(?P<host>[a-z0-9-]+)/(?P<path>.*)$"
)


def _upstream_url(url: str) -> str:
    route = MTLS_PROXY_ROUTE.match(url)
    if route is None:
        return url
    return f"https://{route.group('host')}.korenet.cloud/{route.group('path')}"


def test_bank_mcp_hub_and_api_router_registrations_match() -> None:
    hub = json.loads((REPO_ROOT / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
    hub_entry = hub["servers"]["bank-mcp"]
    assert set(hub_entry) == {"type", "url"}
    assert hub_entry["type"] == "http"
    assert _upstream_url(hub_entry["url"]) == MCP_URL

    registry = (
        REPO_ROOT
        / "KoreNet.API"
        / "Services"
        / "Gateway"
        / "SovereignEndpointRegistry.cs"
    ).read_text(encoding="utf-8")
    bank_entry = re.search(
        r'new\(\) \{ Key = "bank",(?P<body>.*?)\},',
        registry,
        flags=re.DOTALL,
    )

    assert bank_entry is not None
    body = bank_entry.group("body")
    assert "Kind = SovereignSurfaceKind.Mcp" in body
    assert 'BaseUrlEnvVar = "MCP_BANK_URL"' in body
    assert f'DefaultBaseUrl = "{MCP_URL}"' in body
    assert "read-only" in body.lower()

    runtime_hub = json.loads(
        (REPO_ROOT / "config" / "fleet" / "mcp-hub.json").read_text(encoding="utf-8")
    )
    runtime_entry = next(
        server for server in runtime_hub["servers"] if server["key"] == "bank"
    )
    assert runtime_entry["kind"] == "Mcp"
    assert runtime_entry["baseUrlEnvVar"] == "MCP_BANK_URL"
    assert runtime_entry["defaultBaseUrl"] == MCP_URL
    assert runtime_entry["tier"] == "Read"
    assert runtime_entry["deployed"] is True

    openapi = json.loads(
        (
            REPO_ROOT
            / "MSTeamsNotification.Module"
            / "TeamsAgentManifests"
            / "korenet-tools-openapi.json"
        ).read_text(encoding="utf-8")
    )
    assert M365_SERVER_LIST in openapi["paths"]["/api/v1/mcp"]["get"]["description"]

    plugin = json.loads(
        (
            REPO_ROOT
            / "MSTeamsNotification.Module"
            / "TeamsAgentManifests"
            / "korenet-tools-plugin.json"
        ).read_text(encoding="utf-8")
    )
    list_tool = next(
        function
        for function in plugin["functions"]
        if function["name"] == "listMcpServers"
    )
    assert M365_SERVER_LIST in list_tool["description"]


def test_bank_mcp_is_real_read_only_and_kubernetes_owned() -> None:
    tools = json.loads(
        (REPO_ROOT / "Tools" / "mcp-bank-server" / "src" / "tools.json").read_text(
            encoding="utf-8"
        )
    )
    assert len(tools["tools"]) == 10
    assert tools["errorTopic"] == "korenet-infrastructure-errors"
    assert tools["category"] == "infra"
    assert all(tool["name"].startswith("bank_") for tool in tools["tools"])
    assert all(
        tool["path"].startswith("/api/bank-dashboard/") for tool in tools["tools"]
    )

    deployment = (REPO_ROOT / "deploy" / "k8s" / "mcp-readonly-fleet.yaml").read_text(
        encoding="utf-8"
    )
    bank_section = deployment.split("# ---- bank ----", 1)[1].split(
        "# ---- blockchainmonitor ----", 1
    )[0]
    assert "name: mcp-bank" in bank_section
    assert "replicas: 2" in bank_section
    assert "serviceAccountName: mcp-readonly-sa" in bank_section
    assert "readOnlyRootFilesystem: true" in bank_section
    assert "livenessProbe:" in bank_section
    assert "readinessProbe:" in bank_section
    assert "host: mcp-bank.korenet.cloud" in bank_section

    watchdog = json.loads(
        (REPO_ROOT / "infra" / "mcp-watchdog" / "mcp-servers.json").read_text(
            encoding="utf-8"
        )
    )
    assert (
        "Lists ONLY the MCP servers that run as local processes"
        in watchdog["description"]
    )
    assert all(
        server["name"] not in {"bank-mcp", "mcp-bank"} for server in watchdog["servers"]
    )
