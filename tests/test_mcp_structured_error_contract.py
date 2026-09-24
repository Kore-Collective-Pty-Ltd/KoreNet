from __future__ import annotations

import re
from pathlib import Path

import pytest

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
    assert EXPECTED_SERVERS <= set(
        servers
    ), f"Required MCP servers disappeared: {sorted(EXPECTED_SERVERS - set(servers))}"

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
        handler_text = index_text
        if "import { startWorkIqServer } from './graphCore.js'" in index_text:
            assert "void startWorkIqServer({" in index_text
            runtime_text = (directory / "src" / "graphCore.ts").read_text(
                encoding="utf-8"
            )
            assert "export async function startWorkIqServer(" in runtime_text
            assert "registerTools(registerTool, ctx)" in runtime_text
            handler_text += runtime_text
        assert (
            "createToolFailureResult" in handler_text
        ), f"{name} does not use structured failures"
        assert (
            handler_text.count("createToolFailureResult") >= 2
        ), f"{name} imports but does not call createToolFailureResult"
        opaque_terminal_throws = re.findall(
            r"throw\s+new\s+Error\([\s\S]{0,300}?correlationId=\$\{(?:correlationId|corrId)\}",
            handler_text,
        )
        assert (
            not opaque_terminal_throws
        ), f"{name} still has opaque correlation-tagged throws"


@pytest.fixture
def contract_tree(tmp_path, monkeypatch):
    helper_text = (
        TOOLS_ROOT / "mcp-control-plane-server/src/toolFailureResult.ts"
    ).read_text(encoding="utf-8")
    direct_handler = (
        "import { createToolFailureResult } from './toolFailureResult.js';\n"
        "const result = createToolFailureResult('probe', 'test', {}, new Error('test'));\n"
    )

    def add_server(name):
        source = tmp_path / name / "src"
        source.mkdir(parents=True)
        (source / "toolFailureResult.ts").write_text(helper_text, encoding="utf-8")
        (source / "index.ts").write_text(direct_handler, encoding="utf-8")
        return source

    monkeypatch.setitem(globals(), "TOOLS_ROOT", tmp_path)
    monkeypatch.setitem(globals(), "EXPECTED_SERVERS", {"mcp-required-server"})
    add_server("mcp-required-server")
    return add_server


def test_additional_servers_are_checked_not_exempted(contract_tree):
    added = contract_tree("mcp-new-server")
    test_every_typescript_mcp_server_uses_structured_tool_failures()
    (added / "toolFailureResult.ts").unlink()
    with pytest.raises(AssertionError, match="mcp-new-server lacks toolFailureResult"):
        test_every_typescript_mcp_server_uses_structured_tool_failures()


def test_required_server_inventory_cannot_shrink(contract_tree):
    (TOOLS_ROOT / "mcp-required-server/src/index.ts").unlink()
    with pytest.raises(AssertionError, match="Required MCP servers disappeared"):
        test_every_typescript_mcp_server_uses_structured_tool_failures()


def test_delegated_runtime_must_handle_structured_errors(contract_tree):
    added = contract_tree("mcp-delegated-server")
    handler = (added / "index.ts").read_text(encoding="utf-8")
    (added / "index.ts").write_text(
        "import { startWorkIqServer } from './graphCore.js';\n"
        "void startWorkIqServer({});\n",
        encoding="utf-8",
    )
    runtime = "export async function startWorkIqServer() { registerTools(registerTool, ctx); }\n"
    (added / "graphCore.ts").write_text(handler + runtime, encoding="utf-8")
    test_every_typescript_mcp_server_uses_structured_tool_failures()
    (added / "graphCore.ts").write_text(runtime, encoding="utf-8")
    with pytest.raises(
        AssertionError, match="mcp-delegated-server does not use structured failures"
    ):
        test_every_typescript_mcp_server_uses_structured_tool_failures()
