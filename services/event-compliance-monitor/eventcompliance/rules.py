"""Default expectation rules per regulated workflow.

Rules are data, versioned, and gated for mutation at the API layer. New workflow
types are added here (or loaded from the rules store) — the engine is generic and
reconciles any workflow whose rule is registered below.

Fan-out coverage (each workflow's mandated control events, in order):

  settlement       screening -> approval -> evidence
  payment          screening -> approval -> initiated -> settled -> evidence
  onboarding       kyc -> screening -> approval -> evidence
  vault_withdrawal screening -> approval -> dual-approval -> evidence
  ncd_issuance     custody-registration -> approval -> evidence
  cross_border     screening -> fx-rate-anchor -> approval -> settled -> evidence

Absence of a mandated event past the workflow deadline is a GAP (fail-closed:
"no news" is never treated as success).
"""

from __future__ import annotations

from typing import Dict, Tuple

from .models import ExpectationRule

# --- Canonical KoreNet control-event types (versioned, dotted) ---------------
SCREENING = "korenet.compliance.screening.completed.v1"
KYC_VERIFIED = "korenet.compliance.kyc.verified.v1"
APPROVAL = "korenet.approval.granted.v1"
DUAL_APPROVAL = "korenet.approval.dual.granted.v1"
CUSTODY_VERIFIED = "korenet.custody.registration.verified.v1"
FX_RATE_ANCHORED = "korenet.oracle.rate.anchored.v1"
PAYMENT_INITIATED = "korenet.payment.initiated.v1"
PAYMENT_SETTLED = "korenet.payment.settled.v1"
EVIDENCE_ANCHORED = "korenet.audit.evidence.anchored.v1"


def _chain(*event_types: str) -> Tuple[Tuple[str, str], ...]:
    """Ordering pairs enforcing that each event precedes the next in sequence."""
    return tuple(
        (event_types[i], event_types[i + 1]) for i in range(len(event_types) - 1)
    )


# Every regulated settlement must carry a sanctions/AML screening, an approval,
# and an evidence-anchor event before it can be considered compliant.
_SETTLEMENT = ExpectationRule(
    workflow_type="settlement",
    required=(SCREENING, APPROVAL, EVIDENCE_ANCHORED),
    ordering=_chain(SCREENING, APPROVAL, EVIDENCE_ANCHORED),
    max_latency_seconds=900,
    deadline_seconds=3600,
)

# A payment execution additionally emits an initiation and a settlement event.
_PAYMENT = ExpectationRule(
    workflow_type="payment",
    required=(
        SCREENING,
        APPROVAL,
        PAYMENT_INITIATED,
        PAYMENT_SETTLED,
        EVIDENCE_ANCHORED,
    ),
    ordering=_chain(
        SCREENING,
        APPROVAL,
        PAYMENT_INITIATED,
        PAYMENT_SETTLED,
        EVIDENCE_ANCHORED,
    ),
    max_latency_seconds=1800,
    deadline_seconds=7200,
)

# Bank / counterparty onboarding: KYC verification precedes sanctions screening,
# approval, and the evidence anchor. Onboarding runs over a longer horizon.
_ONBOARDING = ExpectationRule(
    workflow_type="onboarding",
    required=(KYC_VERIFIED, SCREENING, APPROVAL, EVIDENCE_ANCHORED),
    ordering=_chain(KYC_VERIFIED, SCREENING, APPROVAL, EVIDENCE_ANCHORED),
    max_latency_seconds=0,  # timeliness between steps not enforced for onboarding
    deadline_seconds=86400,
)

# A vault withdrawal requires screening plus a dual (four-eyes) approval before
# the evidence anchor.
_VAULT_WITHDRAWAL = ExpectationRule(
    workflow_type="vault_withdrawal",
    required=(SCREENING, APPROVAL, DUAL_APPROVAL, EVIDENCE_ANCHORED),
    ordering=_chain(SCREENING, APPROVAL, DUAL_APPROVAL, EVIDENCE_ANCHORED),
    max_latency_seconds=1800,
    deadline_seconds=3600,
)

# NCD (negotiable certificate of deposit) issuance requires an independent
# custody-registration confirmation before approval and the evidence anchor.
_NCD_ISSUANCE = ExpectationRule(
    workflow_type="ncd_issuance",
    required=(CUSTODY_VERIFIED, APPROVAL, EVIDENCE_ANCHORED),
    ordering=_chain(CUSTODY_VERIFIED, APPROVAL, EVIDENCE_ANCHORED),
    max_latency_seconds=0,
    deadline_seconds=86400,
)

# Cross-border payment: screening, an anchored FX rate (oracle provenance), an
# approval, settlement, and the evidence anchor.
_CROSS_BORDER = ExpectationRule(
    workflow_type="cross_border",
    required=(
        SCREENING,
        FX_RATE_ANCHORED,
        APPROVAL,
        PAYMENT_SETTLED,
        EVIDENCE_ANCHORED,
    ),
    ordering=_chain(
        SCREENING,
        FX_RATE_ANCHORED,
        APPROVAL,
        PAYMENT_SETTLED,
        EVIDENCE_ANCHORED,
    ),
    max_latency_seconds=1800,
    deadline_seconds=7200,
)

_DEFAULT_RULES: Dict[str, ExpectationRule] = {
    r.workflow_type: r
    for r in (
        _SETTLEMENT,
        _PAYMENT,
        _ONBOARDING,
        _VAULT_WITHDRAWAL,
        _NCD_ISSUANCE,
        _CROSS_BORDER,
    )
}


def default_rules() -> Dict[str, ExpectationRule]:
    """Return a copy of the built-in expectation rule set."""
    return dict(_DEFAULT_RULES)
