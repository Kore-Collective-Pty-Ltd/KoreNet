"""LiVinci Codex orchestrator - ML/AI model registry and fleet orchestration runtime."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from security import FleetSecurity, install_fleet_security

try:
    import agent_self_heartbeat as _agent_self_heartbeat
except ImportError:  # pragma: no cover - copied into the production image
    _agent_self_heartbeat = None

app = FastAPI(
    title="LiVinci Codex Orchestrator",
    version="7.7.7",
    description="Sovereign ML orchestration for KoreNet fleet intelligence",
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    response.headers.setdefault(
        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
    )
    return response


install_fleet_security(
    app, FleetSecurity("livinci-orchestrator", "LIVINCI_ORCHESTRATOR")
)

MLFLOW_URI = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
KAFKA_BROKERS = os.getenv("KAFKA_BROKERS", "kafka-broker:9092")
REDIS_URL = os.getenv(
    "REDIS_URL", "rediss://korenet-redis.redis.cache.windows.net:6380"
)
MODEL_REGISTRY_URL = os.getenv("MODEL_REGISTRY_URL", "http://model-registry:8080")

if _agent_self_heartbeat is not None:
    _agent_self_heartbeat.start_agent_self_heartbeat("livinci-codex")


class OrchestrationRequest(BaseModel):
    correlation_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    workflow_id: str
    model_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class OrchestrationResult(BaseModel):
    success: bool
    correlation_id: str
    workflow_id: str
    model_id: str | None = None
    evidence_seal: str
    timestamp: str


class ModelDeployRequest(BaseModel):
    model_id: str
    version: str
    correlation_id: str = Field(default_factory=lambda: uuid.uuid4().hex)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "healthy",
        "service": "livinci-orchestrator",
        "mlflow": MLFLOW_URI,
        "kafka": KAFKA_BROKERS,
        "redis": REDIS_URL.split("@")[-1] if "@" in REDIS_URL else REDIS_URL,
        "model_registry": MODEL_REGISTRY_URL,
    }


@app.get("/health/ready")
async def readiness() -> dict[str, Any]:
    return {"ready": True, "service": "livinci-orchestrator"}


@app.get("/health/live")
async def liveness() -> dict[str, Any]:
    return {"status": "live", "service": "livinci-orchestrator"}


@app.get("/api/v1/models")
async def list_models() -> dict[str, Any]:
    return {
        "models": [
            {"id": "korenet-risk-forecaster", "version": "7.7.7", "status": "ACTIVE"},
            {
                "id": "settlement-outcome-predictor",
                "version": "7.7.7",
                "status": "ACTIVE",
            },
            {"id": "symbolic-reasoning-codex", "version": "7.7.7", "status": "ACTIVE"},
        ],
        "registry": MODEL_REGISTRY_URL,
    }


@app.post("/api/v1/orchestrate", response_model=OrchestrationResult)
async def orchestrate(request: OrchestrationRequest) -> OrchestrationResult:
    if not request.workflow_id:
        raise HTTPException(status_code=400, detail="workflow_id is required")

    seal_input = f"{request.correlation_id}:{request.workflow_id}:{request.model_id or 'default'}"
    evidence_seal = uuid.uuid5(uuid.NAMESPACE_URL, seal_input).hex

    return OrchestrationResult(
        success=True,
        correlation_id=request.correlation_id,
        workflow_id=request.workflow_id,
        model_id=request.model_id,
        evidence_seal=evidence_seal,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.post("/api/v1/models/deploy")
async def deploy_model(request: ModelDeployRequest) -> dict[str, Any]:
    return {
        "success": True,
        "correlation_id": request.correlation_id,
        "model_id": request.model_id,
        "version": request.version,
        "deployed_at": datetime.now(timezone.utc).isoformat(),
        "registry": MODEL_REGISTRY_URL,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
