"""PROPOSE-ONLY treasury funding runbooks.

TOS never moves money. From the analytics it PROPOSES approved, gated funding /
rebalance runbooks and returns the EXACT confirmation phrase the runbook
executor requires. Execution runs only through `runbooks_execute` after a human
confirms (and the PNR preflight passes).
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .fx import FxConverter, FxError
from .models import (
    ConcentrationRisk,
    FundingGap,
    FundingProposal,
    LiquidityCoverage,
)

APPROVED_RUNBOOKS = {
    "RB-TREASURY-FUND-001",  # fund a projected currency shortfall
    "RB-NOSTRO-REBALANCE-001",  # rebalance a concentrated nostro position
}

_Z = Decimal("0")


class FundingProposer:
    def propose(
        self,
        correlation_id: str,
        base_currency: str,
        gaps: List[FundingGap],
        coverage: LiquidityCoverage,
        concentration: List[ConcentrationRisk],
        fx: FxConverter,
    ) -> List[FundingProposal]:
        proposals: List[FundingProposal] = []
        seen: set[tuple] = set()

        # 1) Fund projected shortfalls (largest base shortfall first).
        shortfalls = sorted([g for g in gaps if g.shortfall], key=lambda g: g.gap_base)
        for gap in shortfalls:
            key = ("RB-TREASURY-FUND-001", gap.currency)
            if key in seen:
                continue
            seen.add(key)
            required = -gap.gap  # positive amount needed in the gap currency
            try:
                required_base = fx.to_base(required, gap.currency)
            except FxError:
                required_base = _Z
            proposals.append(
                FundingProposal(
                    runbookId="RB-TREASURY-FUND-001",
                    currency=gap.currency,
                    amount=required,
                    amountBase=required_base,
                    rationale=(
                        f"Projected {gap.currency} shortfall of {required} within "
                        f"{gap.horizon_hours}h (available {gap.available}, "
                        f"outflow {gap.projected_outflow})."
                    ),
                    expectedOutcome=(
                        "Fund the identified currency shortfall via the gated "
                        "treasury funding runbook after human confirmation."
                    ),
                    confirmationPhrase="CONFIRM RUNBOOK EXECUTION: RB-TREASURY-FUND-001",
                    correlationId=correlation_id,
                )
            )

        # 2) If LCR is below the floor and no per-currency shortfall covered it,
        #    propose a base-currency top-up to restore coverage.
        if not coverage.compliant and coverage.stressed_outflow_base > 0:
            needed = (
                Decimal(str(coverage.floor)) * coverage.stressed_outflow_base
                - coverage.available_hqla_base
            )
            if needed > 0 and ("RB-TREASURY-FUND-001", base_currency) not in seen:
                seen.add(("RB-TREASURY-FUND-001", base_currency))
                proposals.append(
                    FundingProposal(
                        runbookId="RB-TREASURY-FUND-001",
                        currency=base_currency,
                        amount=needed,
                        amountBase=needed,
                        rationale=(
                            f"LCR {coverage.lcr} is below floor {coverage.floor}; "
                            f"top up {needed} {base_currency} HQLA to restore coverage."
                        ),
                        expectedOutcome=(
                            "Restore liquidity coverage to the floor via the gated "
                            "treasury funding runbook after human confirmation."
                        ),
                        confirmationPhrase="CONFIRM RUNBOOK EXECUTION: RB-TREASURY-FUND-001",
                        correlationId=correlation_id,
                    )
                )

        # 3) Rebalance a flagged concentration (counterparty dimension first).
        flagged = [
            c for c in concentration if c.flagged and c.dimension == "counterparty"
        ]
        for risk in flagged:
            key = ("RB-NOSTRO-REBALANCE-001", risk.key)
            if key in seen:
                continue
            seen.add(key)
            proposals.append(
                FundingProposal(
                    runbookId="RB-NOSTRO-REBALANCE-001",
                    currency=base_currency,
                    amount=risk.exposure_base,
                    amountBase=risk.exposure_base,
                    rationale=(
                        f"Counterparty '{risk.key}' holds {round(risk.share * 100, 1)}% of "
                        "available liquidity — above the concentration threshold."
                    ),
                    expectedOutcome=(
                        "Rebalance the concentrated nostro position across "
                        "counterparties via the gated rebalance runbook after "
                        "human confirmation."
                    ),
                    confirmationPhrase="CONFIRM RUNBOOK EXECUTION: RB-NOSTRO-REBALANCE-001",
                    correlationId=correlation_id,
                )
            )

        return proposals
