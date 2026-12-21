"""BPM ⇄ everything cross-integration orchestrator for the KoreNet Business Suite.

The suite is already event-sourced: every module write goes through
:class:`~korenet_infrastructure.api.business_suite.core.BusinessEventPublisher`,
which persists an immutable, LIFE-stamped, optionally Omega777-sealed audit event
and fans it out across the sovereign event mesh. This orchestrator adds the
*reaction* layer — when a module (especially **BPM**) emits a lifecycle event, it
evaluates declarative wiring rules and drives concrete effects across the other
suite modules and the sovereign ecosystem:

  * **ticket** — raises a real ticket in the Ticketing module.
  * **settlement** — submits to FastPass when the workflow carries settlement context.
  * **authorize** — checks Eternal Gateway for cross-sovereign authorization.
  * **notify** — targeted mesh fan-out to one ecosystem/module subscriber.
  * **broadcast** — fan-out to *every* suite module and *every* ecosystem target.

Every dispatch is persisted as an immutable ``suite_orchestration`` ledger event
(LIFE-stamped, Omega777-sealed, mesh fanned-out, globally audited). Each effect is
best-effort and never raises, so cross-integration can never break the source
module's own transaction.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from typing import Any, Dict, List, Optional

from .core import EntityStore, SUITE_SOURCE, get_cache
from .integration import get_mesh, registry
from ..business_module_base import utc_now

logger = logging.getLogger("KoreNet.BusinessSuite.Orchestrator")

XINT_TOPIC = os.environ.get("BUSINESS_SUITE_XINT_TOPIC", "korenet-business-xint")

SOVEREIGN_TIER = (
    "master-nexus-quantum-sovereign-omega777-omega-final-"
    "apex-elite-grandmaster-supreme-eternal-global-audit"
)

# Every suite module key (aligned with suite_router._modules).
SUITE_MODULES: List[str] = [
    "bpm", "workspace", "intranet", "neobank", "ticketing", "hr",
    "accounting", "finance", "fleet", "driver", "pmo",
]

# Declarative cross-integration wiring. Each event type maps to the downstream
# targets it drives and the effect used to drive them.
WIRING: Dict[str, List[Dict[str, str]]] = {
    "workflow.started": [
        {"target": "intranet", "effect": "notify"},
        {"target": "monitoring", "effect": "notify"},
    ],
    "workflow.transitioned": [
        {"target": "monitoring", "effect": "notify"},
        {"target": "validation", "effect": "notify"},
    ],
    "workflow.completed": [
        {"target": "accounting", "effect": "notify"},
        {"target": "finance", "effect": "notify"},
        {"target": "fastpass", "effect": "settlement"},
        {"target": "eternal_gateway", "effect": "authorize"},
        {"target": "sentinel", "effect": "notify"},
        {"target": "*", "effect": "broadcast"},
    ],
    "approval.requested": [
        {"target": "ticketing", "effect": "ticket"},
        {"target": "hr", "effect": "notify"},
    ],
    "approval.decided": [
        {"target": "ticketing", "effect": "notify"},
        {"target": "governance", "effect": "notify"},
    ],
}


_XINT = EntityStore(
    "suite_orchestration", id_prefix="XINT", entity_key="dispatch_id",
    created_action="XINT_DISPATCHED", updated_action="XINT_UPDATED",
)


class SuiteOrchestrator:
    """Cross-integration dispatcher binding BPM to every module + the ecosystem."""

    def dispatch(
        self,
        source_module: str,
        event_type: str,
        entity_id: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Drive every wired downstream effect for one lifecycle event.

        Best-effort: individual effect failures are captured, never raised, so
        the source module's own transaction is never broken.
        """
        ctx = dict(context or {})
        cid = ctx.get("correlationId") or f"xint-{uuid.uuid4().hex[:16]}"
        targets = WIRING.get(event_type, [])
        results: List[Dict[str, Any]] = []

        for wire in targets:
            target, effect = wire["target"], wire["effect"]
            try:
                if effect == "ticket":
                    res = self._effect_ticket(source_module, event_type, entity_id, ctx)
                elif effect == "settlement":
                    res = self._effect_settlement(ctx, cid)
                elif effect == "authorize":
                    res = self._effect_authorize(ctx, cid)
                elif effect == "broadcast":
                    res = self._effect_broadcast(source_module, event_type, entity_id, ctx, cid)
                else:
                    res = self._effect_notify(target, source_module, event_type, entity_id, ctx, cid)
                results.append({"target": target, "effect": effect, **res})
            except Exception as exc:  # noqa: BLE001 - cross-integration is best-effort
                logger.warning("xint effect failed target=%s effect=%s: %s", target, effect, exc)
                results.append({"target": target, "effect": effect, "status": "error", "error": str(exc)[:160]})

        ledger_id: Optional[str] = None
        try:
            ledger = _XINT.create(
                {
                    "source_module": source_module,
                    "event_type": event_type,
                    "entity_id": entity_id,
                    "correlationId": cid,
                    "targets": [r["target"] for r in results],
                    "results": results,
                    "context_keys": sorted(ctx.keys()),
                },
                alert=event_type in ("workflow.completed", "approval.decided"),
            )
            ledger_id = ledger["dispatch_id"]
        except Exception as exc:  # noqa: BLE001 - ledger write must never break the source
            logger.warning("xint ledger write failed source=%s event=%s: %s", source_module, event_type, exc)

        return {
            "dispatchId": ledger_id,
            "eventType": event_type,
            "source": source_module,
            "entityId": entity_id,
            "targetsDriven": len(results),
            "results": results,
            "correlationId": cid,
        }

    # -- effects (each best-effort, returns a short status dict) ---------------

    def _effect_ticket(self, source: str, event_type: str, entity_id: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
        from .ticketing_router import _TICKETS

        subject = ctx.get("subject") or f"{source}:{event_type} {entity_id}"
        ticket = _TICKETS.create(
            {
                "subject": f"[{source.upper()}] {subject}"[:200],
                "description": (
                    f"Auto-raised by the suite orchestrator from {source} "
                    f"{event_type} for {entity_id}. Context: "
                    f"{json.dumps(ctx, default=str)[:3500]}"
                ),
                "requester": ctx.get("actor") or "suite-orchestrator",
                "priority": ctx.get("priority", "high"),
                "category": "workflow",
                "status": "open",
                "comments": [],
            },
            alert=True,
        )
        return {"status": "created", "ticketId": ticket["ticket_id"]}

    def _effect_settlement(self, ctx: Dict[str, Any], cid: str) -> Dict[str, Any]:
        amount, currency = ctx.get("amount"), ctx.get("currency")
        if amount is None or not currency:
            return {"status": "skipped", "reason": "no settlement context"}
        from .integration import fastpass_submit

        res = fastpass_submit(
            {
                "amount": amount,
                "currency": currency,
                "reference": ctx.get("reference") or ctx.get("subject"),
                "beneficiary": ctx.get("beneficiary"),
            },
            correlation_id=cid,
        )
        return {"status": "submitted" if res.get("accepted") else "unreachable", "fastpass": res}

    def _effect_authorize(self, ctx: Dict[str, Any], cid: str) -> Dict[str, Any]:
        a, b, scope = ctx.get("sovereign_a"), ctx.get("sovereign_b"), ctx.get("scope")
        if not (a and b and scope):
            return {"status": "skipped", "reason": "no cross-sovereign context"}
        from .integration import eternal_gateway_authorized

        res = eternal_gateway_authorized(a, b, scope, correlation_id=cid)
        return {"status": "authorized" if res.get("authorized") else "denied", "gateway": res}

    def _effect_notify(self, target: str, source: str, event_type: str, entity_id: str, ctx: Dict[str, Any], cid: str) -> Dict[str, Any]:
        envelope = {
            "source": SUITE_SOURCE, "module": source, "action": f"xint.{event_type}",
            "target": target, "entityId": entity_id, "correlationId": cid,
            "payload": {"subject": ctx.get("subject"), "actor": ctx.get("actor")},
        }
        status = get_mesh().publish_event(XINT_TOPIC, envelope)
        return {"status": "fanned_out", "mesh": status}

    def _effect_broadcast(self, source: str, event_type: str, entity_id: str, ctx: Dict[str, Any], cid: str) -> Dict[str, Any]:
        eco = [e["key"] for e in registry()]
        delivered: List[str] = []
        for key in SUITE_MODULES + eco:
            envelope = {
                "source": SUITE_SOURCE, "module": source,
                "action": f"xint.broadcast.{event_type}", "target": key,
                "entityId": entity_id, "correlationId": cid,
                "payload": {"subject": ctx.get("subject")},
            }
            get_mesh().publish_event(XINT_TOPIC, envelope)
            delivered.append(key)
        return {"status": "broadcast", "delivered": len(delivered), "targets": delivered}

    # -- introspection + monitoring -------------------------------------------

    def wiring(self) -> Dict[str, Any]:
        target_set = sorted({w["target"] for wires in WIRING.values() for w in wires if w["target"] != "*"})
        return {
            "tier": SOVEREIGN_TIER,
            "eventTypes": WIRING,
            "targets": target_set,
            "suiteModules": SUITE_MODULES,
            "xintTopic": XINT_TOPIC,
        }

    def ledger(self, *, limit: int = 100, source: Optional[str] = None, event_type: Optional[str] = None) -> List[Dict[str, Any]]:
        items = _XINT.list(filters={"source_module": source, "event_type": event_type})
        return items[: max(1, limit)]

    def health(self, *, probe: bool = False, timeout: float = 3.0) -> Dict[str, Any]:
        dispatches = _XINT.count()
        eco = registry()
        return {
            "rule": "KoreNet=LIFE",
            "orchestrator": "suite-cross-integration",
            "tier": SOVEREIGN_TIER,
            "wiredEventTypes": list(WIRING.keys()),
            "targets": self.wiring()["targets"],
            "suiteModules": SUITE_MODULES,
            "dispatches": dispatches,
            "mesh": get_mesh().health(probe=probe, timeout=timeout),
            "ecosystemTargets": len(eco),
            "cache": get_cache().info(),
            "timestamp": utc_now(),
        }


_orchestrator: Optional[SuiteOrchestrator] = None
_orchestrator_lock = threading.Lock()


def get_orchestrator() -> SuiteOrchestrator:
    """Process-wide suite orchestrator (lazy singleton)."""
    global _orchestrator
    if _orchestrator is None:
        with _orchestrator_lock:
            if _orchestrator is None:
                _orchestrator = SuiteOrchestrator()
    return _orchestrator
