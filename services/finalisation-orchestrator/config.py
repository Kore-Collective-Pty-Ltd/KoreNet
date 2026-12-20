"""Finalisation orchestrator configuration — all posture is env-driven and
fail-closed. No secrets are read here beyond reference names."""

import os
from dataclasses import dataclass, field


def _env(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return int(v)


OMEGAFINAL_REGISTER_RUNBOOK_ID = "RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001"

# Digest-bound identity of the registered OmegaFinal source document. The
# executor refuses the invocation if these do not match its own pins, so the
# orchestrator can never assert against a mutated register.
OMEGAFINAL_SOURCE_DOCUMENT = {
    "fileName": "omegafinal-full-production-live-runbook.md",
    "sha256": "785037a5a978bca3c83ce641f9dae476de26f6c1f1dbea54827b02157e676338",
    "sizeBytes": 40841,
    "lastModifiedUtc": "2026-10-02T18:47:23.3900298Z",
}


@dataclass(frozen=True)
class Config:
    # executor MCP endpoint (in-cluster)
    executor_endpoint: str = (
        _env(
            "RUNBOOK_MCP_ENDPOINT",
            "http://mcp-runbook-executor.korenet-copilot.svc.cluster.local:8080/mcp",
        )
        or ""
    )

    # cycle posture
    cycle_interval_s: int = _env_int("FIN_CYCLE_INTERVAL_S", 900)
    # auto/on = verify + execute allowlisted convergence actions
    # verify = evidence evaluation and events only, nothing submitted
    # off = sleep loop, emits nothing but heartbeats
    convergence_mode: str = field(
        default_factory=lambda: (
            {"on": "auto", "armed": "auto", "disabled": "off"}.get(
                (_env("FIN_CONVERGENCE_MODE", "verify") or "verify").lower(),
                (_env("FIN_CONVERGENCE_MODE", "verify") or "verify").lower(),
            )
        )
    )
    kill_switch: bool = _env_bool("FIN_KILL_SWITCH", False)
    max_actions_per_cycle: int = _env_int("FIN_MAX_ACTIONS_PER_CYCLE", 3)
    action_cooldown_s: int = _env_int("FIN_ACTION_COOLDOWN_S", 3600)

    # authority identity — must match the executor trust registry entry
    authority_id: str = (
        _env("FIN_AUTHORITY_ID", "finalisation-orchestrator")
        or "finalisation-orchestrator"
    )
    authority_role: str = (
        _env("FIN_AUTHORITY_ROLE", "convergence-executor") or "convergence-executor"
    )
    source_channel: str = (
        _env("FIN_SOURCE_CHANNEL", "finalisation-orchestrator")
        or "finalisation-orchestrator"
    )

    # envelope signing key (Key Vault, never inline)
    kv_vault_url: str = (
        _env("FIN_KV_VAULT_URL", "https://koreconfigsa.vault.azure.net") or ""
    )
    kv_signing_key: str = (
        _env("FIN_KV_SIGNING_KEY", "rb-approval-finalisation-orchestrator") or ""
    )

    # events
    service_bus_namespace: str = (
        _env("SERVICE_BUS_NAMESPACE_FQDN", "korenet-sbus-alias.servicebus.windows.net")
        or ""
    )
    event_topic: str = _env("FIN_EVENT_TOPIC", "korenet-infrastructure-events") or ""
    events_enabled: bool = _env_bool("FIN_EVENTS_ENABLED", True)

    # convergence map file (ConfigMap mount; falls back to packaged copy)
    convergence_map_file: str = (
        _env("FIN_CONVERGENCE_MAP_FILE", "convergence-map.yaml")
        or "convergence-map.yaml"
    )

    # allowlist of runbook IDs the orchestrator may submit. The OmegaFinal
    # register is always allowed (verification-only). Anything else must be
    # explicitly enabled here AND present in the convergence map.
    runbook_allowlist: frozenset = frozenset(
        s.strip()
        for s in (_env("FIN_RUNBOOK_ALLOWLIST", "") or "").split(",")
        if s.strip()
    )

    # pinned terminal-evidence digests supplied by the owner out-of-band:
    # JSON {"FLAG": "<sha256>"} — optional, merged under cycle-discovered digs
    pinned_terminal_evidence_json: str = _env("FIN_TERMINAL_EVIDENCE_JSON", "") or ""

    request_timeout_s: int = _env_int("FIN_REQUEST_TIMEOUT_S", 120)


CONFIG = Config()
