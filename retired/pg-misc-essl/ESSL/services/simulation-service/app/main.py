<<<<<<< origin/main
"""ESSL Simulation Service - Scenario execution, cascade simulations, Monte Carlo."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from app.routers import simulation
from essl_common.auth import get_current_user
from essl_common.config import get_settings
from essl_common.database import check_db_health
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest
from pydantic import BaseModel, Field
from starlette.responses import Response

logger = setup_logging("simulation-service")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Simulation Service")
    yield
    await close_neo4j()
    await close_redis()
    logger.info("Simulation Service shut down")


app = FastAPI(
    title="ESSL Simulation Service",
    description="Cascade simulation and Monte Carlo engine",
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

app.include_router(simulation.router, prefix="/simulation", tags=["simulation"])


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
        status=overall, service="simulation-service", dependencies=deps
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
=======
"""ESSL Simulation Service - Scenario execution, cascade simulations, Monte Carlo."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from app.routers import simulation
from essl_common.auth import get_current_user
from essl_common.config import get_settings
from essl_common.database import check_db_health
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse
from essl_common.neo4j_client import check_neo4j_health, close_neo4j
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest
from pydantic import BaseModel, Field
from starlette.responses import Response

logger = setup_logging("simulation-service")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Simulation Service")
    yield
    await close_neo4j()
    await close_redis()
    logger.info("Simulation Service shut down")


app = FastAPI(
    title="ESSL Simulation Service",
    description="Cascade simulation and Monte Carlo engine",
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

app.include_router(simulation.router, prefix="/simulation", tags=["simulation"])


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
        status=overall, service="simulation-service", dependencies=deps
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
