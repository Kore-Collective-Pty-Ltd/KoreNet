"""Cross-border data-flow detection and disposition (exact Decimal risk).

Each data flow is mapped to the jurisdictions of its source and destination
regions. A flow crosses a border when the source and destination jurisdictions
differ, and crosses a regulatory bloc when their blocs differ. A cross-border
flow of regulated data is DISALLOWED unless the dataset policy explicitly
permits cross-border movement; a non-regulated cross-border flow is DISALLOWED
only when cross-border is not permitted.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Tuple

from .config import Settings
from .models import (
    CrossBorderFlow,
    DataFlow,
    Finding,
    FlowDisposition,
    ResidencyPolicy,
)
from .residencymap import jurisdiction_to_bloc, region_to_jurisdiction

_R6 = Decimal("0.000001")


def _effective_regulated_classes(
    policy: ResidencyPolicy | None, settings: Settings
) -> List[str]:
    if policy is not None and policy.sovereignty_classes:
        return [c.strip().lower() for c in policy.sovereignty_classes]
    return list(settings.regulated_classes)


def _effective_allow_cross_border(
    policy: ResidencyPolicy | None, settings: Settings
) -> bool:
    if policy is not None and policy.allow_cross_border is not None:
        return policy.allow_cross_border
    return settings.allow_crossborder


def analyze_flows(
    flows: List[DataFlow],
    policies: List[ResidencyPolicy],
    settings: Settings,
) -> Tuple[List[CrossBorderFlow], List[Finding]]:
    policy_by_dataset: Dict[str, ResidencyPolicy] = {p.dataset: p for p in policies}

    results: List[CrossBorderFlow] = []
    findings: List[Finding] = []

    for flow in flows:
        policy = policy_by_dataset.get(flow.dataset)
        regulated_classes = _effective_regulated_classes(policy, settings)
        allow_cross_border = _effective_allow_cross_border(policy, settings)

        source_region = flow.source_region.strip().lower()
        dest_region = flow.dest_region.strip().lower()
        source_juris = region_to_jurisdiction(source_region)
        dest_juris = region_to_jurisdiction(dest_region)

        crosses_border = (
            source_juris != ""
            and dest_juris != ""
            and source_juris != dest_juris
        )
        crosses_bloc = crosses_border and (
            jurisdiction_to_bloc(source_juris) != jurisdiction_to_bloc(dest_juris)
        )
        involves_regulated = bool(
            {c.strip().lower() for c in flow.data_classes} & set(regulated_classes)
        )

        if not crosses_border:
            disposition = FlowDisposition.WITHIN_JURISDICTION
            risk = Decimal("0")
            rationale = (
                f"Flow stays within jurisdiction "
                f"{source_juris or source_region or 'unknown'}."
            )
        elif involves_regulated and not allow_cross_border:
            disposition = FlowDisposition.CROSS_BORDER_DISALLOWED
            risk = Decimal("1.0")
            rationale = (
                f"Regulated data crosses from {source_juris} to {dest_juris} "
                f"but cross-border movement is not permitted for dataset "
                f"'{flow.dataset}'."
            )
        elif not involves_regulated and not allow_cross_border:
            disposition = FlowDisposition.CROSS_BORDER_DISALLOWED
            risk = Decimal("0.6")
            rationale = (
                f"Flow crosses from {source_juris} to {dest_juris} but "
                f"cross-border movement is not permitted for dataset "
                f"'{flow.dataset}'."
            )
        elif involves_regulated and allow_cross_border:
            disposition = FlowDisposition.CROSS_BORDER_PERMITTED
            risk = Decimal("0.3")
            rationale = (
                f"Regulated data crosses from {source_juris} to {dest_juris}; "
                f"permitted by policy but retained as a residual risk."
            )
        else:
            disposition = FlowDisposition.CROSS_BORDER_PERMITTED
            risk = Decimal("0.1")
            rationale = (
                f"Non-regulated flow crosses from {source_juris} to "
                f"{dest_juris}; permitted by policy."
            )

        risk = risk.quantize(_R6, rounding=ROUND_HALF_UP)

        if disposition == FlowDisposition.CROSS_BORDER_DISALLOWED:
            findings.append(
                Finding(
                    code="CROSS_BORDER_DISALLOWED",
                    target=flow.name,
                    dataset=flow.dataset,
                    severity="CRITICAL" if involves_regulated else "HIGH",
                    detail=rationale,
                )
            )

        results.append(
            CrossBorderFlow(
                name=flow.name,
                dataset=flow.dataset,
                sourceRegion=source_region,
                destRegion=dest_region,
                sourceJurisdiction=source_juris,
                destJurisdiction=dest_juris,
                crossesBorder=crosses_border,
                crossesBloc=crosses_bloc,
                involvesRegulated=involves_regulated,
                disposition=disposition,
                riskScore=risk,
                rationale=rationale,
            )
        )

    results.sort(key=lambda f: f.risk_score, reverse=True)
    return results, findings
