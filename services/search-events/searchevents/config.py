"""Configuration (env-driven; secrets from Key Vault via env at runtime)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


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


@dataclass
class Settings:
    catalog_path: str = field(
        default_factory=lambda: os.getenv(
            "SEARCHEVENTS_CATALOG_PATH",
            str(Path(__file__).with_name("pipeline-project-discovery-catalog.json")),
        )
    )
    service_bus_fqdn: str = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
    )
    # Primary EventBus topic for the search-activity stream.
    search_topic: str = field(
        default_factory=lambda: os.getenv("SEARCHEVENTS_TOPIC", "search-events")
    )
    # Audit persistence topic (structured, replayable audit stream).
    audit_topic: str = field(
        default_factory=lambda: os.getenv("SEARCHEVENTS_AUDIT_TOPIC", "audit-events")
    )
    # Errors route to the infrastructure error topic per the KoreNet routing table.
    error_topic: str = field(
        default_factory=lambda: os.getenv(
            "SEARCHEVENTS_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )
    require_bus: bool = field(
        default_factory=lambda: _get_bool("SEARCHEVENTS_REQUIRE_BUS", False)
    )
    # Bounded in-memory recent-event ledger (proves auditability via /recent).
    recent_capacity: int = field(
        default_factory=lambda: _get_int("SEARCHEVENTS_RECENT_CAPACITY", 500)
    )
    auth_enforce: bool = field(
        default_factory=lambda: _get_bool("SEARCHEVENTS_AUTH_ENFORCE", False)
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
