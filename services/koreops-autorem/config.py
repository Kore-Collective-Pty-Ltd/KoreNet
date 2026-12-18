"""Environment configuration for the KoreOps auto-remediation worker.

Nothing here grants authority. The grants live in AGENTS.md and
config/fleet/orchestration-agents.option3.yaml (orchestrationGovernance.
authorisedAuthorities.ops.autoRemediate); this module only wires the
environment the worker reads at boot. The financial fail-closed boundary
is enforced in code (classify.py), not in configuration — it cannot be
relaxed by an environment variable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Tuple

# (topic, subscription) pairs the worker polls. Subscriptions are provisioned
# by provision_subscriptions.sh — each is an independent fan-out, so adding
# them does not steal messages from existing consumers.
DEFAULT_SUBSCRIPTIONS: List[Tuple[str, str]] = [
    ("korenet-infrastructure-errors", "koreops-autorem"),
    ("korenet-ops-events", "koreops-autorem"),
    ("bank-escalations", "koreops-autorem"),
    ("sentinel-escalations", "koreops-autorem"),
    ("gbcc-ops-events", "koreops-autorem"),
    ("korenet.sentinel.escalated", "koreops-autorem"),
    # Financial error topics are consumed for triage visibility only. The
    # classifier fails closed on them: audit + escalation, never remediation.
    ("korenet-payment-errors", "koreops-autorem"),
    ("korenet-settlement-errors", "koreops-autorem"),
]

# Topics the worker publishes to.
TOPIC_AUDIT = "korenet-audit-events"
TOPIC_ALERTS = "korenet-teams-events"
TOPIC_ERRORS = "korenet-infrastructure-errors"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes")


def _env_list(name: str, default: str) -> List[str]:
    return [p.strip() for p in os.environ.get(name, default).split(",") if p.strip()]


@dataclass(frozen=True)
class AutoremConfig:
    service_bus_namespace: str = ""
    # Namespaces the Kubernetes actuator is permitted to touch. Anything
    # outside this list — and anything matching the financial denylist in
    # classify.py — is denied even if RBAC would allow it.
    remediation_namespaces: Tuple[str, ...] = ("korenet", "default")
    # Per-target cooldown and a global hourly cap: an auto-remediator that
    # restarts the same workload in a loop is itself an incident.
    action_cooldown_s: int = 900
    actions_per_hour_max: int = 20
    # Owner kill-switch is supreme. When the PNR status reports the kill
    # switch armed — or when the status cannot be read at all — the worker
    # drops to observe-only: it still audits and escalates, but executes
    # nothing. PNR status unreachable is treated as armed (fail-closed).
    pnr_status_url: str = (
        "http://koreops-pnr.korenet.svc.cluster.local/api/v1/pnr/go-live/status"
    )
    pnr_required: bool = True
    pnr_cache_s: int = 60
    # Soft brake for operators. False = observe-only regardless of arming.
    autorem_armed: bool = True
    subscriptions: Tuple[Tuple[str, str], ...] = field(
        default_factory=lambda: tuple(DEFAULT_SUBSCRIPTIONS)
    )
    max_delivery_attempts: int = 5
    dependency_retry_s: int = 30


def load_config() -> AutoremConfig:
    subs = tuple(DEFAULT_SUBSCRIPTIONS)
    return AutoremConfig(
        service_bus_namespace=os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip(),
        remediation_namespaces=tuple(
            _env_list("REMEDIATION_NAMESPACES", "korenet,default")
        ),
        action_cooldown_s=int(os.environ.get("ACTION_COOLDOWN_S", "900")),
        actions_per_hour_max=int(os.environ.get("ACTIONS_PER_HOUR_MAX", "20")),
        pnr_status_url=os.environ.get("PNR_STATUS_URL", AutoremConfig.pnr_status_url),
        pnr_required=_env_bool("PNR_REQUIRED", True),
        pnr_cache_s=int(os.environ.get("PNR_CACHE_S", "60")),
        autorem_armed=_env_bool("AUTOREM_ARMED", True),
        subscriptions=subs,
        max_delivery_attempts=int(os.environ.get("MAX_DELIVERY_ATTEMPTS", "5")),
        dependency_retry_s=int(os.environ.get("DEPENDENCY_RETRY_S", "30")),
    )
