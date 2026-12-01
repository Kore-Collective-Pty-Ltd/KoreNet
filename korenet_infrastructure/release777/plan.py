"""Install-sequence evaluation with per-site atomic stages and gated proposals.

A stage is COMPLETE only when every required receipt is independently
verified AND every earlier stage is COMPLETE; evidence that arrives out of
order is reported but never credited (noFalseCompletion). Gated stages are
never executed here - they yield a runbook proposal.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from korenet_infrastructure.release777.approvals import (
    ApprovalPolicy,
    load_policy,
    required_approval,
)
from korenet_infrastructure.release777.assessment import FAILED, SATISFIED, assess
from korenet_infrastructure.release777.findings import Finding
from korenet_infrastructure.release777.gonogo import CONDITIONAL_GO, GO, ROLLBACK
from korenet_infrastructure.release777.manifest import has_errors
from korenet_infrastructure.release777.receipts import Receipt, ReceiptStore
from korenet_infrastructure.release777.stages import (
    COMPUTED,
    PUBLISH_STAGE,
    SHARED,
    STAGE_SPECS,
    TRAFFIC_STAGE,
    confirmation_phrase,
    expand,
)

COMPLETE = "COMPLETE"
FAILED_STAGE = "FAILED"
BLOCKED = "BLOCKED"
AWAITING_EVIDENCE = "AWAITING_EVIDENCE"
AWAITING_GATED_EXECUTION = "AWAITING_GATED_EXECUTION"


ROLLBACK_RUNBOOK_ID = "RB-K777-ROLLBACK"


def _proposal(
    stage: str,
    scopes: List[str],
    correlation_id: str,
    approval: Mapping[str, Any],
    runbook_id: Optional[str] = None,
) -> Dict[str, Any]:
    runbook_id = runbook_id or STAGE_SPECS[stage].runbook_id
    return {
        "stage": stage,
        "runbookId": runbook_id,
        "confirmationPhrase": confirmation_phrase(runbook_id),
        "scopes": scopes,
        "correlationId": correlation_id,
        "requiresPnrPreflight": True,
        "approval": dict(approval),
        "executionPath": "runbooks_execute",
        "precondition": "runbook must be registered in runbook-executor; this engine never executes it",
    }


def evaluate_plan(
    manifest: Mapping[str, Any],
    receipts: Sequence[Receipt],
    findings: Sequence[Finding],
    *,
    correlation_id: str,
    go_no_go: Optional[Mapping[str, Any]] = None,
    approval_policy: Optional[ApprovalPolicy] = None,
) -> Dict[str, Any]:
    # Install-stage runbooks move no money: the policy's non-money tier applies.
    stage_approval = required_approval(
        approval_policy or load_policy(), None, moves_money=False
    )
    heads = ReceiptStore.heads(list(receipts))
    stages: List[Dict[str, Any]] = []
    proposals: List[Dict[str, Any]] = []
    rollback_units: List[str] = []
    next_stage: Optional[str] = None
    predecessor_incomplete = False

    for name in manifest["installSequence"]:
        spec = STAGE_SPECS[name]
        requirements: List[Dict[str, Any]] = []
        if spec.mode == COMPUTED:
            if name == "VALIDATE_PACKAGE":
                raw = FAILED_STAGE if has_errors(list(findings)) else COMPLETE
            else:
                raw = COMPLETE
        else:
            for req in expand(spec.requirements, manifest):
                result = assess(heads.get((req.kind, req.scope, name, "")), manifest)
                requirements.append(
                    {"kind": req.kind, "scope": req.scope, **result.to_dict()}
                )
            states = [r["state"] for r in requirements]
            raw = (
                FAILED_STAGE
                if FAILED in states
                else COMPLETE if all(s == SATISFIED for s in states) else None
            )

        if raw == FAILED_STAGE:
            status = FAILED_STAGE
            if spec.deploy_unit:
                rollback_units.append(spec.deploy_unit)
        elif predecessor_incomplete:
            status = BLOCKED
        elif raw == COMPLETE:
            status = COMPLETE
        else:
            status = AWAITING_GATED_EXECUTION if spec.gated else AWAITING_EVIDENCE

        if (
            status in (AWAITING_EVIDENCE, AWAITING_GATED_EXECUTION)
            and next_stage is None
        ):
            next_stage = name
            if spec.gated:
                missing_scopes = sorted(
                    {r["scope"] for r in requirements if r["state"] != SATISFIED}
                )
                proposal = _gated_proposal(
                    name, missing_scopes, correlation_id, go_no_go, stage_approval
                )
                if proposal is not None:
                    proposals.append(proposal)
        if status == FAILED_STAGE and next_stage is None:
            next_stage = name

        predecessor_incomplete = predecessor_incomplete or status != COMPLETE
        stages.append(
            {
                "stage": name,
                "status": status,
                "gated": spec.gated,
                "requirements": requirements,
            }
        )

    # Per-site atomicity: a site the go/no-go engine has fully verified (it already
    # requires that site's and the bundle's pre-traffic evidence) may be proposed
    # for traffic even while another site is still blocked earlier in the plan.
    if go_no_go is not None and not any(p["stage"] == TRAFFIC_STAGE for p in proposals):
        traffic = next((s for s in stages if s["stage"] == TRAFFIC_STAGE), None)
        if traffic is not None and traffic["status"] != COMPLETE:
            pending = sorted(
                {r["scope"] for r in traffic["requirements"] if r["state"] != SATISFIED}
                or set(go_no_go["sites"])
            )
            proposal = _gated_proposal(
                TRAFFIC_STAGE, pending, correlation_id, go_no_go, stage_approval
            )
            if proposal is not None:
                proposals.append(proposal)

    # Live drift/health loss on a site carrying traffic is a rollback even though
    # its deployment stage succeeded.
    if go_no_go is not None:
        for site, data in go_no_go["sites"].items():
            if data.get("decision") == ROLLBACK and site not in rollback_units:
                rollback_units.append(site)

    bundle_rollback = SHARED in rollback_units and bool(
        manifest["atomicity"].get("wholeBundleRollbackOnSharedContractFailure")
    )
    return {
        "stages": stages,
        "completedStages": sum(1 for s in stages if s["status"] == COMPLETE),
        "totalStages": len(stages),
        "nextStage": next_stage,
        "proposals": proposals,
        "rollback": {
            "units": rollback_units,
            "wholeBundle": bundle_rollback,
            "proposal": (
                _proposal(
                    "VERIFY_ROLLBACK",
                    rollback_units,
                    correlation_id,
                    stage_approval,
                    ROLLBACK_RUNBOOK_ID,
                )
                if rollback_units
                else None
            ),
        },
    }


def _gated_proposal(
    stage: str,
    scopes: List[str],
    correlation_id: str,
    go_no_go: Optional[Mapping[str, Any]],
    approval: Mapping[str, Any],
) -> Optional[Dict[str, Any]]:
    if stage == TRAFFIC_STAGE:
        if go_no_go is None:
            return None
        eligible = [
            s
            for s in scopes
            if go_no_go["sites"].get(s, {}).get("decision") == CONDITIONAL_GO
        ]
        if not eligible:
            return None
        return _proposal(stage, eligible, correlation_id, approval)
    if stage == PUBLISH_STAGE and (
        go_no_go is None or go_no_go["bundleDecision"] != GO
    ):
        return None
    return _proposal(stage, scopes, correlation_id, approval)
