"""Two-way institution communications bridge across Teams, EventBus, and control planes."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.sovereign.institution_registry import (
    get_institution,
    load_all_institutions,
    registry_summary,
)

logger = logging.getLogger("korenet.institution_comms_bridge")

VERSION = "7.7.7"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError:

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error("EventBus unavailable — dropped topic=%s", topic)


InboundHandler = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]


class InstitutionCommsBridge:
    """Routes inbound/outbound institution events with correlationId preservation."""

    def __init__(self) -> None:
        self._handlers: Dict[str, InboundHandler] = {}
        self._wire_default_handlers()

    def _wire_default_handlers(self) -> None:
        for inst in load_all_institutions():
            inst_id = str(inst.get("id", "")).upper()
            if not inst_id:
                continue
            self._handlers[inst_id] = self._default_handler
        try:
            from korenet_infrastructure.sovereign.sovereign_mesh_handlers import register_mesh_handlers

            register_mesh_handlers(self)
        except Exception as exc:
            logger.error("Sovereign mesh handler registration failed: %s", exc)

    @staticmethod
    def _default_handler(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
        correlation_id = payload.get("correlationId") or str(uuid.uuid4())
        outbound_topics = institution.get("outbound_topics") or []
        envelope = {
            "eventType": "INSTITUTION_OUTBOUND",
            "correlationId": correlation_id,
            "institutionId": institution.get("id"),
            "institutionType": institution.get("type"),
            "payload": payload,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": VERSION,
        }
        for topic in outbound_topics:
            _eb_publish(topic, envelope)
        if institution.get("type") == "control_plane":
            _eb_publish("control-plane-events", envelope)
        return {
            "success": True,
            "correlationId": correlation_id,
            "institutionId": institution.get("id"),
            "publishedTopics": outbound_topics,
        }

    def publish_inbound(
        self,
        institution_id: str,
        payload: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        institution = get_institution(institution_id)
        if not institution:
            return {"success": False, "error": f"Unknown institution: {institution_id}"}
        body = dict(payload)
        body["correlationId"] = correlation_id or body.get("correlationId") or str(uuid.uuid4())
        inbound_topics = institution.get("inbound_topics") or []
        envelope = {
            "eventType": "INSTITUTION_INBOUND",
            "correlationId": body["correlationId"],
            "institutionId": institution.get("id"),
            "institutionType": institution.get("type"),
            "payload": body,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": VERSION,
        }
        for topic in inbound_topics:
            _eb_publish(topic, envelope)
        handler = self._handlers.get(str(institution.get("id", "")).upper(), self._default_handler)
        result = handler(body, institution)
        _eb_publish("korenet-registry-events", {
            **envelope,
            "eventType": "INSTITUTION_TWO_WAY_ACK",
            "handlerResult": result,
        })
        return result

    def route_to_control_planes(
        self,
        institution_id: str,
        event_type: str,
        payload: Dict[str, Any],
        *,
        control_plane_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        correlation_id = payload.get("correlationId") or str(uuid.uuid4())
        targets = control_plane_ids or []
        if not targets:
            doc_flows = (get_institution(institution_id) or {}).get("control_planes")
            targets = doc_flows or ["KORENET", "TEAMS", "GBCC"]
        results = []
        for cp_id in targets:
            cp = get_institution(cp_id)
            if not cp:
                continue
            results.append(
                self.publish_inbound(
                    cp_id,
                    {
                        **payload,
                        "correlationId": correlation_id,
                        "sourceInstitutionId": institution_id,
                        "eventType": event_type,
                    },
                )
            )
        return {
            "success": True,
            "correlationId": correlation_id,
            "sourceInstitutionId": institution_id,
            "eventType": event_type,
            "targets": targets,
            "results": results,
        }

    def mesh_status(self) -> Dict[str, Any]:
        summary = registry_summary()
        return {
            "version": VERSION,
            "bridge": "InstitutionCommsBridge",
            "twoWayComms": True,
            "registry": summary,
            "handlerCount": len(self._handlers),
        }


_bridge: Optional[InstitutionCommsBridge] = None


def get_institution_comms_bridge() -> InstitutionCommsBridge:
    global _bridge
    if _bridge is None:
        _bridge = InstitutionCommsBridge()
    return _bridge
