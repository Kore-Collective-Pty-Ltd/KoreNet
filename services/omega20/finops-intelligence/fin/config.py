"""Runtime configuration for the Platform FinOps Intelligence service."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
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


def _get_decimal(name: str, default: str) -> Decimal:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return Decimal(default)
    try:
        return Decimal(raw)
    except Exception:
        return Decimal(default)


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
    service_name: str = "omega20-finops-intelligence"
    version: str = "1.0.0"

    # ---- Upstream cost/usage source (read-only) --------------------------
    cost_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("FIN_COST_API_BASE_URL") or "").strip()
        or None
    )
    cost_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("FIN_COST_API_BEARER") or "").strip() or None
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
            "KORENET_JWT_SUBJECT", "omega20-finops-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("FIN_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("FIN_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("FIN_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "FIN_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("FIN_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("FIN_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("FIN_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "FIN_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("FIN_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("FIN_PG_MAX_POOL", 8))

    # ---- FinOps scoring tuning -------------------------------------------
    # Utilization (P95) below this fraction => rightsizing candidate.
    rightsize_util_ceiling: float = field(
        default_factory=lambda: _get_float("FIN_RIGHTSIZE_UTIL_CEILING", 0.4)
    )
    # Utilization (P95) below this fraction (and idle hours high) => deallocate.
    deallocate_util_ceiling: float = field(
        default_factory=lambda: _get_float("FIN_DEALLOCATE_UTIL_CEILING", 0.05)
    )
    # Idle-hours fraction of the month above which a resource is "idle".
    idle_hours_fraction: float = field(
        default_factory=lambda: _get_float("FIN_IDLE_HOURS_FRACTION", 0.95)
    )
    # Cost-anomaly: actual/expected ratio above this => anomaly.
    anomaly_ratio: float = field(
        default_factory=lambda: _get_float("FIN_ANOMALY_RATIO", 1.5)
    )
    # Commitment coverage floor (fraction) below which a purchase is proposed.
    commitment_coverage_floor: float = field(
        default_factory=lambda: _get_float("FIN_COMMITMENT_COVERAGE_FLOOR", 0.7)
    )
    # Minimum monthly saving (in reporting currency) to surface a recommendation.
    min_saving_threshold: Decimal = field(
        default_factory=lambda: _get_decimal("FIN_MIN_SAVING_THRESHOLD", "5")
    )
    reporting_currency: str = field(
        default_factory=lambda: os.getenv("FIN_REPORTING_CURRENCY", "USD")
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
