"""Environment-driven configuration for the Incident Pattern Intelligence service.

All settings are read once from the process environment. Nothing is hardcoded and no
secret has a production default; the LICK development key is only honoured when
``IPI_LICK_ALLOW_DEV_KEY`` is explicitly enabled.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import lru_cache

SERVICE_NAME = "omega20-incident-pattern-intelligence"
SERVICE_VERSION = "1.0.0"

_DEV_LICK_KEY = "ipi-dev-lick-key-not-for-production-use-0000000000000000"


def _get_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _get_decimal(name: str, default: str) -> Decimal:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return Decimal(default)
    try:
        return Decimal(raw.strip())
    except (InvalidOperation, ValueError):
        return Decimal(default)


@dataclass(frozen=True)
class Settings:
    """Immutable configuration snapshot."""

    service_name: str = SERVICE_NAME
    service_version: str = SERVICE_VERSION

    # --- Upstream incident-history API ------------------------------------
    history_api_base_url: str = field(
        default_factory=lambda: os.environ.get("IPI_HISTORY_API_BASE_URL", "").strip()
    )
    history_api_bearer: str = field(
        default_factory=lambda: os.environ.get("IPI_HISTORY_API_BEARER", "").strip()
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("IPI_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # --- Service-to-service JWT minting (HS256 for upstream calls) ---------
    korenet_jwt_secret: str = field(
        default_factory=lambda: os.environ.get("KORENET_JWT_SECRET", "").strip()
    )
    korenet_jwt_issuer: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_JWT_ISSUER", "https://auth.korenet.cloud"
        ).strip()
    )
    korenet_jwt_audience: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_JWT_AUDIENCE", "korenet-fleet"
        ).strip()
    )
    korenet_jwt_subject: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_JWT_SUBJECT", SERVICE_NAME
        ).strip()
    )

    # --- Inbound JWT verification (RS256) ---------------------------------
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("IPI_AUTH_ENFORCE", False)
    )
    jwt_public_key: str = field(
        default_factory=lambda: os.environ.get("KORENET_JWT_PUBLIC_KEY", "").strip()
    )
    auth_audience: str = field(
        default_factory=lambda: os.environ.get(
            "IPI_AUTH_AUDIENCE", "korenet-fleet"
        ).strip()
    )
    auth_issuer: str = field(
        default_factory=lambda: os.environ.get(
            "IPI_AUTH_ISSUER", "https://auth.korenet.cloud"
        ).strip()
    )

    # --- LICK sovereign signing -------------------------------------------
    lick_key: str = field(
        default_factory=lambda: os.environ.get("IPI_LICK_KEY", "").strip()
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("IPI_LICK_ALLOW_DEV_KEY", False)
    )

    # --- Service Bus event routing ----------------------------------------
    service_bus_fqdn: str = field(
        default_factory=lambda: os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
    )
    event_topic: str = field(
        default_factory=lambda: os.environ.get(
            "IPI_EVENT_TOPIC", "sentinel-events"
        ).strip()
    )
    error_topic: str = field(
        default_factory=lambda: os.environ.get(
            "IPI_ERROR_TOPIC", "korenet-infrastructure-errors"
        ).strip()
    )
    event_subscription: str = field(
        default_factory=lambda: os.environ.get(
            "IPI_EVENT_SUBSCRIPTION", "korenet-ipi-consumer"
        ).strip()
    )

    # --- SQL Server persistence -------------------------------------------
    sql_connection_string: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_SQL_CONNECTION_STRING", ""
        ).strip()
    )
    sql_min_pool: int = field(default_factory=lambda: _get_int("IPI_SQL_MIN_POOL", 1))
    sql_max_pool: int = field(default_factory=lambda: _get_int("IPI_SQL_MAX_POOL", 5))

    # --- Clustering / pattern thresholds ----------------------------------
    window_days: int = field(default_factory=lambda: _get_int("IPI_WINDOW_DAYS", 30))
    recurring_threshold: int = field(
        default_factory=lambda: _get_int("IPI_RECURRING_THRESHOLD", 2)
    )
    chronic_threshold: int = field(
        default_factory=lambda: _get_int("IPI_CHRONIC_THRESHOLD", 3)
    )
    alert_noise_threshold: int = field(
        default_factory=lambda: _get_int("IPI_ALERT_NOISE_THRESHOLD", 5)
    )
    mttr_regression_minutes: Decimal = field(
        default_factory=lambda: _get_decimal("IPI_MTTR_REGRESSION_MINUTES", "120")
    )
    trend_tolerance: Decimal = field(
        default_factory=lambda: _get_decimal("IPI_TREND_TOLERANCE", "0.10")
    )
    spof_dominance: Decimal = field(
        default_factory=lambda: _get_decimal("IPI_SPOF_DOMINANCE", "0.50")
    )
    low_noise_share: Decimal = field(
        default_factory=lambda: _get_decimal("IPI_LOW_NOISE_SHARE", "0.80")
    )

    # --- Runbook proposal caps --------------------------------------------
    max_proposals_per_class: int = field(
        default_factory=lambda: _get_int("IPI_MAX_PROPOSALS_PER_CLASS", 25)
    )

    # --- Telemetry --------------------------------------------------------
    otel_exporter_otlp_endpoint: str = field(
        default_factory=lambda: os.environ.get(
            "OTEL_EXPORTER_OTLP_ENDPOINT", ""
        ).strip()
    )
    applicationinsights_connection_string: str = field(
        default_factory=lambda: os.environ.get(
            "APPLICATIONINSIGHTS_CONNECTION_STRING", ""
        ).strip()
    )
    telemetry_enabled: bool = field(
        default_factory=lambda: _get_bool("IPI_TELEMETRY_ENABLED", True)
    )

    @property
    def dev_lick_key(self) -> str:
        return _DEV_LICK_KEY

    @property
    def persistence_enabled(self) -> bool:
        return bool(self.sql_connection_string)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""

    return Settings()
