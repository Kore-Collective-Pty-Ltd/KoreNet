"""KALEF.AgentRegistry + KALEF.CapabilityRegistry.

Universal discovery and participation register for every eligible KoreNet
agent (Omega-50 §3). Fleet agents, service agents and external provider
agents share one record shape; each keeps its own identity, permissions,
knowledge boundaries and learning configuration.

Capability matching is honest: delegation/learning recommendations are
scored only on declared capabilityTags + domains — a zero-overlap agent is
never recommended on a guess.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class RegistryError(Exception):
    pass


class AgentNotFound(RegistryError):
    pass


class AgentRegistry:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    # ------------------------------------------------------------ register

    def register(self, req: models.AgentRegisterRequest) -> Dict[str, Any]:
        if req.kind not in models.AGENT_KINDS:
            raise RegistryError(f"kind must be one of {models.AGENT_KINDS}")
        if req.trainingEligibility not in models.TRAINING_ELIGIBILITY:
            raise RegistryError(
                f"trainingEligibility must be one of {models.TRAINING_ELIGIBILITY}"
            )
        if req.learningMode not in models.LEARNING_MODES:
            raise RegistryError(
                f"learningMode must be one of {models.LEARNING_MODES}"
            )
        corr = req.correlationId or new_correlation_id()
        existing = self._s.find_one("agent", agentId=req.agentId)
        doc = {
            "agentId": req.agentId,
            "agentName": req.agentName,
            "agentRole": req.agentRole,
            "agentOwner": req.agentOwner,
            "agentVersion": req.agentVersion,
            "kind": req.kind,
            "status": "REGISTERED",
            "modelProvider": req.modelProvider,
            "modelId": req.modelId,
            "modelVersion": req.modelVersion,
            "knowledgeSources": req.knowledgeSources,
            "memorySources": req.memorySources,
            "registeredTools": req.registeredTools,
            "registeredSkills": req.registeredSkills,
            "capabilityTags": sorted(set(req.capabilityTags)),
            "domains": sorted(set(req.domains)),
            "executionPermissions": req.executionPermissions,
            "trainingEligibility": req.trainingEligibility,
            "learningMode": req.learningMode,
            "supportedLearningMethods": req.supportedLearningMethods,
            "evaluationProfile": req.evaluationProfile,
            "feedbackProfile": req.feedbackProfile,
            "deploymentReference": req.deploymentReference,
            "monitoringStatus": "UNKNOWN",
            "certificationStatus": "UNCERTIFIED",
            "tenantId": req.tenantId,
            "jurisdiction": req.jurisdiction,
            "lastSeenAt": None,
        }
        if existing:
            # Re-registration updates metadata, never the identity or
            # permission scope of a live record.
            forbidden = {"agentId", "kind", "executionPermissions", "status"}
            patch = {k: v for k, v in doc.items() if k not in forbidden}
            return self._s.update(
                "agent", existing["id"], patch, req.actor,
                action="re-registered", correlation_id=corr,
            )
        created, _ = self._s.put(
            "agent", doc, req.actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.agent.registered", corr,
            {"agentId": req.agentId, "kind": req.kind,
             "learningMode": req.learningMode,
             "trainingEligibility": req.trainingEligibility},
        )
        return created

    def activate(self, agent_id: str, actor: str, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self.get(agent_id)
        if doc["status"] == "RETIRED":
            raise RegistryError(f"agent {agent_id} is retired")
        out = self._s.update(
            "agent", doc["id"], {"status": "ACTIVE"}, actor,
            action="activated", correlation_id=correlation_id,
        )
        self._p.emit(
            "kalef.agent.activated", correlation_id or new_correlation_id(),
            {"agentId": agent_id},
        )
        return out

    def suspend(self, agent_id: str, actor: str, reason: str,
                correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self.get(agent_id)
        out = self._s.update(
            "agent", doc["id"],
            {"status": "SUSPENDED", "suspensionReason": reason},
            actor, action="suspended", correlation_id=correlation_id,
        )
        self._p.emit(
            "kalef.agent.suspended", correlation_id or new_correlation_id(),
            {"agentId": agent_id, "reason": reason}, severity="MEDIUM",
        )
        return out

    def heartbeat(self, agent_id: str, actor: str) -> Dict[str, Any]:
        doc = self.get(agent_id)
        return self._s.update(
            "agent", doc["id"],
            {"lastSeenAt": storemod._now(), "monitoringStatus": "OBSERVED"},
            actor, action="heartbeat",
        )

    # -------------------------------------------------------------- queries

    def get(self, agent_id: str) -> Dict[str, Any]:
        doc = self._s.find_one("agent", agentId=agent_id)
        if doc is None:
            raise AgentNotFound(f"agent {agent_id} not registered")
        return doc

    def list(self, status: Optional[str] = None, kind: Optional[str] = None,
             domain: Optional[str] = None) -> List[Dict[str, Any]]:
        agents = self._s.find("agent", status=status, kind=kind)
        if domain:
            agents = [a for a in agents if domain in (a.get("domains") or [])]
        return agents

    def eligible_for_learning(self) -> List[Dict[str, Any]]:
        return [
            a for a in self.list(status="ACTIVE")
            if a.get("trainingEligibility") != "NONE"
        ]

    # ---------------------------------------------------- capability match

    def match_capabilities(
        self,
        tags: List[str],
        domains: Optional[List[str]] = None,
        require_active: bool = True,
    ) -> List[Dict[str, Any]]:
        """Score agents by declared capability overlap — never zero-guess."""
        wanted = set(tags or [])
        wanted_domains = set(domains or [])
        scored = []
        for a in self._s.find("agent"):
            if require_active and a.get("status") != "ACTIVE":
                continue
            overlap = len(wanted & set(a.get("capabilityTags") or []))
            domain_overlap = len(wanted_domains & set(a.get("domains") or []))
            if wanted and overlap == 0 and (not wanted_domains or domain_overlap == 0):
                continue
            scored.append({
                "agentId": a["agentId"],
                "agentName": a["agentName"],
                "score": overlap + domain_overlap,
                "capabilityOverlap": sorted(wanted & set(a.get("capabilityTags") or [])),
                "domainOverlap": sorted(wanted_domains & set(a.get("domains") or [])),
                "learningMode": a.get("learningMode"),
            })
        scored.sort(key=lambda s: -s["score"])
        return scored

    def participation_matrix(self) -> Dict[str, Any]:
        """Omega-50 §3 reporting view: who participates and how."""
        agents = self._s.find("agent")
        by_mode: Dict[str, List[str]] = {m: [] for m in models.LEARNING_MODES}
        ineligible = []
        for a in agents:
            if a.get("trainingEligibility") == "NONE" or a.get("status") != "ACTIVE":
                ineligible.append(a["agentId"])
            else:
                by_mode.setdefault(a.get("learningMode", "CENTRALIZED_EVALUATION"), [])
                by_mode[a.get("learningMode", "CENTRALIZED_EVALUATION")].append(a["agentId"])
        return {
            "totalRegistered": len(agents),
            "active": len([a for a in agents if a.get("status") == "ACTIVE"]),
            "byLearningMode": by_mode,
            "excluded": ineligible,
        }


class CapabilityRegistry:
    """Skill/tool catalogue per agent — the substrate §8 evolution operates on."""

    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def catalogue(self, agent_id: str) -> Dict[str, Any]:
        doc = self._s.find_one("agent", agentId=agent_id)
        if doc is None:
            raise AgentNotFound(f"agent {agent_id} not registered")
        return {
            "agentId": agent_id,
            "registeredTools": doc.get("registeredTools") or [],
            "registeredSkills": doc.get("registeredSkills") or [],
            "capabilityTags": doc.get("capabilityTags") or [],
        }
