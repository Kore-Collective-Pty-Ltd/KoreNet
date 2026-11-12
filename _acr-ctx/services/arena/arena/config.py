"""Arena environment resolution. Every secret resolves from env (Key Vault
CSI under Workload Identity in production); nothing is hardcoded. Missing
upstreams degrade to honest UNAVAILABLE responses, never fabricated data."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, ""))
    except ValueError:
        return default


@dataclass(frozen=True)
class ArenaConfig:
    service_name: str = "arena"
    version: str = "1.0.0"
    # Upstream read surfaces — unset = UNAVAILABLE (reported truthfully).
    pcf_base_url: str = ""
    bridge_base_url: str = ""
    upstream_timeout_s: float = 5.0
    upstream_breaker_failures: int = 3
    upstream_breaker_reset_s: int = 30
    # Audit persistence. Optional; when required and absent, actions fail closed.
    sql_dsn: str = ""
    audit_require_persistence: bool = False
    # §18 — minimum source-authority levels before Arena may *display* a
    # financial state. Below threshold the UI shows PENDING_EXTERNAL_CONFIRMATION.
    display_level_settled: int = 7
    display_level_credited: int = 8
    display_level_final: int = 9
    # Governed actions: distinct approvers required before a runbook proposal
    # may be marked AWAITING_GOVERNED_EXECUTION. The requester never counts.
    governed_approvals_required: int = 1


def load() -> ArenaConfig:
    return ArenaConfig(
        pcf_base_url=_env("ARENA_PCF_BASE_URL").rstrip("/"),
        bridge_base_url=_env("ARENA_BRIDGE_BASE_URL").rstrip("/"),
        upstream_timeout_s=float(_env("ARENA_UPSTREAM_TIMEOUT_S", "5")),
        upstream_breaker_failures=_env_int("ARENA_UPSTREAM_BREAKER_FAILURES", 3),
        upstream_breaker_reset_s=_env_int("ARENA_UPSTREAM_BREAKER_RESET_S", 30),
        sql_dsn=_env("ARENA_SQL_DSN"),
        audit_require_persistence=_env_bool("ARENA_AUDIT_REQUIRE_PERSISTENCE"),
        display_level_settled=_env_int("ARENA_DISPLAY_LEVEL_SETTLED", 7),
        display_level_credited=_env_int("ARENA_DISPLAY_LEVEL_CREDITED", 8),
        display_level_final=_env_int("ARENA_DISPLAY_LEVEL_FINAL", 9),
        governed_approvals_required=_env_int("ARENA_GOVERNED_APPROVALS_REQUIRED", 1),
    )
