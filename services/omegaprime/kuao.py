"""KoreNet Universal Autonomy Orchestrator — policy + decomposition (Wave 002).

Pure functions over the store/registry/kernel. No I/O of its own; every
mutation flows through the kernel/registry so audit events and fail-closed
rules are inherited, not re-implemented.

Policy doctrine (AGENTS.md / shadow-mode-governance):
  * the kernel dispatches ENGINEERING work only — FINANCIAL and GOVERNANCE
    risk classes are never auto-decomposed by KUAO
  * LOW/MEDIUM missions that are APPROVED may be decomposed and dispatched
  * HIGH/CRITICAL missions decompose but are flagged for supervised review —
    the mission lifecycle gates (VALIDATED->APPROVED) remain the authority
  * a mission that is not yet APPROVED may not decompose into work items
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import models

# Risk classes the kernel may never auto-execute — runbook/PNR gate territory.
HUMAN_GATED_RISKS = {"FINANCIAL", "GOVERNANCE"}
# Risk classes flagged for supervised review after decomposition.
SUPERVISED_RISKS = {"HIGH", "CRITICAL"}
# Mission statuses in which work may actually be dispatched.
EXECUTABLE_STATUSES = {"APPROVED", "QUEUED", "ASSIGNED", "EXECUTING", "TESTING"}


class PlanError(Exception):
    pass


class PolicyDenied(Exception):
    pass


def policy_gate(mission: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate whether a mission may be decomposed/dispatched by KUAO.

    Returns a decision record — it is itself auditable evidence. It never
    confers authority; gated classes are refused, not downgraded.
    """
    risk = (mission.get("riskClassification") or "LOW").upper()
    status = mission.get("executionStatus") or "PROPOSED"
    reasons: List[str] = []

    if risk in HUMAN_GATED_RISKS:
        reasons.append(
            f"riskClassification {risk} is runbook/PNR gated — KUAO must not "
            "auto-decompose; escalate to a human authority")
        allowed = False
    elif status not in EXECUTABLE_STATUSES:
        reasons.append(
            f"executionStatus {status} precedes approval — decomposition "
            "would create work before authority exists")
        allowed = False
    else:
        allowed = True

    if risk in SUPERVISED_RISKS:
        reasons.append(f"riskClassification {risk} — supervised review advised")

    return {
        "allowed": allowed,
        "riskClassification": risk,
        "executionStatus": status,
        "supervised": risk in SUPERVISED_RISKS,
        "reasons": reasons,
    }


def decompose_steps(mission: Dict[str, Any],
                    steps: Optional[List[Dict[str, Any]]] = None
                    ) -> List[Dict[str, Any]]:
    """Normalise an execution plan into kernel-dispatchable step records.

    Source order: explicit `steps` argument, then mission.ExecutionPlan.steps.
    Each step requires a workType; optional keys: payload, priority,
    requiredTags, name. Malformed plans fail closed with PlanError — a partial
    decomposition is never emitted.
    """
    if steps is None:
        plan = mission.get("executionPlan") or {}
        if isinstance(plan, str):
            import json
            try:
                plan = json.loads(plan)
            except Exception:
                plan = {}
        steps = plan.get("steps") or []
    if not steps:
        raise PlanError("mission carries no decomposition steps")
    normalised: List[Dict[str, Any]] = []
    for i, s in enumerate(steps):
        if not isinstance(s, dict) or not s.get("workType"):
            raise PlanError(f"step {i} is malformed — workType required")
        wt = s["workType"]
        if not isinstance(wt, str) or len(wt) > 64:
            raise PlanError(f"step {i} workType invalid")
        payload = s.get("payload") or {}
        if not isinstance(payload, dict):
            raise PlanError(f"step {i} payload must be an object")
        normalised.append({
            "seq": i,
            "name": s.get("name") or f"step-{i}",
            "workType": wt,
            "payload": payload,
            "priority": int(s.get("priority", 50)),
            "requiredTags": list(s.get("requiredTags") or []),
            "idempotencyKey":
                f"{mission['missionId']}:plan:{i}:{wt}",
        })
    return normalised
