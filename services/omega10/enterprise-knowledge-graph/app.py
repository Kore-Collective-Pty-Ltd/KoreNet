"""KoreNet Omega 10 — Enterprise Knowledge Graph FastAPI surface.

Read-only HTTP + GraphQL API over the unified operational knowledge graph.
Every authoritative output is LICK-signed, carries a correlationId, and emits a
structured event. Errors route to `korenet-infrastructure-errors`. EKG never
mutates KoreNet domain state — the graph is a projection.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional, Set

from ekg import SERVICE_NAME, __version__
from ekg.config import get_settings
from ekg.engine import GraphEngine
from ekg.events import EventPublisher
from ekg.ingest import UpstreamError, UpstreamProjector
from ekg.models import EdgeType, GraphSnapshot, NodeType
from ekg.persistence import Repository
from ekg.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from ekg.telemetry import init_telemetry
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

settings = get_settings()
_state: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    events = EventPublisher(settings)
    repository = Repository(settings, events)
    await repository.start()
    projector = UpstreamProjector(settings, events)
    signer = LickSigner(settings)
    engine = GraphEngine(settings, events, repository, projector, signer)
    loaded = await engine.load()
    verifier = JwtVerifier(settings)

    _state.update(
        events=events,
        repository=repository,
        projector=projector,
        signer=signer,
        engine=engine,
        verifier=verifier,
    )
    events.emit(
        "ekg.service.started",
        new_correlation_id(),
        {
            "version": __version__,
            "persistenceBackend": repository.backend,
            "loadedRows": loaded,
            "nodeCount": engine.graph.node_count,
            "edgeCount": engine.graph.edge_count,
            "authEnforced": verifier.enforced,
            "lickEnabled": signer.enabled,
        },
    )
    try:
        yield
    finally:
        await projector.close()
        await repository.stop()
        events.close()


app = FastAPI(
    title="KoreNet Omega 10 — Enterprise Knowledge Graph",
    version=__version__,
    description=(
        "Read-only unified knowledge graph over KoreNet operational/business "
        "entities: node retrieval, traversal, shortest-path, type subgraphs, "
        "semantic search, and master entity resolution. Projection-only; never "
        "mutates KoreNet domain state."
    ),
    lifespan=lifespan,
)

metrics = init_telemetry(settings, app)


def get_claims(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    verifier: JwtVerifier = _state["verifier"]
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    try:
        return verifier.verify(token)
    except SecurityError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={"error": exc.code, "message": exc.message},
        )


def get_correlation_id(x_correlation_id: Optional[str] = Header(default=None)) -> str:
    return x_correlation_id or new_correlation_id()


def _parse_node_types(values: Optional[List[str]]) -> Optional[Set[NodeType]]:
    if not values:
        return None
    out: Set[NodeType] = set()
    for v in values:
        try:
            out.add(NodeType(v.upper()))
        except ValueError:
            raise HTTPException(
                status_code=400, detail={"error": "INVALID_NODE_TYPE", "value": v}
            )
    return out


def _parse_edge_types(values: Optional[List[str]]) -> Optional[Set[EdgeType]]:
    if not values:
        return None
    out: Set[EdgeType] = set()
    for v in values:
        try:
            out.add(EdgeType(v.upper()))
        except ValueError:
            raise HTTPException(
                status_code=400, detail={"error": "INVALID_EDGE_TYPE", "value": v}
            )
    return out


@app.get("/healthz", include_in_schema=False)
@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "healthy", "service": SERVICE_NAME, "version": __version__}


@app.get("/readyz", include_in_schema=False)
async def readyz():
    engine: GraphEngine = _state.get("engine")
    repository: Repository = _state.get("repository")
    if engine is None or repository is None:
        return JSONResponse(status_code=503, content={"status": "not ready"})
    return {
        "status": "ready",
        "service": SERVICE_NAME,
        "persistenceBackend": repository.backend,
        "nodeCount": engine.graph.node_count,
        "edgeCount": engine.graph.edge_count,
    }


@app.get("/metrics/summary", include_in_schema=False)
async def metrics_summary():
    return metrics.snapshot


def _timed(kind: str, fn):
    started = time.perf_counter()
    result = fn()
    metrics.record_query(kind, (time.perf_counter() - started) * 1000.0)
    return result


@app.get("/api/v1/ekg/node/{node_id:path}", tags=["graph"])
async def get_node(
    node_id: str,
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    return _timed("node", lambda: engine.get_node(node_id, correlation_id)).model_dump(
        mode="json", by_alias=True
    )


@app.get("/api/v1/ekg/neighborhood/{node_id:path}", tags=["graph"])
async def neighborhood(
    node_id: str,
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    return _timed(
        "neighborhood", lambda: engine.neighborhood(node_id, correlation_id)
    ).model_dump(mode="json", by_alias=True)


@app.get("/api/v1/ekg/traverse", tags=["graph"])
async def traverse(
    start: str = Query(..., min_length=1),
    depth: int = Query(2, ge=1, le=6),
    edge_type: Optional[List[str]] = Query(None),
    directed: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    edge_types = _parse_edge_types(edge_type)
    return _timed(
        "traverse",
        lambda: engine.traverse(start, depth, correlation_id, edge_types, directed),
    ).model_dump(mode="json", by_alias=True)


@app.get("/api/v1/ekg/path", tags=["graph"])
async def shortest_path(
    source: str = Query(..., min_length=1),
    target: str = Query(..., min_length=1),
    directed: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    return _timed(
        "shortestPath",
        lambda: engine.shortest_path(source, target, correlation_id, directed),
    ).model_dump(mode="json", by_alias=True)


@app.get("/api/v1/ekg/subgraph", tags=["graph"])
async def subgraph(
    node_type: List[str] = Query(...),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    types = _parse_node_types(node_type)
    return _timed(
        "subgraph", lambda: engine.subgraph(types, correlation_id)
    ).model_dump(mode="json", by_alias=True)


@app.get("/api/v1/ekg/search", tags=["graph"])
async def search(
    q: str = Query(..., min_length=1),
    node_type: Optional[List[str]] = Query(None),
    limit: int = Query(20, ge=1, le=200),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    types = _parse_node_types(node_type)
    return _timed(
        "search", lambda: engine.search(q, correlation_id, types, limit)
    ).model_dump(mode="json", by_alias=True)


@app.get("/api/v1/ekg/stats", tags=["graph"])
async def stats(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    engine: GraphEngine = _state["engine"]
    return engine.stats(correlation_id).model_dump(mode="json", by_alias=True)


@app.post("/api/v1/ekg/ingest", tags=["control"])
async def ingest(
    snapshot: GraphSnapshot,
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Ingest a caller-supplied graph snapshot (projection of upstream truth)."""
    engine: GraphEngine = _state["engine"]
    events: EventPublisher = _state["events"]
    try:
        res = await engine.ingest_snapshot(snapshot, correlation_id, persist=persist)
    except SecurityError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={
                "error": exc.code,
                "message": exc.message,
                "correlationId": correlation_id,
            },
        )
    except Exception as exc:
        events.route_error(correlation_id, "EKG_INGEST_FAILED", f"ingest failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail={"error": "EKG_INGEST_FAILED", "correlationId": correlation_id},
        )
    return res.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/ekg/project", tags=["control"])
async def project(
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Project KoreNet observability into the graph (read-only upstream)."""
    engine: GraphEngine = _state["engine"]
    try:
        res = await engine.project_upstream(correlation_id, persist=persist)
    except UpstreamError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={
                "error": exc.code,
                "message": exc.message,
                "correlationId": correlation_id,
            },
        )
    return res.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/ekg/resolve", tags=["control"])
async def resolve(
    dry_run: bool = Query(True),
    persist: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Run master entity resolution (dry-run by default; merges only when off)."""
    engine: GraphEngine = _state["engine"]
    res = await engine.resolve(correlation_id, dry_run=dry_run, persist=persist)
    return res.model_dump(mode="json", by_alias=True)


# GraphQL (optional surface — import-guarded).
try:
    from ekg.graphql_schema import schema as graphql_schema
    from strawberry.fastapi import GraphQLRouter

    async def _graphql_context() -> Dict[str, Any]:
        return {"engine": _state.get("engine")}

    graphql_app = GraphQLRouter(graphql_schema, context_getter=_graphql_context)
    app.include_router(graphql_app, prefix="/graphql")
except Exception:
    pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.health_port)
