"""PROPOSE-ONLY runbook builders for Liquidity Risk Intelligence.

SHADOW-MODE: this service raises no funding, draws no facility, and moves no
money. It PROPOSES gated runbooks a human treasury/ALM officer must confirm:
  * RB-LIQ-RAISE-HQLA-001         — LCR below the regulatory floor.
  * RB-LIQ-RESTRUCTURE-FUNDING-001 — NSFR below the regulatory floor.
  * RB-LIQ-INTRADAY-BUFFER-001    — intraday headroom breached (buffer floor).
  * RB-LIQ-FUNDING-GAP-001        — a ratio in the WATCH band (pre-emptive).
"""

from __future__ import annotations

from typing import List

from .models import PositionFinding, RunbookProposal

RB_RAISE_HQLA = "RB-LIQ-RAISE-HQLA-001"
RB_RESTRUCTURE_FUNDING = "RB-LIQ-RESTRUCTURE-FUNDING-001"
RB_INTRADAY_BUFFER = "RB-LIQ-INTRADAY-BUFFER-001"
RB_FUNDING_GAP = "RB-LIQ-FUNDING-GAP-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    findings: List[PositionFinding],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for f in findings[:max_per_class]:
        target = f"{f.entity}:{f.currency}"

        if "LCR" in f.breaches:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RAISE_HQLA,
                    target=target,
                    rationale=(
                        f"LCR {f.lcr} below floor on {target}; HQLA shortfall "
                        f"{f.hqla_shortfall}."
                    ),
                    expectedOutcome=(
                        f"Raising the HQLA buffer for '{target}' is proposed pending "
                        "human confirmation (no asset is purchased by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_RAISE_HQLA),
                    correlationId=correlation_id,
                )
            )

        if "NSFR" in f.breaches:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RESTRUCTURE_FUNDING,
                    target=target,
                    rationale=(
                        f"NSFR {f.nsfr} below floor on {target}; stable-funding gap "
                        f"{f.funding_gap}."
                    ),
                    expectedOutcome=(
                        f"Restructuring funding toward more stable sources for "
                        f"'{target}' is proposed (no funding is raised here)."
                    ),
                    confirmationPhrase=_phrase(RB_RESTRUCTURE_FUNDING),
                    correlationId=correlation_id,
                )
            )

        if "INTRADAY" in f.breaches:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INTRADAY_BUFFER,
                    target=target,
                    rationale=(
                        f"Intraday headroom {f.intraday_headroom} breached the buffer "
                        f"floor on {target}."
                    ),
                    expectedOutcome=(
                        f"Reprioritising intraday settlement / pre-positioning liquidity "
                        f"for '{target}' is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_INTRADAY_BUFFER),
                    correlationId=correlation_id,
                )
            )

        # Pre-emptive: WATCH band on a ratio (not yet a breach).
        if not f.breaches and ("LCR" in f.watches or "NSFR" in f.watches):
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FUNDING_GAP,
                    target=target,
                    rationale=(
                        f"{target} approaching a liquidity threshold "
                        f"({', '.join(f.watches)}); pre-emptive review proposed."
                    ),
                    expectedOutcome=(
                        f"A pre-emptive funding-gap review for '{target}' is proposed "
                        "before any floor is breached."
                    ),
                    confirmationPhrase=_phrase(RB_FUNDING_GAP),
                    correlationId=correlation_id,
                )
            )

    return proposals
