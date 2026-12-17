"""BPM sovereign orchestrator — gates GBCC, Sentinel, bank escalation, and cross-institution flows."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.institution_comms_bridge import get_institution_comms_bridge
from korenet_infrastructure.sovereign.institution_registry import (
    get_institution,
    load_registry_yaml,
)

logger = logging.getLogger("korenet.bpm_sovereign_orchestrator")

VERSION = "7.7.7"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError:

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error("EventBus unavailable — dropped topic=%s", topic)


class BpmSovereignOrchestrator:
    """Starts sovereign BPM flows and fans out to institution comms bridge."""

    def __init__(self) -> None:
        self._bridge = get_institution_comms_bridge()
        self._flows = load_registry_yaml().get("bpm_flows") or {}

    def _flow_spec(self, flow_type: str) -> Dict[str, Any]:
        spec = self._flows.get(flow_type)
        if not spec:
            raise ValueError(f"Unknown sovereign BPM flow: {flow_type}")
        return spec

    def start_flow(
        self,
        flow_type: str,
        *,
        institution_id: str,
        correlation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        spec = self._flow_spec(flow_type)
        cid = correlation_id or str(uuid.uuid4())
        ctx = dict(context or {})
        workflow_id = f"SOV-{flow_type.upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        instance = {
            "workflowId": workflow_id,
            "workflowType": flow_type.upper(),
            "institutionId": institution_id,
            "correlationId": cid,
            "currentState": spec.get("initial_state", "intake"),
            "states": spec.get("states", []),
            "terminalStates": spec.get("terminal_states", []),
            "requiresTeamsApproval": spec.get("requires_teams_approval", False),
            "context": ctx,
            "startedAt": datetime.now(timezone.utc).isoformat(),
            "version": VERSION,
            "orchestrationMode": "LIVE",
        }
        phases = [
            "INSTITUTION_INTAKE",
            "BPM_TASK",
            "TWO_WAY_COMMS",
            "EXECUTE",
            "AUDIT_PUBLISH",
        ]
        try:
            from korenet_infrastructure.services.ecosystem_bpm_bridge import (
                start_orchestration_workflow,
            )

            bpm = start_orchestration_workflow(
                ecosystem_id=f"institution-{institution_id}",
                correlation_id=cid,
                phases=phases,
                workflow_type="SOVEREIGN_INSTITUTION_FLOW",
            )
            instance["bpm"] = bpm
            instance["bpmInstanceId"] = bpm.get("bpmInstanceId")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Institution BPM bridge unavailable: %s", exc)
        _eb_publish("quest-decision-log", {
            "eventType": "SOVEREIGN_BPM_STARTED",
            **instance,
        })
        _eb_publish("institution-bpm-events", instance)
        institution = get_institution(institution_id)
        control_planes = spec.get("control_planes") or []
        route_result = self._bridge.route_to_control_planes(
            institution_id,
            f"SOVEREIGN_BPM_{flow_type.upper()}",
            {"workflowId": workflow_id, "flowType": flow_type, **ctx},
            control_plane_ids=control_planes,
        )
        if institution and institution.get("teams_channel"):
            _eb_publish("teams-events", {
                "eventType": "BPM_TASK_OPENED",
                "correlationId": cid,
                "workflowId": workflow_id,
                "teamsChannel": institution.get("teams_channel"),
                "flowType": flow_type,
                "subject": ctx.get("subject", flow_type),
            })
        logger.info(
            "Sovereign BPM started flow=%s institution=%s workflowId=%s correlationId=%s",
            flow_type,
            institution_id,
            workflow_id,
            cid,
        )
        return {
            "success": True,
            "started": True,
            "workflowId": workflow_id,
            "flowType": flow_type,
            "correlationId": cid,
            "currentState": instance["currentState"],
            "controlPlanes": control_planes,
            "routeResult": route_result,
        }

    def transition(
        self,
        workflow_id: str,
        *,
        to_state: str,
        actor: str,
        note: str = "",
        correlation_id: Optional[str] = None,
        bpm_instance_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cid = correlation_id or str(uuid.uuid4())
        if bpm_instance_id:
            try:
                from korenet_infrastructure.services.bpm_orchestration_driver import (
                    _transition_instance,
                )

                _transition_instance(
                    bpm_instance_id,
                    to_state=to_state,
                    actor=actor,
                    note=note or f"sovereign transition workflowId={workflow_id}",
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("BPM instance transition failed: %s", exc)
        event = {
            "eventType": "SOVEREIGN_BPM_TRANSITION",
            "workflowId": workflow_id,
            "toState": to_state,
            "actor": actor,
            "note": note,
            "correlationId": cid,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        _eb_publish("quest-decision-log", event)
        _eb_publish("institution-bpm-events", event)
        return {"success": True, **event}

    def list_flows(self) -> List[str]:
        return list(self._flows.keys())


_orchestrator: Optional[BpmSovereignOrchestrator] = None


def get_bpm_sovereign_orchestrator() -> BpmSovereignOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = BpmSovereignOrchestrator()
    return _orchestrator
