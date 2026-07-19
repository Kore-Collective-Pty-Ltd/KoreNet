"""Runtime configuration for the Corridor Performance Intelligence service
(Omega 40 #41)."""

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
    service_name: str = "omega40-corridor-intelligence"
    version: str = "1.0.0"

    # ---- Upstream corridor stats source (read-only) ----------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("COR_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("COR_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega40-corridor-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("COR_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("COR_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("COR_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "COR_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("COR_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("COR_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("COR_EVENT_TOPIC", "sentinel-events")
    )
    # Corridor performance is platform-tier: errors route to infrastructure errors.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "COR_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("COR_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("COR_PG_MAX_POOL", 8))

    # ---- Corridor SLA / scoring tuning -----------------------------------
    # Success-rate floor: below it a corridor is FAILING (reliability SLA miss).
    min_success_rate: Decimal = field(
        default_factory=lambda: _get_decimal("COR_MIN_SUCCESS_RATE", "0.98")
    )
    # p95 latency (ms) ceiling: above it a corridor is FAILING (latency SLA miss).
    max_p95_latency_ms: int = field(
        default_factory=lambda: _get_int("COR_MAX_P95_LATENCY_MS", 5000)
    )
    # FX spread (bps) ceiling: above it the corridor is uncompetitive (DEGRADED).
    max_fx_spread_bps: Decimal = field(
        default_factory=lambda: _get_decimal("COR_MAX_FX_SPREAD_BPS", "50")
    )
    # Cost ratio ceiling (fee/cost as a fraction of amount); above it -> DEGRADED.
    cost_ceiling_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("COR_COST_CEILING_RATIO", "0.02")
    )
    # Tail-latency ratio (p99/p50) at/above which reliability variance is
    # elevated (DEGRADED, throttle proposed).
    max_tail_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("COR_MAX_TAIL_RATIO", "3.0")
    )
    # Fraction of the p95 target at/above which latency is "warning" (DEGRADED
    # even though not yet breaching).
    latency_warn_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("COR_LATENCY_WARN_RATIO", "0.8")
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
