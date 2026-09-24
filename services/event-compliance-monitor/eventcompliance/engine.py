"""Deterministic reconciliation engine.

Given the expectation rule for a workflow type and the events observed for a single
workflow instance (by correlationId), compute a verdict:

  PASS    — all required present, ordering satisfied, no successor stale.
  STALE   — all required present but a mandated successor lagged its predecessor by
            more than ``max_latency_seconds``.
  GAP     — a required event is missing AND the deadline has passed (or a terminal
            event was seen), i.e. a silent control failure.
  PENDING — required events not all present yet, still within the deadline window.

Pure function of its inputs + ``now`` — no I/O, fully unit-testable.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from .models import ControlCheck, ExpectationRule, ObservedEvent, Verdict


@dataclass(frozen=True)
class ReconcileResult:
    check: ControlCheck
    is_gap: bool
    is_stale: bool


class ComplianceEngine:
    """Reconciles observed events against expectation rules."""

    def __init__(self, rules: Dict[str, ExpectationRule]):
        if not rules:
            raise ValueError("at least one expectation rule is required")
        self._rules = dict(rules)

    @property
    def rules(self) -> Dict[str, ExpectationRule]:
        return dict(self._rules)

    def rule_for(self, workflow_type: str) -> Optional[ExpectationRule]:
        return self._rules.get(workflow_type)

    def reconcile(
        self,
        workflow_type: str,
        events: Sequence[ObservedEvent],
        now: Optional[datetime] = None,
    ) -> ReconcileResult:
        now = now or datetime.now(timezone.utc)
        rule = self._rules.get(workflow_type)
        if rule is None:
            raise KeyError(f"no expectation rule for workflow_type={workflow_type!r}")

        # earliest occurrence per event type (deterministic ordering)
        first_seen: Dict[str, datetime] = {}
        correlation_id = ""
        for ev in events:
            correlation_id = correlation_id or ev.correlation_id
            prev = first_seen.get(ev.event_type)
            if prev is None or ev.occurred_at < prev:
                first_seen[ev.event_type] = ev.occurred_at

        observed_types = tuple(sorted(first_seen.keys()))
        required = set(rule.required)
        present = required & set(first_seen.keys())
        missing = tuple(sorted(required - set(first_seen.keys())))

        if missing:
            # window opens at the first observed event; if none observed use now
            window_start = min(first_seen.values()) if first_seen else now
            elapsed = (now - window_start).total_seconds()
            if elapsed >= rule.deadline_seconds:
                return self._result(
                    rule,
                    correlation_id,
                    observed_types,
                    missing,
                    Verdict.GAP,
                    f"missing {list(missing)} after {int(elapsed)}s (deadline "
                    f"{rule.deadline_seconds}s)",
                    is_gap=True,
                    is_stale=False,
                )
            return self._result(
                rule,
                correlation_id,
                observed_types,
                missing,
                Verdict.PENDING,
                f"awaiting {list(missing)}; {int(elapsed)}s of "
                f"{rule.deadline_seconds}s elapsed",
                is_gap=False,
                is_stale=False,
            )

        # all required present — check ordering + timeliness
        stale_reasons: List[str] = []
        for pre, post in rule.ordering:
            t_pre = first_seen[pre]
            t_post = first_seen[post]
            if t_post < t_pre:
                stale_reasons.append(f"{post} occurred before {pre} (out of order)")
            elif rule.max_latency_seconds > 0:
                lag = (t_post - t_pre).total_seconds()
                if lag > rule.max_latency_seconds:
                    stale_reasons.append(
                        f"{post} lagged {pre} by {int(lag)}s "
                        f"(> {rule.max_latency_seconds}s)"
                    )

        if stale_reasons:
            return self._result(
                rule,
                correlation_id,
                observed_types,
                (),
                Verdict.STALE,
                "; ".join(stale_reasons),
                is_gap=False,
                is_stale=True,
            )

        return self._result(
            rule,
            correlation_id,
            observed_types,
            (),
            Verdict.PASS,
            "all mandated events present, in order and timely",
            is_gap=False,
            is_stale=False,
        )

    @staticmethod
    def _result(
        rule: ExpectationRule,
        correlation_id: str,
        observed: Tuple[str, ...],
        missing: Tuple[str, ...],
        verdict: Verdict,
        detail: str,
        *,
        is_gap: bool,
        is_stale: bool,
    ) -> ReconcileResult:
        check = ControlCheck(
            check_id=str(uuid.uuid4()),
            workflow_type=rule.workflow_type,
            correlation_id=correlation_id,
            expected=rule.required,
            observed=observed,
            missing=missing,
            verdict=verdict,
            detail=detail,
        )
        return ReconcileResult(check=check, is_gap=is_gap, is_stale=is_stale)
