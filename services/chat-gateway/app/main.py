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
from .claim_provenance import enforce as enforce_claim_provenance
from .cognitive import CognitiveClient, CognitiveError
from .config import get_settings
from .connectors import ConnectorStore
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
eventbus = EventBusClient(settings)
connectors = ConnectorStore(settings)
files = FileStore(settings)
sessions = SessionStore(settings)
_http: httpx.AsyncClient | None = None


def http() -> httpx.AsyncClient:
    assert _http is not None, "HTTP client not initialised"
    return _http


@app.on_event("startup")
async def _startup() -> None:
    global _http
    _http = httpx.AsyncClient(follow_redirects=True)
    log(
        _LOG,
        logging.INFO,
        "chat-gateway started",
        agentCount=len(registry.list()),
        env=settings.environment,
    )


@app.on_event("shutdown")
async def _shutdown() -> None:
    if _http is not None:
        await _http.aclose()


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
    agent_id: str, use_memory: bool, latest_user: str, twin: str | None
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
    return system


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
        system = await _build_system(agent_id, use_memory, latest_user, twin)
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
        # Persist the assistant turn to the durable session (fail-open).
        if session_id and full:
            turn_meta = {
                "model": result.get("model"),
                "provider": result.get("provider"),
                "usage": result.get("usage", {}),
                "memoryStored": store_status.get("stored", False),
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
    system = await _build_system(agent_id, use_memory, latest_user, twin)
    result = await llm.complete(
        http(),
        system,
        messages,
        resolve_model_request(payload.get("model"), agent.model),
    )
    # Governance claims carry no evidence unless an independent verifier supplied it.
    content, provenance = enforce_claim_provenance(result.content or "")
    store_status = {"stored": False}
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
    session_id = str(payload.get("sessionId", "")).strip() or None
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
        "sessionId": session_id,
        "provenance": provenance.to_dict(),
    }


# ===========================================================================
# Chat sessions (durable, replica-shared conversation history)
# ===========================================================================
@app.get("/api/sessions")
async def sessions_list() -> dict:
    items = await asyncio.to_thread(sessions.list)
    return {"sessions": items, "count": len(items)}


@app.post("/api/sessions")
async def sessions_create(payload: dict = Body(default=None)) -> dict:
    payload = payload or {}
    return await asyncio.to_thread(
        sessions.create,
        str(payload.get("agentId", "")),
        str(payload.get("twinId", "")),
        str(payload.get("title", "")),
    )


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
