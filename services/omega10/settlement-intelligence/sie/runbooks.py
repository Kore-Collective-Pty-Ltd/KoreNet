"""Gated runbook PROPOSALS.

SIE never executes state changes. Based on an intelligence report it PROPOSES
approved settlement runbooks and returns the EXACT confirmation phrase the
runbook executor requires. Execution is performed only by `runbooks_execute`
after a human types the phrase (and passes the PNR preflight gate).
"""

from __future__ import annotations

from typing import Any, Dict, List

from .models import (
    BreakClassification,
    IntelligenceReport,
    Outcome,
    RunbookProposal,
)

# Only these approved settlement runbooks may be proposed. Matches the
# settlement MCP server + runbook-executor registry.
APPROVED_RUNBOOKS = {
    "RB-SETTLEMENT-RETRY-001",
    "RB-RECONCILIATION-FORCE-001",
    "RB-EXCEPTION-CLEAR-001",
}


def _proposal(
    runbook_id: str,
    parameters: Dict[str, Any],
    rationale: str,
    expected_outcome: str,
    correlation_id: str,
) -> RunbookProposal:
    if runbook_id not in APPROVED_RUNBOOKS:
        raise ValueError(f"runbook {runbook_id} is not on the approved list")
    return RunbookProposal(
        runbookId=runbook_id,
        parameters=parameters,
        rationale=rationale,
        expectedOutcome=expected_outcome,
        confirmationPhrase=f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
        executionTool="runbooks_execute",
        correlationId=correlation_id,
    )


class RunbookProposer:
    def propose(self, report: IntelligenceReport) -> List[RunbookProposal]:
        proposals: List[RunbookProposal] = []
        corr = report.correlation_id

        # 1) Retry high-risk delayed settlements (not failed — failed need
        #    investigation, not blind retry).
        if report.outcome:
            delayed_ids = [
                s.settlement_id
                for s in report.outcome.scores
                if s.predicted_outcome == Outcome.DELAYED and s.requires_attention
            ]
            if delayed_ids:
                proposals.append(
                    _proposal(
                        "RB-SETTLEMENT-RETRY-001",
                        {"settlementIds": delayed_ids[:50], "window": report.window},
                        rationale=(
                            f"{len(delayed_ids)} settlements are predicted DELAYED "
                            "and below the attention threshold."
                        ),
                        expected_outcome=(
                            "Re-submit the identified delayed settlements through "
                            "the gated retry runbook after human confirmation."
                        ),
                        correlation_id=corr,
                    )
                )

        # 2) Force reconciliation on AMOUNT/MISSING breaks flagged for it.
        if report.reconciliation:
            force_breaks = [
                c.break_id
                for c in report.reconciliation.classified
                if c.recommended_runbook == "RB-RECONCILIATION-FORCE-001"
            ]
            if force_breaks:
                proposals.append(
                    _proposal(
                        "RB-RECONCILIATION-FORCE-001",
                        {"breakIds": force_breaks[:50], "window": report.window},
                        rationale=(
                            f"{len(force_breaks)} reconciliation breaks classified "
                            "as AMOUNT/MISSING require a forced reconciliation pass."
                        ),
                        expected_outcome=(
                            "Force a reconciliation pass over the identified breaks "
                            "after human confirmation."
                        ),
                        correlation_id=corr,
                    )
                )

        # 3) Clear correlated exception clusters (largest first).
        if report.exceptions and report.exceptions.clusters:
            largest = report.exceptions.clusters[0]
            if largest.size >= 3:
                proposals.append(
                    _proposal(
                        "RB-EXCEPTION-CLEAR-001",
                        {
                            "exceptionIds": largest.member_ids[:50],
                            "clusterLabel": largest.label,
                            "window": report.window,
                        },
                        rationale=(
                            f"Cluster '{largest.label}' has {largest.size} correlated "
                            f"exceptions ({largest.root_cause_hypothesis})."
                        ),
                        expected_outcome=(
                            "Clear the correlated exception cluster after human "
                            "confirmation."
                        ),
                        correlation_id=corr,
                    )
                )

        return proposals
