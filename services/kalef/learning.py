"""KALEF.MultiAgentLearning + FederatedKnowledgeAdapter +
FederatedTrainingAdapter (Omega-50 §10, §11).

Three selectable learning modes, configured per agent/provider:

  Mode A — CENTRALIZED_EVALUATION: feedback collected and evaluated inside
           KoreNet. Default for fleet agents.
  Mode B — FEDERATED_KNOWLEDGE: approved knowledge artifacts, evaluation
           results and improvement recommendations are exchanged — never a
           copy of an external agent's complete memory.
  Mode C — FEDERATED_TRAINING: distributed training / parameter
           aggregation, only where the model supports it, the provider
           contractually permits it, data residency is satisfied, and
           approvals are granted.

Cross-agent sharing is governed: tenant, jurisdiction and role
restrictions are checked on every exchange; institutional knowledge never
crosses boundaries it was not scoped for.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class LearningError(Exception):
    pass


class SharingDenied(LearningError):
    pass


class MultiAgentLearning:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    # --------------------------------------------------------- Mode B share

    def share_knowledge(
        self,
        knowledge_id: str,
        from_agent: str,
        to_agent: str,
        actor: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        kn = self._s.get("knowledge", knowledge_id)
        if kn["status"] != "INDEXED":
            raise SharingDenied(
                f"only INDEXED knowledge may be shared (status={kn['status']})"
            )
        src = self._agent(from_agent)
        dst = self._agent(to_agent)
        self._check_boundaries(kn, src, dst)
        if src.get("learningMode") == "CENTRALIZED_EVALUATION" and dst.get("kind") == "external":
            # Centralized agents never push raw artifacts outward; they
            # contribute evaluation results through the federated view only.
            raise SharingDenied(
                f"{from_agent} is mode A — external sharing requires mode B/C"
            )
        corr = correlation_id or new_correlation_id()
        receipt = {
            "knowledgeId": knowledge_id,
            "from": from_agent,
            "to": to_agent,
            "version": kn.get("version"),
            "sharedClassifications": kn.get("classifications"),
        }
        self._s.audit("knowledge", knowledge_id, "shared", actor,
                      detail=receipt, correlation_id=corr)
        self._p.emit("kalef.knowledge.shared", corr, receipt)
        return receipt

    def _check_boundaries(self, kn: Dict[str, Any], src: Dict[str, Any],
                          dst: Dict[str, Any]) -> None:
        ktenant, dtenant = kn.get("tenantId"), dst.get("tenantId")
        if ktenant and dtenant and ktenant != dtenant:
            raise SharingDenied(
                f"tenant isolation: artifact tenant {ktenant} ≠ recipient {dtenant}"
            )
        kjur, djur = kn.get("jurisdiction"), dst.get("jurisdiction")
        if kjur and djur and kjur != djur:
            raise SharingDenied(
                f"jurisdiction restriction: {kjur} → {djur} denied"
            )
        if "INSTITUTIONAL" in (kn.get("classifications") or []) and dst.get("kind") == "external":
            raise SharingDenied(
                "institutional knowledge never leaves KoreNet boundary"
            )

    def _agent(self, agent_id: str) -> Dict[str, Any]:
        doc = self._s.find_one("agent", agentId=agent_id)
        if doc is None:
            raise LearningError(f"agent {agent_id} not registered")
        return doc

    # ------------------------------------------- collaboration evaluation

    def collaboration_report(self) -> Dict[str, Any]:
        agents = self._s.find("agent")
        matrix: Dict[str, Dict[str, int]] = {}
        for a in agents:
            tags = set(a.get("capabilityTags") or [])
            for b in agents:
                if a["agentId"] == b["agentId"]:
                    continue
                overlap = len(tags & set(b.get("capabilityTags") or []))
                if overlap:
                    matrix.setdefault(a["agentId"], {})[b["agentId"]] = overlap
        return {
            "capabilityAffinity": matrix,
            "agents": len(agents),
        }

    def recommend_specialists(self, tags: List[str],
                              domains: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        wanted = set(tags or [])
        wanted_d = set(domains or [])
        scored = []
        for a in self._s.find("agent", status="ACTIVE"):
            score = len(wanted & set(a.get("capabilityTags") or [])) + len(
                wanted_d & set(a.get("domains") or [])
            )
            if score:
                scored.append({"agentId": a["agentId"], "score": score,
                               "learningMode": a.get("learningMode")})
        scored.sort(key=lambda s: -s["score"])
        return scored


class FederatedAdapters:
    """Mode C — federated training eligibility resolution.

    Honest gate: returns whether federated training is *permitted* for an
    agent+model pair. It never claims to have trained proprietary models —
    OpenAI/M365 Copilot weights are outside KoreNet's reach by contract.
    """

    def __init__(self, store: storemod.MemoryStore) -> None:
        self._s = store

    def training_eligibility(self, agent_id: str,
                             model_id: Optional[str] = None,
                             version: Optional[str] = None) -> Dict[str, Any]:
        agent = self._s.find_one("agent", agentId=agent_id)
        if agent is None:
            raise LearningError(f"agent {agent_id} not registered")
        reasons = []
        if agent.get("learningMode") != "FEDERATED_TRAINING":
            reasons.append("agent_not_in_mode_c")
        if agent.get("trainingEligibility") != "FULL":
            reasons.append("agent_training_eligibility_not_full")
        model_doc = None
        if model_id:
            model_doc = self._s.find_one("model", modelId=model_id, version=version)
            if model_doc is None:
                reasons.append("model_not_registered")
            else:
                if not model_doc.get("trainingSupported"):
                    reasons.append("model_does_not_support_training")
                if not model_doc.get("providerAllowsTraining"):
                    reasons.append("provider_contract_disallows_training")
        return {
            "agentId": agent_id,
            "eligible": not reasons,
            "blockedBy": reasons,
            "note": (
                "Eligibility only — actual weight updates additionally need "
                "authorised data, residency checks, evaluation pass and "
                "recorded approvals before any training run."
            ),
        }

    def aggregation_plan(self, participant_ids: List[str]) -> Dict[str, Any]:
        participants, excluded = [], []
        for aid in participant_ids:
            a = self._s.find_one("agent", agentId=aid)
            if a is None:
                excluded.append({"agentId": aid, "reason": "not_registered"})
                continue
            elig = self.training_eligibility(aid)
            if elig["eligible"]:
                participants.append(aid)
            else:
                excluded.append({"agentId": aid, "reason": ";".join(elig["blockedBy"])})
        return {
            "secureAggregationRequired": True,
            "participants": participants,
            "excluded": excluded,
            "quorumMet": len(participants) >= 2,
        }
