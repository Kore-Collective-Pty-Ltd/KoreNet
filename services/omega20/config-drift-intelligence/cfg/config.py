"""Runtime configuration for the Config Drift Intelligence service (Omega 20 #29)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional, Tuple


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


def _get_csv(name: str, default: str) -> Tuple[str, ...]:
    raw = os.getenv(name)
    value = raw if raw is not None and raw.strip() else default
    return tuple(sorted({p.strip() for p in value.split(",") if p.strip()}))


@dataclass(frozen=True)
class Settings:
    service_name: str = "omega20-config-drift-intelligence"
    version: str = "1.0.0"

    # ---- Upstream desired/actual config source (read-only) ---------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega20-config-drift-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CFG_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CFG_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CFG_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CFG_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CFG_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("CFG_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CFG_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CFG_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CFG_PG_MAX_POOL", 8))

    # ---- Drift scoring tuning --------------------------------------------
    # Keys present in actual but absent from desired count as drift when true.
    treat_extra_as_drift: bool = field(
        default_factory=lambda: _get_bool("CFG_TREAT_EXTRA_AS_DRIFT", True)
    )
    # Keys ignored on both sides (noisy/server-managed fields).
    ignore_keys: Tuple[str, ...] = field(
        default_factory=lambda: _get_csv(
            "CFG_IGNORE_KEYS",
            "status,lastAppliedConfiguration,resourceVersion,generation,uid,creationTimestamp",
        )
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
