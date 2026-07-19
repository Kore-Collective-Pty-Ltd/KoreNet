"""Configuration for the Sanctions & Watchlist Screening Intelligence service.

Every knob is sourced from the environment (or Azure Key Vault-projected env
vars). Nothing is hardcoded; secrets never carry defaults. The Settings object
is frozen and cached so the whole service reads one consistent snapshot.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _get_decimal(name: str, default: str) -> Decimal:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        raw = default
    try:
        return Decimal(raw.strip())
    except (InvalidOperation, ValueError):
        return Decimal(default)


def _get_str(name: str, default: str = "") -> str:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip()


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the sanctions screening service."""

    service_name: str = "omega30-sanctions-intelligence"
    version: str = "1.0.0"

    # Upstream watchlist / subject source.
    watchlist_api_base_url: str = field(
        default_factory=lambda: _get_str("SANC_WATCHLIST_API_BASE_URL")
    )
    watchlist_api_bearer: str = field(
        default_factory=lambda: _get_str("SANC_WATCHLIST_API_BEARER")
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("SANC_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # JWT the service mints to call the upstream (HS256).
    korenet_jwt_secret: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_SECRET")
    )
    korenet_jwt_issuer: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_ISSUER", "korenet.cloud")
    )
    korenet_jwt_audience: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_AUDIENCE", "api.korenet.cloud")
    )
    korenet_jwt_subject: str = field(
        default_factory=lambda: _get_str(
            "KORENET_JWT_SUBJECT", "omega30-sanctions-intelligence"
        )
    )

    # Inbound auth enforcement (RS256).
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("SANC_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: _get_str("SANC_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: _get_str(
            "SANC_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )
    jwt_public_key: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_PUBLIC_KEY")
    )

    # LICK signing of authoritative reports.
    lick_key: str = field(default_factory=lambda: _get_str("SANC_LICK_KEY"))
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("SANC_LICK_ALLOW_DEV_KEY", False)
    )

    # Event bus.
    service_bus_fqdn: str = field(
        default_factory=lambda: _get_str("SERVICE_BUS_NAMESPACE_FQDN")
    )
    event_topic: str = field(
        default_factory=lambda: _get_str("SANC_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: _get_str(
            "SANC_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # Persistence.
    pg_connection_string: str = field(
        default_factory=lambda: _get_str("KORENET_PG_CONNECTION_STRING")
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("SANC_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("SANC_PG_MAX_POOL", 8))

    # Screening tuning.
    match_threshold: Decimal = field(
        default_factory=lambda: _get_decimal("SANC_MATCH_THRESHOLD", "0.85")
    )
    review_threshold: Decimal = field(
        default_factory=lambda: _get_decimal("SANC_REVIEW_THRESHOLD", "0.70")
    )
    list_freshness_sla_hours: int = field(
        default_factory=lambda: _get_int("SANC_LIST_FRESHNESS_SLA_HOURS", 24)
    )
    dob_disambiguation: bool = field(
        default_factory=lambda: _get_bool("SANC_DOB_DISAMBIGUATION", True)
    )

    # Telemetry.
    otel_exporter_endpoint: str = field(
        default_factory=lambda: _get_str("OTEL_EXPORTER_OTLP_ENDPOINT")
    )
    app_insights_connection: str = field(
        default_factory=lambda: _get_str("APPLICATIONINSIGHTS_CONNECTION_STRING")
    )

    health_port: int = field(default_factory=lambda: _get_int("HEALTH_PORT", 8080))

    @property
    def persistence_enabled(self) -> bool:
        return bool(self.pg_connection_string)


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Return the cached process-wide settings snapshot."""

    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
