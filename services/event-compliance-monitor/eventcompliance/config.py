"""Configuration (env-driven, secrets from Key Vault via env at runtime)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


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

    @property
    def bus_configured(self) -> bool:
        return bool(self.service_bus_fqdn)


def load_settings() -> Settings:
    return Settings()
