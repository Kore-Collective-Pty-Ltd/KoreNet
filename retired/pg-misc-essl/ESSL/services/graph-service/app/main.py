<<<<<<< origin/main
"""ESSL Graph Service - Neo4j graph operations."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from app.routers import graph
from essl_common.config import get_settings
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest
from starlette.responses import Response

logger = setup_logging("graph-service")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Graph Service")
    yield
    await close_neo4j()
    await close_redis()
    logger.info("Graph Service shut down")


app = FastAPI(
    title="ESSL Graph Service",
    description="Graph CRUD, queries, and analytics for ecosystem dependencies",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graph.router, prefix="/graph", tags=["graph"])


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    neo4j_ok = await check_neo4j_health()
    redis_ok = await check_redis_health()
    deps = {
        "neo4j": "ok" if neo4j_ok else "degraded",
        "redis": "ok" if redis_ok else "degraded",
    }
    overall = "ok" if all([neo4j_ok, redis_ok]) else "degraded"
    return HealthResponse(status=overall, service="graph-service", dependencies=deps)


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
=======
"""ESSL Graph Service - Neo4j graph operations."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from app.routers import graph
from essl_common.config import get_settings
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest
from starlette.responses import Response

logger = setup_logging("graph-service")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Graph Service")
    yield
    await close_neo4j()
    await close_redis()
    logger.info("Graph Service shut down")


app = FastAPI(
    title="ESSL Graph Service",
    description="Graph CRUD, queries, and analytics for ecosystem dependencies",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graph.router, prefix="/graph", tags=["graph"])


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    neo4j_ok = await check_neo4j_health()
    redis_ok = await check_redis_health()
    deps = {
        "neo4j": "ok" if neo4j_ok else "degraded",
        "redis": "ok" if redis_ok else "degraded",
    }
    overall = "ok" if all([neo4j_ok, redis_ok]) else "degraded"
    return HealthResponse(status=overall, service="graph-service", dependencies=deps)


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
