"""KALEF.PredictiveIntelligence + DriftDetector + RegressionEngine +
SafetyEvaluator (Omega-50 §12).

Predictions are derived from recorded outcomes/telemetry — published with
evidence references and confidence, and kept strictly separate from
production evidence when produced by simulation. This module computes
from store state; it does not fabricate signals where no data exists.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class PredictiveError(Exception):
    pass


PREDICTION_SUBJECTS = (
    "agent_failure", "tool_failure", "integration_degradation",
    "queue_backlog", "workflow_delay", "deployment_regression",
    "infrastructure_capacity", "node_disconnection", "pipeline_failure",
    "liquidity_shortfall", "settlement_confirmation_delay",
    "knowledge_staleness", "model_drift",
)


class PredictiveEngine:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def failure_risk(self, agent_id: str) -> Dict[str, Any]:
        """Agent failure risk from verified outcome history.

        Confidence is a function of sample size — with no history the
        answer is 'insufficient evidence', not a fabricated number.
        """
        outcomes = self._s.find("outcome", agentId=agent_id)
        n = len(outcomes)
        if n == 0:
            return {"agentId": agent_id, "risk": None, "confidence": 0.0,
                    "evidence": "insufficient_data"}
        negatives = [
            o for o in outcomes
            if o.get("outcomeClass") in (
                "VERIFIED_FAILURE", "EXECUTION_FAILURE", "TOOL_FAILURE",
                "POLICY_VIOLATION", "INCORRECT_RESPONSE",
            )
        ]
        rate = len(negatives) / n
        confidence = min(1.0, n / 20.0)
        level = ("HIGH" if rate >= 0.3 else "MEDIUM" if rate >= 0.1 else "LOW")
        return {
            "agentId": agent_id,
            "risk": level,
            "failureRate": round(rate, 4),
            "confidence": round(confidence, 3),
            "sampleSize": n,
            "evidence": [o["id"] for o in negatives[:10]],
        }

    def publish_prediction(self, subject: str, subject_ref: str,
                           risk: str, confidence: float,
                           evidence_refs: List[str],
                           actor: str,
                           simulated: bool = False,
                           correlation_id: Optional[str] = None) -> Dict[str, Any]:
        if subject not in PREDICTION_SUBJECTS:
            raise PredictiveError(f"subject must be one of {PREDICTION_SUBJECTS}")
        if not (0.0 <= confidence <= 1.0):
            raise PredictiveError("confidence must be 0..1")
        if not evidence_refs:
            raise PredictiveError(
                "predictions publish with evidence — no unsupported forecasts"
            )
        corr = correlation_id or new_correlation_id()
        doc, _ = self._s.put(
            "prediction",
            {
                "subject": subject,
                "subjectRef": subject_ref,
                "risk": risk,
                "confidence": round(confidence, 3),
                "evidenceRefs": evidence_refs,
                "simulated": bool(simulated),  # §12: sims ≠ production evidence
            },
            actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.prediction.published", corr,
            {"predictionId": doc["id"], "subject": subject,
             "subjectRef": subject_ref, "risk": risk,
             "confidence": doc["confidence"], "simulated": simulated},
            severity="MEDIUM" if risk in ("HIGH", "CRITICAL") else "LOW",
        )
        return doc

    def drift_report(self) -> List[Dict[str, Any]]:
        """Models whose recorded driftScore breaches threshold."""
        drifted = []
        for m in self._s.find("model"):
            d = (m.get("performance") or {}).get("driftScore")
            if d is not None and d >= 0.25:
                drifted.append({
                    "modelId": m["modelId"], "version": m["version"],
                    "driftScore": d, "status": m["status"],
                })
        return drifted

    def regression_candidates(self) -> List[Dict[str, Any]]:
        """Improvements in PERFORMANCE_MEASUREMENT with negative delta
        signals — regression engine view for the release controller."""
        flagged = []
        for imp in self._s.find("improvement", stage="PERFORMANCE_MEASUREMENT"):
            delta = (imp.get("performanceDelta") or {})
            if delta.get("regressions", 0) > 0 or delta.get("quality", 0) < 0:
                flagged.append({
                    "improvementId": imp["id"], "delta": delta,
                })
        return flagged

    def safety_evaluation(self, improvement_id: str) -> Dict[str, Any]:
        """Pre-deployment safety check on an improvement candidate."""
        doc = self._s.get("improvement", improvement_id)
        findings = []
        if doc.get("simulationOnly") and doc.get("stage") in (
            "CONTROLLED_DEPLOYMENT", "PERFORMANCE_MEASUREMENT",
        ):
            findings.append("simulation_artifact_in_production_path")
        diff = doc.get("candidateDiff") or {}
        text = str(diff).lower()
        for marker in ("permission", "secret", "credential", "bypass",
                       "kill-switch", "governance"):
            if marker in text:
                findings.append(f"sensitive_marker:{marker}")
        return {
            "improvementId": improvement_id,
            "safe": not findings,
            "findings": findings,
        }
