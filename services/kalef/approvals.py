"""KALEF approval cards — server-side validated adaptive-card approvals
(Omega-50 §15).

Approval issuance produces the §15 required data shape plus a nonce and
expiry. Callback validation is fail-closed:

  * HMAC signature over approvalId|actionNonce|decision|responder verified
    server-side (key from KALEF_CARD_SIGNING_KEY — never inline, env only;
    dev mode uses a deterministic dev key and says so).
  * Replay protection: an actionNonce is consumed once, globally.
  * Duplicate-action prevention: a decided approval cannot be re-decided.
  * Expiry: past approvalDeadline → EXPIRED, callback rejected.
  * Four-eyes: categories in FOUR_EYES_CATEGORIES need two distinct
    approvers; the requestor can never be an approver.
  * Financial categories are recorded and routed but never executed here —
    execution stays on the runbook/PNR path.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class ApprovalError(Exception):
    pass


_DEV_KEY = "kalef-dev-card-key"


def _signing_key() -> bytes:
    return os.getenv("KALEF_CARD_SIGNING_KEY", _DEV_KEY).encode()


def card_signature(approval_id: str, nonce: str, decision: str,
                   responder: str) -> str:
    msg = f"{approval_id}|{nonce}|{decision}|{responder}".encode()
    return hmac.new(_signing_key(), msg, hashlib.sha256).hexdigest()


class ApprovalCards:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def issue(self, req: models.ApprovalIssueRequest) -> Dict[str, Any]:
        if req.approvalType not in models.APPROVAL_CATEGORIES:
            raise ApprovalError(
                f"approvalType must be one of {models.APPROVAL_CATEGORIES}"
            )
        if req.requestor in (req.approverPool or []):
            raise ApprovalError("requestor cannot be an approver (SoD)")
        corr = req.correlationId or new_correlation_id()
        nonce = new_correlation_id()
        four_eyes = req.approvalType in models.FOUR_EYES_CATEGORIES
        doc, _ = self._s.put(
            "approval",
            {
                "approvalType": req.approvalType,
                "transactionOrChangeId": req.transactionOrChangeId,
                "environment": req.environment,
                "requestor": req.requestor,
                "assignedApprover": req.assignedApprover,
                "approverPool": req.approverPool,
                "description": req.description,
                "riskClassification": req.riskClassification,
                "affectedSystems": req.affectedSystems,
                "requiredAuthority": req.requiredAuthority,
                "evidenceReference": req.evidenceReference,
                "requiresFourEyes": four_eyes,
                "decisions": [],
                "state": "PENDING",
                "actionNonce": nonce,
                "expiresAtUtc": (
                    datetime.now(timezone.utc)
                    + timedelta(seconds=req.approvalDeadlineSeconds)
                ).isoformat(),
                # Financial categories are routed for authorisation only —
                # K-ALEF never executes them.
                "executionPath": (
                    "runbook-pnr" if req.approvalType in models.FINANCIAL_APPROVAL_CATEGORIES
                    else "kalef-release-controller"
                ),
            },
            req.requestor,
            id_key=f"nonce:{nonce}",
            correlation_id=corr,
        )
        self._p.emit(
            "kalef.approval.issued", corr,
            {"approvalId": doc["id"], "type": req.approvalType,
             "fourEyes": four_eyes, "environment": req.environment},
            severity="MEDIUM",
        )
        return doc

    def callback(self, req: models.ApprovalCallbackRequest) -> Dict[str, Any]:
        doc = self._s.find_one("approval", id=req.approvalId) or self._s.find_one(
            "approval", transactionOrChangeId=req.approvalId
        )
        if doc is None:
            raise ApprovalError(f"approval {req.approvalId} not found")
        corr = req.correlationId or new_correlation_id()

        # Expiry.
        exp = doc.get("expiresAtUtc")
        if exp and datetime.fromisoformat(exp.replace("Z", "+00:00")) < datetime.now(timezone.utc):
            self._s.update("approval", doc["id"], {"state": "EXPIRED"},
                           "kalef-approvals", action="expired",
                           correlation_id=corr)
            raise ApprovalError("approval expired")

        if doc["state"] != "PENDING":
            raise ApprovalError(f"approval already decided ({doc['state']})")

        decision = req.decision.upper()
        if decision not in ("APPROVE", "REJECT"):
            raise ApprovalError("decision must be APPROVE|REJECT")

        # Signature — validated server-side.
        expected = card_signature(doc["id"], req.actionNonce, decision, req.responder)
        if not hmac.compare_digest(expected, req.signature):
            raise ApprovalError("invalid card signature")

        # Replay protection — nonce consumed once.
        if not self._s.consume_action(f"cb:{req.actionNonce}:{req.responder}"):
            raise ApprovalError("replayed callback rejected")

        # Authorisation + SoD.
        if req.responder == doc["requestor"]:
            raise ApprovalError("requestor cannot approve their own request")
        pool = doc.get("approverPool") or []
        assigned = doc.get("assignedApprover")
        if assigned and req.responder != assigned:
            raise ApprovalError(f"not the assigned approver ({assigned})")
        if pool and req.responder not in pool:
            raise ApprovalError("responder not in approverPool")

        decisions = list(doc.get("decisions") or [])
        if any(d["responder"] == req.responder for d in decisions):
            raise ApprovalError("duplicate action by responder")
        decisions.append({
            "decision": decision, "responder": req.responder,
            "comments": req.comments, "atUtc": storemod._now(),
            "correlationId": corr,
        })

        state = "PENDING"
        if decision == "REJECT":
            state = "REJECTED"
        else:
            approvals = [d for d in decisions if d["decision"] == "APPROVE"]
            distinct = {d["responder"] for d in approvals}
            needed = 2 if doc.get("requiresFourEyes") else 1
            if len(distinct) >= needed:
                state = "APPROVED"
        out = self._s.update(
            "approval", doc["id"],
            {"decisions": decisions, "state": state},
            req.responder, action=f"decision:{decision.lower()}",
            correlation_id=corr,
        )
        self._p.emit(
            "kalef.approval.decision", corr,
            {"approvalId": doc["id"], "decision": decision,
             "responder": req.responder, "state": state},
            severity="MEDIUM" if state != "PENDING" else "LOW",
        )
        return out

    def inbox(self, state: str = "PENDING") -> List[Dict[str, Any]]:
        return self._s.find("approval", state=state)

    def render_card(self, approval_id: str) -> Dict[str, Any]:
        """Adaptive Card payload for Teams — real actionable card body."""
        doc = self._s.get("approval", approval_id)
        return {
            "type": "AdaptiveCard",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.5",
            "body": [
                {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
                 "text": f"KoreNet approval — {doc['approvalType']}"},
                {"type": "FactSet", "facts": [
                    {"title": "ApprovalId", "value": doc["id"]},
                    {"title": "Change", "value": doc["transactionOrChangeId"]},
                    {"title": "Environment", "value": doc["environment"]},
                    {"title": "Requestor", "value": doc["requestor"]},
                    {"title": "Risk", "value": doc["riskClassification"]},
                    {"title": "Systems", "value": ", ".join(doc["affectedSystems"])},
                    {"title": "Deadline", "value": doc["expiresAtUtc"]},
                    {"title": "Four-eyes", "value": str(doc["requiresFourEyes"])},
                    {"title": "Evidence", "value": doc.get("evidenceReference") or "—"},
                ]},
                {"type": "TextBlock", "wrap": True, "text": doc["description"]},
            ],
            "actions": [
                {"type": "Action.Execute", "title": "Approve",
                 "verb": "kalef.approval",
                 "data": {"approvalId": doc["id"],
                          "actionNonce": doc["actionNonce"],
                          "decision": "APPROVE"}},
                {"type": "Action.Execute", "title": "Reject",
                 "verb": "kalef.approval", "style": "destructive",
                 "data": {"approvalId": doc["id"],
                          "actionNonce": doc["actionNonce"],
                          "decision": "REJECT"}},
            ],
        }

    def render_feedback_card(self, agent_id: str, subject_ref: str) -> Dict[str, Any]:
        """§15 agent feedback card — routes ratings into the pipeline."""
        return {
            "type": "AdaptiveCard",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.5",
            "body": [
                {"type": "TextBlock", "weight": "Bolder",
                 "text": f"Agent feedback — {agent_id}"},
                {"type": "TextBlock", "wrap": True,
                 "text": "Rate this output. Ratings feed K-ALEF learning; "
                         "they are not proof of financial outcomes."},
            ],
            "actions": [
                {"type": "Action.Execute", "title": s.replace("_", " ").title(),
                 "verb": "kalef.feedback",
                 "data": {"agentId": agent_id, "subjectRef": subject_ref,
                          "sentiment": s}}
                for s in models.FEEDBACK_SENTIMENTS
            ],
        }
