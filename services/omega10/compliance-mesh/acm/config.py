"""Runtime configuration for the AI Compliance Mesh service.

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
    service_name: str = "omega10-compliance-mesh"
    version: str = "1.0.0"

    # ---- Upstream compliance observability (read-only) -------------------
    compliance_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("ACM_COMPLIANCE_API_BASE_URL") or "").strip()
        or None
    )
    compliance_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("ACM_COMPLIANCE_API_BEARER") or "").strip()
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
            "KORENET_JWT_SUBJECT", "omega10-compliance-mesh"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("ACM_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("ACM_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("ACM_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "ACM_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing ----------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("ACM_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("ACM_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("ACM_EVENT_TOPIC", "sentinel-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "ACM_ERROR_TOPIC", "korenet-compliance-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("ACM_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("ACM_PG_MAX_POOL", 8))

    # ---- Screening / monitoring tuning -----------------------------------
    # Name-match similarity threshold for a sanctions/PEP watchlist hit (0..1).
    screening_match_threshold: float = field(
        default_factory=lambda: _get_float("ACM_SCREENING_MATCH_THRESHOLD", 0.85)
    )
    # KYC completeness threshold below which a party is flagged incomplete.
    kyc_completeness_floor: float = field(
        default_factory=lambda: _get_float("ACM_KYC_COMPLETENESS_FLOOR", 0.9)
    )
    # Currency-unit threshold above which a single transaction is reportable
    # (structuring analysis references this).
    reporting_threshold: float = field(
        default_factory=lambda: _get_float("ACM_REPORTING_THRESHOLD", 10000.0)
    )
    # Velocity: max transactions per party within the window before flagging.
    velocity_max_txns: int = field(
        default_factory=lambda: _get_int("ACM_VELOCITY_MAX_TXNS", 10)
    )
    velocity_window_minutes: int = field(
        default_factory=lambda: _get_int("ACM_VELOCITY_WINDOW_MINUTES", 60)
    )
    # High-risk jurisdictions (comma-separated ISO country codes / corridors).
    high_risk_jurisdictions: str = field(
        default_factory=lambda: os.getenv(
            "ACM_HIGH_RISK_JURISDICTIONS", "IR,KP,SY,CU,RU"
        )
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

    @property
    def high_risk_set(self) -> set:
        return {
            c.strip().upper()
            for c in self.high_risk_jurisdictions.split(",")
            if c.strip()
        }


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
