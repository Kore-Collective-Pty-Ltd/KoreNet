"""Environment-driven configuration for the Inward Confirmation Ingestor.

All values come from the environment (Key Vault / Workload Identity in-cluster).
No secrets are ever hardcoded. The service is capture-only and fails closed:
inbound webhooks require a signature when enforcement is on, and the gpi Tracker
poll is a no-op unless a real tracker URL is configured.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _get_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, str(default)).strip())
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, str(default)).strip())
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    """Immutable settings snapshot."""

    # ---- service ---------------------------------------------------------
    health_port: int = field(default_factory=lambda: _get_int("HEALTH_PORT", 8080))

    # ---- inbound webhook auth (fail-closed) ------------------------------
    # Shared HMAC secret the sending bank/gateway signs the raw body with
    # (X-Kore-Signature: sha256=<hex>). Sourced from Key Vault. When unset AND
    # enforcement is on, inbound webhooks are rejected (401) — never trusted.
    webhook_secret: Optional[str] = field(
        default_factory=lambda: (os.getenv("ICI_WEBHOOK_SECRET") or "").strip() or None
    )
    webhook_auth_enforce: bool = field(
        default_factory=lambda: _get_bool("ICI_WEBHOOK_AUTH_ENFORCE", True)
    )

    # One bank per scoped capture/feed binding. Use separate Key Vault keys.
    scoped_bank_bic: str = field(
        default_factory=lambda: os.getenv("ICI_SCOPED_BANK_BIC", "")
    )
    scoped_capture_key: Optional[str] = field(
        default_factory=lambda: os.getenv("ICI_SCOPED_CAPTURE_KEY")
    )
    scoped_reader_key: Optional[str] = field(
        default_factory=lambda: os.getenv("ICI_SCOPED_READER_KEY")
    )

    # ---- SWIFT gpi Tracker (optional pull source; fail-closed) -----------
    # Read-only Tracker API. When unset, the poll endpoint is a no-op and
    # captures nothing (rather than inventing a confirmation).
    gpi_tracker_url: str = field(
        default_factory=lambda: (os.getenv("GPI_TRACKER_URL") or "").strip()
    )
    gpi_tracker_api_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("GPI_TRACKER_API_KEY") or "").strip() or None
    )
    gpi_timeout_s: float = field(
        default_factory=lambda: _get_float("GPI_TRACKER_TIMEOUT_S", 20.0)
    )
    # Only these gpi statuses count as a real credit confirmation.
    gpi_confirmed_statuses: str = field(
        default_factory=lambda: (
            os.getenv("GPI_CONFIRMED_STATUSES") or "ACCC,ACSC"
        ).strip()
    )

    sql_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("ICI_SQL_CONNECTION_STRING")
            or os.getenv("KORENET_SQL_CONNECTION_STRING")
            or ""
        ).strip()
        or None
    )
    sql_timeout_s: int = field(
        default_factory=lambda: _get_int("ICI_SQL_TIMEOUT_S", 15)
    )
    tenant_id: Optional[str] = field(
        default_factory=lambda: (os.getenv("ICI_TENANT_ID") or "").strip() or None
    )
    allow_in_memory: bool = field(
        default_factory=lambda: _get_bool("ICI_ALLOW_IN_MEMORY", False)
    )

    # ---- EventBus (audit/error routing) ----------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    settlement_error_topic: str = field(
        default_factory=lambda: os.getenv(
            "ICI_SETTLEMENT_ERROR_TOPIC", "korenet-settlement-errors"
        )
    )
    infra_error_topic: str = field(
        default_factory=lambda: os.getenv(
            "ICI_INFRA_ERROR_TOPIC", "korenet-infrastructure-errors"
        )
    )
    evidence_event_topic: str = field(
        default_factory=lambda: os.getenv(
            "ICI_EVIDENCE_TOPIC", "korenet-confirmation-responses"
        )
    )

    # ---- LICK anchoring --------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("ICI_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("ICI_LICK_ALLOW_DEV_KEY", False)
    )

    @property
    def gpi_configured(self) -> bool:
        return bool(self.gpi_tracker_url)

    @property
    def persistence_enabled(self) -> bool:
        return bool(self.sql_connection_string)


def load_settings() -> Settings:
    return Settings()
