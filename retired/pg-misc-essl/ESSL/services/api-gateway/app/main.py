<<<<<<< origin/main
"""ESSL API Gateway - Main entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from app.routers import (
    alerts,
    auth,
    dependencies,
    entities,
    projects,
    reports,
    runs,
    scenarios,
    signals,
)
from essl_common.config import get_settings
from essl_common.database import check_db_health, get_engine
from essl_common.logging import setup_logging
from essl_common.models import Base, HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest
from starlette.responses import Response

REQUEST_COUNT = Counter(
    "essl_http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
REQUEST_LATENCY = Histogram(
    "essl_http_request_duration_seconds", "HTTP request latency", ["method", "path"]
)

logger = setup_logging("api-gateway")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    logger.info("Starting ESSL API Gateway", env=settings.essl_env)

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured")

    yield

    await close_neo4j()
    await close_redis()
    logger.info("ESSL API Gateway shut down")


app = FastAPI(
    title="ESSL - Ecosystem Stress Test Lab",
    description="Integrated platform for financial, environmental, and enterprise ecosystem stress testing",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    import time

    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    path = request.url.path
    REQUEST_COUNT.labels(
        method=request.method, path=path, status=response.status_code
    ).inc()
    REQUEST_LATENCY.labels(method=request.method, path=path).observe(duration)

    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "code": "INTERNAL_ERROR"},
    )


app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(projects.router, prefix="/projects", tags=["projects"])
app.include_router(
    entities.router, prefix="/projects/{project_id}/entities", tags=["entities"]
)
app.include_router(
    dependencies.router,
    prefix="/projects/{project_id}/dependencies",
    tags=["dependencies"],
)
app.include_router(
    signals.router, prefix="/projects/{project_id}/signals", tags=["signals"]
)
app.include_router(
    scenarios.router, prefix="/projects/{project_id}/scenarios", tags=["scenarios"]
)
app.include_router(runs.router, prefix="/runs", tags=["runs"])
app.include_router(
    alerts.router, prefix="/projects/{project_id}/alerts", tags=["alerts"]
)
app.include_router(reports.router, prefix="/reports", tags=["reports"])


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    db_ok = await check_db_health()
    neo4j_ok = await check_neo4j_health()
    redis_ok = await check_redis_health()

    deps = {
        "postgres": "ok" if db_ok else "degraded",
        "neo4j": "ok" if neo4j_ok else "degraded",
        "redis": "ok" if redis_ok else "degraded",
    }

    overall = "ok" if all([db_ok, neo4j_ok, redis_ok]) else "degraded"

    return HealthResponse(
        status=overall,
        service="api-gateway",
        version="1.0.0",
        dependencies=deps,
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
=======
"""ESSL API Gateway - Main entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from app.routers import (
    alerts,
    auth,
    dependencies,
    entities,
    projects,
    reports,
    runs,
    scenarios,
    signals,
)
from essl_common.config import get_settings
from essl_common.database import check_db_health, get_engine
from essl_common.logging import setup_logging
from essl_common.models import Base, HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest
from starlette.responses import Response

REQUEST_COUNT = Counter(
    "essl_http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
REQUEST_LATENCY = Histogram(
    "essl_http_request_duration_seconds", "HTTP request latency", ["method", "path"]
)

logger = setup_logging("api-gateway")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    logger.info("Starting ESSL API Gateway", env=settings.essl_env)

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured")

    yield

    await close_neo4j()
    await close_redis()
    logger.info("ESSL API Gateway shut down")


app = FastAPI(
    title="ESSL - Ecosystem Stress Test Lab",
    description="Integrated platform for financial, environmental, and enterprise ecosystem stress testing",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    import time

    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    path = request.url.path
    REQUEST_COUNT.labels(
        method=request.method, path=path, status=response.status_code
    ).inc()
    REQUEST_LATENCY.labels(method=request.method, path=path).observe(duration)

    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "code": "INTERNAL_ERROR"},
    )


app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(projects.router, prefix="/projects", tags=["projects"])
app.include_router(
    entities.router, prefix="/projects/{project_id}/entities", tags=["entities"]
)
app.include_router(
    dependencies.router,
    prefix="/projects/{project_id}/dependencies",
    tags=["dependencies"],
)
app.include_router(
    signals.router, prefix="/projects/{project_id}/signals", tags=["signals"]
)
app.include_router(
    scenarios.router, prefix="/projects/{project_id}/scenarios", tags=["scenarios"]
)
app.include_router(runs.router, prefix="/runs", tags=["runs"])
app.include_router(
    alerts.router, prefix="/projects/{project_id}/alerts", tags=["alerts"]
)
app.include_router(reports.router, prefix="/reports", tags=["reports"])


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    db_ok = await check_db_health()
    neo4j_ok = await check_neo4j_health()
    redis_ok = await check_redis_health()

    deps = {
        "sql": "ok" if db_ok else "degraded",
        "neo4j": "ok" if neo4j_ok else "degraded",
        "redis": "ok" if redis_ok else "degraded",
    }

    overall = "ok" if all([db_ok, neo4j_ok, redis_ok]) else "degraded"

    return HealthResponse(
        status=overall,
        service="api-gateway",
        version="1.0.0",
        dependencies=deps,
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
