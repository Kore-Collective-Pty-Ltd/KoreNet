"""KoreNet Gate Control System.

Configurable, fail-closed gates for privileged actions: human approval, risk,
treasury, trading, compliance, security and production.

The engine is advisory infrastructure — it computes a verdict and emits an
audit event. It does not itself execute, approve, or reverse any payment,
settlement, or ledger operation.
"""

from __future__ import annotations

from .engine import (
    CONFIRMATION_PHRASE_TEMPLATE,
    GateControlEngine,
    evaluate_all,
    expected_confirmation_phrase,
)
from .models import (
    AUDIT_SOURCE,
    Approval,
    EmergencyOverride,
    GateDecision,
    GateMode,
    GateRequest,
    GateResult,
    GateType,
    PnrState,
    Reason,
    Verdict,
    aggregate_verdicts,
    parse_ts,
)
from .policy import (
    DEFAULT_MIN_JUSTIFICATION,
    GatePolicy,
    GatePolicySet,
    default_policy_set,
)

__all__ = [
    "AUDIT_SOURCE",
    "CONFIRMATION_PHRASE_TEMPLATE",
    "DEFAULT_MIN_JUSTIFICATION",
    "Approval",
    "EmergencyOverride",
    "GateControlEngine",
    "GateDecision",
    "GateMode",
    "GatePolicy",
    "GatePolicySet",
    "GateRequest",
    "GateResult",
    "GateType",
    "PnrState",
    "Reason",
    "Verdict",
    "aggregate_verdicts",
    "default_policy_set",
    "evaluate_all",
    "expected_confirmation_phrase",
    "parse_ts",
]
