"""Environment-driven configuration for the Backup & DR Readiness Intelligence service.

All settings are read once from the process environment. Nothing is hardcoded and no
secret has a production default; the LICK development key is only honoured when
``DR_LICK_ALLOW_DEV_KEY`` is explicitly enabled.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import lru_cache

SERVICE_NAME = "omega20-dr-intelligence"
SERVICE_VERSION = "1.0.0"

_DEV_LICK_KEY = "dr-dev-lick-key-not-for-production-use-00000000000000000"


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

    # --- Upstream DR inventory API ----------------------------------------
    inventory_api_base_url: str = field(
        default_factory=lambda: os.environ.get("DR_INVENTORY_API_BASE_URL", "").strip()
    )
    inventory_api_bearer: str = field(
        default_factory=lambda: os.environ.get("DR_INVENTORY_API_BEARER", "").strip()
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("DR_UPSTREAM_TIMEOUT_SECONDS", 10.0)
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
        default_factory=lambda: _get_bool("DR_AUTH_ENFORCE", False)
    )
    jwt_public_key: str = field(
        default_factory=lambda: os.environ.get("KORENET_JWT_PUBLIC_KEY", "").strip()
    )
    auth_audience: str = field(
        default_factory=lambda: os.environ.get(
            "DR_AUTH_AUDIENCE", "korenet-fleet"
        ).strip()
    )
    auth_issuer: str = field(
        default_factory=lambda: os.environ.get(
            "DR_AUTH_ISSUER", "https://auth.korenet.cloud"
        ).strip()
    )

    # --- LICK sovereign signing -------------------------------------------
    lick_key: str = field(
        default_factory=lambda: os.environ.get("DR_LICK_KEY", "").strip()
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("DR_LICK_ALLOW_DEV_KEY", False)
    )

    # --- Service Bus event routing ----------------------------------------
    service_bus_fqdn: str = field(
        default_factory=lambda: os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
    )
    event_topic: str = field(
        default_factory=lambda: os.environ.get(
            "DR_EVENT_TOPIC", "sentinel-events"
        ).strip()
    )
    error_topic: str = field(
        default_factory=lambda: os.environ.get(
            "DR_ERROR_TOPIC", "korenet-infrastructure-errors"
        ).strip()
    )
    event_subscription: str = field(
        default_factory=lambda: os.environ.get(
            "DR_EVENT_SUBSCRIPTION", "korenet-dr-consumer"
        ).strip()
    )

    # --- SQL Server persistence -------------------------------------------
    sql_connection_string: str = field(
        default_factory=lambda: os.environ.get(
            "KORENET_SQL_CONNECTION_STRING", ""
        ).strip()
    )
    sql_min_pool: int = field(default_factory=lambda: _get_int("DR_SQL_MIN_POOL", 1))
    sql_max_pool: int = field(default_factory=lambda: _get_int("DR_SQL_MAX_POOL", 5))

    # --- Readiness scoring weights (must sum to 1.0) ----------------------
    weight_backup_freshness: Decimal = field(
        default_factory=lambda: _get_decimal("DR_WEIGHT_BACKUP_FRESHNESS", "0.25")
    )
    weight_rpo: Decimal = field(
        default_factory=lambda: _get_decimal("DR_WEIGHT_RPO", "0.25")
    )
    weight_rto: Decimal = field(
        default_factory=lambda: _get_decimal("DR_WEIGHT_RTO", "0.20")
    )
    weight_drill: Decimal = field(
        default_factory=lambda: _get_decimal("DR_WEIGHT_DRILL", "0.15")
    )
    weight_retention: Decimal = field(
        default_factory=lambda: _get_decimal("DR_WEIGHT_RETENTION", "0.15")
    )

    # --- Readiness status classification floors ---------------------------
    healthy_floor: Decimal = field(
        default_factory=lambda: _get_decimal("DR_HEALTHY_FLOOR", "0.85")
    )
    degraded_floor: Decimal = field(
        default_factory=lambda: _get_decimal("DR_DEGRADED_FLOOR", "0.50")
    )

    # --- DR policy thresholds ---------------------------------------------
    drill_max_age_days: int = field(
        default_factory=lambda: _get_int("DR_DRILL_MAX_AGE_DAYS", 90)
    )
    rto_replica_required_below_minutes: int = field(
        default_factory=lambda: _get_int("DR_RTO_REPLICA_REQUIRED_BELOW_MINUTES", 240)
    )
    rto_ready_floor: Decimal = field(
        default_factory=lambda: _get_decimal("DR_RTO_READY_FLOOR", "0.60")
    )

    # --- Runbook proposal caps --------------------------------------------
    max_proposals_per_class: int = field(
        default_factory=lambda: _get_int("DR_MAX_PROPOSALS_PER_CLASS", 25)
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
        default_factory=lambda: _get_bool("DR_TELEMETRY_ENABLED", True)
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
