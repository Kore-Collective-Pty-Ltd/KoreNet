"""Brain Fabric: MCP client parsing, per-turn persistence, and the no-split-brain guard."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

_APP_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _APP_ROOT.parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.brain import BrainFabric, parse_mcp_response  # noqa: E402
from app.config import Settings  # noqa: E402

BRAIN_SERVERS = (
    "memory",
    "presence",
    "knowledge-graph",
    "intent",
    "coordinator",
    "dream",
    "genesis",
    "economic-brain",
    "simulation",
)


def _settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("BRAIN_MEMORY_MCP_URL", "http://memory.test/mcp")
    monkeypatch.setenv("BRAIN_PRESENCE_MCP_URL", "http://presence.test/mcp")
    monkeypatch.setenv("BRAIN_KG_MCP_URL", "http://kg.test/mcp")
    monkeypatch.setenv("BRAIN_PIN_CONNECTION", "false")
    monkeypatch.delenv("BRAIN_DISABLED", raising=False)
    return Settings()


# --------------------------------------------------------------------------
# response parsing (JSON and SSE frames, tool errors, rpc errors)
# --------------------------------------------------------------------------
def _rpc(result: dict) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": "1", "result": result})


def test_parse_json_result_unwraps_tool_text():
    out = parse_mcp_response(
        200,
        "application/json",
        _rpc(
            {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps({"stored": True, "memory": {"id": "m-1"}}),
                    }
                ]
            }
        ),
    )
    assert out == {"ok": True, "data": {"stored": True, "memory": {"id": "m-1"}}}


def test_parse_sse_frame_takes_last_data_line():
    body = (
        "event: message\ndata: "
        + _rpc({"content": [{"type": "text", "text": '{"agentCount": 3}'}]})
        + "\n\n"
    )
    out = parse_mcp_response(200, "text/event-stream", body)
    assert out["ok"] and out["data"] == {"agentCount": 3}


def test_parse_tool_error_is_not_ok():
    out = parse_mcp_response(
        200,
        "application/json",
        _rpc(
            {
                "isError": True,
                "content": [
                    {"type": "text", "text": "presence_heartbeat failed: boom"}
                ],
            }
        ),
    )
    assert out["ok"] is False and "boom" in out["error"]


def test_parse_http_error_and_rpc_error():
    assert parse_mcp_response(503, "text/plain", "down")["ok"] is False
    rpc_err = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": "1",
            "error": {"code": -32601, "message": "unknown tool"},
        }
    )
    out = parse_mcp_response(200, "application/json", rpc_err)
    assert out == {"ok": False, "error": "unknown tool", "code": -32601}


# --------------------------------------------------------------------------
# a fake brain: three MCP servers behind one MockTransport
# --------------------------------------------------------------------------
class FakeBrain:
    """Three stateful streamable-HTTP MCP servers behind one MockTransport:
    initialize issues a session id, calls without it are 400, DELETE ends it."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.memories: list[dict] = []
        self.presence: dict[str, dict] = {}
        self.nodes: dict[tuple[str, str], str] = {}
        self.edges: set[tuple[str, str, str]] = set()
        self.sessions: set[str] = set()
        self.deleted: int = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            self.sessions.discard(request.headers.get("mcp-session-id", ""))
            self.deleted += 1
            return httpx.Response(200)
        rpc = json.loads(request.content)
        assert "text/event-stream" in request.headers["accept"]
        if rpc["method"] == "initialize":
            sid = f"sess-{len(self.sessions) + self.deleted + 1}"
            self.sessions.add(sid)
            return httpx.Response(
                200,
                headers={"mcp-session-id": sid},
                json={
                    "jsonrpc": "2.0",
                    "id": rpc["id"],
                    "result": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "serverInfo": {"name": request.url.host},
                    },
                },
            )
        sid = request.headers.get("mcp-session-id")
        if not sid:
            return httpx.Response(
                400,
                json={
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32000,
                        "message": "Bad Request: Mcp-Session-Id header is required",
                    },
                    "id": None,
                },
            )
        if sid not in self.sessions:
            return httpx.Response(
                404,
                json={
                    "jsonrpc": "2.0",
                    "error": {"code": -32001, "message": "Session not found"},
                    "id": None,
                },
            )
        if rpc["method"] == "notifications/initialized":
            return httpx.Response(202)
        name, args = rpc["params"]["name"], rpc["params"]["arguments"]
        self.calls.append((request.url.host, name, args))
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": rpc["id"],
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(self.dispatch(name, args))}
                    ]
                },
            },
        )

    def dispatch(self, name: str, a: dict) -> dict:
        if name == "memory_store":
            assert a["memoryType"] in (
                "episodic",
                "semantic",
                "procedural",
                "economic",
                "collective",
            )
            mid = f"mem-{len(self.memories) + 1}"
            self.memories.append({"id": mid, **a})
            return {
                "stored": True,
                "memory": {
                    "id": mid,
                    "agentId": a["agentId"],
                    "memoryType": a["memoryType"],
                    "content": a["content"],
                    "metadata": a["metadata"],
                },
            }
        if name == "memory_recent":
            items = [
                m
                for m in self.memories
                if not a.get("agentId") or m["agentId"] == a["agentId"]
            ]
            # live rows are Postgres snake_case (agent_id, memory_type, ...)
            rows = [
                {
                    "id": m["id"],
                    "agent_id": m["agentId"],
                    "memory_type": m["memoryType"],
                    "content": m["content"],
                    "metadata": m["metadata"],
                    "tags": m.get("tags", []),
                }
                for m in reversed(items)
            ]
            return {"memories": rows[: a.get("limit", 50)], "count": len(items)}
        if name == "memory_stats":
            return {"total": len(self.memories)}
        if name == "presence_heartbeat":
            self.presence[a["agentId"]] = a
            return {"agentId": a["agentId"], "state": a["state"]}
        if name == "presence_snapshot":
            agents = [
                {
                    "agent_id": k,
                    "state": v["state"],
                    "activity": v["activity"],
                    "stale": False,
                    "seconds_since_beat": 1,
                }
                for k, v in self.presence.items()
            ]
            return {"agents": agents, "agentCount": len(agents), "byState": []}
        if name == "kg_upsertNode":
            key = (a["kind"], a["label"])
            self.nodes.setdefault(
                key, f"00000000-0000-4000-8000-{len(self.nodes) + 1:012d}"
            )
            return {
                "node": {
                    "node_id": self.nodes[key],
                    "kind": a["kind"],
                    "label": a["label"],
                }
            }
        if name == "kg_relate":
            self.edges.add((a["fromNode"], a["toNode"], a["relType"]))
            return {"edge": {"rel_type": a["relType"]}}
        if name == "kg_stats":
            return {"nodes": len(self.nodes), "edges": len(self.edges)}
        raise AssertionError(f"unexpected tool {name}")


def _client(fake: FakeBrain) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(fake.handler))


def test_turn_persists_memory_presence_and_synapses(monkeypatch: pytest.MonkeyPatch):
    fake = FakeBrain()
    brain = BrainFabric(_settings(monkeypatch))

    async def run() -> dict:
        async with _client(fake) as c:
            await brain.heartbeat(
                c,
                agent_id="korenet-fleet",
                activity="chat",
                context={"sessionId": "s-1"},
                correlation_id="not-a-uuid",
            )
            stored = await brain.remember(
                c,
                agent_id="korenet-fleet",
                content="User: hi\nFleet: pong",
                metadata={"sessionId": "s-1"},
                correlation_id="not-a-uuid",
            )
            syn = await brain.synapse(
                c,
                agent_id="korenet-fleet",
                session_id="s-1",
                memory_id=stored["memoryId"],
                client_kind="web",
                model="claude-fable-5-1",
            )
            block = await brain.awareness_block(
                c, agent_id="korenet-fleet", session_id="s-2"
            )
            return {"stored": stored, "syn": syn, "block": block}

    out = asyncio.run(run())
    assert out["stored"]["ok"] and out["stored"]["memoryId"] == "mem-1"
    # correlationId was coerced to a UUID for the server's zod schema
    assert all(len(a.get("correlationId", "")) == 36 for _, _, a in fake.calls)
    # synapses: agent->fleet, agent->client, agent->model, agent->session, agent->memory, session->memory
    assert out["syn"]["edges"] == 6
    rels = {r for _, _, r in fake.edges}
    assert rels == {
        "MEMBER_OF",
        "SERVED_VIA",
        "USED_MODEL",
        "SPOKE_IN",
        "REMEMBERS",
        "PRODUCED",
    }
    assert ("agent", "korenet-fleet") in fake.nodes and ("session", "s-1") in fake.nodes
    assert ("fleet", "korenet-sovereign-fleet") in fake.nodes
    # the awareness block carries presence AND cross-session recall (different session)
    assert (
        "FLEET PRESENCE" in out["block"]
        and "korenet-fleet: online / chat" in out["block"]
    )
    assert "CROSS-SESSION RECALL" in out["block"] and "Fleet: pong" in out["block"]
    assert "[this session]" not in out["block"]
    hosts = {h for h, _, _ in fake.calls}
    assert hosts == {"memory.test", "presence.test", "kg.test"}
    # every call did the stateful handshake and released its session
    assert fake.sessions == set() and fake.deleted == len(fake.calls)


def test_twin_syncs_presence_experience_and_synapses_into_primary_brain(
    monkeypatch: pytest.MonkeyPatch,
):
    """A digital twin beats as its own presence row (prefixed by its primary),
    writes memory UNDER THE PRIMARY agentId, and is wired TWIN_OF -> primary and
    EXPERIENCED -> memory, so the primary's recall already contains the twin's
    experience and the primary's awareness block lists the twin as present."""
    from app.brain import twin_presence_id

    fake = FakeBrain()
    brain = BrainFabric(_settings(monkeypatch))

    async def run() -> dict:
        async with _client(fake) as c:
            await brain.heartbeat(
                c, agent_id="sovereign-cloud", activity="chat via twin za-1"
            )
            await brain.heartbeat(
                c,
                agent_id=twin_presence_id("sovereign-cloud", "za-1"),
                activity="chat",
                context={"primary": "sovereign-cloud"},
            )
            stored = await brain.remember(
                c,
                agent_id="sovereign-cloud",
                content="User: fx?\nSovereign Cloud: ZAR/USD ok",
                tags=["chat-exchange", "za-1"],
                metadata={"sessionId": "s-9", "twin": "za-1"},
            )
            syn = await brain.synapse(
                c,
                agent_id="sovereign-cloud",
                session_id="s-9",
                memory_id=stored["memoryId"],
                client_kind="teams",
                model="gpt-6-astra",
                twin="za-1",
            )
            block = await brain.awareness_block(
                c, agent_id="sovereign-cloud", session_id="s-1"
            )
            return {"syn": syn, "block": block}

    out = asyncio.run(run())
    assert twin_presence_id("sovereign-cloud", "za-1") == "sovereign-cloud::twin::za-1"
    assert {"sovereign-cloud", "sovereign-cloud::twin::za-1"} <= set(fake.presence)
    # memory lives under the PRIMARY; the twin is a facet
    assert (
        fake.memories[0]["agentId"] == "sovereign-cloud"
        and fake.memories[0]["metadata"]["twin"] == "za-1"
    )
    # MEMBER_OF, TWIN_OF, SERVED_VIA, USED_MODEL, SPOKE_IN, REMEMBERS, EXPERIENCED, PRODUCED
    assert out["syn"]["edges"] == 8 and out["syn"]["twinNode"]
    rels = {r for _, _, r in fake.edges}
    assert {"TWIN_OF", "EXPERIENCED", "MEMBER_OF", "REMEMBERS"} <= rels
    twin_node = fake.nodes[("twin", "sovereign-cloud::za-1")]
    agent_node = fake.nodes[("agent", "sovereign-cloud")]
    assert (twin_node, agent_node, "TWIN_OF") in fake.edges
    # the primary's awareness sees the twin present and its experience in recall
    assert "Your twins present: za-1" in out["block"]
    assert "[twin za-1] User: fx?" in out["block"]


def test_unreachable_fabric_is_fail_open_and_reported(monkeypatch: pytest.MonkeyPatch):
    brain = BrainFabric(_settings(monkeypatch))

    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(boom)) as c:
            stored = await brain.remember(c, agent_id="a", content="x")
            block = await brain.awareness_block(c, agent_id="a", session_id=None)
            status = await brain.status(c)
            return stored, block, status

    stored, block, status = asyncio.run(run())
    assert stored["ok"] is False and "refused" in stored["error"]
    assert block == ""
    assert (
        status["memory"]["connected"] is False
        and status["presence"]["connected"] is False
    )


def test_disabled_flag_short_circuits(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("BRAIN_DISABLED", "true")
    brain = BrainFabric(Settings())
    assert brain.enabled is False

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: pytest.fail("must not call"))
        ) as c:
            return await brain.remember(
                c, agent_id="a", content="x"
            ), await brain.awareness_block(c, agent_id="a", session_id=None)

    stored, block = asyncio.run(run())
    assert stored == {"ok": False, "disabled": True} and block == ""


# --------------------------------------------------------------------------
# NO SPLIT BRAIN: the deployed catalog and the gateway manifest must both point
# every brain surface at the one korenet_brain plane in korenet-copilot.
# --------------------------------------------------------------------------
def test_hub_catalog_registers_every_brain_server_on_one_plane():
    hub = json.loads(
        (_REPO_ROOT / "config" / "fleet" / "mcp-hub.json").read_text(encoding="utf-8")
    )
    servers = {s["key"]: s for s in hub["servers"]}
    missing = [k for k in BRAIN_SERVERS if k not in servers]
    assert not missing, f"brain servers missing from deployed hub catalog: {missing}"
    for key in BRAIN_SERVERS:
        s = servers[key]
        assert s["deployed"] is True, key
        assert (
            s["defaultBaseUrl"]
            == f"http://mcp-{key}.korenet-copilot.svc.cluster.local:8080/mcp"
        ), key
        assert s["statusPath"] == "/readyz", key
        assert s["tier"] in ("Read", "WriteGated"), key
    # money-adjacent reasoning surfaces are read-only through the gateway
    assert servers["economic-brain"]["tier"] == "Read"
    assert servers["simulation"]["tier"] == "Read"


def test_gateway_manifest_binds_brain_plane_in_cluster():
    text = (_APP_ROOT / "k8s" / "deployment.yaml").read_text(encoding="utf-8")
    for env, svc in (
        ("BRAIN_MEMORY_MCP_URL", "mcp-memory"),
        ("BRAIN_PRESENCE_MCP_URL", "mcp-presence"),
        ("BRAIN_KG_MCP_URL", "mcp-knowledge-graph"),
    ):
        assert f"name: {env}" in text, env
        assert f"http://{svc}.korenet-copilot.svc.cluster.local:8080/mcp" in text, svc
    assert "name: BRAIN_PRESENCE_SYNC_SECONDS" in text


def test_settings_default_to_the_live_brain_plane(monkeypatch: pytest.MonkeyPatch):
    for k in (
        "BRAIN_MEMORY_MCP_URL",
        "BRAIN_PRESENCE_MCP_URL",
        "BRAIN_KG_MCP_URL",
        "BRAIN_DISABLED",
    ):
        monkeypatch.delenv(k, raising=False)
    s = Settings()
    assert s.brain_memory_url.endswith("mcp-memory.korenet.cloud/mcp")
    assert s.brain_presence_url.endswith("mcp-presence.korenet.cloud/mcp")
    assert s.brain_kg_url.endswith("mcp-knowledge-graph.korenet.cloud/mcp")
    assert s.brain_disabled is False and s.brain_presence_sync_seconds == 60
