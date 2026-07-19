"""Runtime configuration for the AML / Transaction Monitoring Intelligence
service (Omega 30 #31)."""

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
    service_name: str = "omega30-aml-intelligence"
    version: str = "1.0.0"

    # ---- Upstream transaction-monitoring source (read-only) --------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("AML_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("AML_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega30-aml-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("AML_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("AML_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("AML_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "AML_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("AML_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("AML_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("AML_EVENT_TOPIC", "sentinel-events")
    )
    # Compliance-tier service: errors route to the compliance topic by default.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "AML_ERROR_TOPIC", "korenet-compliance-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("AML_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("AML_PG_MAX_POOL", 8))

    # ---- AML typology / scoring tuning -----------------------------------
    # Cash/transaction reporting threshold (structuring reference).
    structuring_threshold: Decimal = field(
        default_factory=lambda: _get_decimal("AML_STRUCTURING_THRESHOLD", "10000")
    )
    # Fraction of the threshold at/above which a txn is "just below" (structuring band).
    structuring_band: float = field(
        default_factory=lambda: _get_float("AML_STRUCTURING_BAND", 0.9)
    )
    # Minimum count of near-threshold txns to flag structuring.
    structuring_min_count: int = field(
        default_factory=lambda: _get_int("AML_STRUCTURING_MIN_COUNT", 3)
    )
    # Minimum distinct inbound counterparties to flag smurfing (fan-in).
    smurf_min_counterparties: int = field(
        default_factory=lambda: _get_int("AML_SMURF_MIN_COUNTERPARTIES", 5)
    )
    # Outbound/inbound ratio at/above which flow looks like pass-through layering.
    layering_passthrough_ratio: float = field(
        default_factory=lambda: _get_float("AML_LAYERING_PASSTHROUGH_RATIO", 0.9)
    )
    # Minimum pass-through transaction count for layering.
    layering_min_txns: int = field(
        default_factory=lambda: _get_int("AML_LAYERING_MIN_TXNS", 6)
    )
    # Known mule-network links at/above which the mule signal fires.
    mule_link_threshold: int = field(
        default_factory=lambda: _get_int("AML_MULE_LINK_THRESHOLD", 3)
    )
    # Alert score bands (0..100).
    alert_score: int = field(default_factory=lambda: _get_int("AML_ALERT_SCORE", 60))
    monitor_score: int = field(
        default_factory=lambda: _get_int("AML_MONITOR_SCORE", 30)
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
