"""Runtime configuration for the Counterparty & Credit Risk Intelligence
service (Omega 30 #36)."""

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
    service_name: str = "omega30-counterparty-intelligence"
    version: str = "1.0.0"

    # ---- Upstream exposure/limits source (read-only) ---------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CPTY_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CPTY_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega30-counterparty-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CPTY_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CPTY_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CPTY_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CPTY_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CPTY_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CPTY_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("CPTY_EVENT_TOPIC", "sentinel-events")
    )
    # Compliance/risk-tier service: errors route to the compliance topic.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CPTY_ERROR_TOPIC", "korenet-compliance-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CPTY_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CPTY_PG_MAX_POOL", 8))

    # ---- Counterparty / credit-risk scoring tuning -----------------------
    # Limit utilisation (exposure / limit) at/above which a line is a BREACH.
    utilisation_breach: float = field(
        default_factory=lambda: _get_float("CPTY_UTILISATION_BREACH", 1.0)
    )
    # Utilisation at/above which a line is NEAR-LIMIT (warning band).
    utilisation_warn: float = field(
        default_factory=lambda: _get_float("CPTY_UTILISATION_WARN", 0.9)
    )
    # Single-name concentration (largest exposure / total) ceiling.
    single_name_ceiling: float = field(
        default_factory=lambda: _get_float("CPTY_SINGLE_NAME_CEILING", 0.25)
    )
    # Portfolio Herfindahl-Hirschman Index ceiling (0..1) for concentration.
    hhi_ceiling: float = field(
        default_factory=lambda: _get_float("CPTY_HHI_CEILING", 0.2)
    )
    # Number of largest counterparties used for the top-N concentration share.
    top_n: int = field(default_factory=lambda: _get_int("CPTY_TOP_N", 5))
    # Top-N aggregate exposure share ceiling.
    top_n_share_ceiling: float = field(
        default_factory=lambda: _get_float("CPTY_TOP_N_SHARE_CEILING", 0.6)
    )
    # A rating downgrade of >= this many notches raises the downgrade signal.
    downgrade_notches: int = field(
        default_factory=lambda: _get_int("CPTY_DOWNGRADE_NOTCHES", 1)
    )
    # A downgrade of >= this many notches is a hard alert-level signal.
    downgrade_alert_notches: int = field(
        default_factory=lambda: _get_int("CPTY_DOWNGRADE_ALERT_NOTCHES", 2)
    )
    # Alert / monitor score bands (0..100).
    alert_score: int = field(default_factory=lambda: _get_int("CPTY_ALERT_SCORE", 60))
    monitor_score: int = field(
        default_factory=lambda: _get_int("CPTY_MONITOR_SCORE", 30)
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
