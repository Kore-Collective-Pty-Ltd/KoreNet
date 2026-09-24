"""Runtime configuration for the Carbon / Sustainability Intelligence service."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _get_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    service_name: str = "omega20-carbon-intelligence"
    version: str = "1.0.0"

    # ---- Upstream telemetry / grid-intensity source (read-only) ----------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CARB_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CARB_METRICS_API_BEARER") or "").strip()
        or None
    )
    korenet_jwt_secret: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_SECRET") or "").strip() or None
    )
    korenet_jwt_issuer: str = field(
        default_factory=lambda: os.getenv("KORENET_JWT_ISSUER", "korenet.cloud")
    )
    korenet_jwt_audience: str = field(
        default_factory=lambda: os.getenv("KORENET_JWT_AUDIENCE", "api.korenet.cloud")
    )
    korenet_jwt_subject: str = field(
        default_factory=lambda: os.getenv(
            "KORENET_JWT_SUBJECT", "omega20-carbon-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CARB_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CARB_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CARB_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CARB_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CARB_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CARB_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    teams_webhook_url: str = field(
        default_factory=lambda: (os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("CARB_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CARB_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CARB_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CARB_PG_MAX_POOL", 8))

    # ---- Carbon model tuning (energy -> kgCO2e) --------------------------
    # Estimated power draw per vCPU-hour of real utilisation, in watts.
    watts_per_vcpu: float = field(
        default_factory=lambda: _get_float("CARB_WATTS_PER_VCPU", 12.0)
    )
    # Estimated power draw per GiB of provisioned memory, in watts.
    watts_per_gib_mem: float = field(
        default_factory=lambda: _get_float("CARB_WATTS_PER_GIB_MEM", 0.38)
    )
    # Datacentre Power Usage Effectiveness multiplier.
    default_pue: float = field(default_factory=lambda: _get_float("CARB_PUE", 1.2))
    # Grid carbon intensity used when a region declares none (gCO2e/kWh).
    default_grid_intensity: float = field(
        default_factory=lambda: _get_float("CARB_DEFAULT_GRID_INTENSITY", 450.0)
    )
    # A workload footprint (kgCO2e for the window) above this is HIGH.
    high_carbon_kg_threshold: float = field(
        default_factory=lambda: _get_float("CARB_HIGH_CARBON_KG_THRESHOLD", 10.0)
    )
    # Region renewable fraction at/below this makes a workload a move candidate.
    renewable_floor: float = field(
        default_factory=lambda: _get_float("CARB_RENEWABLE_FLOOR", 0.5)
    )
    # Minimum kgCO2e saving to surface a reschedule recommendation.
    reschedule_saving_floor_kg: float = field(
        default_factory=lambda: _get_float("CARB_RESCHEDULE_SAVING_FLOOR_KG", 1.0)
    )

    # ---- Telemetry --------------------------------------------------------
    otel_exporter_endpoint: Optional[str] = field(
        default_factory=lambda: (os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or "").strip()
        or None
    )
    app_insights_connection: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING") or ""
        ).strip()
        or None
    )

    health_port: int = field(default_factory=lambda: _get_int("HEALTH_PORT", 8080))

    @property
    def persistence_enabled(self) -> bool:
        return self.pg_connection_string is not None


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
