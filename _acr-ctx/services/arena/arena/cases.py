"""Arena case store — exceptions, investigations, incidents, approvals.

In-memory ring with deterministic IDs. This is operational state, not
financial state — cases never assert ledger truth, they reference it by
correlation key. Governance proposals (§17 GOVERNED actions) live here with
a dual-control lifecycle:

    PROPOSED → AWAITING_GOVERNED_EXECUTION   (distinct approver(s) recorded)
    PROPOSED → REJECTED
    AWAITING_GOVERNED_EXECUTION → HANDED_OFF (to runbook-executor, recorded)

Arena NEVER executes a governed action itself — handoff is an audit record,
not a dispatch. Execution is the governed runbook-executor's job.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CaseStore:
    def __init__(self, max_records: int = 50_000) -> None:
        self._lock = threading.Lock()
        self._cases: Dict[str, Dict[str, Any]] = {}
        self._order: List[str] = []
        self._max = max_records

    def _put(self, case: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._cases[case["caseId"]] = case
            self._order.append(case["caseId"])
            while len(self._order) > self._max:
                self._cases.pop(self._order.pop(0), None)
        return case

    def open_case(self, *, kind: str, title: str, opened_by: str,
                  correlation_id: str, severity: str = "MEDIUM",
                  detail: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._put({
            "caseId": f"{kind[:3].upper()}-{uuid.uuid4().hex[:10]}",
            "kind": kind,  # EXCEPTION | INVESTIGATION | INCIDENT | APPROVAL
            "title": title,
            "status": "OPEN",
            "severity": severity,
            "openedBy": opened_by,
            "openedAt": _now(),
            "correlationId": correlation_id,
            "assignee": None,
            "detail": detail or {},
            "history": [{"at": _now(), "by": opened_by, "event": "OPENED"}],
        })

    def propose_governed(self, *, action: str, target: str, reason: str,
                         requested_by: str, correlation_id: str,
                         runbook: str, required_approvals: int,
                         parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._put({
            "caseId": f"GOV-{uuid.uuid4().hex[:10]}",
            "kind": "GOVERNED_PROPOSAL",
            "title": f"{action} → {target}",
            "status": "PROPOSED",
            "severity": "HIGH",
            "openedBy": requested_by,
            "openedAt": _now(),
            "correlationId": correlation_id,
            "assignee": None,
            "detail": {
                "action": action,
                "target": target,
                "reason": reason,
                "runbook": runbook,
                "parameters": parameters or {},
                "requiredApprovals": required_approvals,
                "approvals": [],
            },
            "history": [{"at": _now(), "by": requested_by,
                         "event": "PROPOSED", "note": reason}],
        })

    def get(self, case_id: str) -> Optional[Dict[str, Any]]:
        return self._cases.get(case_id)

    def approve(self, case_id: str, approver: str) -> Dict[str, Any]:
        """Record a distinct approver. Requester can never approve own proposal."""
        with self._lock:
            case = self._cases.get(case_id)
            if not case or case["kind"] != "GOVERNED_PROPOSAL":
                raise KeyError(case_id)
            if case["status"] != "PROPOSED":
                raise ValueError(f"proposal is {case['status']}, not PROPOSED")
            if approver == case["openedBy"]:
                raise PermissionError("SELF_APPROVAL_DENIED")
            approvals = case["detail"]["approvals"]
            if approver in {a["by"] for a in approvals}:
                raise ValueError("approver already recorded")
            approvals.append({"by": approver, "at": _now()})
            case["history"].append({"at": _now(), "by": approver, "event": "APPROVED"})
            if len(approvals) >= case["detail"]["requiredApprovals"]:
                case["status"] = "AWAITING_GOVERNED_EXECUTION"
                case["history"].append({"at": _now(), "by": "arena",
                                        "event": "QUORUM_REACHED",
                                        "note": "eligible for governed runbook-executor pickup"})
            return dict(case)

    def reject(self, case_id: str, actor: str, note: str = "") -> Dict[str, Any]:
        with self._lock:
            case = self._cases.get(case_id)
            if not case or case["kind"] != "GOVERNED_PROPOSAL":
                raise KeyError(case_id)
            if case["status"] != "PROPOSED":
                raise ValueError(f"proposal is {case['status']}, not PROPOSED")
            case["status"] = "REJECTED"
            case["history"].append({"at": _now(), "by": actor, "event": "REJECTED", "note": note})
            return dict(case)

    def handoff(self, case_id: str, actor: str, handoff_ref: str) -> Dict[str, Any]:
        """Record that a quorum-approved proposal went to the governed executor."""
        with self._lock:
            case = self._cases.get(case_id)
            if not case or case["kind"] != "GOVERNED_PROPOSAL":
                raise KeyError(case_id)
            if case["status"] != "AWAITING_GOVERNED_EXECUTION":
                raise ValueError(f"proposal is {case['status']}, not ready for handoff")
            case["status"] = "HANDED_OFF"
            case["detail"]["handoffRef"] = handoff_ref
            case["history"].append({"at": _now(), "by": actor,
                                    "event": "HANDED_OFF", "note": handoff_ref})
            return dict(case)

    def assign(self, case_id: str, assignee: str, actor: str) -> Dict[str, Any]:
        with self._lock:
            case = self._cases.get(case_id)
            if not case:
                raise KeyError(case_id)
            case["assignee"] = assignee
            case["history"].append({"at": _now(), "by": actor,
                                    "event": "ASSIGNED", "note": assignee})
            return dict(case)

    def close(self, case_id: str, actor: str, note: str = "") -> Dict[str, Any]:
        with self._lock:
            case = self._cases.get(case_id)
            if not case:
                raise KeyError(case_id)
            case["status"] = "CLOSED"
            case["history"].append({"at": _now(), "by": actor, "event": "CLOSED", "note": note})
            return dict(case)

    def list(self, kind: str = "", status: str = "", limit: int = 200) -> List[Dict[str, Any]]:
        out = [self._cases[cid] for cid in reversed(self._order)
               if cid in self._cases
               and (not kind or self._cases[cid]["kind"] == kind)
               and (not status or self._cases[cid]["status"] == status)]
        return out[:limit]
