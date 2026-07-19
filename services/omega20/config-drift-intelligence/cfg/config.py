"""Runtime configuration for the Config Drift Intelligence service."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional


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


_DEFAULT_SENSITIVE_FIELDS = (
    "replicas,image,securityContext,resources.limits.cpu,resources.limits.memory,"
    "env,hostNetwork,privileged,serviceAccountName,ingress.host,tls"
)


@dataclass(frozen=True)
class Settings:
    service_name: str = "omega20-config-drift-intelligence"
    version: str = "1.0.0"

    # ---- Upstream desired/actual config source (read-only metadata only) -
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega20-config-drift-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("CFG_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("CFG_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("CFG_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "CFG_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("CFG_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("CFG_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("CFG_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "CFG_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("CFG_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("CFG_PG_MAX_POOL", 8))

    # ---- Drift scoring tuning --------------------------------------------
    # Drifted-field fraction (drifted / total) thresholds.
    drift_warn_fraction: float = field(
        default_factory=lambda: _get_float("CFG_DRIFT_WARN_FRACTION", 0.10)
    )
    drift_critical_fraction: float = field(
        default_factory=lambda: _get_float("CFG_DRIFT_CRITICAL_FRACTION", 0.30)
    )
    # days_since_reconcile / reconcile_sla_days at/above this => RECONCILE_STALE.
    reconcile_stale_ratio: float = field(
        default_factory=lambda: _get_float("CFG_RECONCILE_STALE_RATIO", 1.0)
    )
    default_reconcile_sla_days: int = field(
        default_factory=lambda: _get_int("CFG_DEFAULT_RECONCILE_SLA_DAYS", 7)
    )
    # Dotted field paths whose drift is always CRITICAL regardless of fraction.
    sensitive_fields: List[str] = field(
        default_factory=lambda: [
            f.strip()
            for f in os.getenv("CFG_SENSITIVE_FIELDS", _DEFAULT_SENSITIVE_FIELDS).split(
                ","
            )
            if f.strip()
        ]
    )
    # managed_by values considered "not under IaC control".
    unmanaged_markers: List[str] = field(
        default_factory=lambda: [
            m.strip().lower()
            for m in os.getenv("CFG_UNMANAGED_MARKERS", "manual,none,unmanaged,").split(
                ","
            )
            if m.strip()
        ]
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
