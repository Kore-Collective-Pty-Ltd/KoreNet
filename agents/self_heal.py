from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from core.eventbus.bus import EventBus


@dataclass
class HealthSignal:
    component: str
    healthy: bool
    detail: str


@dataclass
class HealAction:
    component: str
    action: str
    executed: bool
    detail: str


class SelfHealAgent:
    def __init__(
        self,
        *,
        event_bus: EventBus,
        probes: Dict[str, Callable[[], HealthSignal]],
        remediations: Optional[Dict[str, Callable[[], str]]] = None,
    ) -> None:
        self._event_bus = event_bus
        self._probes = probes
        self._remediations = remediations or {}

    def run_once(self, correlation_id: str, dry_run: bool = True) -> List[HealAction]:
        actions: List[HealAction] = []

        for name, probe in self._probes.items():
            signal = probe()
            if signal.healthy:
                continue

            remediation = self._remediations.get(name)
            if remediation is None:
                actions.append(HealAction(component=name, action="none", executed=False, detail="no remediation"))
                continue

            if dry_run:
                actions.append(HealAction(component=name, action=remediation.__name__, executed=False, detail="dry-run"))
                continue

            try:
                detail = remediation()
                actions.append(HealAction(component=name, action=remediation.__name__, executed=True, detail=detail))
            except Exception as exc:
                actions.append(
                    HealAction(component=name, action=remediation.__name__, executed=False, detail=str(exc))
                )

        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": correlation_id,
                "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                "stage": "agents.self-heal",
                "status": "DRY_RUN" if dry_run else "EXECUTED",
                "timestampUtc": _utc(),
                "payload": {"actions": [a.__dict__ for a in actions]},
            },
        )

        return actions


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
