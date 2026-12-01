"""Runtime configuration for the Delivery Intelligence service (Omega 40)."""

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
    service_name: str = "omega40-delivery-intelligence"
    version: str = "1.0.0"

    # ---- Upstream shipment-snapshot source (read-only) --------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("DELIVERY_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("DELIVERY_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega40-delivery-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("DELIVERY_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("DELIVERY_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("DELIVERY_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "DELIVERY_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("DELIVERY_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("DELIVERY_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("DELIVERY_EVENT_TOPIC", "sentinel-events")
    )
    # Delivery intelligence is platform-tier: errors route to infrastructure errors.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "DELIVERY_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (SQL Server, optional) -------------------------------
    sql_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_SQL_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    sql_min_pool: int = field(default_factory=lambda: _get_int("DELIVERY_SQL_MIN_POOL", 1))
    sql_max_pool: int = field(default_factory=lambda: _get_int("DELIVERY_SQL_MAX_POOL", 8))

    # ---- Delivery SLA / scoring tuning ------------------------------------
    # Max acceptable transit time (hours, shippedAt -> deliveredAt). A
    # delivered shipment over it is DEGRADED; an in-transit shipment whose age
    # exceeds it is DEGRADED (overdue).
    max_transit_hours: Decimal = field(
        default_factory=lambda: _get_decimal("DELIVERY_MAX_TRANSIT_HOURS", "72")
    )
    # Fraction of max_transit_hours at/above which an in-transit shipment is
    # flagged "at risk" in views (still HEALTHY unless over the ceiling).
    transit_warn_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("DELIVERY_TRANSIT_WARN_RATIO", "0.80")
    )
    # Snapshot staleness ceiling: a capturedAt older than this many minutes
    # marks the whole report DEGRADED (data may be stale).
    max_snapshot_age_minutes: int = field(
        default_factory=lambda: _get_int("DELIVERY_MAX_SNAPSHOT_AGE_MINUTES", 60)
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
        return self.sql_connection_string is not None


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
