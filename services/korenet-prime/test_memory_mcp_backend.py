import json
import uuid

import memory


class Response:
    status = 200

    def __init__(self, body):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self._body


def tool_response(payload):
    return Response(json.dumps({
        "jsonrpc": "2.0",
        "id": "test",
        "result": {"content": [{"type": "text", "text": json.dumps(payload)}]},
    }).encode())


def test_canonical_backend_stores_durable_record(monkeypatch):
    calls = []

    def open_request(request, timeout):
        if isinstance(request, str):
            return Response(b"{}")
        envelope = json.loads(request.data)
        calls.append(envelope)
        return tool_response({"stored": True, "deterministicId": str(uuid.uuid4())})

    monkeypatch.setattr(memory.urllib.request, "urlopen", open_request)
    backend = memory._MemoryMcpBackend("http://memory/mcp", 1)
    backend.put("org", "policy", {"enabled": True}, {
        "agentId": "agent-a",
        "tenantId": "tenant-a",
        "classification": "internal",
        "correlationId": str(uuid.uuid4()),
    }, None, None)

    arguments = calls[0]["params"]["arguments"]
    assert calls[0]["params"]["name"] == "memory_store"
    assert arguments["metadata"]["scope"] == "org"
    assert arguments["metadata"]["key"] == "policy"
    assert arguments["metadata"]["tenantId"] == "tenant-a"
    assert arguments["agentId"] == "agent-a"
    assert arguments["correlationId"]


def test_durable_mode_requires_canonical_metadata(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    monkeypatch.setenv("MEMORY_MCP_URL", "http://memory/mcp")
    monkeypatch.setattr(memory.urllib.request, "urlopen", lambda *_args, **_kwargs: Response(b"{}"))
    fabric = memory.MemoryFabric()

    try:
        fabric.put("agent", "key", "value", None, {"correlationId": str(uuid.uuid4())})
    except ValueError as exc:
        assert "agentId" in str(exc)
        assert "tenantId" in str(exc)
        assert "classification" in str(exc)
    else:
        raise AssertionError("durable metadata validation did not fail closed")