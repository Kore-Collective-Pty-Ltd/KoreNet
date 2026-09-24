"""Runtime configuration for the Churn & Retention Intelligence service
(Omega 40 #43)."""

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
    service_name: str = "omega40-churn-intelligence"
    version: str = "1.0.0"

    # ---- Upstream churn/retention stats source (read-only) ---------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CHURN_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CHURN_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega40-churn-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CHURN_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CHURN_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CHURN_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CHURN_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CHURN_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CHURN_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("CHURN_EVENT_TOPIC", "sentinel-events")
    )
    # Churn intelligence is platform-tier: errors route to infrastructure errors.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CHURN_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CHURN_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CHURN_PG_MAX_POOL", 8))

    # ---- Churn / retention scoring tuning --------------------------------
    # Churn-risk ceiling: at/above it a customer is FAILING (high churn risk).
    risk_ceiling: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_RISK_CEILING", "0.5")
    )
    # Dormancy baseline (days inactive): beyond it a customer is dormant.
    dormancy_days: int = field(
        default_factory=lambda: _get_int("CHURN_DORMANCY_DAYS", 45)
    )
    # Cohort retention drift (period-over-period decay) ceiling; above -> review.
    retention_drift_ceiling: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_RETENTION_DRIFT_CEILING", "0.15")
    )
    # Monetary value floor at/above which a customer is VIP (escalate at risk).
    vip_value_floor: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_VIP_VALUE_FLOOR", "10000")
    )
    # Fraction of the dormancy baseline at/above which recency is "warning"
    # (rising dormancy -> DEGRADED even though not yet dormant).
    recency_warn_ratio: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_RECENCY_WARN_RATIO", "0.8")
    )
    # Activity-frequency decline fraction ceiling; above it -> DEGRADED.
    max_frequency_decline: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_MAX_FREQUENCY_DECLINE", "0.5")
    )
    # Monetary decline fraction ceiling; above it -> DEGRADED.
    max_monetary_decline: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_MAX_MONETARY_DECLINE", "0.5")
    )
    # Engagement floor (0..1); below it engagement is depressed -> DEGRADED.
    min_engagement: Decimal = field(
        default_factory=lambda: _get_decimal("CHURN_MIN_ENGAGEMENT", "0.5")
    )
    # Tenure baseline (days): below it loyalty is unproven (new-customer churn
    # variance proxy); at/above it the tenure risk is zero.
    tenure_baseline_days: int = field(
        default_factory=lambda: _get_int("CHURN_TENURE_BASELINE_DAYS", 90)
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
