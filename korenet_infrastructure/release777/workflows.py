"""Treasury / Payroll workflow artifacts: structural validation and governed stepping."""

from __future__ import annotations

import re
from collections import deque
from typing import Any, Dict, List, Mapping, Optional, Set

from korenet_infrastructure.release777.approvals import (
    ApprovalPolicy,
    load_policy,
    required_approval,
)
from korenet_infrastructure.release777.domain import (
    ZERO_VARIANCE_TOKEN,
    missing_requirements,
    scan_prohibited,
)
from korenet_infrastructure.release777.findings import Finding, error
from korenet_infrastructure.release777.stages import (
    PAYROLL,
    STAGE_SPECS,
    TREASURY,
    confirmation_phrase,
    expand,
)

ERROR_TOPICS = (
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
)
_RUNBOOK_ID = re.compile(r"^RB-[A-Z0-9]+(-[A-Z0-9]+)+$")
# The reservation runbook is proposed on approval; the instruction/release that
# follows requires proof that the reservation was actually booked.
RESERVATION_APPROVED_TOKEN = "reservationAmountApproved"
RESERVATION_BOOKED_TOKEN = "sourceVaultReservationBooked"


class WorkflowError(ValueError):
    """An invalid workflow transition was requested."""


def _reachable(start: str, edges: Mapping[str, Set[str]]) -> Set[str]:
    seen = {start}
    queue = deque([start])
    while queue:
        for nxt in edges.get(queue.popleft(), set()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def _validate_state_machine(sm: Mapping[str, Any], path: str) -> List[Finding]:
    findings: List[Finding] = []
    states = sm.get("states") or []
    state_set = set(states)
    if len(state_set) != len(states):
        findings.append(error("WF_DUPLICATE_STATE", path, "states must be unique"))
    initial = sm.get("initial")
    terminal = set(sm.get("terminal") or [])
    failure = set(sm.get("failure") or [])
    if initial not in state_set:
        findings.append(
            error("WF_INITIAL_UNKNOWN", path, f"initial state {initial!r} not declared")
        )
    if not terminal or not terminal <= state_set or not failure <= state_set:
        findings.append(
            error(
                "WF_TERMINAL_UNKNOWN", path, "terminal/failure states must be declared"
            )
        )

    forward: Dict[str, Set[str]] = {s: set() for s in states}
    reverse: Dict[str, Set[str]] = {s: set() for s in states}
    for index, transition in enumerate(sm.get("transitions") or []):
        tpath = f"{path}.transitions[{index}]"
        src, dst = transition.get("from"), transition.get("to")
        if src not in state_set or dst not in state_set:
            findings.append(
                error("WF_TRANSITION_UNKNOWN_STATE", tpath, f"{src!r} -> {dst!r}")
            )
            continue
        requires = transition.get("requires")
        if (
            not isinstance(requires, list)
            or not requires
            or not all(isinstance(r, str) and r for r in requires)
        ):
            findings.append(
                error(
                    "WF_TRANSITION_REQUIRES",
                    tpath,
                    "requires must be a non-empty list of names",
                )
            )
        if transition.get("gated") and not _RUNBOOK_ID.match(
            str(transition.get("runbookId", ""))
        ):
            findings.append(
                error(
                    "WF_GATED_RUNBOOK",
                    tpath,
                    "gated transitions need an RB-* runbookId",
                )
            )
        if src in terminal or src in failure:
            findings.append(error("WF_TERMINAL_OUTGOING", tpath, f"{src} is terminal"))
        forward[src].add(dst)
        reverse[dst].add(src)

    if initial in state_set:
        unreachable = state_set - _reachable(initial, forward)
        if unreachable:
            findings.append(
                error(
                    "WF_UNREACHABLE", path, f"unreachable states: {sorted(unreachable)}"
                )
            )
    can_finish: Set[str] = set()
    for t in terminal & state_set:
        can_finish |= _reachable(t, reverse)
    stuck = state_set - failure - can_finish
    if stuck:
        findings.append(
            error(
                "WF_NO_PATH_TO_TERMINAL",
                path,
                f"states cannot reach terminal: {sorted(stuck)}",
            )
        )
    return findings


def _transitions_requiring(
    doc: Mapping[str, Any], name: str
) -> List[Mapping[str, Any]]:
    return [
        t
        for t in doc["stateMachine"]["transitions"]
        if name in (t.get("requires") or [])
    ]


def _validate_treasury(
    doc: Mapping[str, Any], manifest: Mapping[str, Any], path: str
) -> List[Finding]:
    findings: List[Finding] = []
    ts = manifest["treasurySettlement"]
    graph = doc.get("canonicalGraph") or {}
    nodes = graph.get("nodes") or []
    if sorted(nodes) != sorted(ts["canonicalGraph"]) or len(set(nodes)) != len(nodes):
        findings.append(
            error(
                "TREASURY_GRAPH_NODES",
                path,
                "nodes must equal treasurySettlement.canonicalGraph",
            )
        )
    adjacency: Dict[str, Set[str]] = {n: set() for n in nodes}
    for edge in graph.get("edges") or []:
        a, b = edge.get("from"), edge.get("to")
        if a not in adjacency or b not in adjacency or not edge.get("relation"):
            findings.append(error("TREASURY_GRAPH_EDGE", path, f"invalid edge {edge}"))
            continue
        adjacency[a].add(b)
        adjacency[b].add(a)
    if nodes and _reachable(nodes[0], adjacency) != set(nodes):
        findings.append(
            error(
                "TREASURY_GRAPH_DISCONNECTED", path, "canonical graph must be connected"
            )
        )

    rules = doc.get("rules") or {}
    for key in (
        "mirrorRule",
        "selfSettleEligibleOnlyWhenVerified",
        "usettleInternalFinalityDistinctFromExternalBankCredit",
        "tPlus0FinalRequiresExternalFinalityLedgerAndZeroVariance",
    ):
        if rules.get(key) != ts.get(key):
            findings.append(
                error(
                    "TREASURY_RULE_MISMATCH",
                    f"{path}.rules.{key}",
                    "must equal manifest",
                )
            )

    reserve = _transitions_requiring(doc, RESERVATION_APPROVED_TOKEN)
    instruct = _transitions_requiring(doc, "approvedRail")
    if rules.get("reserveBeforeInstruction") is not True or not reserve or not instruct:
        findings.append(
            error(
                "TREASURY_RESERVE_FIRST",
                path,
                "reservation and instruction transitions required",
            )
        )
    elif (
        not all(t.get("gated") for t in reserve + instruct)
        or instruct[0]["from"] != reserve[0]["to"]
        or not all(RESERVATION_BOOKED_TOKEN in t["requires"] for t in instruct)
        or any(RESERVATION_BOOKED_TOKEN in t["requires"] for t in reserve)
    ):
        findings.append(
            error(
                "TREASURY_RESERVE_FIRST",
                path,
                "instruction must follow a gated reservation and require its booking; "
                "the reservation itself may not require its own booking",
            )
        )

    terminal = set(doc["stateMachine"]["terminal"])
    into_terminal = [
        t for t in doc["stateMachine"]["transitions"] if t.get("to") in terminal
    ]
    if not into_terminal or not all(
        ZERO_VARIANCE_TOKEN in t.get("requires", []) for t in into_terminal
    ):
        findings.append(
            error(
                "TREASURY_FINALITY",
                path,
                "final state requires reconciliationVariance0.00",
            )
        )
    for token in ("externalFinalityVerified", "ledgerPostingVerified"):
        if not _transitions_requiring(doc, token):
            findings.append(
                error("TREASURY_FINALITY", path, f"no transition requires {token}")
            )
    return findings


def _validate_payroll(
    doc: Mapping[str, Any], manifest: Mapping[str, Any], path: str
) -> List[Finding]:
    findings: List[Finding] = []
    kcm = manifest["kcm"]
    if sorted(doc.get("owners") or []) != sorted(kcm["payrollOwners"]) or sorted(
        kcm["payrollOwners"]
    ) != sorted(manifest["ownership"]["Payroll"]):
        findings.append(
            error(
                "PAYROLL_OWNERS",
                path,
                "owners must equal kcm.payrollOwners and ownership.Payroll",
            )
        )
    if (
        doc.get("tradingExcluded") is not True
        or manifest["ownership"].get("Trading") != "EXCLUDED_SEPARATE_DOMAIN"
    ):
        findings.append(
            error("PAYROLL_TRADING_SEPARATION", path, "trading must be excluded")
        )
    controls = doc.get("controls") or {}
    if sorted(controls.get("KCM1") or []) != sorted(kcm["kcm1Controls"]):
        findings.append(
            error(
                "PAYROLL_CONTROLS",
                f"{path}.controls.KCM1",
                "must equal kcm.kcm1Controls",
            )
        )
    if sorted(controls.get("KCM2") or []) != sorted(kcm["kcm2Controls"]):
        findings.append(
            error(
                "PAYROLL_CONTROLS",
                f"{path}.controls.KCM2",
                "must equal kcm.kcm2Controls",
            )
        )
    required = {
        r for t in doc["stateMachine"]["transitions"] for r in t.get("requires", [])
    }
    uncovered = [c for c in kcm["kcm1Controls"] if c not in required]
    if uncovered:
        findings.append(
            error(
                "PAYROLL_CONTROLS_UNENFORCED",
                path,
                f"KCM1 controls not enforced: {uncovered}",
            )
        )
    release = _transitions_requiring(doc, "releaseApproved")
    reserve = _transitions_requiring(doc, RESERVATION_APPROVED_TOKEN)
    if (
        not release
        or not reserve
        or not all(t.get("gated") for t in release + reserve)
        or not all(RESERVATION_BOOKED_TOKEN in t["requires"] for t in release)
        or any(RESERVATION_BOOKED_TOKEN in t["requires"] for t in reserve)
    ):
        findings.append(
            error(
                "PAYROLL_RELEASE_GATE",
                path,
                "payroll reserve and release must be gated, release requiring the booking",
            )
        )
    return findings


def validate_workflow(
    doc: Mapping[str, Any],
    manifest: Mapping[str, Any],
    reference: Mapping[str, Any],
    path: str,
) -> List[Finding]:
    findings: List[Finding] = []
    expect = {
        "schemaVersion": "1.0.0",
        "artifactId": reference.get("artifactId"),
        "status": reference.get("status"),
        "publicationId": manifest["package"]["publicationId"],
    }
    for key, value in expect.items():
        if doc.get(key) != value:
            findings.append(
                error(
                    "WF_IDENTITY",
                    f"{path}.{key}",
                    f"expected {value!r}, got {doc.get(key)!r}",
                )
            )

    unit = doc.get("deployUnit")
    spec = STAGE_SPECS.get(str(doc.get("deployStage")))
    if (
        spec is None
        or spec.deploy_unit != unit
        or spec.name not in manifest["installSequence"]
    ):
        findings.append(
            error(
                "WF_DEPLOY_STAGE",
                path,
                "deployStage must be the installSequence stage for deployUnit",
            )
        )

    arch = manifest["architecture"]
    access = doc.get("dataAccess") or {}
    if (access.get("reads"), access.get("writes"), access.get("monetaryType")) != (
        arch["databaseReads"],
        arch["databaseWrites"],
        arch["monetaryType"],
    ):
        findings.append(
            error(
                "WF_DATA_ACCESS",
                f"{path}.dataAccess",
                "must match manifest architecture",
            )
        )
    if doc.get("errorTopic") not in ERROR_TOPICS:
        findings.append(
            error(
                "WF_ERROR_TOPIC", f"{path}.errorTopic", "must be a mapped error topic"
            )
        )
    if not set(doc.get("owners") or []) <= set(manifest["targets"]):
        findings.append(
            error("WF_OWNERS", f"{path}.owners", "owners must be target sites")
        )
    if not set(doc.get("pendingLiveEvidence") or []) <= set(
        manifest["pendingLiveEvidence"]
    ):
        findings.append(
            error(
                "WF_PENDING_EVIDENCE",
                path,
                "pendingLiveEvidence must be manifest entries",
            )
        )

    for section in ("readback", "acceptance"):
        ref = doc.get(section) or {}
        stage = STAGE_SPECS.get(str(ref.get("stage")))
        kinds = (
            {(r.kind, r.scope) for r in expand(stage.requirements, manifest)}
            if stage
            else set()
        )
        if (ref.get("receiptKind"), unit) not in kinds:
            findings.append(
                error(
                    "WF_RECEIPT_BINDING",
                    f"{path}.{section}",
                    "receiptKind/stage not in stage contract",
                )
            )

    sm = doc.get("stateMachine")
    if not isinstance(sm, Mapping):
        findings.append(error("WF_STATE_MACHINE", path, "stateMachine is required"))
        return findings
    findings.extend(_validate_state_machine(sm, f"{path}.stateMachine"))
    if any(
        f.code in ("WF_TRANSITION_UNKNOWN_STATE", "WF_INITIAL_UNKNOWN")
        for f in findings
    ):
        return findings
    if unit == TREASURY:
        findings.extend(_validate_treasury(doc, manifest, path))
    elif unit == PAYROLL:
        findings.extend(_validate_payroll(doc, manifest, path))
    else:
        findings.append(
            error("WF_DEPLOY_UNIT", f"{path}.deployUnit", f"unsupported unit {unit!r}")
        )
    return findings


def advance(
    doc: Mapping[str, Any],
    current: str,
    target: str,
    evidence: Mapping[str, Any],
    correlation_id: str,
    approval_policy: Optional[ApprovalPolicy] = None,
) -> Dict[str, Any]:
    """Step a workflow instance. Gated transitions are proposed, never taken.

    Every gated workflow transition moves money, so its proposal carries the
    approval band for ``evidence['amount']`` (the instruction total).
    """
    transition: Optional[Mapping[str, Any]] = next(
        (
            t
            for t in doc["stateMachine"]["transitions"]
            if t["from"] == current and t["to"] == target
        ),
        None,
    )
    if transition is None:
        raise WorkflowError(
            f"no transition {current} -> {target} in {doc['artifactId']}"
        )
    leaked = scan_prohibited(evidence)
    if leaked:
        raise WorkflowError(f"prohibited data in evidence: {leaked}")
    missing = missing_requirements(transition["requires"], evidence)
    result: Dict[str, Any] = {
        "artifactId": doc["artifactId"],
        "correlationId": correlation_id,
        "from": current,
        "to": target,
        "missing": missing,
        "allowed": False,
        "state": current,
        "proposal": None,
    }
    if missing:
        return result
    if transition.get("gated"):
        runbook_id = transition["runbookId"]
        result["proposal"] = {
            "runbookId": runbook_id,
            "confirmationPhrase": confirmation_phrase(runbook_id),
            "requiresPnrPreflight": True,
            "errorTopic": doc["errorTopic"],
            "approval": required_approval(
                approval_policy or load_policy(),
                evidence.get("amount"),
                moves_money=True,
                currency=evidence.get("currency"),
            ),
            "parameters": {
                "artifactId": doc["artifactId"],
                "from": current,
                "to": target,
                "amount": evidence.get("amount"),
                "currency": evidence.get("currency"),
            },
        }
        return result
    result.update(allowed=True, state=target)
    return result
