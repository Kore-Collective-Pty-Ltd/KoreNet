"""Runtime configuration for the Vendor Spend Intelligence service (Omega 20 #26)."""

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
    service_name: str = "omega20-vendor-intelligence"
    version: str = "1.0.0"

    # ---- Upstream vendor-spend/licensing source (read-only) --------------
    spend_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("VEN_SPEND_API_BASE_URL") or "").strip()
        or None
    )
    spend_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("VEN_SPEND_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega20-vendor-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("VEN_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("VEN_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("VEN_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "VEN_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("VEN_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("VEN_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("VEN_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "VEN_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("VEN_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("VEN_PG_MAX_POOL", 8))

    # ---- Licensing/spend scoring tuning ----------------------------------
    # Default renewal review window (days) when a license does not declare one.
    default_renewal_review_window_days: int = field(
        default_factory=lambda: _get_int("VEN_DEFAULT_RENEWAL_REVIEW_WINDOW_DAYS", 60)
    )
    # Idle-seat fraction at/above this => utilisation FAIL.
    underutilisation_ceiling: float = field(
        default_factory=lambda: _get_float("VEN_UNDERUTILISATION_CEILING", 0.4)
    )
    # Idle-seat fraction at/above this (but below ceiling) => utilisation WARN.
    underutilisation_warn: float = field(
        default_factory=lambda: _get_float("VEN_UNDERUTILISATION_WARN", 0.15)
    )
    # Seat deviation from need at/above this => rightsizing FAIL.
    rightsizing_tolerance: float = field(
        default_factory=lambda: _get_float("VEN_RIGHTSIZING_TOLERANCE", 0.25)
    )
    # Monthly wasted spend at/above this (in the license currency) => spend FAIL.
    monthly_waste_ceiling: float = field(
        default_factory=lambda: _get_float("VEN_MONTHLY_WASTE_CEILING", 500.0)
    )
    # Wasted-spend fraction at/above this => spend FAIL.
    spend_waste_fraction_ceiling: float = field(
        default_factory=lambda: _get_float("VEN_SPEND_WASTE_FRACTION_CEILING", 0.3)
    )
    # Overall license score at/below this => license FAIL.
    license_fail_score: float = field(
        default_factory=lambda: _get_float("VEN_LICENSE_FAIL_SCORE", 0.7)
    )
    # Overall license score at/below this (but above fail) => license WARN.
    license_warn_score: float = field(
        default_factory=lambda: _get_float("VEN_LICENSE_WARN_SCORE", 0.9)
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
