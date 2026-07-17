"""Environment-driven configuration for the Observability Coverage Intelligence service.

All settings are read once from the process environment. Nothing is hardcoded and no
secret has a production default; the LICK development key is only honoured when
``OBS_LICK_ALLOW_DEV_KEY`` is explicitly enabled.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import lru_cache

SERVICE_NAME = "omega20-obs-coverage-intelligence"
SERVICE_VERSION = "1.0.0"

_DEV_LICK_KEY = "obs-dev-lick-key-not-for-production-use-0000000000000000"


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

    # --- Upstream observability inventory API -----------------------------
    inventory_api_base_url: str = field(
        default_factory=lambda: os.environ.get("OBS_INVENTORY_API_BASE_URL", "").strip()
    )
    inventory_api_bearer: str = field(
        default_factory=lambda: os.environ.get("OBS_INVENTORY_API_BEARER", "").strip()
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("OBS_UPSTREAM_TIMEOUT_SECONDS", 10.0)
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
        default_factory=lambda: os.environ.get("KORENET_JWT_AUDIENCE", "korenet-fleet").strip()
    )
    korenet_jwt_subject: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_JWT_SUBJECT", SERVICE_NAME
        ).strip()
    )

    # --- Inbound JWT verification (RS256) ---------------------------------
    auth_enforce: bool = field(default_factory=lambda: _get_bool("OBS_AUTH_ENFORCE", False))
    jwt_public_key: str = field(
        default_factory=lambda: os.environ.get("KORENET_JWT_PUBLIC_KEY", "").strip()
    )
    auth_audience: str = field(
        default_factory=lambda: os.environ.get("OBS_AUTH_AUDIENCE", "korenet-fleet").strip()
    )
    auth_issuer: str = field(
        default_factory=lambda: os.environ.get(
            "OBS_AUTH_ISSUER", "https://auth.korenet.cloud"
        ).strip()
    )

    # --- LICK sovereign signing -------------------------------------------
    lick_key: str = field(default_factory=lambda: os.environ.get("OBS_LICK_KEY", "").strip())
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("OBS_LICK_ALLOW_DEV_KEY", False)
    )

    # --- Service Bus event routing ----------------------------------------
    service_bus_fqdn: str = field(
        default_factory=lambda: os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
    )
    event_topic: str = field(
        default_factory=lambda: os.environ.get("OBS_EVENT_TOPIC", "sentinel-events").strip()
    )
    error_topic: str = field(
        default_factory=lambda: os.environ.get(
            "OBS_ERROR_TOPIC", "korenet-infrastructure-errors"
        ).strip()
    )
    event_subscription: str = field(
        default_factory=lambda: os.environ.get(
            "OBS_EVENT_SUBSCRIPTION", "korenet-obs-consumer"
        ).strip()
    )

    # --- PostgreSQL persistence -------------------------------------------
    pg_connection_string: str = field(
        default_factory=lambda: os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("OBS_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("OBS_PG_MAX_POOL", 5))

    # --- Coverage scoring weights (must sum to 1.0) -----------------------
    weight_traces: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_TRACES", "0.25")
    )
    weight_metrics: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_METRICS", "0.25")
    )
    weight_logs: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_LOGS", "0.20")
    )
    weight_alerting: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_ALERTING", "0.15")
    )
    weight_dashboard: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_DASHBOARD", "0.10")
    )
    weight_probe: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_WEIGHT_PROBE", "0.05")
    )

    # --- Coverage status classification floors ----------------------------
    healthy_floor: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_HEALTHY_FLOOR", "0.85")
    )
    degraded_floor: Decimal = field(
        default_factory=lambda: _get_decimal("OBS_DEGRADED_FLOOR", "0.50")
    )

    # --- Runbook proposal caps --------------------------------------------
    max_proposals_per_class: int = field(
        default_factory=lambda: _get_int("OBS_MAX_PROPOSALS_PER_CLASS", 25)
    )

    # --- Telemetry --------------------------------------------------------
    otel_exporter_otlp_endpoint: str = field(
        default_factory=lambda: os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    )
    applicationinsights_connection_string: str = field(
        default_factory=lambda: os.environ.get(
            "APPLICATIONINSIGHTS_CONNECTION_STRING", ""
        ).strip()
    )
    telemetry_enabled: bool = field(
        default_factory=lambda: _get_bool("OBS_TELEMETRY_ENABLED", True)
    )

    @property
    def dev_lick_key(self) -> str:
        return _DEV_LICK_KEY

    @property
    def persistence_enabled(self) -> bool:
        return bool(self.pg_connection_string)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""

    return Settings()
