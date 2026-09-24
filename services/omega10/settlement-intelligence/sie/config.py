"""Runtime configuration for the Settlement Intelligence Engine.

All configuration is environment-driven. Secrets (JWT keys, LICK keys,
connection strings) are ALWAYS sourced from the environment (populated in
production by the Azure Key Vault CSI driver / Workload Identity) and NEVER
hardcoded. Missing required security material fails closed at request time.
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
    """Immutable settings snapshot resolved once at process start."""

    service_name: str = "omega10-settlement-intelligence"
    version: str = "1.0.0"

    # ---- Upstream KoreNet API (read-only observability) -------------------
    korenet_api_base_url: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_API_BASE_URL") or "").strip()
        or None
    )
    korenet_api_bearer: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_API_BEARER") or "").strip() or None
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
            "KORENET_JWT_SUBJECT", "omega10-settlement-intelligence"
        )
    )
    upstream_timeout_seconds: float = field(
        default_factory=lambda: _get_float("SIE_UPSTREAM_TIMEOUT_SECONDS", 10.0)
    )

    # ---- Inbound auth (Q.U.E.S.T.) ---------------------------------------
    # RS256 public key (PEM) used to verify inbound JWTs. When absent and
    # SIE_AUTH_ENFORCE is true, protected routes fail closed (503).
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("SIE_AUTH_ENFORCE", False)
    )
    auth_audience: str = field(
        default_factory=lambda: os.getenv("SIE_AUTH_AUDIENCE", "korenet-fleet")
    )
    auth_issuer: str = field(
        default_factory=lambda: os.getenv(
            "SIE_AUTH_ISSUER", "https://auth.korenet.cloud"
        )
    )

    # ---- LICK signing (per-service HMAC-SHA256) --------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("SIE_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("SIE_LICK_ALLOW_DEV_KEY", False)
    )

    # ---- Event system (Azure Service Bus) --------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    event_topic: str = field(
        default_factory=lambda: os.getenv("SIE_EVENT_TOPIC", "settlement-events")
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "SIE_ERROR_TOPIC", "korenet-settlement-errors"
        )
    )

    # ---- Persistence (PostgreSQL) ----------------------------------------
    pg_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("KORENET_PG_CONNECTION_STRING") or ""
        ).strip()
        or None
    )
    pg_min_pool: int = field(default_factory=lambda: _get_int("SIE_PG_MIN_POOL", 1))
    pg_max_pool: int = field(default_factory=lambda: _get_int("SIE_PG_MAX_POOL", 8))

    # ---- Scoring / model tuning ------------------------------------------
    model_path: Optional[str] = field(
        default_factory=lambda: (os.getenv("SIE_MODEL_PATH") or "").strip() or None
    )
    # SLA breach forecast horizon (minutes) and the certainty threshold below
    # which SIE recommends operator attention.
    sla_forecast_horizon_minutes: int = field(
        default_factory=lambda: _get_int("SIE_SLA_HORIZON_MINUTES", 60)
    )
    attention_threshold: float = field(
        default_factory=lambda: _get_float("SIE_ATTENTION_THRESHOLD", 0.75)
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
    """Return the process-wide settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
