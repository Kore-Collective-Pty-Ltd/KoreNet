"""Benjii Prime runtime — assembly / composition root.

Builds a fully-wired :class:`PrimeLoop` from environment configuration, choosing
the Service Bus event bus when configured (else the in-memory fallback), wiring
the policy engine, approval manager, break-glass manager, hash-chained audit
trail, all specialized agents, the simulation runner, the release planner, and
the Teams/Graph notification bridge.

This is the single seam ``services/benjii-prime/app.py`` imports to expose the
runtime over HTTP, and that a Service Bus consumer imports to drive the loop.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable, Mapping, Optional

from benjii_agents import (
    AgentRegistry,
    AuditAgent,
    ComplianceAgent,
    DeploymentReadinessAgent,
    InfrastructureAgent,
    MonitoringAgent,
    NotificationAgent,
    PaymentAgent,
    RegistryIntegrityAgent,
    ReleaseControlAgent,
    SettlementAgent,
    SimulationAgent,
    SyncStateAgent,
    VaultAgent,
)
from benjii_approvals import ApprovalManager
from benjii_audit import AuditTrail
from benjii_breakglass import BreakGlassManager
from benjii_eventbus import ERROR_TOPIC_BY_CATEGORY, TOPICS, EventBus, build_event_bus
from benjii_loop import PrimeLoop, PrimeMetrics
from benjii_policy import PolicyEngine
from benjii_release import ReleasePlanner
from benjii_runtime_domain import Environment, EventEnvelope
from benjii_simulation import SimulationRunner
from benjii_sqga import build_sqga_plane
from korechain import KoreChain
from koreid import GENESIS_ROOT, mint

__all__ = ["BenjiiRuntime", "build_runtime"]

_log = logging.getLogger("benjii.runtime")


def _teams_sender_factory() -> Optional[Callable[..., bool]]:
    """Build a Teams/Graph notification sender if configured, else None.

    Uses the repo's existing outbound patterns: a Teams incoming-webhook URL
    (TEAMS_WEBHOOK_URL) is the simplest path; Graph posting is handled by the
    MSTeamsNotification module / mcp-graph-server in-cluster. A send failure
    returns False so the NotificationAgent raises (never silent).
    """
    webhook = (os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
    if not webhook:
        return None

    def _send(
        level: str,
        category: str,
        channel: str,
        title: str,
        message: str,
        correlation_id: str,
    ) -> bool:
        try:
            import urllib.request

            colour = {"INFO": "2EB67D", "WARNING": "ECB22E", "CRITICAL": "E01E5A"}.get(
                level, "808080"
            )
            card = {
                "@type": "MessageCard",
                "@context": "https://schema.org/extensions",
                "themeColor": colour,
                "summary": title or f"Benjii Prime {level}",
                "sections": [
                    {
                        "activityTitle": f"[{level}] {title}",
                        "activitySubtitle": f"channel={channel} category={category}",
                        "text": message,
                        "facts": [{"name": "correlationId", "value": correlation_id}],
                    }
                ],
            }
            req = urllib.request.Request(
                webhook,
                data=json.dumps(card).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(
                req, timeout=8
            ) as resp:  # noqa: S310 - trusted webhook
                return 200 <= resp.status < 300
        except Exception as exc:  # noqa: BLE001 - report False so the agent raises
            _log.error(
                json.dumps(
                    {
                        "eventType": "notify.send.failed",
                        "error": str(exc),
                        "level": level,
                    }
                )
            )
            return False

    return _send


class BenjiiRuntime:
    """Holds the composed loop plus the components tests/HTTP surfaces need."""

    def __init__(
        self,
        *,
        loop: PrimeLoop,
        event_bus: EventBus,
        policy: PolicyEngine,
        approvals: ApprovalManager,
        break_glass: BreakGlassManager,
        audit: AuditTrail,
        registry: AgentRegistry,
        simulation: SimulationRunner,
        planner: ReleasePlanner,
        metrics: PrimeMetrics,
    ) -> None:
        self.loop = loop
        self.event_bus = event_bus
        self.policy = policy
        self.approvals = approvals
        self.break_glass = break_glass
        self.audit = audit
        self.registry = registry
        self.simulation = simulation
        self.planner = planner
        self.metrics = metrics

    def handle_command(self, raw: Mapping[str, Any]) -> dict:
        return self.loop.handle_command(raw)

    def health(self) -> dict:
        return {
            "status": "ok",
            "environment": self.policy.environment.value,
            "safeMode": self.policy.safe_mode,
            "breakGlassActive": self.break_glass.is_active(),
            "approvalsPending": self.approvals.pending_count(),
            "knownActions": len(self.registry.actions()),
            "auditRecords": len(self.audit),
            "auditIntact": self.audit.validate(),
            "sqga": self.audit.sqga_status(),
        }


def build_runtime(
    *,
    event_bus: Optional[EventBus] = None,
    force_in_memory: bool = False,
    health_provider: Optional[Callable[[], dict]] = None,
) -> BenjiiRuntime:
    bus = event_bus or build_event_bus(force_in_memory=force_in_memory)
    metrics = PrimeMetrics()

    env_raw = (os.getenv("RUNTIME_ENV") or "dev").strip().lower()
    environment = (
        Environment(env_raw)
        if env_raw in {"dev", "staging", "production"}
        else Environment.DEV
    )
    policy = PolicyEngine(environment=environment)
    approvals = ApprovalManager()
    break_glass = BreakGlassManager()
    # Sovereign Quantum Global Audit (SQGA): the audit trail is LICK-signed and
    # KoreChain-anchored (GENESIS-07). The SQGA KoreChain uses its OWN durable
    # path (SQGA_CHAIN_PATH) so it never contends with any other KoreChain
    # writer. In production the plane is ENFORCED (fail-closed) unless
    # SQGA_ENFORCE=false; a missing LICK-HMAC key then refuses every audit
    # append, and therefore every authoritative action (NO_SILENT_FAILURES).
    sqga_authority = mint(
        "SQGA", "BENJII", {"authority": "benjii-prime-audit", "root": GENESIS_ROOT}
    )
    sqga_chain = KoreChain(path=(os.getenv("SQGA_CHAIN_PATH") or None))
    sqga_plane = build_sqga_plane(
        authority_kore_id=sqga_authority,
        korechain=sqga_chain,
        agent_id="benjii-prime",
    )
    audit = AuditTrail(path=os.getenv("BENJII_AUDIT_PATH") or None, sqga=sqga_plane)
    planner = ReleasePlanner()

    # Error router: publish an error envelope to the mapped topic (fail-loud).
    def _error_router(
        category: str, message: str, detail: Mapping[str, Any], correlation_id: str
    ) -> None:
        topic = ERROR_TOPIC_BY_CATEGORY.get(category, TOPICS["infrastructure_errors"])
        env = EventEnvelope.create(
            topic,
            "error",
            {"category": category, "message": message, "detail": dict(detail)},
            correlation_id=correlation_id,
            source="benjii-prime",
            severity="HIGH",
        )
        try:
            bus.publish(env)
        except Exception as exc:  # noqa: BLE001 - audited, never silent
            audit.append(
                "eventbus",
                "error_publish_failed",
                {"topic": topic, "error": str(exc)},
                correlation_id=correlation_id,
            )

    # Simulation status -> infrastructure-status topic.
    def _sim_status(event_type: str, detail: Mapping[str, Any]) -> None:
        env = EventEnvelope.create(
            TOPICS["infrastructure_status"],
            event_type,
            dict(detail),
            correlation_id=str(detail.get("correlationId", "")),
            source="benjii-prime",
        )
        try:
            bus.publish(env)
        except Exception:  # noqa: BLE001 - simulation status is best-effort but audited
            audit.append(
                "eventbus",
                "sim_status_publish_failed",
                {"eventType": event_type},
                correlation_id=str(detail.get("correlationId", "")),
            )

    simulation = SimulationRunner(
        status_sink=_sim_status,
        live_connectors_enabled=(
            os.getenv("BENJII_LIVE_CONNECTORS", "false").strip().lower() == "true"
        ),
    )

    notifier = NotificationAgent(
        sender=_teams_sender_factory(), error_router=_error_router
    )

    registry = AgentRegistry(
        [
            SimulationAgent(simulation, error_router=_error_router),
            PaymentAgent(error_router=_error_router),
            SettlementAgent(error_router=_error_router),
            ComplianceAgent(error_router=_error_router),
            VaultAgent(error_router=_error_router),
            InfrastructureAgent(error_router=_error_router),
            MonitoringAgent(
                health_provider or (lambda: {"status": "ok"}),
                error_router=_error_router,
            ),
            AuditAgent(audit, error_router=_error_router),
            RegistryIntegrityAgent(error_router=_error_router),
            SyncStateAgent(error_router=_error_router),
            DeploymentReadinessAgent(planner, error_router=_error_router),
            ReleaseControlAgent(planner, error_router=_error_router),
            notifier,
        ]
    )

    loop = PrimeLoop(
        event_bus=bus,
        policy=policy,
        approvals=approvals,
        break_glass=break_glass,
        audit=audit,
        registry=registry,
        notifier=notifier,
        metrics=metrics,
    )
    return BenjiiRuntime(
        loop=loop,
        event_bus=bus,
        policy=policy,
        approvals=approvals,
        break_glass=break_glass,
        audit=audit,
        registry=registry,
        simulation=simulation,
        planner=planner,
        metrics=metrics,
    )
