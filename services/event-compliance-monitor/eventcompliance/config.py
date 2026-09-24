"""Configuration (env-driven, secrets from Key Vault via env at runtime)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _get_list(name: str) -> List[str]:
    raw = os.getenv(name) or ""
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class Settings:
    service_bus_fqdn: str = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
    )
    # Compliance signals fan out to this topic per the KoreNet error-routing table.
    compliance_topic: str = field(
        default_factory=lambda: os.getenv(
            "EVENTCOMPLIANCE_TOPIC", "korenet-compliance-errors"
        )
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("EVENTCOMPLIANCE_AUTH_ENFORCE", False)
    )
    jwt_public_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip()
        or None
    )

    # Live ingestion: topics whose workflow lifecycle events feed reconciliation.
    input_topics: List[str] = field(
        default_factory=lambda: _get_list("EVENTCOMPLIANCE_INPUT_TOPICS")
    )
    input_subscription: str = field(
        default_factory=lambda: (
            os.getenv("EVENTCOMPLIANCE_SUBSCRIPTION") or "event-compliance-monitor"
        ).strip()
    )
    sweep_interval_seconds: int = field(
        default_factory=lambda: _get_int("EVENTCOMPLIANCE_SWEEP_SECONDS", 60)
    )

    # --- Phase 4: silence detection / predictive gaps / auto-hold -------------
    silence_default_seconds: int = field(
        default_factory=lambda: _get_int("EVENTCOMPLIANCE_SILENCE_SECONDS", 900)
    )
    silence_sweep_seconds: int = field(
        default_factory=lambda: _get_int("EVENTCOMPLIANCE_SILENCE_SWEEP_SECONDS", 60)
    )
    forecast_warn_bps: int = field(
        default_factory=lambda: _get_int("EVENTCOMPLIANCE_FORECAST_WARN_BPS", 6000)
    )
    forecast_critical_bps: int = field(
        default_factory=lambda: _get_int("EVENTCOMPLIANCE_FORECAST_CRITICAL_BPS", 8500)
    )
    autohold_enabled: bool = field(
        default_factory=lambda: _get_bool("EVENTCOMPLIANCE_AUTOHOLD_ENABLED", True)
    )

    @property
    def bus_configured(self) -> bool:
        return bool(self.service_bus_fqdn)

    @property
    def consumer_enabled(self) -> bool:
        """Live consumer runs only when a bus AND at least one input topic are set."""
        return bool(self.service_bus_fqdn) and bool(self.input_topics)


def load_settings() -> Settings:
    return Settings()
