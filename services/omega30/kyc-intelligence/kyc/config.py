"""Runtime configuration for the KYC / CDD Lifecycle Intelligence service."""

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
    service_name: str = "omega30-kyc-intelligence"
    version: str = "1.0.0"

    # ---- Upstream KYC/CDD case source (read-only metadata only) ----------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("KYC_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("KYC_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega30-kyc-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("KYC_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("KYC_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("KYC_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "KYC_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KYC_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("KYC_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("KYC_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "KYC_ERROR_TOPIC", "korenet-compliance-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("KYC_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("KYC_PG_MAX_POOL", 8))

    # ---- Lifecycle scoring tuning ----------------------------------------
    # Re-KYC review cycle (days) by risk rating.
    review_cycle_high_days: int = field(
        default_factory=lambda: _get_int("KYC_REVIEW_CYCLE_HIGH_DAYS", 365)
    )
    review_cycle_medium_days: int = field(
        default_factory=lambda: _get_int("KYC_REVIEW_CYCLE_MEDIUM_DAYS", 730)
    )
    review_cycle_low_days: int = field(
        default_factory=lambda: _get_int("KYC_REVIEW_CYCLE_LOW_DAYS", 1095)
    )
    # Days-to-review at/below this (and >= 0) => REVIEW_DUE.
    review_warn_days: int = field(
        default_factory=lambda: _get_int("KYC_REVIEW_WARN_DAYS", 30)
    )
    # Days-to-doc-expiry at/below this (and >= 0) => DOC_EXPIRING.
    doc_expiry_warn_days: int = field(
        default_factory=lambda: _get_int("KYC_DOC_EXPIRY_WARN_DAYS", 30)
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

    def review_cycle_days(self, risk_rating: str) -> int:
        mapping = {
            "HIGH": self.review_cycle_high_days,
            "MEDIUM": self.review_cycle_medium_days,
            "LOW": self.review_cycle_low_days,
        }
        return mapping.get(risk_rating, self.review_cycle_medium_days)


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
