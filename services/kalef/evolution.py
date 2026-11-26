"""KALEF.SkillEvolution + ToolOptimizer + PromptOptimizer (Omega-50 §8).

Improvement candidates move through the mandated pipeline:

  DISCOVER_GAP → GENERATE_CANDIDATE → RISK_ASSESSMENT → ISOLATED_TESTING
    → REGRESSION_TESTING → APPROVAL_GATE → CONTROLLED_DEPLOYMENT
    → PERFORMANCE_MEASUREMENT → MQSGA_VERIFICATION → CERTIFIED

Hard guards:
  * A candidate may never modify permission/security/governance fields —
    agents cannot self-expand authority (FORBIDDEN_CANDIDATE_FIELDS,
    checked recursively into candidateDiff).
  * APPROVAL_GATE requires an approvalRef — no self-approved promotion.
  * MQSGA_VERIFICATION requires mqsga evidence — the certifier, not the
    fabric, confers production certification.
  * simulationOnly candidates cannot enter CONTROLLED_DEPLOYMENT.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class EvolutionError(Exception):
    pass


class TransitionDenied(EvolutionError):
    pass


# Ordered pipeline with gate requirements per transition.
STAGE_ORDER = list(models.IMPROVEMENT_STAGES)


def _contains_forbidden(diff: Any, path: str = "") -> Optional[str]:
    """Deep-scan a candidate diff for forbidden field names."""
    if isinstance(diff, dict):
        for k, v in diff.items():
            p = f"{path}.{k}" if path else str(k)
            if str(k) in models.FORBIDDEN_CANDIDATE_FIELDS:
                return p
            hit = _contains_forbidden(v, p)
            if hit:
                return hit
    elif isinstance(diff, list):
        for i, v in enumerate(diff):
            hit = _contains_forbidden(v, f"{path}[{i}]")
            if hit:
                return hit
    return None


class ImprovementPipeline:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def propose(self, req: models.ImprovementCandidateRequest) -> Dict[str, Any]:
        if req.kind not in models.IMPROVEMENT_KINDS:
            raise EvolutionError(
                f"kind must be one of {models.IMPROVEMENT_KINDS}"
            )
        forbidden = _contains_forbidden(req.candidateDiff)
        if forbidden:
            raise TransitionDenied(
                f"candidate modifies forbidden field {forbidden} — "
                "agents may not self-expand permissions or weaken security"
            )
        if req.targetAgentId:
            agent = self._s.find_one("agent", agentId=req.targetAgentId)
            if agent is None:
                raise EvolutionError(f"agent {req.targetAgentId} not registered")
        corr = req.correlationId or new_correlation_id()
        doc, _ = self._s.put(
            "improvement",
            {
                "kind": req.kind,
                "targetAgentId": req.targetAgentId,
                "title": req.title,
                "gapDescription": req.gapDescription,
                "candidateDiff": req.candidateDiff,
                "riskClassification": req.riskClassification,
                "simulationOnly": req.simulationOnly,
                "stage": "GENERATE_CANDIDATE",
                "stageHistory": [{"stage": "DISCOVER_GAP", "actor": req.actor}],
                "evidenceRefs": [],
                "approvalRef": None,
                "mqsgaEvidenceRef": None,
            },
            req.actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.improvement.proposed", corr,
            {"improvementId": doc["id"], "kind": req.kind,
             "targetAgentId": req.targetAgentId,
             "risk": req.riskClassification},
        )
        return doc

    def transition(
        self, improvement_id: str, req: models.ImprovementTransitionRequest
    ) -> Dict[str, Any]:
        doc = self._s.get("improvement", improvement_id)
        current = doc["stage"]
        if current in models.IMPROVEMENT_TERMINAL:
            raise TransitionDenied(f"improvement is terminal ({current})")
        target = req.toStage
        if target in ("REJECTED", "ABANDONED"):
            return self._finish(doc, target, req)
        if target not in STAGE_ORDER:
            raise TransitionDenied(f"unknown stage {target}")
        cur_i = STAGE_ORDER.index(current)
        tgt_i = STAGE_ORDER.index(target)
        if tgt_i != cur_i + 1:
            raise TransitionDenied(
                f"illegal transition {current} → {target}: stages advance "
                "one at a time through the mandated pipeline"
            )
        # Gate checks.
        if target == "RISK_ASSESSMENT" and not req.evidenceRefs:
            raise TransitionDenied("RISK_ASSESSMENT requires risk evidence refs")
        if target in ("ISOLATED_TESTING", "REGRESSION_TESTING") and doc["simulationOnly"] is False and doc["riskClassification"] in ("HIGH", "CRITICAL"):
            pass  # allowed — high risk still must be tested
        if target == "CONTROLLED_DEPLOYMENT":
            if doc["simulationOnly"]:
                raise TransitionDenied(
                    "simulationOnly candidates never reach deployment — "
                    "simulation results are kept separate from production evidence"
                )
            if not req.approvalRef and not doc.get("approvalRef"):
                raise TransitionDenied(
                    "CONTROLLED_DEPLOYMENT requires an approvalRef from the "
                    "APPROVAL_GATE — no self-approved promotion"
                )
        if target == "APPROVAL_GATE" and not req.approvalRef:
            raise TransitionDenied(
                "entering APPROVAL_GATE requires a K-ALEF/Teams approvalRef"
            )
        if target == "MQSGA_VERIFICATION" and not req.evidenceRefs:
            raise TransitionDenied(
                "MQSGA_VERIFICATION requires certification evidence refs"
            )
        if target == "CONTROLLED_DEPLOYMENT" and doc["riskClassification"] in ("HIGH", "CRITICAL") and not req.approvalRef:
            raise TransitionDenied("high-risk deployment requires approvalRef")

        patch: Dict[str, Any] = {
            "stage": target,
            "stageHistory": doc["stageHistory"]
            + [{"stage": target, "actor": req.actor, "notes": req.notes}],
            "evidenceRefs": sorted(set(doc.get("evidenceRefs", []) + req.evidenceRefs)),
        }
        if req.approvalRef:
            patch["approvalRef"] = req.approvalRef
        if target == "MQSGA_VERIFICATION":
            patch["mqsgaEvidenceRef"] = req.evidenceRefs[0] if req.evidenceRefs else None
            patch["stage"] = "CERTIFIED"  # MQSGA verification confers certification
            patch["stageHistory"] = patch["stageHistory"] + [
                {"stage": "CERTIFIED", "actor": req.actor}
            ]
        out = self._s.update(
            "improvement", improvement_id, patch, req.actor,
            action=f"stage:{target}",
            correlation_id=req.correlationId,
        )
        self._p.emit(
            "kalef.improvement.stage", req.correlationId or new_correlation_id(),
            {"improvementId": improvement_id, "from": current,
             "to": out["stage"], "kind": doc["kind"]},
            severity="MEDIUM" if out["stage"] in ("CONTROLLED_DEPLOYMENT", "CERTIFIED") else "LOW",
        )
        return out

    def _finish(self, doc: Dict[str, Any], status: str,
                req: models.ImprovementTransitionRequest) -> Dict[str, Any]:
        out = self._s.update(
            "improvement", doc["id"],
            {
                "stage": status,
                "stageHistory": doc["stageHistory"]
                + [{"stage": status, "actor": req.actor, "notes": req.notes}],
            },
            req.actor, action=f"stage:{status}",
            correlation_id=req.correlationId,
        )
        self._p.emit(
            "kalef.improvement.closed", req.correlationId or new_correlation_id(),
            {"improvementId": doc["id"], "status": status},
        )
        return out

    def rollback(self, improvement_id: str, actor: str, reason: str,
                 correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("improvement", improvement_id)
        if doc["stage"] not in ("CONTROLLED_DEPLOYMENT", "PERFORMANCE_MEASUREMENT", "CERTIFIED"):
            raise TransitionDenied(
                f"only deployed/certified improvements roll back (stage={doc['stage']})"
            )
        out = self._s.update(
            "improvement", improvement_id,
            {"stage": "ROLLED_BACK", "rollbackReason": reason,
             "stageHistory": doc["stageHistory"]
             + [{"stage": "ROLLED_BACK", "actor": actor, "notes": reason}]},
            actor, action="rolled_back", correlation_id=correlation_id,
        )
        self._p.emit(
            "kalef.improvement.rolled_back", correlation_id or new_correlation_id(),
            {"improvementId": improvement_id, "reason": reason},
            severity="HIGH",
        )
        return out

    def list(self, stage: Optional[str] = None,
             target_agent: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.find("improvement", stage=stage, targetAgentId=target_agent)
