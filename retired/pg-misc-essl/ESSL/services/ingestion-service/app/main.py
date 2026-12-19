<<<<<<< origin/main
"""ESSL Ingestion Service - Accept signals/events, validate, publish to bus."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from essl_common.auth import get_current_user
from essl_common.bus import get_event_bus
from essl_common.config import get_settings
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse, SignalType
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, generate_latest
from pydantic import BaseModel, Field
from starlette.responses import Response

logger = setup_logging("ingestion-service")

SIGNALS_INGESTED = Counter(
    "essl_signals_ingested_total", "Total signals ingested", ["signal_type"]
)
SIGNALS_REJECTED = Counter(
    "essl_signals_rejected_total", "Total signals rejected", ["reason"]
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Ingestion Service")
    yield
    await close_redis()
    logger.info("Ingestion Service shut down")


app = FastAPI(
    title="ESSL Ingestion Service",
    description="Signal and event ingestion with validation and bus publishing",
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


class SignalIngest(BaseModel):
    entity_id: str | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BatchIngestRequest(BaseModel):
    project_id: str
    signals: list[SignalIngest]


class IngestResponse(BaseModel):
    accepted: int
    rejected: int
    signal_ids: list[str]
    errors: list[str]


@app.post("/ingest", response_model=IngestResponse)
async def ingest_signals(
    body: BatchIngestRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> IngestResponse:
    settings = get_settings()
    bus = get_event_bus()
    accepted = 0
    rejected = 0
    signal_ids: list[str] = []
    errors: list[str] = []

    for i, signal in enumerate(body.signals):
        try:
            if signal.value is None:
                errors.append(f"Signal {i}: value is required")
                rejected += 1
                SIGNALS_REJECTED.labels(reason="missing_value").inc()
                continue

            if signal.confidence < 0 or signal.confidence > 1:
                errors.append(f"Signal {i}: confidence must be between 0 and 1")
                rejected += 1
                SIGNALS_REJECTED.labels(reason="invalid_confidence").inc()
                continue

            signal_id = str(uuid.uuid4())
            bus.publish(
                topic=settings.kafka_topic_signals,
                key=signal_id,
                data={
                    "signal_id": signal_id,
                    "project_id": body.project_id,
                    "entity_id": signal.entity_id,
                    "signal_type": signal.signal_type.value,
                    "timestamp": signal.timestamp.isoformat(),
                    "value": signal.value,
                    "unit": signal.unit,
                    "source": signal.source,
                    "confidence": signal.confidence,
                    "metadata": signal.metadata,
                },
            )
            signal_ids.append(signal_id)
            accepted += 1
            SIGNALS_INGESTED.labels(signal_type=signal.signal_type.value).inc()

        except Exception as e:
            errors.append(f"Signal {i}: {str(e)}")
            rejected += 1
            SIGNALS_REJECTED.labels(reason="publish_error").inc()

    logger.info(
        "Batch ingestion complete",
        accepted=accepted,
        rejected=rejected,
        project_id=body.project_id,
    )
    return IngestResponse(
        accepted=accepted, rejected=rejected, signal_ids=signal_ids, errors=errors
    )


@app.post("/ingest/single")
async def ingest_single_signal(
    project_id: str,
    body: SignalIngest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    settings = get_settings()
    bus = get_event_bus()
    signal_id = str(uuid.uuid4())

    bus.publish(
        topic=settings.kafka_topic_signals,
        key=signal_id,
        data={
            "signal_id": signal_id,
            "project_id": project_id,
            "entity_id": body.entity_id,
            "signal_type": body.signal_type.value,
            "timestamp": body.timestamp.isoformat(),
            "value": body.value,
            "unit": body.unit,
            "source": body.source,
            "confidence": body.confidence,
            "metadata": body.metadata,
        },
    )
    SIGNALS_INGESTED.labels(signal_type=body.signal_type.value).inc()
    return {"signal_id": signal_id, "status": "accepted"}


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    redis_ok = await check_redis_health()
    bus_ok = False
    try:
        bus = get_event_bus()
        bus_ok = bus.check_health()
    except Exception:
        pass

    deps = {
        "redis": "ok" if redis_ok else "degraded",
        "kafka": "ok" if bus_ok else "degraded",
    }
    overall = "ok" if all([redis_ok, bus_ok]) else "degraded"
    return HealthResponse(
        status=overall, service="ingestion-service", dependencies=deps
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
=======
"""ESSL Ingestion Service - Accept signals/events, validate, publish to bus."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from essl_common.auth import get_current_user
from essl_common.bus import get_event_bus
from essl_common.config import get_settings
from essl_common.logging import setup_logging
from essl_common.models import HealthResponse, SignalType
from essl_common.redis_client import check_redis_health, close_redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, generate_latest
from pydantic import BaseModel, Field
from starlette.responses import Response

logger = setup_logging("ingestion-service")

SIGNALS_INGESTED = Counter(
    "essl_signals_ingested_total", "Total signals ingested", ["signal_type"]
)
SIGNALS_REJECTED = Counter(
    "essl_signals_rejected_total", "Total signals rejected", ["reason"]
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting ESSL Ingestion Service")
    yield
    await close_redis()
    logger.info("Ingestion Service shut down")


app = FastAPI(
    title="ESSL Ingestion Service",
    description="Signal and event ingestion with validation and bus publishing",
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


class SignalIngest(BaseModel):
    entity_id: str | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BatchIngestRequest(BaseModel):
    project_id: str
    signals: list[SignalIngest]


class IngestResponse(BaseModel):
    accepted: int
    rejected: int
    signal_ids: list[str]
    errors: list[str]


@app.post("/ingest", response_model=IngestResponse)
async def ingest_signals(
    body: BatchIngestRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> IngestResponse:
    settings = get_settings()
    bus = get_event_bus()
    accepted = 0
    rejected = 0
    signal_ids: list[str] = []
    errors: list[str] = []

    for i, signal in enumerate(body.signals):
        try:
            if signal.value is None:
                errors.append(f"Signal {i}: value is required")
                rejected += 1
                SIGNALS_REJECTED.labels(reason="missing_value").inc()
                continue

            if signal.confidence < 0 or signal.confidence > 1:
                errors.append(f"Signal {i}: confidence must be between 0 and 1")
                rejected += 1
                SIGNALS_REJECTED.labels(reason="invalid_confidence").inc()
                continue

            signal_id = str(uuid.uuid4())
            bus.publish(
                topic=settings.kafka_topic_signals,
                key=signal_id,
                data={
                    "signal_id": signal_id,
                    "project_id": body.project_id,
                    "entity_id": signal.entity_id,
                    "signal_type": signal.signal_type.value,
                    "timestamp": signal.timestamp.isoformat(),
                    "value": signal.value,
                    "unit": signal.unit,
                    "source": signal.source,
                    "confidence": signal.confidence,
                    "metadata": signal.metadata,
                },
            )
            signal_ids.append(signal_id)
            accepted += 1
            SIGNALS_INGESTED.labels(signal_type=signal.signal_type.value).inc()

        except Exception as e:
            errors.append(f"Signal {i}: {str(e)}")
            rejected += 1
            SIGNALS_REJECTED.labels(reason="publish_error").inc()

    logger.info(
        "Batch ingestion complete",
        accepted=accepted,
        rejected=rejected,
        project_id=body.project_id,
    )
    return IngestResponse(
        accepted=accepted, rejected=rejected, signal_ids=signal_ids, errors=errors
    )


@app.post("/ingest/single")
async def ingest_single_signal(
    project_id: str,
    body: SignalIngest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    settings = get_settings()
    bus = get_event_bus()
    signal_id = str(uuid.uuid4())

    bus.publish(
        topic=settings.kafka_topic_signals,
        key=signal_id,
        data={
            "signal_id": signal_id,
            "project_id": project_id,
            "entity_id": body.entity_id,
            "signal_type": body.signal_type.value,
            "timestamp": body.timestamp.isoformat(),
            "value": body.value,
            "unit": body.unit,
            "source": body.source,
            "confidence": body.confidence,
            "metadata": body.metadata,
        },
    )
    SIGNALS_INGESTED.labels(signal_type=body.signal_type.value).inc()
    return {"signal_id": signal_id, "status": "accepted"}


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    redis_ok = await check_redis_health()
    bus_ok = False
    try:
        bus = get_event_bus()
        bus_ok = bus.check_health()
    except Exception:
        pass

    deps = {
        "redis": "ok" if redis_ok else "degraded",
        "kafka": "ok" if bus_ok else "degraded",
    }
    overall = "ok" if all([redis_ok, bus_ok]) else "degraded"
    return HealthResponse(
        status=overall, service="ingestion-service", dependencies=deps
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type="text/plain")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
