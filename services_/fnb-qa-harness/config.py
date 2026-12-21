"""Configuration for the FNB QA harness.

Credentials come from the environment only -- never from a file in this repo.
The QA host is pinned so the harness is structurally incapable of reaching the
production FNB rail, which has no provisioned transport credential and must keep
failing closed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse

QA_HOST = "api.p.fnb.co.za"
DEFAULT_BASE = f"https://{QA_HOST}/apigateway"


class FnbQaConfigError(RuntimeError):
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


@dataclass(frozen=True)
class FnbQaConfig:
    client_id: str
    client_secret: str
    base_url: str
    account_id: str
    scope: str
    auth_code: str
    timeout_s: float

    @property
    def credentials_present(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def token_url(self) -> str:
        return f"{self.base_url}/oauth2/token/v2"

    def unmet_requirements(self) -> list[str]:
        """Named gaps, never secret values."""
        gaps: list[str] = []
        if not self.client_id:
            gaps.append("FNB_QA_CLIENT_ID is not set")
        if not self.client_secret:
            gaps.append("FNB_QA_CLIENT_SECRET is not set")
        if not self.account_id:
            gaps.append("FNB_QA_ACCOUNT_ID is not set")
        return gaps


def load_config() -> FnbQaConfig:
    base = _env("FNB_QA_BASE_URL", DEFAULT_BASE).rstrip("/")
    host = urlparse(base).hostname or ""
    if host != QA_HOST:
        raise FnbQaConfigError(
            f"refusing to run against '{host or base}'. This harness is QA-only and is "
            f"pinned to {QA_HOST}. The production rail is served by services/fnb-edge, "
            "which fails closed until FNB provisions a transport credential."
        )
    return FnbQaConfig(
        client_id=_env("FNB_QA_CLIENT_ID"),
        client_secret=_env("FNB_QA_CLIENT_SECRET"),
        base_url=base,
        account_id=_env("FNB_QA_ACCOUNT_ID"),
        scope=_env("FNB_QA_SCOPE"),
        auth_code=_env("FNB_QA_AUTH_CODE"),
        timeout_s=float(_env("FNB_QA_TIMEOUT_S", "30")),
    )
