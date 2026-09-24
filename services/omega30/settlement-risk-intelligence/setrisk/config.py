"""Runtime configuration for the Settlement & Payment Risk Intelligence service
(Omega 30 #40)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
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


def _get_decimal(name: str, default: str) -> Decimal:
    raw = os.getenv(name)
    value = raw if raw is not None and raw.strip() else default
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        return Decimal(default)


@dataclass(frozen=True)
class Settings:
    service_name: str = "omega30-settlement-risk-intelligence"
    version: str = "1.0.0"

    # ---- Upstream settlement source (read-only) --------------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("SETRISK_METRICS_API_BASE_URL") or ""
        ).strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("SETRISK_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega30-settlement-risk-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("SETRISK_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("SETRISK_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("SETRISK_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "SETRISK_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("SETRISK_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("SETRISK_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("SETRISK_EVENT_TOPIC", "sentinel-events")
    )
    # Settlement-tier service: errors route to settlement errors.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "SETRISK_ERROR_TOPIC", "korenet-settlement-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("SETRISK_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("SETRISK_PG_MAX_POOL", 8))

    # ---- Risk tuning -----------------------------------------------------
    # Herstatt principal exposure (in the sold currency) at/above which an
    # obligation is CRITICAL.
    material_exposure: Decimal = field(
        default_factory=lambda: _get_decimal("SETRISK_MATERIAL_EXPOSURE", "1000000")
    )
    # Hours-to-cutoff at/below which an unconfirmed leg is a HIGH fail risk.
    fail_cutoff_hours: float = field(
        default_factory=lambda: _get_float("SETRISK_FAIL_CUTOFF_HOURS", 2.0)
    )
    # Hours-to-cutoff at/below which an unconfirmed leg is a MEDIUM fail risk.
    warn_cutoff_hours: float = field(
        default_factory=lambda: _get_float("SETRISK_WARN_CUTOFF_HOURS", 12.0)
    )
    # Settlement-timing gap (hours) at/above which timing risk is flagged.
    timing_gap_hours: float = field(
        default_factory=lambda: _get_float("SETRISK_TIMING_GAP_HOURS", 5.0)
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
