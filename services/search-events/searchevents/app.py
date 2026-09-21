"""FastAPI surface for KoreNet search events and domain discovery.

The service accepts search-activity signals and exposes a deterministic,
read-only Pipeline Project domain catalog. It mutates no financial state.
"""

from __future__ import annotations

import collections
import logging
from typing import Any, Deque, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .catalog import DiscoveryCatalog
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
    catalog = DiscoveryCatalog.from_file(cfg.catalog_path)
    publisher = SearchEventPublisher(
        search_topic=cfg.search_topic,
        audit_topic=cfg.audit_topic,
        service_bus_fqdn=cfg.service_bus_fqdn,
    )
    ledger: Deque[Dict[str, Any]] = collections.deque(maxlen=cfg.recent_capacity)

    app = FastAPI(
        title="KoreNet Search-Event Pipeline",
        version="1.1.0",
        description="Search activity observability and read-only domain discovery catalog.",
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

    @app.get("/api/v1/search/catalog")
    def catalog_export(
        correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    ) -> Dict[str, Any]:
        effective_correlation_id = correlation_id or new_correlation_id()
        records = catalog.export(effective_correlation_id)
        return {
            "catalogId": "PIPELINE-PROJECT-DISCOVERY-CATALOG-001",
            "correlationId": effective_correlation_id,
            "recordCount": len(records),
            "records": records,
        }

    @app.get("/api/v1/search/catalog/membership")
    def catalog_membership(
        correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    ) -> Dict[str, Any]:
        return catalog_export(correlation_id)

    @app.get("/api/v1/search/catalog/health")
    def catalog_health(
        correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    ) -> Dict[str, Any]:
        result = catalog_export(correlation_id)
        return {
            **result,
            "status": "PASS",
            "backend": "local-deterministic-catalog",
            "indexedAtUtc": catalog.indexed_at_utc,
        }

    @app.get("/api/v1/search/catalog/query")
    def catalog_query(
        query: str = Query(..., min_length=1, max_length=256),
        correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    ) -> Dict[str, Any]:
        effective_correlation_id = correlation_id or new_correlation_id()
        matches = catalog.search(query)
        return {
            "correlationId": effective_correlation_id,
            "query": query,
            "resultCount": len(matches),
            "searchResultValidatorStatus": "PASS" if matches else "FAIL",
            "results": [
                {
                    "domain": entry.domain,
                    "displayName": entry.display_name,
                    "sourceRecordId": entry.source_record_id,
                }
                for entry in matches
            ],
        }

    @app.get("/status")
    def status() -> Dict[str, Any]:
        return {
            "service": "search-events",
            "busConfigured": cfg.bus_configured,
            "searchTopic": cfg.search_topic,
            "auditTopic": cfg.audit_topic,
            "busRequired": cfg.require_bus,
            "ledgerSize": len(ledger),
            "ledgerCapacity": cfg.recent_capacity,
            "catalogConfigured": True,
            "catalogEntryCount": catalog.count,
            "catalogIndexedAtUtc": catalog.indexed_at_utc,
        }

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> JSONResponse:
        bus_ready = cfg.bus_configured or not cfg.require_bus
        return JSONResponse(
            status_code=200 if bus_ready else 503,
            content={
            "status": "ready" if bus_ready else "not-ready",
            "catalogStatus": "ready",
            "catalogEntryCount": catalog.count,
            "busRequired": cfg.require_bus,
            "busConfigured": cfg.bus_configured,
            },
        )

    return app


app = create_app()
