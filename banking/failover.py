from __future__ import annotations

from typing import Any, Dict, List, Protocol

from banking.usettl.base import TerminalRailError
from core.eventbus.bus import EventBus

# Statuses that mean the rail genuinely accepted the instruction.
# DISPATCHED/SHADOW_DISPATCHED are the legacy external-rail claims;
# POSTED_INTERNAL/SETTLED are the USETTL engine's honest truth classes.
ACCEPTED_STATUSES = {"DISPATCHED", "SHADOW_DISPATCHED", "POSTED_INTERNAL", "SETTLED"}


class RailAdapter(Protocol):
    def send(self, payload: Dict[str, Any], correlation_id: str, shadow_mode: bool = True) -> Dict[str, Any]:
        ...


class FailoverOrchestrator:
    def __init__(self, event_bus: EventBus, adapters: Dict[str, RailAdapter]) -> None:
        self._event_bus = event_bus
        self._adapters = {k.upper(): v for k, v in adapters.items()}

    def execute(
        self,
        *,
        rails_in_order: List[str],
        rail_payloads: Dict[str, Dict[str, Any]],
        correlation_id: str,
        shadow_mode: bool = True,
    ) -> Dict[str, Any]:
        errors: List[Dict[str, str]] = []

        for rail in rails_in_order:
            adapter = self._adapters.get(rail.upper())
            payload = rail_payloads.get(rail.upper())
            if adapter is None or payload is None:
                errors.append({"rail": rail, "error": "adapter-or-payload-missing"})
                continue

            try:
                response = adapter.send(payload, correlation_id=correlation_id, shadow_mode=shadow_mode)
                status = str(response.get("status", ""))
                if status in ACCEPTED_STATUSES:
                    self._event_bus.publish(
                        "korenet-ops-events",
                        {
                            "correlationId": correlation_id,
                            "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                            "stage": "banking.failover",
                            "status": "RAIL_SELECTED",
                            "timestampUtc": _utc(),
                            "payload": {"rail": rail, "response": response},
                        },
                    )
                    return {"accepted": True, "rail": rail, "response": response, "errors": errors}

                errors.append({"rail": rail, "error": f"unexpected-status:{status}"})
            except TerminalRailError as exc:
                # Fail-closed refusal (verification/validation/posture) — terminal.
                # Cascading to a weaker tier would let a strict-tier refusal be
                # evaded by a lenient one; failover exists for availability only.
                errors.append({"rail": rail, "error": str(exc), "terminal": "true"})
                self._event_bus.publish_error(
                    "settlement",
                    correlation_id=correlation_id,
                    source="banking.failover",
                    code="RAIL_TERMINAL_REFUSAL",
                    message=f"{rail} refused the instruction fail-closed: {exc}",
                    context={"rail": rail, "attempts": errors},
                    severity="HIGH",
                )
                return {"accepted": False, "errors": errors, "terminal": True}
            except Exception as exc:
                errors.append({"rail": rail, "error": str(exc)})

        self._event_bus.publish_error(
            "infrastructure",
            correlation_id=correlation_id,
            source="banking.failover",
            code="RAIL_FAILOVER_EXHAUSTED",
            message="No rail accepted the transfer",
            context={"attempts": errors},
            severity="HIGH",
        )
        return {"accepted": False, "errors": errors}


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
