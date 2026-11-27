"""KALEF.ModelRouter + ModelRegistry + ModelEvaluation + ExperimentManager
(Omega-50 §9, §13).

Routing is a deterministic, auditable policy: eligible models are filtered
by hard constraints (data classification ceiling, jurisdiction, provider
availability, capability coverage) then scored on the remaining dimensions.
RESTRICTED_FINANCIAL/SOVEREIGN data can never route to a model whose
maxDataClassification is below the requirement — no restricted data to
unauthorised providers.

Champion–challenger experiments compare versions on recorded metrics and
can never carry financialActionsAllowed=True.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class RoutingError(Exception):
    pass


CLASSIFICATION_RANK = {c: i for i, c in enumerate(models.DATA_CLASSIFICATIONS)}
LATENCY_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
COMPLEXITY_RANK = {"TRIVIAL": 0, "STANDARD": 1, "COMPLEX": 2, "REASONING": 3}


class ModelRegistry:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def register(self, req: models.ModelRegisterRequest) -> Dict[str, Any]:
        if req.maxDataClassification not in models.DATA_CLASSIFICATIONS:
            raise RoutingError(
                f"maxDataClassification must be one of {models.DATA_CLASSIFICATIONS}"
            )
        if req.latencyClass not in LATENCY_RANK:
            raise RoutingError("latencyClass must be LOW|MEDIUM|HIGH")
        existing = self._s.find_one(
            "model", modelId=req.modelId, version=req.version
        )
        doc = {
            "modelId": req.modelId,
            "provider": req.provider,
            "version": req.version,
            "capabilities": sorted(set(req.capabilities)),
            "costPerKToken": req.costPerKToken,
            "latencyClass": req.latencyClass,
            "maxDataClassification": req.maxDataClassification,
            "jurisdictions": req.jurisdictions,
            "trainingSupported": req.trainingSupported,
            "providerAllowsTraining": req.providerAllowsTraining,
            "endpointRef": req.endpointRef,
            "status": "REGISTERED",
            "performance": {"evalScore": None, "driftScore": None},
            "providerAvailable": True,
        }
        if existing:
            forbidden = {"modelId", "provider"}
            patch = {k: v for k, v in doc.items() if k not in forbidden}
            return self._s.update("model", existing["id"], patch, req.actor,
                                  action="re-registered",
                                  correlation_id=req.correlationId)
        created, _ = self._s.put("model", doc, req.actor,
                                 correlation_id=req.correlationId)
        self._p.emit(
            "kalef.model.registered", req.correlationId or new_correlation_id(),
            {"modelId": req.modelId, "provider": req.provider,
             "version": req.version},
        )
        return created

    def set_status(self, doc_id: str, status: str, actor: str,
                   correlation_id: Optional[str] = None) -> Dict[str, Any]:
        if status not in models.MODEL_STATUSES:
            raise RoutingError(f"status must be one of {models.MODEL_STATUSES}")
        return self._s.update("model", doc_id, {"status": status}, actor,
                              action=f"status:{status}",
                              correlation_id=correlation_id)

    def record_evaluation(self, model_id: str, version: str, eval_score: float,
                          drift_score: Optional[float], actor: str,
                          correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.find_one("model", modelId=model_id, version=version)
        if doc is None:
            raise RoutingError(f"model {model_id}@{version} not registered")
        perf = dict(doc.get("performance") or {})
        perf["evalScore"] = eval_score
        if drift_score is not None:
            perf["driftScore"] = drift_score
        status = doc["status"]
        if status == "REGISTERED" and eval_score is not None:
            status = "ELIGIBLE"
        return self._s.update(
            "model", doc["id"],
            {"performance": perf, "status": status},
            actor, action="evaluated", correlation_id=correlation_id,
        )

    def get(self, model_id: str, version: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.find_one("model", modelId=model_id, version=version)
        if doc is None:
            raise RoutingError(f"model {model_id} not registered")
        return doc

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.find("model", status=status)


class ModelRouter:
    """Deterministic policy router — every decision is explainable."""

    def __init__(self, store: storemod.MemoryStore) -> None:
        self._s = store

    def route(self, req: models.RouteRequest) -> Dict[str, Any]:
        if req.dataClassification not in CLASSIFICATION_RANK:
            raise RoutingError("unknown dataClassification")
        required_rank = CLASSIFICATION_RANK[req.dataClassification]
        eligible, excluded = [], []
        for m in self._s.find("model"):
            reasons = self._eligibility(m, req, required_rank)
            if reasons:
                excluded.append({"modelId": m["modelId"], "version": m["version"],
                                 "reasons": reasons})
            else:
                eligible.append(m)
        if not eligible:
            return {"selected": None, "fallbacks": [], "excluded": excluded,
                    "reason": "no eligible model under hard constraints"}
        scored = sorted(eligible, key=lambda m: -self._score(m, req))
        return {
            "selected": self._view(scored[0], self._score(scored[0], req)),
            "fallbacks": [self._view(m, self._score(m, req)) for m in scored[1:3]],
            "excluded": excluded,
            "dimensions": list(models.ROUTING_DIMENSIONS),
        }

    def _eligibility(self, m: Dict[str, Any], req: models.RouteRequest,
                     required_rank: int) -> List[str]:
        reasons = []
        if m.get("status") not in ("ELIGIBLE", "ACTIVE", "SHADOW"):
            reasons.append("status_not_routable")
        if not m.get("providerAvailable", True):
            reasons.append("provider_unavailable")
        if CLASSIFICATION_RANK.get(m.get("maxDataClassification", "INTERNAL"), 1) < required_rank:
            reasons.append("data_classification_exceeds_model_clearance")
        if req.jurisdiction and m.get("jurisdictions") and req.jurisdiction not in m["jurisdictions"]:
            reasons.append("jurisdiction_not_supported")
        needed = set(req.requiredCapabilities or [])
        if needed and not needed <= set(m.get("capabilities") or []):
            reasons.append("missing_required_capabilities")
        if req.maxLatencyClass and LATENCY_RANK.get(m.get("latencyClass", "HIGH"), 2) > LATENCY_RANK[req.maxLatencyClass]:
            reasons.append("latency_above_budget")
        if req.maxCostPerKToken is not None and (m.get("costPerKToken") or 0) > req.maxCostPerKToken:
            reasons.append("cost_above_budget")
        return reasons

    def _score(self, m: Dict[str, Any], req: models.RouteRequest) -> float:
        perf = (m.get("performance") or {}).get("evalScore") or 0.5
        latency = 1.0 / (1 + LATENCY_RANK.get(m.get("latencyClass", "MEDIUM"), 1))
        cost = 1.0 / (1 + (m.get("costPerKToken") or 0))
        status_bonus = {"ACTIVE": 0.2, "ELIGIBLE": 0.1, "SHADOW": 0.0}.get(m.get("status"), 0.0)
        drift = (m.get("performance") or {}).get("driftScore") or 0.0
        return round(0.5 * perf + 0.2 * latency + 0.1 * cost + status_bonus - 0.3 * drift, 4)

    @staticmethod
    def _view(m: Dict[str, Any], score: float) -> Dict[str, Any]:
        return {
            "modelId": m["modelId"], "provider": m["provider"],
            "version": m["version"], "score": score,
            "latencyClass": m["latencyClass"],
            "maxDataClassification": m["maxDataClassification"],
            "status": m["status"],
        }


class ExperimentManager:
    """Champion–challenger (§13): shadow → canary/A-B → promote/rollback."""

    _FLOW = {
        "PROPOSED": ["BASELINE_EVALUATION", "REJECTED"],
        "BASELINE_EVALUATION": ["CANDIDATE_EVALUATION", "REJECTED"],
        "CANDIDATE_EVALUATION": ["SHADOW", "REJECTED"],
        "SHADOW": ["CANARY", "AB_TEST", "REJECTED"],
        "CANARY": ["PROMOTED", "ROLLED_BACK"],
        "AB_TEST": ["PROMOTED", "ROLLED_BACK"],
        "PROMOTED": ["ROLLED_BACK"],
    }

    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def create(self, req: models.ExperimentCreateRequest) -> Dict[str, Any]:
        if req.financialActionsAllowed:
            raise RoutingError(
                "experiments may never execute real financial actions — "
                "financialActionsAllowed must stay False (§13)"
            )
        doc, _ = self._s.put(
            "experiment",
            {
                "name": req.name,
                "championRef": req.championRef,
                "challengerRef": req.challengerRef,
                "status": "PROPOSED",
                "evaluationProfile": req.evaluationProfile,
                "trafficPercent": req.trafficPercent,
                "financialActionsAllowed": False,
                "metrics": {"baseline": {}, "candidate": {}},
                "comparisons": {},
            },
            req.actor, correlation_id=req.correlationId,
        )
        self._p.emit(
            "kalef.experiment.created", req.correlationId or new_correlation_id(),
            {"experimentId": doc["id"], "champion": req.championRef,
             "challenger": req.challengerRef},
        )
        return doc

    def record_metrics(self, exp_id: str, arm: str, metrics: Dict[str, Any],
                       actor: str, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("experiment", exp_id)
        if arm not in ("baseline", "candidate"):
            raise RoutingError("arm must be baseline|candidate")
        m = dict(doc["metrics"])
        m[arm].update(metrics)
        # Compute comparison views when both arms have data.
        comp = dict(doc.get("comparisons") or {})
        if m["baseline"] and m["candidate"]:
            for key in ("latency", "cost", "quality", "security", "regressions"):
                b, c = m["baseline"].get(key), m["candidate"].get(key)
                if b is not None and c is not None:
                    comp[f"{key}Delta"] = round(c - b, 6)
        return self._s.update(
            "experiment", exp_id, {"metrics": m, "comparisons": comp},
            actor, action="metrics_recorded", correlation_id=correlation_id,
        )

    def transition(self, exp_id: str, to_status: str, actor: str,
                   approval_ref: Optional[str] = None,
                   correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("experiment", exp_id)
        allowed = self._FLOW.get(doc["status"], [])
        if to_status not in allowed:
            raise RoutingError(
                f"illegal experiment transition {doc['status']} → {to_status}"
            )
        if to_status == "PROMOTED" and not approval_ref:
            raise RoutingError(
                "promotion requires approvalRef — approval-based promotion only"
            )
        out = self._s.update(
            "experiment", exp_id,
            {"status": to_status, "promotionApprovalRef": approval_ref},
            actor, action=f"status:{to_status}",
            correlation_id=correlation_id,
        )
        self._p.emit(
            "kalef.experiment.status", correlation_id or new_correlation_id(),
            {"experimentId": exp_id, "status": to_status},
            severity="MEDIUM" if to_status in ("PROMOTED", "ROLLED_BACK") else "LOW",
        )
        return out

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.find("experiment", status=status)
