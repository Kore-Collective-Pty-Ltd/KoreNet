"""Configuration for the Investec Programmable Banking integration.

All credentials come from the environment (projected from Azure Key Vault via
the CSI driver in-cluster) — NEVER hardcoded. The service fails closed: if the
Investec API credentials are absent, readiness is false and API calls raise.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class InvestecConfig:
    client_id: str
    client_secret: str
    api_key: str
    api_base: str
    timeout_s: float

    @property
    def credentials_present(self) -> bool:
        return bool(self.client_id and self.client_secret and self.api_key)


def load_config() -> InvestecConfig:
    """Load config from the environment. Missing secrets yield empty strings so
    the service can still start and expose /health, but /readyz and API calls
    fail closed until credentials are projected."""
    return InvestecConfig(
        client_id=os.environ.get("INVESTEC_CLIENT_ID", "").strip(),
        client_secret=os.environ.get("INVESTEC_CLIENT_SECRET", "").strip(),
        api_key=os.environ.get("INVESTEC_API_KEY", "").strip(),
        api_base=os.environ.get(
            "INVESTEC_API_BASE", "https://openapi.investec.com"
        ).rstrip("/"),
        timeout_s=float(os.environ.get("INVESTEC_TIMEOUT_S", "30")),
    )
