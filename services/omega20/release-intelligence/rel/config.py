"""Runtime configuration for the Release Train Intelligence service (Omega 20 #20)."""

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
    service_name: str = "omega20-release-intelligence"
    version: str = "1.0.0"

    # ---- Upstream release/metrics source (read-only) ---------------------
    metrics_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("REL_METRICS_API_BASE_URL") or "").strip()
        or None
    )
    metrics_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("REL_METRICS_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega20-release-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("REL_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("REL_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("REL_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "REL_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("REL_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("REL_LICK_ALLOW_DEV_KEY", False)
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
        default_factory=lambda: os.getenv("REL_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "REL_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("REL_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("REL_PG_MAX_POOL", 8))

    # ---- Release-readiness scoring tuning --------------------------------
    # Test pass ratio at/below this => tests FAIL.
    test_fail_ratio: float = field(
        default_factory=lambda: _get_float("REL_TEST_FAIL_RATIO", 0.8)
    )
    # Dependency-satisfied ratio at/below this => dependencies FAIL.
    dependency_fail_ratio: float = field(
        default_factory=lambda: _get_float("REL_DEPENDENCY_FAIL_RATIO", 0.75)
    )
    # Open-blocker count at/above this => blockers FAIL (also the decay span).
    blocker_fail_count: int = field(
        default_factory=lambda: _get_int("REL_BLOCKER_FAIL_COUNT", 3)
    )
    # Approvals-received ratio at/below this => approvals FAIL.
    approval_fail_ratio: float = field(
        default_factory=lambda: _get_float("REL_APPROVAL_FAIL_RATIO", 0.5)
    )
    # Overall readiness score at/below this => service BLOCKED.
    readiness_fail_score: float = field(
        default_factory=lambda: _get_float("REL_READINESS_FAIL_SCORE", 0.7)
    )
    # Overall readiness score at/below this (but above fail) => service AT_RISK.
    readiness_warn_score: float = field(
        default_factory=lambda: _get_float("REL_READINESS_WARN_SCORE", 0.9)
    )
    # Number of services sharing an interface at/above which a collision is HIGH.
    collision_high_service_count: int = field(
        default_factory=lambda: _get_int("REL_COLLISION_HIGH_SERVICE_COUNT", 3)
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
