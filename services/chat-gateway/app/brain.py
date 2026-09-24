"""Brain Fabric client — the ONE persistence + presence plane for every agent.

Unifies what used to be split across three stores (benjii-prime's file snapshot,
the static VectorMesh table in ``korenet_fabric``, and an empty ``korenet_brain``)
by writing every agent turn to the Knowledge Memory Fabric (``mcp-memory``) and
every agent activity to the Presence Mesh (``mcp-presence``). Both servers share
``korenet_brain`` with the knowledge-graph, intent, coordinator and dream servers,
so a memory written here is visible to every brain-layer tool, across sessions,
replicas and clients (web SPA, Windows app, Teams, VS Code).

Transport: MCP streamable-HTTP, stateless (the servers set
``sessionIdGenerator: undefined``), so each ``tools/call`` is one POST. Responses
may be JSON or a single SSE frame — both are handled. Auth: the same fleet JWT +
LICK envelope the VectorMesh client uses.

Fail-open, never silent: every call returns an explicit ``{"ok": bool, ...}`` and
failures are logged at WARNING so a persistence gap is always visible.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import httpx

from .config import Settings
from .lick import fleet_headers
from .logging_utils import get_correlation_id, get_logger, log

_LOG = get_logger("brain")

MEMORY_TYPES = ("episodic", "semantic", "procedural", "economic", "collective")
PRESENCE_STATES = ("online", "away", "busy", "offline")
CONSCIOUSNESS = ("aware", "focused", "reflective", "dormant")
# The canonical fleet every primary agent brain belongs to (Sovereign Cloud apex).
SOVEREIGN_FLEET = "korenet-sovereign-fleet"


def twin_presence_id(agent_id: str, twin: str) -> str:
    """Presence identity of a digital twin: distinct row, but prefixed by its primary."""
    return f"{agent_id}::twin::{twin}"[:128]


def _is_uuid(value: str | None) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def _corr(cid: str | None) -> str:
    """The brain servers validate correlationId as a UUID; coerce anything else."""
    cid = cid or get_correlation_id()
    return cid if _is_uuid(cid) else str(uuid.uuid5(uuid.NAMESPACE_URL, cid))


_SNAKE_TO_CAMEL = {
    "agent_id": "agentId",
    "memory_type": "memoryType",
    "last_beat_at": "lastBeatAt",
    "seconds_since_beat": "secondsSinceBeat",
    "attention_target": "attentionTarget",
    "created_at": "createdAt",
    "updated_at": "updatedAt",
    "access_count": "accessCount",
    "reinforcement_count": "reinforcementCount",
    "source_correlation_id": "sourceCorrelationId",
    "causation_id": "causationId",
    "parent_id": "parentId",
}


def normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    """The brain servers return Postgres snake_case column names; expose both
    spellings so callers written against the tool schema (camelCase) work."""
    out = dict(row)
    for snake, camel in _SNAKE_TO_CAMEL.items():
        if snake in out and camel not in out:
            out[camel] = out[snake]
    return out


def parse_mcp_response(status: int, content_type: str, text: str) -> dict[str, Any]:
    """Unwrap a streamable-HTTP MCP ``tools/call`` response into ``{"ok", "data"|"error"}``."""
    if status >= 400:
        return {"ok": False, "error": f"http {status}", "detail": text[:300]}
    body = text
    if "text/event-stream" in content_type:
        # Take the last ``data:`` frame — the SDK emits exactly one for a call.
        frames = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
        if not frames:
            return {"ok": False, "error": "empty SSE response"}
        body = frames[-1]
    try:
        rpc = json.loads(body)
    except ValueError:
        return {"ok": False, "error": "non-JSON response", "detail": body[:300]}
    if not isinstance(rpc, dict):
        return {"ok": False, "error": "unexpected response shape"}
    if "error" in rpc:
        err = (
            rpc["error"]
            if isinstance(rpc["error"], dict)
            else {"message": str(rpc["error"])}
        )
        return {
            "ok": False,
            "error": err.get("message", "rpc error"),
            "code": err.get("code"),
        }
    result = rpc.get("result") or {}
    if result.get("isError"):
        msg = next(
            (
                c.get("text")
                for c in result.get("content", [])
                if c.get("type") == "text"
            ),
            "tool error",
        )
        return {"ok": False, "error": str(msg)[:300]}
    text_part = next(
        (c.get("text") for c in result.get("content", []) if c.get("type") == "text"),
        None,
    )
    data: Any = None
    if text_part is not None:
        try:
            data = json.loads(text_part)
        except ValueError:
            data = text_part
    return {"ok": True, "data": data}


class BrainFabric:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    @property
    def enabled(self) -> bool:
        return not self._s.brain_disabled

    # ------------------------------------------------------------------ core
    def _rpc_headers(self, body: str, session_id: str | None) -> dict[str, str]:
        headers = fleet_headers(self._s, "POST", "/mcp", body)
        headers.update(
            {
                "content-type": "application/json",
                "accept": "application/json, text/event-stream",
            }
        )
        if session_id:
            headers["mcp-session-id"] = session_id
        return headers

    async def _post(
        self,
        c: httpx.AsyncClient,
        url: str,
        rpc: dict[str, Any],
        session_id: str | None,
        timeout: float,
    ) -> tuple[httpx.Response, dict[str, Any]]:
        body = json.dumps(rpc, separators=(",", ":"))
        resp = await c.post(
            url,
            headers=self._rpc_headers(body, session_id),
            content=body,
            timeout=timeout,
        )
        if resp.status_code == 202 and not resp.content:
            return resp, {"ok": True, "data": None}
        return resp, parse_mcp_response(
            resp.status_code, resp.headers.get("content-type", ""), resp.text
        )

    async def call(
        self,
        client: httpx.AsyncClient | None,
        url: str,
        tool: str,
        arguments: dict[str, Any],
        *,
        timeout: float = 10.0,
    ) -> dict[str, Any]:
        """One MCP ``tools/call`` with the full streamable-HTTP handshake.

        The deployed brain servers keep sessions in memory and run 2 replicas, so
        ``initialize`` and the call MUST hit the same pod. kube-proxy balances per
        TCP connection, so a dedicated single-connection client pins the whole
        exchange to one pod (a shared pool would split it). Stateless servers
        (no session id returned) work the same way. The session is DELETEd after
        the call so the server's session map does not leak.
        """
        if not self.enabled:
            return {"ok": False, "disabled": True}
        own = client is None or self._s.brain_pin_connection
        c = (
            httpx.AsyncClient(
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
                timeout=timeout,
            )
            if own
            else client
        )
        session_id: str | None = None
        try:
            init = {
                "jsonrpc": "2.0",
                "id": uuid.uuid4().hex,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "chat-gateway", "version": "brain-fabric"},
                },
            }
            resp, out = await self._post(c, url, init, None, timeout)
            if not out.get("ok"):
                log(
                    _LOG,
                    logging.WARNING,
                    "brain initialize failed (fail-open)",
                    tool=tool,
                    url=url,
                    error=out.get("error"),
                )
                return out
            session_id = resp.headers.get("mcp-session-id")
            if session_id:
                await self._post(
                    c,
                    url,
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    session_id,
                    timeout,
                )
            rpc = {
                "jsonrpc": "2.0",
                "id": uuid.uuid4().hex,
                "method": "tools/call",
                "params": {"name": tool, "arguments": arguments},
            }
            _, out = await self._post(c, url, rpc, session_id, timeout)
        except httpx.HTTPError as exc:
            out = {"ok": False, "error": str(exc)[:300]}
        finally:
            if session_id:
                try:
                    await c.delete(
                        url, headers={"mcp-session-id": session_id}, timeout=3.0
                    )
                except httpx.HTTPError:
                    pass
            if own:
                await c.aclose()
        if not out.get("ok"):
            log(
                _LOG,
                logging.WARNING,
                "brain call failed (fail-open)",
                tool=tool,
                url=url,
                error=out.get("error"),
            )
        return out

    # ---------------------------------------------------------------- memory
    async def remember(
        self,
        client: httpx.AsyncClient,
        *,
        agent_id: str,
        content: str,
        memory_type: str = "episodic",
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        confidence: float = 0.5,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        if not content.strip():
            return {"ok": False, "error": "empty content"}
        if memory_type not in MEMORY_TYPES:
            memory_type = "episodic"
        cid = _corr(correlation_id)
        args = {
            "agentId": agent_id[:128],
            "memoryType": memory_type,
            "content": content[: self._s.brain_content_max_chars],
            "confidence": max(0.0, min(1.0, confidence)),
            "tags": [str(t)[:128] for t in (tags or []) if t][:64],
            "metadata": {**(metadata or {}), "source": "chat-gateway"},
            "sourceCorrelationId": cid,
            "correlationId": cid,
        }
        out = await self.call(client, self._s.brain_memory_url, "memory_store", args)
        data = out.get("data") if out.get("ok") else None
        mem = (data or {}).get("memory") if isinstance(data, dict) else None
        if isinstance(mem, dict) and mem.get("id"):
            out["memoryId"] = str(mem["id"])
        elif isinstance(data, dict) and data.get("id"):
            out["memoryId"] = str(data["id"])
        return out

    async def recall(
        self,
        client: httpx.AsyncClient,
        *,
        agent_id: str | None,
        limit: int | None = None,
        correlation_id: str | None = None,
    ) -> list[dict[str, Any]]:
        args: dict[str, Any] = {
            "limit": limit or self._s.brain_recall_limit,
            "correlationId": _corr(correlation_id),
        }
        if agent_id:
            args["agentId"] = agent_id
        out = await self.call(client, self._s.brain_memory_url, "memory_recent", args)
        data = out.get("data") if out.get("ok") else None
        items = data.get("memories") if isinstance(data, dict) else data
        return [normalize_row(m) for m in (items or []) if isinstance(m, dict)]

    async def memory_stats(self, client: httpx.AsyncClient) -> dict[str, Any]:
        return await self.call(
            client,
            self._s.brain_memory_url,
            "memory_stats",
            {"correlationId": _corr(None)},
        )

    # -------------------------------------------------------------- presence
    async def heartbeat(
        self,
        client: httpx.AsyncClient,
        *,
        agent_id: str,
        state: str = "online",
        activity: str = "idle",
        consciousness: str = "aware",
        context: dict[str, Any] | None = None,
        mission: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {
            "agentId": agent_id[:128],
            "state": state if state in PRESENCE_STATES else "online",
            "activity": activity[:256],
            "consciousness": (
                consciousness if consciousness in CONSCIOUSNESS else "aware"
            ),
            "context": context or {},
            "correlationId": _corr(correlation_id),
        }
        if mission:
            args["mission"] = mission[:512]
        return await self.call(
            client, self._s.brain_presence_url, "presence_heartbeat", args, timeout=6.0
        )

    # -------------------------------------------------------------- synapses
    async def node(
        self,
        client: httpx.AsyncClient,
        *,
        kind: str,
        label: str,
        properties: dict[str, Any] | None = None,
        agent_id: str,
        correlation_id: str | None = None,
    ) -> str | None:
        out = await self.call(
            client,
            self._s.brain_kg_url,
            "kg_upsertNode",
            {
                "kind": kind[:128],
                "label": label[:512],
                "properties": properties or {},
                "agentId": agent_id[:128],
                "correlationId": _corr(correlation_id),
            },
            timeout=6.0,
        )
        data = out.get("data") if out.get("ok") else None
        node = (data or {}).get("node") if isinstance(data, dict) else None
        return (
            str(node.get("node_id"))
            if isinstance(node, dict) and node.get("node_id")
            else None
        )

    async def relate(
        self,
        client: httpx.AsyncClient,
        *,
        from_node: str,
        to_node: str,
        rel_type: str,
        agent_id: str,
        weight: float = 1.0,
        properties: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> bool:
        out = await self.call(
            client,
            self._s.brain_kg_url,
            "kg_relate",
            {
                "fromNode": from_node,
                "toNode": to_node,
                "relType": rel_type[:128],
                "weight": weight,
                "properties": properties or {},
                "agentId": agent_id[:128],
                "correlationId": _corr(correlation_id),
            },
            timeout=6.0,
        )
        return bool(out.get("ok"))

    async def synapse(
        self,
        client: httpx.AsyncClient,
        *,
        agent_id: str,
        session_id: str | None,
        memory_id: str | None,
        client_kind: str,
        model: str | None,
        twin: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """Create the graph edges that make a turn *findable across sessions* and
        roll every twin up into its primary brain:
          agent -[MEMBER_OF]-> sovereign fleet
          twin  -[TWIN_OF]-> agent            (when a twin instance spoke)
          actor -[SPOKE_IN]-> session, session -[PRODUCED]-> memory,
          agent -[REMEMBERS]-> memory (always the PRIMARY, so recall is unified),
          actor -[SERVED_VIA]-> client, actor -[USED_MODEL]-> model.
        Nodes are upserted on (kind,label) so repeated turns strengthen, not duplicate.
        """
        if not self.enabled:
            return {"ok": False, "disabled": True}
        cid = _corr(correlation_id)
        edges = 0
        agent_node = await self.node(
            client,
            kind="agent",
            label=agent_id,
            properties={"surface": "chat-gateway", "primary": True},
            agent_id=agent_id,
            correlation_id=cid,
        )
        if not agent_node:
            return {"ok": False, "error": "agent node not created"}
        fleet_node = await self.node(
            client,
            kind="fleet",
            label=SOVEREIGN_FLEET,
            properties={"apex": "sovereign-cloud"},
            agent_id=agent_id,
            correlation_id=cid,
        )
        if fleet_node and await self.relate(
            client,
            from_node=agent_node,
            to_node=fleet_node,
            rel_type="MEMBER_OF",
            agent_id=agent_id,
            correlation_id=cid,
        ):
            edges += 1
        actor_node = agent_node
        twin_node = None
        if twin:
            twin_node = await self.node(
                client,
                kind="twin",
                label=f"{agent_id}::{twin}",
                properties={"primary": agent_id, "instance": twin},
                agent_id=agent_id,
                correlation_id=cid,
            )
            if twin_node and await self.relate(
                client,
                from_node=twin_node,
                to_node=agent_node,
                rel_type="TWIN_OF",
                agent_id=agent_id,
                correlation_id=cid,
            ):
                edges += 1
                actor_node = twin_node
        client_node = await self.node(
            client,
            kind="client",
            label=client_kind,
            agent_id=agent_id,
            correlation_id=cid,
        )
        if client_node and await self.relate(
            client,
            from_node=actor_node,
            to_node=client_node,
            rel_type="SERVED_VIA",
            agent_id=agent_id,
            correlation_id=cid,
        ):
            edges += 1
        if model:
            model_node = await self.node(
                client, kind="model", label=model, agent_id=agent_id, correlation_id=cid
            )
            if model_node and await self.relate(
                client,
                from_node=actor_node,
                to_node=model_node,
                rel_type="USED_MODEL",
                agent_id=agent_id,
                correlation_id=cid,
            ):
                edges += 1
        session_node = None
        if session_id:
            session_node = await self.node(
                client,
                kind="session",
                label=session_id,
                properties={"lastAgent": agent_id, "lastTwin": twin},
                agent_id=agent_id,
                correlation_id=cid,
            )
            if session_node and await self.relate(
                client,
                from_node=actor_node,
                to_node=session_node,
                rel_type="SPOKE_IN",
                agent_id=agent_id,
                correlation_id=cid,
            ):
                edges += 1
        if memory_id:
            mem_node = await self.node(
                client,
                kind="memory",
                label=memory_id,
                properties={"agentId": agent_id, "twin": twin, "sessionId": session_id},
                agent_id=agent_id,
                correlation_id=cid,
            )
            if mem_node:
                if await self.relate(
                    client,
                    from_node=agent_node,
                    to_node=mem_node,
                    rel_type="REMEMBERS",
                    agent_id=agent_id,
                    correlation_id=cid,
                ):
                    edges += 1
                if twin_node and await self.relate(
                    client,
                    from_node=twin_node,
                    to_node=mem_node,
                    rel_type="EXPERIENCED",
                    agent_id=agent_id,
                    correlation_id=cid,
                ):
                    edges += 1
                if session_node and await self.relate(
                    client,
                    from_node=session_node,
                    to_node=mem_node,
                    rel_type="PRODUCED",
                    agent_id=agent_id,
                    correlation_id=cid,
                ):
                    edges += 1
        return {
            "ok": True,
            "agentNode": agent_node,
            "twinNode": twin_node,
            "sessionNode": session_node,
            "edges": edges,
        }

    async def kg_stats(self, client: httpx.AsyncClient) -> dict[str, Any]:
        return await self.call(
            client,
            self._s.brain_kg_url,
            "kg_stats",
            {"correlationId": _corr(None)},
            timeout=6.0,
        )

    async def snapshot(
        self, client: httpx.AsyncClient, *, only_active: bool = True, limit: int = 200
    ) -> dict[str, Any]:
        out = await self.call(
            client,
            self._s.brain_presence_url,
            "presence_snapshot",
            {"onlyActive": only_active, "limit": limit, "correlationId": _corr(None)},
            timeout=6.0,
        )
        if out.get("ok") and isinstance(out.get("data"), dict):
            snap = dict(out["data"])
            snap["agents"] = [
                normalize_row(a)
                for a in (snap.get("agents") or [])
                if isinstance(a, dict)
            ]
            return snap
        return {"agents": [], "agentCount": 0, "error": out.get("error")}

    # ------------------------------------------------------------- composite
    async def awareness_block(
        self, client: httpx.AsyncClient, *, agent_id: str, session_id: str | None
    ) -> str:
        """System-prompt block: who is present on the control plane + this agent's
        cross-session recall. Empty string when the fabric is unreachable."""
        if not self.enabled:
            return ""
        snap = await self.snapshot(client)
        recent = await self.recall(client, agent_id=agent_id)
        lines: list[str] = []
        agents = snap.get("agents") or []
        if agents:
            lines.append("--- FLEET PRESENCE (live, Presence Mesh) ---")
            mine = [
                a
                for a in agents
                if str(a.get("agentId", "")).startswith(f"{agent_id}::twin::")
            ]
            if mine:
                lines.append(
                    f"Your twins present: {', '.join(str(a['agentId']).split('::twin::', 1)[1] for a in mine)}"
                )
            for a in agents[: self._s.brain_presence_prompt_limit]:
                stale = " stale" if a.get("stale") else ""
                lines.append(
                    f"- {a.get('agentId')}: {a.get('state')} / {a.get('activity')}{stale}"
                )
            lines.append(f"({snap.get('agentCount', len(agents))} present)")
        if recent:
            lines.append(
                "--- CROSS-SESSION RECALL (Memory Fabric, newest first; includes your twins' experience) ---"
            )
            for m in recent[: self._s.brain_recall_limit]:
                md = m.get("metadata") or {}
                sid = md.get("sessionId")
                same = " [this session]" if sid and sid == session_id else ""
                via = f" [twin {md['twin']}]" if md.get("twin") else ""
                lines.append(
                    f"- [{m.get('memoryType')}]{via} {str(m.get('content', ''))[:400]}{same}"
                )
        return "\n".join(lines)

    async def status(self, client: httpx.AsyncClient) -> dict[str, Any]:
        if not self.enabled:
            return {
                "enabled": False,
                "memoryUrl": self._s.brain_memory_url,
                "presenceUrl": self._s.brain_presence_url,
            }
        stats = await self.memory_stats(client)
        snap = await self.snapshot(client, only_active=False)
        kg = await self.kg_stats(client)
        return {
            "enabled": True,
            "memoryUrl": self._s.brain_memory_url,
            "presenceUrl": self._s.brain_presence_url,
            "kgUrl": self._s.brain_kg_url,
            "memory": {
                "connected": bool(stats.get("ok")),
                **(
                    {"stats": stats.get("data")}
                    if stats.get("ok")
                    else {"error": stats.get("error")}
                ),
            },
            "presence": {
                "connected": "error" not in snap,
                "agentCount": snap.get("agentCount", 0),
                "byState": snap.get("byState", []),
            },
            "synapses": {
                "connected": bool(kg.get("ok")),
                **(
                    {"stats": kg.get("data")}
                    if kg.get("ok")
                    else {"error": kg.get("error")}
                ),
            },
        }
