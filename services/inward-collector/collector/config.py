"""Environment-driven configuration for the Inward Collector.

Everything comes from the environment (Key Vault / Workload Identity in-cluster).
The collector fails CLOSED: with no bank credentials it collects nothing and
reports not-ready, rather than emitting an empty or invented statement.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional


def _get_int(key: str, default: int) -> int:
    try:
        return int((os.getenv(key) or str(default)).strip())
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float((os.getenv(key) or str(default)).strip())
    except (TypeError, ValueError):
        return default


def _get_list(key: str) -> List[str]:
    raw = (os.getenv(key) or "").strip()
    return [p.strip() for p in raw.split(",") if p.strip()]


@dataclass(frozen=True)
class Settings:
    # ---- Investec Open API (source) --------------------------------------
    investec_client_id: Optional[str] = field(
        default_factory=lambda: (os.getenv("INVESTEC_CLIENT_ID") or "").strip() or None
    )
    investec_client_secret: Optional[str] = field(
        default_factory=lambda: (os.getenv("INVESTEC_CLIENT_SECRET") or "").strip()
        or None
    )
    investec_api_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("INVESTEC_API_KEY") or "").strip() or None
    )
    investec_api_base: str = field(
        default_factory=lambda: (
            os.getenv("INVESTEC_API_BASE") or "https://openapi.investec.com"
        ).strip()
    )
    investec_timeout_s: float = field(
        default_factory=lambda: _get_float("INVESTEC_TIMEOUT_S", 30.0)
    )
    # Restrict collection to specific account ids; empty = all accounts the
    # credentials can see.
    investec_accounts: List[str] = field(
        default_factory=lambda: _get_list("COLLECTOR_INVESTEC_ACCOUNTS")
    )

    # ---- ICI (sink) -------------------------------------------------------
    ici_url: str = field(
        default_factory=lambda: (
            os.getenv("COLLECTOR_ICI_URL")
            or "http://inward-confirmation-ingestor.default.svc.cluster.local"
        ).strip()
    )
    ici_webhook_secret: Optional[str] = field(
        default_factory=lambda: (os.getenv("ICI_WEBHOOK_SECRET") or "").strip() or None
    )
    ici_timeout_s: float = field(
        default_factory=lambda: _get_float("COLLECTOR_ICI_TIMEOUT_S", 30.0)
    )

    # ---- schedule ---------------------------------------------------------
    interval_s: int = field(
        default_factory=lambda: _get_int("COLLECTOR_INTERVAL_S", 3600)
    )
    lookback_days: int = field(
        default_factory=lambda: _get_int("COLLECTOR_LOOKBACK_DAYS", 7)
    )
    # Off by default: a collector that starts pulling on deploy without anyone
    # asking is a surprise. Enable explicitly.
    schedule_enabled: bool = field(
        default_factory=lambda: (os.getenv("COLLECTOR_SCHEDULE_ENABLED") or "")
        .strip()
        .lower()
        in ("1", "true", "yes", "on")
    )

    # ---- EventBus (audit/error routing) ----------------------------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    settlement_error_topic: str = field(
        default_factory=lambda: os.getenv(
            "COLLECTOR_ERROR_TOPIC", "korenet-settlement-errors"
        )
    )

    @property
    def investec_configured(self) -> bool:
        return bool(
            self.investec_client_id
            and self.investec_client_secret
            and self.investec_api_key
        )

    @property
    def sink_configured(self) -> bool:
        return bool(self.ici_url and self.ici_webhook_secret)

    @property
    def ready(self) -> bool:
        return self.investec_configured and self.sink_configured


def load_settings() -> Settings:
    return Settings()
