"""Pydantic models for the Quantum Sovereign Launcher."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ServiceStatus(str, Enum):
    PENDING = "pending"
    STARTING = "starting"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    SKIPPED = "skipped"


class LayerStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    HEALTHY = "healthy"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class LaunchPhase(str, Enum):
    PREFLIGHT = "preflight"
    LAUNCHING = "launching"
    HEALTHY = "healthy"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"


class HealthProbeType(str, Enum):
    HTTP = "http"
    TCP = "tcp"
    EXEC = "exec"
    NONE = "none"


class ServiceEntry(BaseModel):
    """A single service in the boot sequence."""

    name: str
    namespace: str = "default"
    deployment_name: Optional[str] = None  # defaults to name if not set
    health_path: str = "/health"
    health_port: int = 8080
    health_probe: HealthProbeType = HealthProbeType.HTTP
    expected_status: int = 200
    timeout_seconds: int = 120
    replicas: int = 1
    critical: bool = True  # if False, failure won't block next layer
    pnr_gated: bool = False  # requires PNR Armed state

    @property
    def k8s_name(self) -> str:
        return self.deployment_name or self.name


class LayerDefinition(BaseModel):
    """A dependency layer in the boot sequence."""

    layer: int
    name: str
    description: str = ""
    services: list[ServiceEntry] = Field(default_factory=list)
    parallel: bool = True  # services within layer boot in parallel
    gate_timeout_seconds: int = 300  # max wait for layer to be healthy


class BootSequence(BaseModel):
    """Full boot sequence configuration."""

    version: str = "7.7.7"
    name: str = "QuantumSovereignLauncher"
    layers: list[LayerDefinition] = Field(default_factory=list)
    pnr_preflight_url: str = ""
    servicebus_topic: str = "korenet-infrastructure-errors"


class HealthResult(BaseModel):
    """Result of a health check against a service."""

    service_name: str
    namespace: str
    healthy: bool
    status_code: Optional[int] = None
    latency_ms: float = 0.0
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceState(BaseModel):
    """Runtime state of a service during launch."""

    entry: ServiceEntry
    status: ServiceStatus = ServiceStatus.PENDING
    health: Optional[HealthResult] = None
    attempts: int = 0
    started_at: Optional[datetime] = None
    healthy_at: Optional[datetime] = None


class LayerState(BaseModel):
    """Runtime state of a layer during launch."""

    definition: LayerDefinition
    status: LayerStatus = LayerStatus.PENDING
    services: list[ServiceState] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class LaunchState(BaseModel):
    """Global launch state."""

    phase: LaunchPhase = LaunchPhase.PREFLIGHT
    layers: list[LayerState] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    correlation_id: str = ""
    total_services: int = 0
    healthy_services: int = 0

    @property
    def readiness_pct(self) -> float:
        if self.total_services == 0:
            return 0.0
        return (self.healthy_services / self.total_services) * 100.0


class LaunchEvent(BaseModel):
    """Event published to Service Bus during launch lifecycle."""

    correlation_id: str
    event_type: str  # e.g. "launch.started", "layer.healthy", "service.failed"
    severity: str = "INFO"
    source: str = "quantum-sovereign-launcher"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    layer: Optional[int] = None
    service: Optional[str] = None
    detail: dict = Field(default_factory=dict)
