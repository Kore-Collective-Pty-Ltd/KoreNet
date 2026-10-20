"""Configuration for the Data Lineage Intelligence service.

All tunables are sourced from the environment. Secrets (LICK key, JWT keys,
Service Bus namespace, SQL Server DSN) have NO defaults; the service fails
closed when a required secret is absent. The scoring weights, classification
floors and lineage policy thresholds have deterministic defaults so the
readiness engine behaves identically in every environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from typing import Optional

SERVICE_NAME = "omega20-lineage-intelligence"
SERVICE_VERSION = "1.0.0"

# Built-in development LICK key. Only honoured when LIN_LICK_ALLOW_DEV_KEY is
# explicitly enabled; never present in a production deployment.
_DEV_LICK_KEY = "lin-dev-lick-key-not-for-production-use-0000000000000000"


def _get_str(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return value if value is not None else default


def _get_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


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
    except (ValueError, ArithmeticError):
        return Decimal(default)


@dataclass(frozen=True)
class Settings:
    """Immutable, environment-derived configuration for the service."""

    service_name: str = SERVICE_NAME
    service_version: str = SERVICE_VERSION

    # --- Upstream lineage inventory API ------------------------------------
    inventory_api_base_url: str = field(
        default_factory=lambda: _get_str("LIN_INVENTORY_API_BASE_URL")
    )
    inventory_api_bearer: str = field(
        default_factory=lambda: _get_str("LIN_INVENTORY_API_BEARER")
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("LIN_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # --- Service-to-service JWT minting (HS256, for calling upstream) -------
    korenet_jwt_secret: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_SECRET")
    )
    korenet_jwt_issuer: str = field(
        default_factory=lambda: _get_str(
            "KORENET_JWT_ISSUER", "https://auth.korenet.cloud"
        )
    )
    korenet_jwt_audience: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_AUDIENCE", "korenet-fleet")
    )
    korenet_jwt_subject: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_SUBJECT", SERVICE_NAME)
    )

    # --- Inbound JWT verification (RS256) ----------------------------------
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("LIN_AUTH_ENFORCE", False)
    )
    jwt_public_key: str = field(
        default_factory=lambda: _get_str("KORENET_JWT_PUBLIC_KEY")
    )
    auth_audience: str = field(
        default_factory=lambda: _get_str("LIN_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: _get_str(
            "LIN_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # --- LICK sovereign signing --------------------------------------------
    lick_key: str = field(default_factory=lambda: _get_str("LIN_LICK_KEY"))
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("LIN_LICK_ALLOW_DEV_KEY", False)
    )

    # --- Service Bus event routing -----------------------------------------
    service_bus_fqdn: str = field(
        default_factory=lambda: _get_str("SERVICE_BUS_NAMESPACE_FQDN")
    )
    event_topic: str = field(
        default_factory=lambda: _get_str("LIN_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: _get_str(
            "LIN_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )
    event_subscription: str = field(
        default_factory=lambda: _get_str(
            "LIN_EVENT_SUBSCRIPTION", "korenet-lin-consumer"
        )
    )

    # --- SQL Server persistence (schema: lineage) --------------------------
    sql_connection_string: str = field(
        default_factory=lambda: _get_str("KORENET_SQL_CONNECTION_STRING")
    )
    sql_min_pool: int = field(default_factory=lambda: _get_int("LIN_SQL_MIN_POOL", 1))
    sql_max_pool: int = field(default_factory=lambda: _get_int("LIN_SQL_MAX_POOL", 5))

    # --- Lineage health scoring weights (must sum to 1.0) ------------------
    weight_documentation: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_WEIGHT_DOCUMENTATION", "0.25")
    )
    weight_connectivity: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_WEIGHT_CONNECTIVITY", "0.20")
    )
    weight_provenance: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_WEIGHT_PROVENANCE", "0.25")
    )
    weight_freshness: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_WEIGHT_FRESHNESS", "0.15")
    )
    weight_resilience: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_WEIGHT_RESILIENCE", "0.15")
    )

    # --- Status classification floors --------------------------------------
    healthy_floor: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_HEALTHY_FLOOR", "0.85")
    )
    degraded_floor: Decimal = field(
        default_factory=lambda: _get_decimal("LIN_DEGRADED_FLOOR", "0.50")
    )

    # --- Lineage policy thresholds -----------------------------------------
    stale_max_age_hours: int = field(
        default_factory=lambda: _get_int("LIN_STALE_MAX_AGE_HOURS", 72)
    )
    single_point_min_consumers: int = field(
        default_factory=lambda: _get_int("LIN_SINGLE_POINT_MIN_CONSUMERS", 3)
    )
    high_impact_threshold: int = field(
        default_factory=lambda: _get_int("LIN_HIGH_IMPACT_THRESHOLD", 5)
    )

    # --- Runbook proposal caps ---------------------------------------------
    max_proposals_per_class: int = field(
        default_factory=lambda: _get_int("LIN_MAX_PROPOSALS_PER_CLASS", 25)
    )

    # --- Telemetry ---------------------------------------------------------
    otel_exporter_endpoint: str = field(
        default_factory=lambda: _get_str("OTEL_EXPORTER_OTLP_ENDPOINT")
    )
    appinsights_connection_string: str = field(
        default_factory=lambda: _get_str("APPLICATIONINSIGHTS_CONNECTION_STRING")
    )
    telemetry_enabled: bool = field(
        default_factory=lambda: _get_bool("LIN_TELEMETRY_ENABLED", True)
    )

    @property
    def dev_lick_key(self) -> str:
        return _DEV_LICK_KEY

    @property
    def effective_lick_key(self) -> Optional[str]:
        """Return the LICK key to use, or None when signing is not provisioned."""

        if self.lick_key:
            return self.lick_key
        if self.lick_allow_dev_key:
            return self.dev_lick_key
        return None

    @property
    def persistence_enabled(self) -> bool:
        return bool(self.sql_connection_string)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""

    return Settings()
