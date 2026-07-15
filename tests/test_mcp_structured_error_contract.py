from __future__ import annotations

import re
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_ROOT = REPO_ROOT / "Tools"
EXPECTED_SERVERS = {
    "mcp-atomic-settlement-server",
    "mcp-control-plane-server",
    "mcp-devin-server",
    "mcp-escrow-smart-contracts-server",
    "mcp-eventbus-server",
    "mcp-fabric-proxy-server",
    "mcp-foundry-toolkit-server",
    "mcp-github-server",
    "mcp-graph-server",
    "mcp-korenet-server",
    "mcp-koreoracle-server",
    "mcp-payments-server",
    "mcp-postgres-server",
    "mcp-redis-server",
    "mcp-settlement-server",
    "mcp-ull-server",
}


def _server_directories() -> dict[str, Path]:
    return {
        path.name: path
        for path in TOOLS_ROOT.glob("mcp-*-server")
        if (path / "src" / "index.ts").is_file()
    }


def test_every_typescript_mcp_server_uses_structured_tool_failures():
    servers = _server_directories()
    assert set(servers) == EXPECTED_SERVERS

    for name, directory in sorted(servers.items()):
        helper = directory / "src" / "toolFailureResult.ts"
        assert helper.is_file(), f"{name} lacks toolFailureResult.ts"
        helper_text = helper.read_text(encoding="utf-8")
        for required in (
            "isError",
            "error:",
            "innerError:",
            "innerExceptionChain:",
            "serializeToolErrorChain",
        ):
            assert required in helper_text, f"{name} helper lacks {required}"

        index_text = (directory / "src" / "index.ts").read_text(encoding="utf-8")
        assert "createToolFailureResult" in index_text, f"{name} does not use structured failures"
        assert index_text.count("createToolFailureResult") >= 2, (
            f"{name} imports but does not call createToolFailureResult"
        )
        opaque_terminal_throws = re.findall(
            r"throw\s+new\s+Error\([\s\S]{0,300}?correlationId=\$\{(?:correlationId|corrId)\}",
            index_text,
        )
        assert not opaque_terminal_throws, f"{name} still has opaque correlation-tagged throws"