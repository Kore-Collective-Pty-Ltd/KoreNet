"""Runtime configuration for the Self-Healing Infrastructure service.

Environment-driven. Secrets are sourced from the environment (Key Vault CSI /
Workload Identity in production) and never hardcoded. Missing required security
material fails closed at request time.
"""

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
    service_name: str = "omega10-self-healing"
    version: str = "1.0.0"

    # ---- Upstream platform health (read-only) ----------------------------
    # The control-plane / platform health API SHI reads. When unset, SHI still
    # serves POST /analyze (caller-supplied signals) for backtest/what-if.
    health_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("SHI_HEALTH_API_BASE_URL") or "").strip()
        or None
    )
    health_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("SHI_HEALTH_API_BEARER") or "").strip()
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
        default_factory=lambda: os.getenv("KORENET_JWT_SUBJECT", "omega10-self-healing")
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("SHI_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("SHI_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("SHI_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "SHI_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("SHI_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("SHI_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("SHI_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "SHI_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("SHI_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("SHI_PG_MAX_POOL", 8))

    # ---- Detection tuning ------------------------------------------------
    # Health score below which a service is UNHEALTHY / requires attention.
    unhealthy_threshold: float = field(
        default_factory=lambda: _get_float("SHI_UNHEALTHY_THRESHOLD", 0.6)
    )
    degraded_threshold: float = field(
        default_factory=lambda: _get_float("SHI_DEGRADED_THRESHOLD", 0.8)
    )
    # Robust z-score (MAD) above which a metric point is anomalous.
    anomaly_z_threshold: float = field(
        default_factory=lambda: _get_float("SHI_ANOMALY_Z_THRESHOLD", 3.5)
    )
    # Event-flow staleness (seconds) beyond which a topic is considered silent.
    event_staleness_seconds: int = field(
        default_factory=lambda: _get_int("SHI_EVENT_STALENESS_SECONDS", 300)
    )
    # Restart count over the window that flags a crash-loop.
    crashloop_restart_threshold: int = field(
        default_factory=lambda: _get_int("SHI_CRASHLOOP_RESTART_THRESHOLD", 3)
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
