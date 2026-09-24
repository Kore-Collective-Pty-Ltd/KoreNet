"""Runtime configuration for the Autonomous Software Factory service.

Environment-driven. Secrets are sourced from the environment (Key Vault CSI /
Workload Identity in production) and never hardcoded. Missing required security
material fails closed at request time.
"""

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
    service_name: str = "omega10-autonomous-software-factory"
    version: str = "1.0.0"

    # ---- Upstream delivery source (read-only, e.g. GitHub via KoreNet API) --
    delivery_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("ASF_DELIVERY_API_BASE_URL") or "").strip()
        or None
    )
    delivery_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("ASF_DELIVERY_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega10-autonomous-software-factory"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("ASF_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("ASF_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("ASF_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "ASF_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("ASF_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("ASF_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("ASF_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "ASF_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("ASF_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("ASF_PG_MAX_POOL", 8))

    # ---- Delivery scoring tuning -----------------------------------------
    # Pipeline success-rate floors for HEALTHY / DEGRADED classification.
    pipeline_healthy_floor: float = field(
        default_factory=lambda: _get_float("ASF_PIPELINE_HEALTHY_FLOOR", 0.9)
    )
    pipeline_degraded_floor: float = field(
        default_factory=lambda: _get_float("ASF_PIPELINE_DEGRADED_FLOOR", 0.7)
    )
    # Flakiness classification threshold (mixed pass/fail rate).
    flaky_threshold: float = field(
        default_factory=lambda: _get_float("ASF_FLAKY_THRESHOLD", 0.1)
    )
    # PR-risk band thresholds (0..1).
    pr_risk_high: float = field(
        default_factory=lambda: _get_float("ASF_PR_RISK_HIGH", 0.7)
    )
    pr_risk_medium: float = field(
        default_factory=lambda: _get_float("ASF_PR_RISK_MEDIUM", 0.4)
    )
    # "Large" PR change size (additions + deletions) used to normalise size risk.
    pr_large_change_lines: int = field(
        default_factory=lambda: _get_int("ASF_PR_LARGE_CHANGE_LINES", 800)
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
