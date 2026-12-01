"""KALEF MCP federation tool surface (Omega-50 §17).

Proposed read-only operational tools for external clients (ChatGPT etc.)
via the single KoreNet MCP Federation Gateway — not a second MCP server.
Each tool is declared with name/description/tier and resolved against the
K-ALEF store + OmegaPrime (K-PAEF) where reachable.

Read tools are tier=Read; feedback submission is tier=WriteGated
(authenticated, user-scoped — enforced upstream at the gateway's authn
layer; K-ALEF records submittedBy for audit either way).
"""

from __future__ import annotations

import os
import urllib.request
import json
from typing import Any, Callable, Dict, Optional

import store as storemod


TOOL_DEFS = [
    {"name": "omega50_get_programme_status", "tier": "Read",
     "description": "Omega-50 programme status: tracks, gaps, certifications."},
    {"name": "omega50_get_campaign_progress", "tier": "Read",
     "description": "Active K-PAEF campaign/mission progress."},
    {"name": "omega50_get_blockers", "tier": "Read",
     "description": "Current blocked missions and programme blockers."},
    {"name": "omega50_get_pending_approvals", "tier": "Read",
     "description": "Pending approvals across K-ALEF and OmegaPrime."},
    {"name": "omega50_get_recent_deployments", "tier": "Read",
     "description": "Recent controlled deployments/releases."},
    {"name": "omega50_get_certification_status", "tier": "Read",
     "description": "MQSGA certification status summary."},
    {"name": "omega50_get_handover_status", "tier": "Read",
     "description": "Session→K-PAEF handover readiness."},
    {"name": "kpaef_get_worker_health", "tier": "Read",
     "description": "K-PAEF worker fleet health."},
    {"name": "kpaef_get_campaign_status", "tier": "Read",
     "description": "Campaign status from the mission registry."},
    {"name": "kpaef_get_task_evidence", "tier": "Read",
     "description": "Evidence references for a mission/work item."},
    {"name": "korenet_get_incidents", "tier": "Read",
     "description": "Open incidents recorded against the fabric."},
    {"name": "korenet_get_pipeline_health", "tier": "Read",
     "description": "Improvement/release pipeline health."},
    {"name": "korenet_get_node_health", "tier": "Read",
     "description": "Agent monitoring status summary."},
    {"name": "mqsga_get_audit_status", "tier": "Read",
     "description": "MQSGA audit trail status."},
    {"name": "mqsga_get_certification_evidence", "tier": "Read",
     "description": "Certification evidence for a subject."},
    {"name": "agent_submit_feedback", "tier": "WriteGated",
     "description": "Submit authorised agent feedback into K-ALEF."},
    {"name": "agent_report_incorrect_output", "tier": "WriteGated",
     "description": "Report an incorrect agent output."},
    {"name": "agent_submit_correction", "tier": "WriteGated",
     "description": "Submit a human/agent correction."},
    {"name": "agent_get_evaluation_status", "tier": "Read",
     "description": "Evaluation status for an agent."},
    {"name": "agent_get_learning_status", "tier": "Read",
     "description": "Learning status for an agent."},
    {"name": "agent_get_recent_improvements", "tier": "Read",
     "description": "Recent improvement pipeline activity for an agent."},
]


def _omegaprime(path: str) -> Optional[Dict[str, Any]]:
    """Read-through to the K-PAEF (omegaprime) API when configured."""
    base = os.getenv("OMEGAPRIME_URL", "").strip().rstrip("/")
    if not base:
        return None
    try:
        with urllib.request.urlopen(f"{base}{path}", timeout=5) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


class McpToolSurface:
    """Tool handlers backed by the K-ALEF store; K-PAEF data read-through."""

    def __init__(self, store: storemod.MemoryStore, app_state: Dict[str, Any]) -> None:
        self._s = store
        self._state = app_state  # references to pipeline/registry/etc.

    def list_tools(self) -> Dict[str, Any]:
        return {"tools": TOOL_DEFS, "count": len(TOOL_DEFS)}

    def invoke(self, name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        args = args or {}
        fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = getattr(
            self, f"_t_{name}", None
        )
        if fn is None:
            return {"error": f"unknown tool {name}"}
        return fn(args)

    # ------------------------------------------------------------- omega50

    def _t_omega50_get_programme_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        reg = self._state.get("registry")
        return {
            "programme": "omega-50",
            "agents": reg.participation_matrix() if reg else {},
            "kalef": {
                "improvements": len(self._s.find("improvement")),
                "certifiedImprovements": len(self._s.find("improvement", stage="CERTIFIED")),
                "releases": len(self._s.find("release")),
                "experiments": len(self._s.find("experiment")),
            },
            "kpaef": _omegaprime("/api/v1/status/global") or "unreachable",
        }

    def _t_omega50_get_campaign_progress(self, a: Dict[str, Any]) -> Dict[str, Any]:
        return _omegaprime("/api/v1/status/active") or {"status": "unreachable"}

    def _t_omega50_get_blockers(self, a: Dict[str, Any]) -> Dict[str, Any]:
        return _omegaprime("/api/v1/status/blocked") or {"status": "unreachable"}

    def _t_omega50_get_pending_approvals(self, a: Dict[str, Any]) -> Dict[str, Any]:
        cards = self._state.get("approvals")
        kalef_inbox = cards.inbox() if cards else []
        op = _omegaprime("/api/v1/approvals/inbox") or {}
        return {"kalef": kalef_inbox, "kpaef": op.get("inbox", "unreachable")}

    def _t_omega50_get_recent_deployments(self, a: Dict[str, Any]) -> Dict[str, Any]:
        rel = sorted(self._s.find("release"),
                     key=lambda r: r.get("updatedAtUtc", ""), reverse=True)
        return {"releases": rel[:20]}

    def _t_omega50_get_certification_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        imps = self._s.find("improvement")
        return {
            "certified": [i["id"] for i in imps if i.get("stage") == "CERTIFIED"],
            "awaitingMqsga": [i["id"] for i in imps
                              if i.get("stage") == "PERFORMANCE_MEASUREMENT"],
        }

    def _t_omega50_get_handover_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        op = _omegaprime("/health")
        return {
            "kpaefReachable": op is not None,
            "kpaefHealth": op,
            "durableExecution": "omegaprime",
            "kalefDurable": self._s.backend == "mssql",
        }

    # --------------------------------------------------------------- kpaef

    def _t_kpaef_get_worker_health(self, a: Dict[str, Any]) -> Dict[str, Any]:
        return _omegaprime("/api/v1/kernel/workers") or {"status": "unreachable"}

    def _t_kpaef_get_campaign_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        pid = a.get("programId")
        path = f"/api/v1/missions?programId={pid}" if pid else "/api/v1/missions"
        return _omegaprime(path) or {"status": "unreachable"}

    def _t_kpaef_get_task_evidence(self, a: Dict[str, Any]) -> Dict[str, Any]:
        mid = a.get("missionId")
        if not mid:
            return {"error": "missionId required"}
        return _omegaprime(f"/api/v1/missions/{mid}?detail=true") or {"status": "unreachable"}

    # ------------------------------------------------------------- korenet

    def _t_korenet_get_incidents(self, a: Dict[str, Any]) -> Dict[str, Any]:
        return {"incidents": self._s.find(
            "outcome", outcomeClass="POLICY_VIOLATION"
        ) + self._s.find("outcome", outcomeClass="EXECUTION_FAILURE")}

    def _t_korenet_get_pipeline_health(self, a: Dict[str, Any]) -> Dict[str, Any]:
        rel = self._s.find("release")
        return {
            "activeReleases": [r["id"] for r in rel if r["state"] in ("STAGING", "CANARY", "MEASURING")],
            "failedReleases": [r["id"] for r in rel if r["state"] == "FAILED"],
            "rolledBack": [r["id"] for r in rel if r["state"] == "ROLLED_BACK"],
        }

    def _t_korenet_get_node_health(self, a: Dict[str, Any]) -> Dict[str, Any]:
        agents = self._s.find("agent")
        return {
            "total": len(agents),
            "observed": len([x for x in agents if x.get("monitoringStatus") == "OBSERVED"]),
            "unknown": len([x for x in agents if x.get("monitoringStatus") in (None, "UNKNOWN")]),
        }

    # --------------------------------------------------------------- mqsga

    def _t_mqsga_get_audit_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        return {"historyEntries": len(self._s.list_history())}

    def _t_mqsga_get_certification_evidence(self, a: Dict[str, Any]) -> Dict[str, Any]:
        iid = a.get("improvementId")
        if not iid:
            return {"error": "improvementId required"}
        try:
            imp = self._s.get("improvement", iid)
        except Exception:
            return {"error": f"improvement {iid} not found"}
        return {
            "improvementId": iid,
            "stage": imp.get("stage"),
            "mqsgaEvidenceRef": imp.get("mqsgaEvidenceRef"),
            "evidenceRefs": imp.get("evidenceRefs"),
            "history": self._s.list_history("improvement", iid),
        }

    # --------------------------------------------------------------- agent

    def _t_agent_submit_feedback(self, a: Dict[str, Any]) -> Dict[str, Any]:
        import models
        pipe = self._state.get("feedback")
        if pipe is None:
            return {"error": "feedback pipeline unavailable"}
        req = models.FeedbackSubmitRequest(
            agentId=a.get("agentId", ""),
            channel=a.get("channel", "agent_report"),
            sentiment=a.get("sentiment"),
            outcomeClass=a.get("outcomeClass"),
            subjectRef=a.get("subjectRef"),
            detail=a.get("detail"),
            evidenceRefs=a.get("evidenceRefs") or [],
            submittedBy=a.get("submittedBy", "mcp-gateway"),
            idempotencyKey=a.get("idempotencyKey"),
        )
        return {"feedback": pipe.submit_feedback(req)}

    def _t_agent_report_incorrect_output(self, a: Dict[str, Any]) -> Dict[str, Any]:
        a = dict(a, outcomeClass="INCORRECT_RESPONSE", sentiment="INCORRECT")
        return self._t_agent_submit_feedback(a)

    def _t_agent_submit_correction(self, a: Dict[str, Any]) -> Dict[str, Any]:
        a = dict(a, outcomeClass="HUMAN_CORRECTION", sentiment="SUGGEST_CORRECTION")
        return self._t_agent_submit_feedback(a)

    def _t_agent_get_evaluation_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        pipe = self._state.get("feedback")
        if pipe is None:
            return {"error": "feedback pipeline unavailable"}
        return pipe.evaluation_status(a.get("agentId", ""))

    def _t_agent_get_learning_status(self, a: Dict[str, Any]) -> Dict[str, Any]:
        pipe = self._state.get("feedback")
        if pipe is None:
            return {"error": "feedback pipeline unavailable"}
        return pipe.learning_status(a.get("agentId", ""))

    def _t_agent_get_recent_improvements(self, a: Dict[str, Any]) -> Dict[str, Any]:
        aid = a.get("agentId")
        imps = self._s.find("improvement", targetAgentId=aid) if aid else self._s.find("improvement")
        imps = sorted(imps, key=lambda i: i.get("updatedAtUtc", ""), reverse=True)
        return {"improvements": imps[:20]}
