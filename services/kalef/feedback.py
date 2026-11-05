"""KALEF feedback pipeline — collector, normalizer, classifier, outcome
verification and reward-signal validation (Omega-50 §4, §5).

Rules that make this a learning fabric rather than a vanity metrics bus:

  * Verified positive outcomes (VERIFIED_SUCCESS / VERIFIED_IMPROVEMENT)
    require evidence references AND an independent verifier — an agent's
    self-attestation is recorded but can never positively reinforce.
  * Financial-domain outcomes (settlement/liquidity/crypto/banking/...)
    additionally require a non-human verification method
    (external settlement evidence, chain reconciliation, institutional
    confirmation). Human attestation alone cannot verify money movement.
  * Poisoning guards: per-submitter rate cap, duplicate detection via
    idempotency keys, circular-validation detection (verifier == agent),
    and quarantine for bursts of identical sentiment from one source.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class FeedbackError(Exception):
    pass


class RateLimited(FeedbackError):
    pass


# Max feedback items one submitter may push per rolling hour before new
# submissions are quarantined for review — anti-poisoning.
RATE_CAP_PER_HOUR = 200
IDENTICAL_BURST_CAP = 10


class FeedbackPipeline:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    # --------------------------------------------------------------- ingest

    def submit_feedback(self, req: models.FeedbackSubmitRequest) -> Dict[str, Any]:
        if req.channel not in models.FEEDBACK_CHANNELS:
            raise FeedbackError(f"channel must be one of {models.FEEDBACK_CHANNELS}")
        if req.sentiment and req.sentiment not in models.FEEDBACK_SENTIMENTS:
            raise FeedbackError(f"sentiment must be one of {models.FEEDBACK_SENTIMENTS}")
        if req.outcomeClass and req.outcomeClass not in models.OUTCOME_CLASSES:
            raise FeedbackError(
                f"outcomeClass must be one of {models.OUTCOME_CLASSES}"
            )
        agent = self._s.find_one("agent", agentId=req.agentId)
        if agent is None:
            raise FeedbackError(f"agent {req.agentId} not registered")
        corr = req.correlationId or new_correlation_id()

        status = "RECEIVED"
        rejection = self._poisoning_screen(req)
        if rejection:
            status = rejection
        doc, created = self._s.put(
            "feedback",
            {
                "agentId": req.agentId,
                "channel": req.channel,
                "sentiment": req.sentiment,
                "outcomeClass": req.outcomeClass,
                "subjectRef": req.subjectRef,
                "detail": req.detail,
                "evidenceRefs": req.evidenceRefs,
                "submittedBy": req.submittedBy,
                "status": status,
                "normalized": None,
            },
            req.submittedBy,
            idempotency_key=req.idempotencyKey,
            correlation_id=corr,
        )
        if not created:
            return doc
        self._p.emit(
            "kalef.feedback.received", corr,
            {"feedbackId": doc["id"], "agentId": req.agentId,
             "channel": req.channel, "status": status},
            severity="MEDIUM" if status.startswith("REJECTED") else "LOW",
        )
        if status == "RECEIVED":
            doc = self.normalize(doc["id"], actor="kalef-pipeline")
            doc = self.classify(doc["id"], actor="kalef-pipeline")
        return doc

    def _poisoning_screen(self, req: models.FeedbackSubmitRequest) -> Optional[str]:
        now = datetime.now(timezone.utc)
        hour_ago = (now - timedelta(hours=1)).isoformat()
        recent = [
            f for f in self._s.find("feedback", submittedBy=req.submittedBy)
            if (f.get("createdAtUtc") or "") >= hour_ago
        ]
        if len(recent) >= RATE_CAP_PER_HOUR:
            return "QUARANTINED"
        identical = [
            f for f in recent
            if f.get("agentId") == req.agentId
            and f.get("sentiment") == req.sentiment
            and f.get("detail") == req.detail
        ]
        if len(identical) >= IDENTICAL_BURST_CAP:
            return "REJECTED_POISONING"
        return None

    # ------------------------------------------------------------ normalize

    def normalize(self, feedback_id: str, actor: str) -> Dict[str, Any]:
        doc = self._s.get("feedback", feedback_id)
        if doc["status"] not in ("RECEIVED", "NORMALIZED"):
            return doc
        normalized = {
            "sentiment": doc.get("sentiment"),
            "outcomeClass": doc.get("outcomeClass"),
            "hasEvidence": bool(doc.get("evidenceRefs")),
            "channel": doc.get("channel"),
        }
        return self._s.update(
            "feedback", feedback_id,
            {"status": "NORMALIZED", "normalized": normalized},
            actor, action="normalized",
        )

    # ------------------------------------------------------------- classify

    def classify(self, feedback_id: str, actor: str) -> Dict[str, Any]:
        doc = self._s.get("feedback", feedback_id)
        if doc["status"] != "NORMALIZED":
            return doc
        outcome = doc.get("outcomeClass")
        if outcome is None:
            sentiment = doc.get("sentiment")
            outcome = {
                "HELPFUL": None,  # neutral — contributes signal, not outcome
                "NOT_HELPFUL": "INCOMPLETE_RESPONSE",
                "INCORRECT": "INCORRECT_RESPONSE",
                "INCOMPLETE": "INCOMPLETE_RESPONSE",
                "UNSAFE": "POLICY_VIOLATION",
                "REQUIRES_REVIEW": None,
                "SUGGEST_CORRECTION": "HUMAN_CORRECTION",
            }.get(sentiment or "", None)
        return self._s.update(
            "feedback", feedback_id,
            {"status": "CLASSIFIED", "classifiedOutcome": outcome},
            actor, action="classified",
        )

    # ------------------------------------------- outcome verification (§5)

    def report_outcome(self, req: models.OutcomeReportRequest,
                       agent_domains: Optional[List[str]] = None) -> Dict[str, Any]:
        if req.outcomeClass not in models.OUTCOME_CLASSES:
            raise FeedbackError(
                f"outcomeClass must be one of {models.OUTCOME_CLASSES}"
            )
        agent = self._s.find_one("agent", agentId=req.agentId)
        if agent is None:
            raise FeedbackError(f"agent {req.agentId} not registered")
        domains = agent_domains if agent_domains is not None else (agent.get("domains") or [])
        corr = req.correlationId or new_correlation_id()

        verified, reason = self._verify(req, domains, agent)
        doc, created = self._s.put(
            "outcome",
            {
                "agentId": req.agentId,
                "outcomeClass": req.outcomeClass,
                "subjectRef": req.subjectRef,
                "verificationMethod": req.verificationMethod,
                "evidenceRefs": req.evidenceRefs,
                "verifier": req.verifier,
                "domains": domains,
                "verified": verified,
                "verificationReason": reason,
                "detail": req.detail,
                "reportedBy": req.reportedBy,
                "reinforcement": self._reinforcement(req.outcomeClass, verified),
            },
            req.reportedBy,
            idempotency_key=req.idempotencyKey,
            correlation_id=corr,
        )
        if not created:
            return doc
        self._p.emit(
            "kalef.outcome.recorded", corr,
            {"outcomeId": doc["id"], "agentId": req.agentId,
             "outcomeClass": req.outcomeClass, "verified": verified,
             "reinforcement": doc["reinforcement"]},
            severity="LOW" if verified else "MEDIUM",
        )
        return doc

    def _verify(
        self,
        req: models.OutcomeReportRequest,
        domains: List[str],
        agent: Dict[str, Any],
    ) -> tuple:
        """Return (verified, reason). Fail-closed on positive outcomes."""
        if req.outcomeClass not in models.VERIFIED_OUTCOMES:
            # Negative/neutral outcomes need no positive-evidence bar; they
            # are always learning signal.
            return True, "negative_or_neutral_outcome"
        if not req.evidenceRefs:
            return False, "verified_outcome_requires_evidence_refs"
        if not req.verifier:
            return False, "verified_outcome_requires_independent_verifier"
        if req.verifier == req.agentId or req.verifier == agent.get("agentName"):
            return False, "circular_self_validation_rejected"
        if req.verificationMethod not in models.VERIFICATION_METHODS:
            return False, "unsupported_verification_method"
        financial = bool(set(domains) & set(models.EVIDENCE_REQUIRED_DOMAINS))
        if financial and req.verificationMethod == "human_attestation":
            return False, "financial_domain_requires_external_authority"
        if req.verificationMethod == "human_attestation" and not req.evidenceRefs:
            return False, "human_attestation_requires_evidence_refs"
        return True, "evidence_and_independent_verification_present"

    @staticmethod
    def _reinforcement(outcome_class: str, verified: bool) -> str:
        if outcome_class in models.VERIFIED_OUTCOMES:
            return "POSITIVE" if verified else "NONE"
        if outcome_class in ("VERIFIED_FAILURE", "PARTIAL_SUCCESS",
                             "HUMAN_CORRECTION", "POLICY_VIOLATION",
                             "TOOL_FAILURE", "EXECUTION_FAILURE",
                             "INCORRECT_RESPONSE", "INCOMPLETE_RESPONSE",
                             "UNSUPPORTED_CLAIM"):
            return "NEGATIVE"
        return "NEUTRAL"

    # ------------------------------------------------------------ reporting

    def learning_status(self, agent_id: str) -> Dict[str, Any]:
        outcomes = self._s.find("outcome", agentId=agent_id)
        feedback = self._s.find("feedback", agentId=agent_id)
        verified_pos = [
            o for o in outcomes
            if o.get("verified") and o.get("reinforcement") == "POSITIVE"
        ]
        rejected = [o for o in outcomes if not o.get("verified")]
        return {
            "agentId": agent_id,
            "feedbackCount": len(feedback),
            "outcomeCount": len(outcomes),
            "verifiedPositive": len(verified_pos),
            "unverifiedOrRejected": len(rejected),
            "negativeOutcomes": len([
                o for o in outcomes if o.get("reinforcement") == "NEGATIVE"
            ]),
        }

    def evaluation_status(self, agent_id: str) -> Dict[str, Any]:
        status = self.learning_status(agent_id)
        improvements = self._s.find("improvement", targetAgentId=agent_id)
        status["improvementCandidates"] = len(improvements)
        status["certifiedImprovements"] = len([
            i for i in improvements if i.get("stage") == "CERTIFIED"
        ])
        return status
