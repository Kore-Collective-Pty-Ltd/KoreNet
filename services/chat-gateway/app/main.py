"""KoreNet Chat Gateway — FastAPI application.

Wires the agent registry, LLM (Opus 4.8 primary), VectorMesh memory, EventBus
monitor, cognitive services, tools management, connectors, and files into one
service that serves both the desktop (Electron) client and the web client at
``chat.korenet.cloud`` (the built SPA is served from ``CHAT_GATEWAY_WEB_DIST``).
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .agents import AgentRegistry
from .brain import BrainFabric, twin_presence_id
from .claim_provenance import enforce as enforce_claim_provenance
from .cognitive import CognitiveClient, CognitiveError
from .config import get_settings
from .connectors import ConnectorStore
from .entra_auth import EntraTokenValidator
from .eventbus import EventBusClient
from .files import FileStore
from .llm import ChatMessage, LlmClient, resolve_model_request
from .logging_utils import (
    configure_logging,
    get_correlation_id,
    get_logger,
    log,
    set_correlation_id,
)
from .memory import MemoryClient
from .sessions import SessionStore
from .status_board import build_status_board
from .tools import load_hub_catalog, scan_agents, update_agents

_LOG = get_logger("main")
settings = get_settings()
configure_logging()

app = FastAPI(title="KoreNet Chat Gateway", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins) or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- shared singletons ------------------------------------------------------
registry = AgentRegistry(settings)
llm = LlmClient(settings)
cognitive = CognitiveClient(settings)
memory = MemoryClient(settings)
brain = BrainFabric(settings)
eventbus = EventBusClient(settings)
connectors = ConnectorStore(settings)
files = FileStore(settings)
sessions = SessionStore(settings)
entra = EntraTokenValidator(settings)
_http: httpx.AsyncClient | None = None
_presence_task: asyncio.Task | None = None


def http() -> httpx.AsyncClient:
    assert _http is not None, "HTTP client not initialised"
    return _http


async def _presence_sync_once() -> dict:
    """Heartbeat the gateway itself and every hub MCP server whose /readyz (or
    statusPath) actually answers, so the Presence Mesh reflects real probes of
    the control plane rather than declared config. Fail-open per server."""
    catalog = load_hub_catalog(settings)
    cid = get_correlation_id()
    targets: list[tuple[dict, str]] = []
    await brain.heartbeat(
        http(),
        agent_id="chat-gateway",
        state="online",
        activity="serving",
        consciousness="aware",
        context={"agents": len(registry.list()), "env": settings.environment},
        mission="unified agent chat + brain fabric bridge",
        correlation_id=cid,
    )
    for s in catalog.get("servers", []):
        url = s.get("probeUrl")
        if not url or not s.get("deployed", True):
            continue
        targets.append((s, url))

    # Bounded concurrency: 120+ servers x 5s timeouts sequentially would outlast
    # the presence stale window (90s) and mark healthy rows stale between sweeps.
    sem = asyncio.Semaphore(16)

    async def one(s: dict, url: str) -> tuple[bool, bool]:
        async with sem:
            try:
                resp = await http().get(url, timeout=5.0)
                up = resp.status_code < 500
                status_code: int | None = resp.status_code
            except httpx.HTTPError:
                up, status_code = False, None
            res = await brain.heartbeat(
                http(),
                agent_id=f"mcp:{s['key']}",
                state="online" if up else "offline",
                activity="serving" if up else "unreachable",
                consciousness="aware" if up else "dormant",
                context={
                    "probeUrl": url,
                    "httpStatus": status_code,
                    "kind": s.get("kind"),
                    "tier": s.get("tier"),
                },
                correlation_id=cid,
            )
            return bool(res.get("ok")), up

    results = await asyncio.gather(*(one(s, u) for s, u in targets))
    beat = sum(1 for ok, _ in results if ok)
    down = sum(1 for _, up in results if not up)
    return {
        "heartbeats": beat,
        "unreachable": down,
        "servers": len(catalog.get("servers", [])),
    }


async def _presence_sync_loop() -> None:
    interval = max(15, settings.brain_presence_sync_seconds)
    while True:
        try:
            summary = await _presence_sync_once()
            log(_LOG, logging.INFO, "presence sync", **summary)
        except (
            Exception
        ) as exc:  # noqa: BLE001 - loop must survive; failure is logged, never silent
            log(_LOG, logging.WARNING, "presence sync failed", error=str(exc))
        await asyncio.sleep(interval)


@app.on_event("startup")
async def _startup() -> None:
    global _http, _presence_task
    _http = httpx.AsyncClient(follow_redirects=True)
    if brain.enabled and settings.brain_presence_sync_seconds > 0:
        _presence_task = asyncio.create_task(_presence_sync_loop())
    log(
        _LOG,
        logging.INFO,
        "chat-gateway started",
        agentCount=len(registry.list()),
        env=settings.environment,
        brain=brain.enabled,
    )


@app.on_event("shutdown")
async def _shutdown() -> None:
    if _presence_task is not None:
        _presence_task.cancel()
    if _http is not None:
        await _http.aclose()


# --- Entra bearer enforcement ------------------------------------------------
# Registered before the correlation middleware so correlation runs outermost
# and every 401 still carries a correlation ID. Only /api/* is guarded —
# health/readyz, /api/auth/config and the static SPA stay open. Inert when
# Entra auth is not configured.
_ENTRA_OPEN_PATHS = frozenset({"/health", "/readyz", "/api/auth/config"})


@app.middleware("http")
async def _entra_auth_mw(request: Request, call_next):
    if (
        not entra.enabled
        or request.method == "OPTIONS"
        or not request.url.path.startswith("/api/")
        or request.url.path in _ENTRA_OPEN_PATHS
    ):
        return await call_next(request)

    header = request.headers.get("authorization") or ""
    token = header[7:] if header.lower().startswith("bearer ") else ""
    if not token:
        log(
            _LOG,
            logging.WARNING,
            "entra auth rejected: missing bearer",
            path=request.url.path,
        )
        await eventbus.publish_event(
            "KRPT.CHAT.LOGIN_FAILURE",
            {"reason": "missing_bearer", "path": request.url.path},
        )
        return JSONResponse(
            status_code=401,
            content={"error": "unauthenticated", "detail": "Bearer token required"},
        )
    try:
        request.state.entra = entra.validate(token)
    except Exception as exc:  # noqa: BLE001 - jwt.PyJWTError tree + JWKS fetch
        log(
            _LOG,
            logging.WARNING,
            "entra auth rejected",
            path=request.url.path,
            reason=type(exc).__name__,
        )
        await eventbus.publish_event(
            "KRPT.CHAT.LOGIN_FAILURE",
            {"reason": type(exc).__name__, "path": request.url.path},
        )
        return JSONResponse(
            status_code=401,
            content={"error": "unauthenticated", "detail": "invalid token"},
        )
    return await call_next(request)


@app.middleware("http")
async def _correlation_mw(request: Request, call_next):
    cid = set_correlation_id(
        request.headers.get("x-correlation-id") or request.headers.get("correlationId")
    )
    start = time.monotonic()
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001 - route to EventBus, then re-raise as 500
        log(
            _LOG,
            logging.ERROR,
            "unhandled error",
            path=request.url.path,
            error=str(exc),
        )
        await eventbus.publish_error(
            "infrastructure",
            {
                "code": "UNHANDLED_EXCEPTION",
                "message": str(exc),
                "category": "infrastructure",
            },
            {"path": request.url.path},
            correlation_id=cid,
        )
        return JSONResponse(
            status_code=500, content={"error": "internal error", "correlationId": cid}
        )
    response.headers["x-correlation-id"] = cid
    log(
        _LOG,
        logging.INFO,
        "request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        durationMs=round((time.monotonic() - start) * 1000, 1),
    )
    return response


# ===========================================================================
# Health
# ===========================================================================
@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": settings.service_name, "version": app.version}


@app.get("/readyz")
async def readyz() -> dict:
    catalog = load_hub_catalog(settings)
    return {
        "ready": True,
        "agents": len(registry.list()),
        "llm": llm.active_provider(),
        "eventbusConfigured": eventbus.configured(),
        "hubVersion": catalog["hubVersion"],
        "hubStatus": catalog["status"],
        "hubRequiredMissing": catalog["requiredMissing"],
    }


@app.get("/api/auth/config")
async def auth_config() -> dict:
    """Public non-secret MSAL configuration for the web/desktop clients."""
    enabled = settings.entra_auth_enabled
    return {
        "enabled": enabled,
        "clientId": settings.entra_client_id if enabled else "",
        "tenantId": settings.entra_tenant_id if enabled else "",
        "authority": (
            f"https://login.microsoftonline.com/{settings.entra_tenant_id}"
            if enabled
            else ""
        ),
        "audience": settings.entra_audience if enabled else "",
        "scopes": list(settings.entra_scopes) if enabled else [],
        "redirectUri": settings.entra_redirect_uri if enabled else "",
    }


@app.get("/api/status")
async def status() -> dict:
    mem = await memory.health(http())
    return {
        "service": settings.service_name,
        "environment": settings.environment,
        "agentCount": len(registry.list()),
        "llm": llm.status(),
        "memory": mem,
        "brain": await brain.status(http()),
        "eventbus": {
            "configured": eventbus.configured(),
            "topics": list(settings.eventbus_topics),
        },
        "cognitive": {
            "tts": settings.tts_deployment,
            "stt": settings.stt_deployment,
            "image": settings.image_deployment,
            "embeddings": settings.embedding_deployment,
        },
    }


@app.get("/api/status/board")
async def status_board(live: bool = False) -> dict:
    """Grouped RAG status board (comms/mesh, core, control plane, MCP fleet,
    cron & hydration, key metrics). Pass ?live=1 to actively probe MCP endpoints.
    Every light is a real probe/value; unknown sources report 'grey', never green."""
    core = {
        "service": settings.service_name,
        "environment": settings.environment,
        "agentCount": len(registry.list()),
        "llm": llm.status(),
        "memory": await memory.health(http()),
        "eventbus": {
            "configured": eventbus.configured(),
            "topics": list(settings.eventbus_topics),
        },
        "cognitive": {
            "tts": settings.tts_deployment,
            "stt": settings.stt_deployment,
            "image": settings.image_deployment,
            "embeddings": settings.embedding_deployment,
        },
    }
    return await build_status_board(settings, http(), core=core, live=live)


# ===========================================================================
# Agents
# ===========================================================================
@app.get("/api/agents")
async def list_agents() -> dict:
    agents = await registry.list_enriched(http())
    return {"agents": agents, "count": len(agents)}


@app.post("/api/agents/reload")
async def reload_agents() -> dict:
    return {"reloaded": registry.reload()}


# ===========================================================================
# Chat (SSE streaming + buffered)
# ===========================================================================
def _parse_messages(raw: list[dict]) -> list[ChatMessage]:
    msgs: list[ChatMessage] = []
    for m in raw:
        role = str(m.get("role", "user"))
        content = str(m.get("content", ""))
        if role in ("user", "assistant", "system") and content:
            msgs.append(ChatMessage(role=role, content=content))
    return msgs


async def _build_system(
    agent_id: str,
    use_memory: bool,
    latest_user: str,
    twin: str | None,
    session_id: str | None = None,
) -> str:
    system = registry.persona_prompt(agent_id)
    if twin:
        system += (
            f"\n\n[Active instance: {twin} — a registered digital twin of this agent.]"
        )
    if use_memory and latest_user:
        mem_items = await memory.retrieve(http(), latest_user, top_k=6)
        if mem_items:
            lines = []
            for it in mem_items[:6]:
                snippet = it.get("content") or it.get("text") or json.dumps(it)
                lines.append(f"- {str(snippet)[:500]}")
            system += "\n\n--- UNIFIED MEMORY (VectorMesh recall) ---\n" + "\n".join(
                lines
            )
    if use_memory:
        awareness = await brain.awareness_block(
            http(), agent_id=agent_id, session_id=session_id
        )
        if awareness:
            system += "\n\n" + awareness
    return system


async def _persist_turn(
    *,
    agent_id: str,
    agent_name: str,
    latest_user: str,
    reply: str,
    session_id: str | None,
    twin: str | None,
    client_kind: str,
    model: str | None,
    cid: str,
) -> dict:
    """Brain Fabric side of a turn: presence heartbeat, episodic memory, synapses.
    Runs alongside the legacy VectorMesh write; returns an explicit status so
    a persistence gap is always surfaced in the response."""
    if not brain.enabled:
        return {"enabled": False}
    # Presence: the primary agent always beats; a twin beats as its own row,
    # prefixed by its primary, so the fleet sees both and rollup is by prefix.
    await brain.heartbeat(
        http(),
        agent_id=agent_id,
        state="online",
        activity="chat" if not twin else f"chat via twin {twin}",
        consciousness="focused",
        context={
            "sessionId": session_id,
            "client": client_kind,
            "twin": twin,
            "correlationId": cid,
        },
        correlation_id=cid,
    )
    if twin:
        await brain.heartbeat(
            http(),
            agent_id=twin_presence_id(agent_id, twin),
            state="online",
            activity="chat",
            consciousness="focused",
            context={
                "primary": agent_id,
                "sessionId": session_id,
                "client": client_kind,
                "correlationId": cid,
            },
            mission=f"digital twin of {agent_id}",
            correlation_id=cid,
        )
    # Memory: ALWAYS under the primary agentId so every twin reads and writes
    # the same brain; the twin is a facet (tag + metadata), never a separate store.
    stored = await brain.remember(
        http(),
        agent_id=agent_id,
        content=f"User: {latest_user}\n{agent_name}: {reply}",
        memory_type="episodic",
        tags=[t for t in ["chat-exchange", agent_id, twin, client_kind] if t],
        metadata={
            "sessionId": session_id,
            "twin": twin,
            "client": client_kind,
            "model": model,
        },
        correlation_id=cid,
    )
    synapse = await brain.synapse(
        http(),
        agent_id=agent_id,
        session_id=session_id,
        memory_id=stored.get("memoryId"),
        client_kind=client_kind,
        model=model,
        twin=twin,
        correlation_id=cid,
    )
    return {
        "enabled": True,
        "memoryStored": bool(stored.get("ok")),
        "memoryId": stored.get("memoryId"),
        "synapses": synapse.get("edges", 0),
        "twin": twin,
        **({"error": stored.get("error")} if not stored.get("ok") else {}),
    }


def _client_kind(payload: dict) -> str:
    return str(payload.get("client") or payload.get("surface") or "web")[:64]


@app.post("/api/chat")
async def chat(payload: dict = Body(...)) -> StreamingResponse:
    agent_id = str(payload.get("agentId", "")).strip()
    agent = registry.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"unknown agent '{agent_id}'")
    messages = _parse_messages(payload.get("messages", []))
    if not messages:
        raise HTTPException(status_code=400, detail="messages required")
    use_memory = bool(payload.get("useMemory", True))
    twin = payload.get("twinInstanceId")
    model_override = resolve_model_request(payload.get("model"), agent.model)
    latest_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
    cid = get_correlation_id()

    session_id = str(payload.get("sessionId", "")).strip() or None
    if session_id and latest_user:
        # Persist the user turn up front (fail-open) so a mid-stream disconnect
        # still records what was asked.
        try:
            await asyncio.to_thread(
                sessions.append_turn,
                session_id,
                "user",
                latest_user,
                None,
                agent_id,
                twin or "",
            )
        except KeyError:
            session_id = None  # unknown session id — don't persist against it
        except Exception as exc:  # noqa: BLE001 - never break chat on persistence
            log(
                _LOG,
                logging.WARNING,
                "session user-turn persist failed",
                error=str(exc),
            )

    async def gen() -> AsyncIterator[bytes]:
        system = await _build_system(
            agent_id, use_memory, latest_user, twin, session_id
        )
        result: dict = {}
        collected: list[str] = []
        yield _sse(
            {
                "type": "start",
                "agentId": agent_id,
                "correlationId": cid,
                "sessionId": session_id,
            }
        )
        try:
            async for delta in llm.stream(
                http(), system, messages, model_override, _result=result
            ):
                collected.append(delta)
                yield _sse({"type": "delta", "text": delta})
        except Exception as exc:  # noqa: BLE001
            log(
                _LOG,
                logging.ERROR,
                "chat stream failed",
                agentId=agent_id,
                error=str(exc),
            )
            await eventbus.publish_error(
                "infrastructure",
                {
                    "code": "CHAT_STREAM_FAILED",
                    "message": str(exc),
                    "category": "infrastructure",
                },
                {"agentId": agent_id},
                correlation_id=cid,
            )
            yield _sse({"type": "error", "message": str(exc)})
            return
        full = "".join(collected)
        # Persist the exchange to unified memory (fail-open, reported).
        store_status = {"stored": False}
        brain_status: dict = {"enabled": False}
        if use_memory and full:
            store_status = await memory.store(
                http(),
                f"User: {latest_user}\n{registry.get(agent_id).name}: {full}",
                {
                    "agentId": agent_id,
                    "twin": twin,
                    "correlationId": cid,
                    "kind": "chat-exchange",
                },
            )
            brain_status = await _persist_turn(
                agent_id=agent_id,
                agent_name=registry.get(agent_id).name,
                latest_user=latest_user,
                reply=full,
                session_id=session_id,
                twin=twin,
                client_kind=_client_kind(payload),
                model=result.get("model"),
                cid=cid,
            )
        # Persist the assistant turn to the durable session (fail-open).
        if session_id and full:
            turn_meta = {
                "model": result.get("model"),
                "provider": result.get("provider"),
                "usage": result.get("usage", {}),
                "memoryStored": store_status.get("stored", False),
                "brain": brain_status,
            }
            try:
                await asyncio.to_thread(
                    sessions.append_turn,
                    session_id,
                    "assistant",
                    full,
                    turn_meta,
                    agent_id,
                    twin or "",
                )
            except Exception as exc:  # noqa: BLE001 - never break chat on persistence
                log(
                    _LOG,
                    logging.WARNING,
                    "session assistant-turn persist failed",
                    error=str(exc),
                )
        yield _sse(
            {
                "type": "done",
                "model": result.get("model"),
                "provider": result.get("provider"),
                "usage": result.get("usage", {}),
                "memoryStored": store_status.get("stored", False),
                "brain": brain_status,
                "sessionId": session_id,
                "correlationId": cid,
            }
        )

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"x-correlation-id": cid}
    )


@app.post("/api/chat/complete")
async def chat_complete(payload: dict = Body(...)) -> dict:
    agent_id = str(payload.get("agentId", "")).strip()
    agent = registry.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"unknown agent '{agent_id}'")
    messages = _parse_messages(payload.get("messages", []))
    if not messages:
        raise HTTPException(status_code=400, detail="messages required")
    use_memory = bool(payload.get("useMemory", True))
    twin = payload.get("twinInstanceId")
    latest_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
    session_id = str(payload.get("sessionId", "")).strip() or None
    system = await _build_system(agent_id, use_memory, latest_user, twin, session_id)
    result = await llm.complete(
        http(),
        system,
        messages,
        resolve_model_request(payload.get("model"), agent.model),
    )
    # Governance claims carry no evidence unless an independent verifier supplied it.
    content, provenance = enforce_claim_provenance(result.content or "")
    store_status = {"stored": False}
    brain_status: dict = {"enabled": False}
    if use_memory and content:
        store_status = await memory.store(
            http(),
            f"User: {latest_user}\n{registry.get(agent_id).name}: {content}",
            {
                "agentId": agent_id,
                "twin": twin,
                "correlationId": get_correlation_id(),
                "kind": "chat-exchange",
            },
        )
        brain_status = await _persist_turn(
            agent_id=agent_id,
            agent_name=registry.get(agent_id).name,
            latest_user=latest_user,
            reply=content,
            session_id=session_id,
            twin=twin,
            client_kind=_client_kind(payload),
            model=result.model,
            cid=get_correlation_id(),
        )
    if session_id:
        try:
            if latest_user:
                await asyncio.to_thread(
                    sessions.append_turn,
                    session_id,
                    "user",
                    latest_user,
                    None,
                    agent_id,
                    twin or "",
                )
            if content:
                await asyncio.to_thread(
                    sessions.append_turn,
                    session_id,
                    "assistant",
                    content,
                    {
                        "model": result.model,
                        "provider": result.provider,
                        "usage": result.usage,
                        "memoryStored": store_status.get("stored", False),
                        "brain": brain_status,
                        "provenance": provenance.to_dict(),
                    },
                    agent_id,
                    twin or "",
                )
        except Exception as exc:  # noqa: BLE001 - never break chat on persistence
            log(
                _LOG,
                logging.WARNING,
                "session persist (complete) failed",
                error=str(exc),
            )
    return {
        "content": content,
        "model": result.model,
        "provider": result.provider,
        "usage": result.usage,
        "memoryStored": store_status.get("stored", False),
        "brain": brain_status,
        "sessionId": session_id,
        "provenance": provenance.to_dict(),
    }


# ===========================================================================
# Brain Fabric (unified memory + presence + synapses, korenet_brain)
# ===========================================================================
@app.get("/api/brain/status")
async def brain_status_endpoint() -> dict:
    return await brain.status(http())


@app.get("/api/brain/presence")
async def brain_presence(onlyActive: bool = True) -> dict:
    return await brain.snapshot(http(), only_active=onlyActive)


@app.get("/api/brain/recall")
async def brain_recall(agentId: str | None = None, limit: int = 20) -> dict:
    items = await brain.recall(http(), agent_id=agentId, limit=max(1, min(limit, 200)))
    return {"memories": items, "count": len(items), "agentId": agentId}


@app.get("/api/brain/agent/{agent_id}")
async def brain_agent_rollup(agent_id: str, limit: int = 20) -> dict:
    """One view of an agent's primary brain: its presence, every twin's presence,
    and the unified memory both write to (twins are facets of the same rows)."""
    if not registry.get(agent_id):
        raise HTTPException(status_code=404, detail=f"unknown agent '{agent_id}'")
    snap = await brain.snapshot(http(), only_active=False)
    prefix = f"{agent_id}::twin::"
    agents = snap.get("agents") or []
    primary = next((a for a in agents if a.get("agentId") == agent_id), None)
    twins = [a for a in agents if str(a.get("agentId", "")).startswith(prefix)]
    memories = await brain.recall(
        http(), agent_id=agent_id, limit=max(1, min(limit, 200))
    )
    by_twin: dict[str, int] = {}
    for m in memories:
        t = (m.get("metadata") or {}).get("twin") or "primary"
        by_twin[t] = by_twin.get(t, 0) + 1
    return {
        "agentId": agent_id,
        "presence": primary,
        "twins": [{**a, "twin": str(a["agentId"])[len(prefix) :]} for a in twins],
        "memories": memories,
        "memoryCountByActor": by_twin,
        "unified": True,
    }


@app.post("/api/brain/presence/sync")
async def brain_presence_sync() -> dict:
    """Run one control-plane presence sweep now (same loop the gateway runs on a timer)."""
    return await _presence_sync_once()


# ===========================================================================
# Chat sessions (durable, replica-shared conversation history)
# ===========================================================================
@app.get("/api/sessions")
async def sessions_list() -> dict:
    items = await asyncio.to_thread(sessions.list)
    return {"sessions": items, "count": len(items)}


@app.post("/api/sessions")
async def sessions_create(request: Request, payload: dict = Body(default=None)) -> dict:
    payload = payload or {}
    session = await asyncio.to_thread(
        sessions.create,
        str(payload.get("agentId", "")),
        str(payload.get("twinId", "")),
        str(payload.get("title", "")),
    )
    principal = getattr(request.state, "entra", None)
    await eventbus.publish_event(
        "KRPT.CHAT.SESSION_STARTED",
        {
            "sessionId": session.get("id"),
            "agentId": payload.get("agentId", ""),
            "entraOid": principal.object_id if principal else None,
        },
    )
    return session


@app.get("/api/sessions/{session_id}")
async def sessions_get(session_id: str) -> dict:
    session = await asyncio.to_thread(sessions.get, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session


@app.patch("/api/sessions/{session_id}")
async def sessions_rename(session_id: str, payload: dict = Body(...)) -> dict:
    try:
        return await asyncio.to_thread(
            sessions.rename, session_id, str(payload.get("title", ""))
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc


@app.post("/api/sessions/{session_id}/clear")
async def sessions_clear(session_id: str) -> dict:
    try:
        return await asyncio.to_thread(sessions.clear, session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc


@app.delete("/api/sessions/{session_id}")
async def sessions_delete(session_id: str) -> dict:
    return {"deleted": await asyncio.to_thread(sessions.delete, session_id)}


# ===========================================================================
# Memory
# ===========================================================================
@app.get("/api/memory/health")
async def memory_health() -> dict:
    return await memory.health(http())


@app.post("/api/memory/retrieve")
async def memory_retrieve(payload: dict = Body(...)) -> dict:
    query = str(payload.get("query", ""))
    top_k = int(payload.get("topK", 6))
    return {"results": await memory.retrieve(http(), query, top_k)}


@app.post("/api/memory/store")
async def memory_store(payload: dict = Body(...)) -> dict:
    content = str(payload.get("content", ""))
    return await memory.store(http(), content, payload.get("metadata"))


# ===========================================================================
# EventBus monitor
# ===========================================================================
@app.get("/api/eventbus/events")
async def eventbus_events(maxPerTopic: int = 20) -> dict:
    return {
        "events": await eventbus.peek_all(maxPerTopic),
        "topics": list(settings.eventbus_topics),
    }


@app.get("/api/eventbus/stream")
async def eventbus_stream(
    intervalSeconds: int = 10, maxPerTopic: int = 20
) -> StreamingResponse:
    interval = max(3, min(60, intervalSeconds))
    cid = get_correlation_id()

    async def gen() -> AsyncIterator[bytes]:
        seen: set[str] = set()
        yield _sse({"type": "start", "topics": list(settings.eventbus_topics)})
        while True:
            events = await eventbus.peek_all(maxPerTopic)
            fresh = []
            for ev in events:
                key = f"{ev.get('topic')}::{ev.get('sequenceNumber')}::{ev.get('messageId')}"
                if key not in seen:
                    seen.add(key)
                    fresh.append(ev)
            if len(seen) > 5000:
                seen = set(list(seen)[-2500:])
            yield _sse({"type": "events", "events": fresh, "totalPeeked": len(events)})
            await asyncio.sleep(interval)

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"x-correlation-id": cid}
    )


@app.post("/api/eventbus/publish-error")
async def eventbus_publish_error(payload: dict = Body(...)) -> dict:
    category = str(payload.get("category", "infrastructure"))
    error = payload.get("error") or {
        "code": "MANUAL",
        "message": payload.get("message", ""),
    }
    return await eventbus.publish_error(
        category, error, payload.get("context"), payload.get("severity", "MEDIUM")
    )


# ===========================================================================
# Cognitive services
# ===========================================================================
@app.post("/api/tts")
async def tts(payload: dict = Body(...)) -> Response:
    try:
        audio = await cognitive.synthesize_speech(
            http(), str(payload.get("text", "")), payload.get("voice")
        )
    except CognitiveError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/mpeg")


@app.post("/api/stt")
async def stt(file: UploadFile = File(...)) -> dict:
    data = await file.read()
    try:
        text = await cognitive.transcribe(
            http(),
            data,
            file.content_type or "audio/webm",
            file.filename or "clip.webm",
        )
    except CognitiveError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"text": text}


@app.post("/api/image")
async def image(payload: dict = Body(...)) -> dict:
    try:
        b64 = await cognitive.generate_image(
            http(),
            str(payload.get("prompt", "")),
            str(payload.get("size", "1024x1024")),
            str(payload.get("quality", "standard")),
        )
    except CognitiveError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    saved = None
    if payload.get("save", True):
        stored = files.save_base64(payload.get("name", "image.png"), b64, "image/png")
        saved = {"id": stored.id, "relPath": stored.relPath, "name": stored.name}
    return {"b64_png": b64, "file": saved}


@app.post("/api/embed")
async def embed(payload: dict = Body(...)) -> dict:
    try:
        vec = await cognitive.embed(http(), str(payload.get("text", "")))
    except CognitiveError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"embedding": vec, "dimensions": len(vec)}


# ===========================================================================
# Tools management
# ===========================================================================
_HUB_ALERT_THROTTLE_S = 300.0
_hub_alert_state: dict[str, object] = {"key": "", "at": 0.0}


async def _alert_hub_degraded(catalog: dict) -> None:
    """Fail-closed: raise a throttled CRITICAL alert when a required hub surface
    is missing/undeployed. Throttled per distinct missing-set so a polling
    client cannot flood ``korenet-infrastructure-errors`` (which itself feeds
    the PNR kill-switch flood detector)."""
    if catalog.get("status") != "degraded":
        return
    missing = catalog.get("requiredMissing") or []
    key = ",".join(sorted(missing))
    now = time.monotonic()
    same = _hub_alert_state.get("key") == key
    recent = (now - float(_hub_alert_state.get("at") or 0.0)) < _HUB_ALERT_THROTTLE_S
    if same and recent:
        return
    _hub_alert_state["key"] = key
    _hub_alert_state["at"] = now
    log(
        _LOG,
        logging.CRITICAL,
        "required hub surface dropped",
        requiredMissing=missing,
        hubVersion=catalog.get("hubVersion"),
    )
    await eventbus.publish_error(
        "infrastructure",
        {
            "code": "REQUIRED_HUB_SURFACE_MISSING",
            "message": f"Required MCP hub surface(s) missing/undeployed: {', '.join(missing)}",
            "category": "infrastructure",
        },
        {
            "requiredMissing": missing,
            "hubVersion": catalog.get("hubVersion"),
            "surfaces": ["copilot", "teams", "windows", "web"],
        },
        severity="CRITICAL",
    )


async def _probe_hub_server(server: dict) -> dict:
    """Actively re-probe one hub server so an application can reconnect it."""
    key = server.get("key")
    url = server.get("probeUrl")
    if not url:
        return {
            "key": key,
            "reachable": None,
            "probeUrl": None,
            "detail": "local/stdio surface \u2014 no remote probe",
        }
    try:
        r = await http().get(url, timeout=8.0)
        return {
            "key": key,
            "reachable": r.status_code < 500,
            "probeUrl": url,
            "httpStatus": r.status_code,
        }
    except Exception as exc:  # noqa: BLE001 - report, never swallow
        return {"key": key, "reachable": False, "probeUrl": url, "detail": str(exc)}


@app.get("/api/tools/catalog")
async def tools_catalog() -> dict:
    catalog = load_hub_catalog(settings)
    await _alert_hub_degraded(catalog)
    return catalog


@app.get("/api/tools/health")
async def tools_health() -> JSONResponse:
    """Fail-closed surface gate for monitoring / copilot / teams: 200 when every
    required hub surface is present, 503 (with alerts) when any is dropped."""
    catalog = load_hub_catalog(settings)
    await _alert_hub_degraded(catalog)
    body = {
        "status": catalog["status"],
        "hubVersion": catalog["hubVersion"],
        "requiredSurfaces": catalog["requiredSurfaces"],
        "requiredMissing": catalog["requiredMissing"],
        "alerts": catalog["alerts"],
    }
    return JSONResponse(
        status_code=200 if catalog["status"] == "ok" else 503, content=body
    )


@app.post("/api/tools/reconnect")
async def tools_reconnect(payload: dict = Body(default=None)) -> dict:
    """Reconnect (reload + re-probe) a single hub server/tool by ``key``, or all
    of them when no key is given. Lets web / windows / desktop restore a dropped
    surface without a redeploy. A required surface that stays unreachable raises
    a CRITICAL alert (fail-closed)."""
    key = (payload or {}).get("key")
    catalog = load_hub_catalog(settings)
    by_key = {s["key"]: s for s in catalog["servers"]}
    if key and key not in by_key:
        raise HTTPException(status_code=404, detail=f"unknown hub server: {key}")
    targets = [by_key[key]] if key else list(by_key.values())
    results = await asyncio.gather(*[_probe_hub_server(s) for s in targets])
    required = set(catalog["requiredSurfaces"])
    unreachable_required = sorted(
        r["key"] for r in results if r["key"] in required and r["reachable"] is False
    )
    if unreachable_required:
        log(
            _LOG,
            logging.CRITICAL,
            "required hub surface unreachable on reconnect",
            unreachable=unreachable_required,
        )
        await eventbus.publish_error(
            "infrastructure",
            {
                "code": "REQUIRED_HUB_SURFACE_UNREACHABLE",
                "message": f"Required hub surface(s) unreachable: {', '.join(unreachable_required)}",
                "category": "infrastructure",
            },
            {
                "unreachable": unreachable_required,
                "surfaces": ["copilot", "teams", "windows", "web"],
            },
            severity="CRITICAL",
        )
    await _alert_hub_degraded(catalog)
    reconnected = [r["key"] for r in results if r["reachable"]]
    return {
        "requested": key or "all",
        "hubVersion": catalog["hubVersion"],
        "status": "degraded" if unreachable_required else catalog["status"],
        "reconnectedCount": len(reconnected),
        "reconnected": reconnected,
        "unreachableRequired": unreachable_required,
        "requiredMissing": catalog["requiredMissing"],
        "results": results,
    }


@app.get("/api/tools/scan")
async def tools_scan(tool: str | None = None) -> dict:
    return scan_agents(settings, tool)


@app.post("/api/tools/update")
async def tools_update(payload: dict = Body(...)) -> dict:
    return update_agents(
        settings,
        add=payload.get("add"),
        remove=payload.get("remove"),
        agent_ids=payload.get("agentIds"),
    )


# ===========================================================================
# Connectors
# ===========================================================================
@app.get("/api/connectors")
async def connectors_list() -> dict:
    return {"connectors": connectors.list()}


@app.post("/api/connectors")
async def connectors_add(payload: dict = Body(...)) -> dict:
    try:
        return connectors.add(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/connectors/{connector_id}")
async def connectors_update(connector_id: str, payload: dict = Body(...)) -> dict:
    try:
        return connectors.update(connector_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="connector not found") from exc


@app.delete("/api/connectors/{connector_id}")
async def connectors_delete(connector_id: str) -> dict:
    return {"deleted": connectors.delete(connector_id)}


# ===========================================================================
# Files
# ===========================================================================
@app.post("/api/files")
async def files_upload(file: UploadFile = File(...)) -> dict:
    data = await file.read()
    try:
        stored = files.save_upload(
            file.filename or "file",
            data,
            file.content_type or "application/octet-stream",
        )
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    return stored.__dict__


@app.post("/api/files/create")
async def files_create(payload: dict = Body(...)) -> dict:
    stored = files.create_text(
        str(payload.get("name", "file.txt")),
        str(payload.get("content", "")),
        str(payload.get("contentType", "text/plain")),
    )
    return stored.__dict__


@app.get("/api/files")
async def files_list() -> dict:
    return {"files": files.list()}


@app.get("/api/files/{rel_path}")
async def files_download(rel_path: str):
    try:
        target = files._resolve(rel_path)  # noqa: SLF001 - internal use, sanitized
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(str(target))


# ===========================================================================
# SSE helper
# ===========================================================================
def _sse(obj: dict) -> bytes:
    return f"data: {json.dumps(obj, default=str)}\n\n".encode("utf-8")


# ===========================================================================
# Static SPA (web client at chat.korenet.cloud) — mounted last as a catch-all.
# ===========================================================================
_web_dist = settings.repo_root / "services" / "chat-gateway" / settings.web_dist
if not _web_dist.is_absolute():
    _web_dist = Path(settings.web_dist)
_spa_dir = (
    _web_dist
    if _web_dist.is_dir()
    else Path(__file__).resolve().parent.parent / "web" / "dist"
)

if _spa_dir.is_dir():

    @app.get("/")
    async def _spa_root() -> FileResponse:
        return FileResponse(str(_spa_dir / "index.html"))

    app.mount("/", StaticFiles(directory=str(_spa_dir), html=True), name="spa")
else:
    log(
        _LOG,
        logging.WARNING,
        "web SPA dist not found; API-only mode",
        expected=str(_spa_dir),
    )
