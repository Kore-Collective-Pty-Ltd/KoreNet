"""Runtime configuration for the Customer Journey / CX Intelligence service
(Omega 40 #42)."""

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
    service_name: str = "omega40-cx-intelligence"
    version: str = "1.0.0"

    # ---- Upstream journey-funnel source (read-only) ----------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CX_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CX_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega40-cx-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CX_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CX_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CX_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CX_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CX_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CX_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("CX_EVENT_TOPIC", "sentinel-events")
    )
    # CX intelligence is platform-tier: errors route to infrastructure errors.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CX_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CX_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CX_PG_MAX_POOL", 8))

    # ---- CX journey SLA / scoring tuning ---------------------------------
    # Activation-rate floor: below it a funnel is FAILING (activation SLA miss).
    min_activation_rate: Decimal = field(
        default_factory=lambda: _get_decimal("CX_MIN_ACTIVATION_RATE", "0.60")
    )
    # Per-stage drop-off ceiling: worst stage over it -> FAILING (drop-off SLA).
    max_dropoff_rate: Decimal = field(
        default_factory=lambda: _get_decimal("CX_MAX_DROPOFF_RATE", "0.30")
    )
    # Friction density ceiling (friction events per entrant); above it -> DEGRADED.
    friction_ceiling: Decimal = field(
        default_factory=lambda: _get_decimal("CX_FRICTION_CEILING", "0.20")
    )
    # Time-to-value ceiling (hours to reach the activation stage); above it ->
    # DEGRADED.
    max_time_to_value_hours: Decimal = field(
        default_factory=lambda: _get_decimal("CX_MAX_TIME_TO_VALUE_HOURS", "48")
    )
    # End-to-end conversion floor; below it the funnel is weak (DEGRADED,
    # outreach proposed).
    min_conversion_rate: Decimal = field(
        default_factory=lambda: _get_decimal("CX_MIN_CONVERSION_RATE", "0.40")
    )
    # Fraction of the drop-off ceiling at/above which a stage is "warning"
    # (DEGRADED even though not yet breaching).
    dropoff_warn_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("CX_DROPOFF_WARN_RATIO", "0.80")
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
