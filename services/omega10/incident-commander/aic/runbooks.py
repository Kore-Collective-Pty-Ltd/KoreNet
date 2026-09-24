"""Propose-only gated remediation runbooks for the Autonomous Incident Commander.

AIC NEVER executes state changes. It only builds runbook *proposals* — each
carries the exact human confirmation phrase and the execution tool
(``runbooks_execute``) that a human operator must invoke, subject to the
runbook-executor PNR preflight + confirmation-phrase gate. This module contains
no execution path whatsoever.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List

from .models import Category, IncidentState, SevLevel

RB_DECLARE_INCIDENT = "RB-AIC-DECLARE-INCIDENT-001"
RB_PAGE_COMMANDER = "RB-AIC-PAGE-COMMANDER-001"
RB_ESCALATE_SEV1 = "RB-AIC-ESCALATE-SEV1-001"
RB_POST_INCIDENT_REVIEW = "RB-AIC-POST-INCIDENT-REVIEW-001"

ALL_RUNBOOKS: List[str] = [
    RB_DECLARE_INCIDENT,
    RB_PAGE_COMMANDER,
    RB_ESCALATE_SEV1,
    RB_POST_INCIDENT_REVIEW,
]

EXECUTION_TOOL = "runbooks_execute"

_PROPOSE_ONLY_NOTE = (
    "PROPOSE-ONLY — AIC never executes. A human operator must confirm via the "
    "runbook-executor (PNR preflight + exact confirmation phrase)."
)


def confirmation_phrase(runbook_id: str) -> str:
    """The exact phrase a human must supply to the runbook-executor."""
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def _proposal(
    runbook_id: str,
    target: str,
    parameters: Dict[str, Any],
    rationale: str,
    expected_outcome: str,
    correlation_id: str,
) -> Dict[str, Any]:
    return {
        "runbookId": runbook_id,
        "target": target,
        "parameters": parameters,
        "rationale": rationale,
        "expectedOutcome": expected_outcome,
        "confirmationPhrase": confirmation_phrase(runbook_id),
        "executionTool": EXECUTION_TOOL,
        "correlationId": correlation_id,
        "note": _PROPOSE_ONLY_NOTE,
    }


def propose_incident_runbooks(
    incident_id: str,
    severity: SevLevel,
    category: Category,
    commander_role: str,
    correlation_ids: List[str],
    value_at_risk: Decimal,
    state: IncidentState,
    correlation_id: str,
) -> List[Dict[str, Any]]:
    """Build the ordered set of gated proposals for an incident.

    Always proposes DECLARE + PAGE-COMMANDER. Adds ESCALATE-SEV1 for SEV1
    incidents and POST-INCIDENT-REVIEW for RESOLVED incidents. Returns a list
    of plain dicts (camelCase keys) suitable for direct JSON serialisation.
    """
    proposals: List[Dict[str, Any]] = [
        _proposal(
            RB_DECLARE_INCIDENT,
            incident_id,
            {
                "incidentId": incident_id,
                "severity": severity.value,
                "category": category.value,
                "correlationIds": correlation_ids,
            },
            "Formally declare the correlated incident in the incident register.",
            "A tracked incident record is opened with severity and owning domain.",
            correlation_id,
        ),
        _proposal(
            RB_PAGE_COMMANDER,
            incident_id,
            {
                "incidentId": incident_id,
                "commanderRole": commander_role,
                "severity": severity.value,
            },
            f"Page the {commander_role} to take command of the incident.",
            "The recommended incident commander is paged and acknowledges ownership.",
            correlation_id,
        ),
    ]
    if severity is SevLevel.SEV1:
        proposals.append(
            _proposal(
                RB_ESCALATE_SEV1,
                incident_id,
                {
                    "incidentId": incident_id,
                    "valueAtRisk": str(value_at_risk),
                    "category": category.value,
                },
                "Escalate the SEV1 to the executive incident bridge and mobilise "
                "all-hands.",
                "Executive on-call engaged and the SEV1 incident bridge is opened.",
                correlation_id,
            )
        )
    if state is IncidentState.RESOLVED:
        proposals.append(
            _proposal(
                RB_POST_INCIDENT_REVIEW,
                incident_id,
                {"incidentId": incident_id},
                "Open a post-incident review for the resolved incident.",
                "A PIR is scheduled with owners, timeline, and corrective actions.",
                correlation_id,
            )
        )
    return proposals
