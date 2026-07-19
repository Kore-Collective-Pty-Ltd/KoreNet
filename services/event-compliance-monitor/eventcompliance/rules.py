"""Default expectation rules per regulated workflow (Phase 1: settlement).

Rules are data, versioned, and gated for mutation at the API layer. New workflow
types are added here (or loaded from the rules store) — the engine is generic.
"""

from __future__ import annotations

from typing import Dict

from .models import ExpectationRule

# Phase 1 MVP — the settlement workflow must carry a sanctions/AML screening, an
# approval, and an evidence-anchor event before it can be considered compliant.
_SETTLEMENT = ExpectationRule(
    workflow_type="settlement",
    required=(
        "korenet.compliance.screening.completed.v1",
        "korenet.approval.granted.v1",
        "korenet.audit.evidence.anchored.v1",
    ),
    ordering=(
        ("korenet.compliance.screening.completed.v1", "korenet.approval.granted.v1"),
        ("korenet.approval.granted.v1", "korenet.audit.evidence.anchored.v1"),
    ),
    max_latency_seconds=900,
    deadline_seconds=3600,
)

_DEFAULT_RULES: Dict[str, ExpectationRule] = {
    _SETTLEMENT.workflow_type: _SETTLEMENT,
}


def default_rules() -> Dict[str, ExpectationRule]:
    """Return a copy of the built-in expectation rule set."""
    return dict(_DEFAULT_RULES)
