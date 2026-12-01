"""Durable internal-outcome decisions for compliance verdicts.

A reconcile verdict (PASS / GAP / STALE) is an internal outcome: on money
workflows it can advance workflow (auto-hold recommendation, escalation).
Each verdict transition is therefore preceded by a recorded
``InternalOutcomeDecision`` (canonical ``payment_truth.OutcomeDecisionLog``
semantics, JSONL-appended when ``ECM_DECISION_LOG_PATH`` /
``ECM_DATA_DIR`` is set).

Doctrine: a compliance verdict is an internal opinion about event ordering —
it is NEVER payment settlement evidence and can never satisfy
``beneficiary_credit`` / ``end_to_end`` requirements. GAP/STALE record
``fail_closed``; PASS records ``accept_for_purpose`` citing the check id.

Fail-open with a loud warning when the canonical controls are unavailable:
this is an audit control on a monitoring path — blocking compliance signals
on a logging failure would hide the gaps the monitor exists to surface.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Optional

_log = logging.getLogger("eventcompliance.truth_decisions")

try:
    _shared = os.path.abspath(
        os.path.join(os.path.dirname(__file__), os.pardir, os.pardir, "shared")
    )
    if _shared not in sys.path:
        sys.path.insert(0, _shared)
    import truth_wiring as _tw  # noqa: E402
except ImportError:  # pragma: no cover - shared modules not shipped
    _tw = None  # type: ignore[assignment]


def _recorder():
    if _tw is None:
        return None
    explicit = (os.getenv("ECM_DECISION_LOG_PATH") or "").strip()
    if not explicit:
        data_dir = (os.getenv("ECM_DATA_DIR") or "").strip()
        if not data_dir:
            return None
        explicit = os.path.join(data_dir, "decisions.jsonl")
    return _tw.DecisionRecorder(
        "event-compliance-monitor",
        log_path=explicit,
        decider="korenet:event-compliance-monitor",
    )


_RECORDER = _recorder()
_warned = False


def record_verdict(check) -> Optional[dict]:
    """Record an InternalOutcomeDecision for a verdict transition.

    Only terminal/fanned verdicts (PASS, GAP, STALE) are recorded — PENDING is
    not an outcome. Returns the decision dict, or None when unavailable.
    """
    global _warned
    verdict = getattr(check.verdict, "value", check.verdict)
    if verdict not in ("PASS", "GAP", "STALE"):
        return None
    if _RECORDER is None:
        if not _warned:
            _warned = True
            _log.warning(
                "truth controls unavailable — ECM verdict decisions are NOT "
                "being recorded"
            )
        return None
    decision = "accept_for_purpose" if verdict == "PASS" else "fail_closed"
    rule_id = {
        "PASS": "KORENET.ECM.CONTROLS_SATISFIED",
        "GAP": "KORENET.ECM.CONTROL_GAP",
        "STALE": "KORENET.ECM.CONTROL_STALE",
    }[verdict]
    next_action = {
        "PASS": "none_required",
        "GAP": "hold_recommendation_or_escalation",
        "STALE": "escalate",
    }[verdict]
    correlation = getattr(check, "correlation_id", "") or "unscoped"
    return _RECORDER.record(
        scope=f"ecm:{check.workflow_type}:{correlation}:{verdict}",
        decision=decision,
        rule_id=rule_id,
        evidence_ref=getattr(check, "check_id", "") or "",
        next_authorised_action=next_action,
    )
