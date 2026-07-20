"""FastAPI surface for the KoreNet Search-Event Pipeline.

Read-only observability service. It accepts search-activity signals, assigns a
correlationId, emits the SEARCH_QUERY -> SEARCH_RESULT | SEARCH_ERROR chain to
the EventBus + audit topics, and exposes a bounded in-memory ledger for audit
inspection. It executes no queries and mutates no financial state.
"""

from __future__ import annotations

import collections
import logging
from typing import Any, Deque, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .events import SearchEventPublisher
from .models import SearchEventName, build_envelope, new_correlation_id

logging.basicConfig(level=logging.INFO)
_LOG = logging.getLogger("searchevents.app")


class QueryRequest(BaseModel):
    domain: str = Field(..., min_length=1, max_length=128)
    query: str = Field(..., min_length=1, max_length=4096)
    correlationId: Optional[str] = Field(default=None, max_length=64)


class ResultRequest(BaseModel):
    correlationId: str = Field(..., min_length=1, max_length=64)
    domain: str = Field(..., min_length=1, max_length=128)
    query: str = Field(..., min_length=1, max_length=4096)
    resultCount: int = Field(..., ge=0)


class ErrorRequest(BaseModel):
    correlationId: str = Field(..., min_length=1, max_length=64)
    domain: str = Field(..., min_length=1, max_length=128)
    query: str = Field(..., min_length=1, max_length=4096)
    error: str = Field(..., min_length=1, max_length=2048)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    cfg = settings or load_settings()
    publisher = SearchEventPublisher(
        search_topic=cfg.search_topic,
        audit_topic=cfg.audit_topic,
        service_bus_fqdn=cfg.service_bus_fqdn,
    )
    ledger: Deque[Dict[str, Any]] = collections.deque(maxlen=cfg.recent_capacity)

    app = FastAPI(
        title="KoreNet Search-Event Pipeline",
        version="1.0.0",
        description="Read-only observability for search activity (SEARCH_QUERY/RESULT/ERROR).",
    )

    def _record(envelope: Dict[str, Any]) -> None:
        ledger.append(envelope)
        publisher.publish(envelope)

    @app.post("/api/v1/search/query", status_code=202)
    def emit_query(req: QueryRequest) -> Dict[str, Any]:
        correlation_id = req.correlationId or new_correlation_id()
        envelope = build_envelope(
            SearchEventName.QUERY, correlation_id, req.domain, req.query
        )
        _record(envelope)
        return {"correlationId": correlation_id, "event": envelope["event"]}

    @app.post("/api/v1/search/result", status_code=202)
    def emit_result(req: ResultRequest) -> Dict[str, Any]:
        envelope = build_envelope(
            SearchEventName.RESULT,
            req.correlationId,
            req.domain,
            req.query,
            result_count=req.resultCount,
        )
        _record(envelope)
        return {"correlationId": req.correlationId, "event": envelope["event"]}

    @app.post("/api/v1/search/error", status_code=202)
    def emit_error(req: ErrorRequest) -> Dict[str, Any]:
        envelope = build_envelope(
            SearchEventName.ERROR,
            req.correlationId,
            req.domain,
            req.query,
            error=req.error,
        )
        _record(envelope)
        return {"correlationId": req.correlationId, "event": envelope["event"]}

    @app.get("/recent")
    def recent(limit: Optional[int] = None) -> Dict[str, Any]:
        effective = cfg.recent_capacity if limit is None else limit
        if effective < 1 or effective > cfg.recent_capacity:
            raise HTTPException(
                status_code=400,
                detail=f"limit must be between 1 and {cfg.recent_capacity}",
            )
        items: List[Dict[str, Any]] = list(ledger)[-effective:]
        return {"count": len(items), "capacity": cfg.recent_capacity, "events": items}

    @app.get("/status")
    def status() -> Dict[str, Any]:
        return {
            "service": "search-events",
            "busConfigured": cfg.bus_configured,
            "searchTopic": cfg.search_topic,
            "auditTopic": cfg.audit_topic,
            "ledgerSize": len(ledger),
            "ledgerCapacity": cfg.recent_capacity,
        }

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> Dict[str, str]:
        return {"status": "ready"}

    return app


app = create_app()
