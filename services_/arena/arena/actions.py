"""Arena action layer — §17 controlled operations, §33 safe remediation.

Risk classes
------------
OBSERVE        Read-only re-query of an upstream surface, or an event-request
               that asks a downstream component to report. Never mutates.
SAFE_REMEDIATE Non-financial remediation explicitly permitted by §33:
               replay of *observational* events, re-run of reconciliation
               reads, connector heartbeat refresh requests.
CASE           Case-management writes inside Arena (escalations,
               investigations, incidents, acknowledgements).
GOVERNED       Anything that could produce an irreversible real-world
               effect. Arena NEVER executes these — it produces a governed
               runbook proposal requiring distinct-approver quorum, then a
               HANDED_OFF record to the governed runbook-executor. The KORS
               confirmation-phrase + PNR gate lives there, not here.

Every action requires a verified principal, an entitled persona, a reason,
and lands on the hash-chained audit trail with a correlationId.
"""

from __future__ import annotations

import uuid
from typing import Any, Callable, Dict, FrozenSet, Optional

from .cases import CaseStore
from .rbac import Persona
from .upstreams import Upstreams

# §33 safe-replay allowlist — observational events only. A replayed event may
# describe state; it must never *be* a financial instruction.
SAFE_REPLAY_EVENTS = frozenset({
    "ledger.entry.detected", "ledger.balance.changed",
    "ledger.transaction.posted", "ledger.source.conflict",
    "ledger.authority.changed", "ledger.reconciliation.completed",
    "bridge.route.selected", "bridge.connector.degraded",
    "bridge.connector.restored",
})

_OPS = frozenset({
    Persona.PAYMENTS_OPERATIONS, Persona.SETTLEMENT_OPERATIONS,
    Persona.BANK_OPERATIONS, Persona.TREASURY_OPERATIONS,
    Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS,
})


class ActionDenied(Exception):
    def __init__(self, code: str, message: str, status: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


class ActionDef:
    def __init__(self, action_id: str, label: str, risk: str,
                 personas: FrozenSet[Persona], runbook: str = "",
                 needs_target: bool = True,
                 handler: Optional[Callable[..., Dict[str, Any]]] = None) -> None:
        self.id = action_id
        self.label = label
        self.risk = risk
        self.personas = personas
        self.runbook = runbook
        self.needs_target = needs_target
        self.handler = handler

    def describe(self) -> Dict[str, Any]:
        return {"id": self.id, "label": self.label, "riskClass": self.risk,
                "runbook": self.runbook or None,
                "personas": sorted(p.value for p in self.personas)}


def build_registry(upstreams: Upstreams, cases: CaseStore,
                   emit_event: Callable[..., Optional[str]],
                   governed_approvals: int) -> Dict[str, ActionDef]:
    """Action catalog. Handlers close over live collaborators."""

    # ---- OBSERVE handlers -------------------------------------------------
    def _requery_ledger(target: str, **_) -> Dict[str, Any]:
        return {"upstream": "pcf", "result": upstreams.payment_ledger_truth(target)}

    def _refresh_nostro(target: str, **_) -> Dict[str, Any]:
        return {"upstream": "pcf", "result": upstreams.get("pcf", "/nostro/positions")}

    def _refresh_connector_health(target: str, **_) -> Dict[str, Any]:
        return {"upstream": "bridge", "result": upstreams.bridge_connector_state()}

    def _request_bank_status(target: str, params: Dict[str, Any],
                             correlation_id: str, **_) -> Dict[str, Any]:
        # Honest request: emits an ops event asking the bank channel for a
        # status report. No answer is fabricated — if the estate has no
        # credentialed channel, the result says so.
        emitted = emit_event(
            "arena.bank-status.requested",
            {"target": target, "institution": params.get("institution")},
            idempotency_key=f"bank-status:{target}:{correlation_id}",
            correlation_id=correlation_id,
        )
        return {"requestEmitted": bool(emitted), "messageId": emitted,
                "note": ("Status request emitted; a response depends on a "
                         "credentialed bank channel existing downstream.")}

    def _request_reconciliation(target: str, params: Dict[str, Any], **_) -> Dict[str, Any]:
        result = upstreams.get("pcf", "/ledger/truth"
                               + (f"?paymentId={target}" if target else ""))
        return {"upstream": "pcf", "result": result}

    def _replay_event(target: str, params: Dict[str, Any], correlation_id: str, **_) -> Dict[str, Any]:
        event_name = params.get("eventName", "")
        if event_name not in SAFE_REPLAY_EVENTS:
            raise ActionDenied(
                "EVENT_NOT_SAFE_REPLAYABLE",
                f"{event_name!r} is not on the observational replay allowlist; "
                "financial-effecting replays require a governed proposal.",
            )
        emitted = emit_event(
            event_name,
            {"replayedFor": target, "replayedBy": "arena", "original": params.get("original")},
            idempotency_key=f"replay:{event_name}:{target}",
            correlation_id=correlation_id,
        )
        return {"replayed": bool(emitted), "messageId": emitted, "event": event_name}

    # ---- CASE handlers ----------------------------------------------------
    def _escalate(target: str, params: Dict[str, Any], actor: str,
                  correlation_id: str, reason: str, **_) -> Dict[str, Any]:
        case = cases.open_case(kind="EXCEPTION",
                               title=params.get("title") or f"Escalation for {target}",
                               opened_by=actor, correlation_id=correlation_id,
                               severity=params.get("severity", "HIGH"),
                               detail={"target": target, "reason": reason})
        return {"case": case}

    def _assign_investigation(target: str, params: Dict[str, Any], actor: str,
                              correlation_id: str, **_) -> Dict[str, Any]:
        assignee = params.get("assignee")
        if not assignee:
            raise ActionDenied("ASSIGNEE_REQUIRED", "params.assignee is required", 400)
        case = cases.open_case(kind="INVESTIGATION",
                               title=params.get("title") or f"Investigation for {target}",
                               opened_by=actor, correlation_id=correlation_id,
                               severity=params.get("severity", "MEDIUM"),
                               detail={"target": target})
        return {"case": cases.assign(case["caseId"], assignee, actor)}

    def _open_incident(target: str, params: Dict[str, Any], actor: str,
                       correlation_id: str, reason: str, **_) -> Dict[str, Any]:
        case = cases.open_case(kind="INCIDENT",
                               title=params.get("title") or f"Incident for {target}",
                               opened_by=actor, correlation_id=correlation_id,
                               severity=params.get("severity", "HIGH"),
                               detail={"target": target, "reason": reason})
        emit_event("arena.incident.opened",
                   {"caseId": case["caseId"], "target": target,
                    "severity": case["severity"]},
                   idempotency_key=f"incident:{case['caseId']}",
                   correlation_id=correlation_id)
        return {"case": case}

    # ---- GOVERNED guard: duplicate-payment risk check ---------------------
    def _retry_payment_precheck(target: str) -> Optional[Dict[str, Any]]:
        """Refuse a retry proposal when upstream truth shows the payment
        already accepted or beyond — re-submitting risks duplicate value."""
        truth = upstreams.payment_ledger_truth(target)
        if not truth.get("available"):
            return None  # unknown → still governed, noted downstream
        data = truth.get("data") or {}
        state = str(data.get("currentState") or data.get("state") or "").upper()
        if state in {"ACCEPTED", "POSTED", "IN_CLEARING", "SETTLED", "CREDITED",
                     "AVAILABLE", "RECONCILED", "FINAL"}:
            raise ActionDenied(
                "PAYMENT_ALREADY_PROGRESSING",
                f"Ledger truth reports {state} for {target}; a retry risks a "
                "duplicate instruction. Investigate evidence instead of resending.",
                409,
            )
        return {"precheckState": state or "UNKNOWN"}

    def registry() -> Dict[str, ActionDef]:
        reg: Dict[str, ActionDef] = {}

        def add(action_id: str, label: str, risk: str,
                personas: FrozenSet[Persona], runbook: str = "",
                needs_target: bool = True, handler=None,
                precheck: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None) -> None:
            a = ActionDef(action_id, label, risk, personas, runbook, needs_target, handler)
            a.precheck = precheck  # type: ignore[attr-defined]
            reg[action_id] = a

        observe = _OPS | {Persona.RECONCILIATION, Persona.AUDIT}
        remediate = frozenset({Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS,
                               Persona.PAYMENTS_OPERATIONS, Persona.SETTLEMENT_OPERATIONS,
                               Persona.RECONCILIATION})
        casew = _OPS | {Persona.COMPLIANCE, Persona.RISK, Persona.AUDIT,
                        Persona.RECONCILIATION}
        governed = frozenset({Persona.PAYMENTS_OPERATIONS, Persona.SETTLEMENT_OPERATIONS,
                              Persona.BANK_OPERATIONS, Persona.TREASURY_OPERATIONS,
                              Persona.PLATFORM_OPERATIONS})

        add("requery-ledger", "Re-query ledger truth", "OBSERVE", observe,
            handler=_requery_ledger)
        add("refresh-nostro", "Refresh nostro position", "OBSERVE", observe,
            handler=_refresh_nostro)
        add("refresh-connector-health", "Refresh connector health", "OBSERVE", observe,
            handler=_refresh_connector_health)
        add("request-bank-status", "Request bank status report", "OBSERVE", observe,
            handler=_request_bank_status)
        add("request-reconciliation", "Request reconciliation run", "OBSERVE", observe,
            handler=_request_reconciliation)
        add("replay-safe-event", "Replay observational event", "SAFE_REMEDIATE", remediate,
            handler=_replay_event)
        add("escalate-exception", "Escalate exception", "CASE", casew,
            handler=_escalate)
        add("assign-investigation", "Assign investigation", "CASE", casew,
            handler=_assign_investigation)
        add("open-incident", "Open incident", "CASE", casew,
            handler=_open_incident)
        add("request-approval", "Request approval", "CASE", casew,
            handler=lambda target, params, actor, correlation_id, reason, **_:
            {"case": cases.open_case(kind="APPROVAL",
                                     title=params.get("title") or f"Approval for {target}",
                                     opened_by=actor, correlation_id=correlation_id,
                                     detail={"target": target, "reason": reason})})

        for gid, label, runbook in (
            ("retry-payment", "Retry payment (governed)", "RB-PAYMENT-RETRY"),
            ("hold-instruction", "Hold instruction (governed)", "RB-INSTRUCTION-HOLD"),
            ("release-hold", "Release permitted hold (governed)", "RB-INSTRUCTION-RELEASE"),
            ("cancel-instruction", "Cancel instruction where rail permits (governed)",
             "RB-INSTRUCTION-CANCEL"),
            ("retry-connector", "Restart failed connector workload (governed)",
             "RB-CONNECTOR-RECOVERY"),
            ("rerun-runbook", "Re-run runbook (governed)", "RB-RUNBOOK-RERUN"),
            ("trigger-liquidity-workflow", "Trigger liquidity workflow (governed)",
             "RB-LIQUIDITY-WORKFLOW"),
            ("trigger-settlement-workflow", "Trigger settlement workflow (governed)",
             "RB-SETTLEMENT-WORKFLOW"),
        ):
            add(gid, label, "GOVERNED", governed, runbook=runbook,
                precheck=_retry_payment_precheck if gid == "retry-payment" else None)
        return reg

    return registry()


def execute(action: ActionDef, *, actor: str, personas: FrozenSet[Persona],
            target: str, reason: str, params: Dict[str, Any],
            correlation_id: str, cases: CaseStore,
            governed_approvals: int) -> Dict[str, Any]:
    """Entitlement check → dispatch. GOVERNED never executes; it proposes."""
    if Persona.SUPER_ADMIN not in personas and not (personas & action.personas):
        raise ActionDenied(
            "PERSONA_NOT_ENTITLED",
            f"None of your personas may run '{action.id}'.",
        )
    if not reason or len(reason.strip()) < 5:
        raise ActionDenied("REASON_REQUIRED", "A substantive reason is required.", 400)
    if action.needs_target and not target:
        raise ActionDenied("TARGET_REQUIRED", "This action requires a target.", 400)

    if action.risk == "GOVERNED":
        precheck_note = None
        if getattr(action, "precheck", None):
            precheck_note = action.precheck(target)  # type: ignore[attr-defined]
        proposal = cases.propose_governed(
            action=action.id, target=target, reason=reason,
            requested_by=actor, correlation_id=correlation_id,
            runbook=action.runbook, required_approvals=governed_approvals,
            parameters=params,
        )
        if precheck_note:
            proposal["detail"]["precheck"] = precheck_note
        return {"executed": False, "governed": True, "proposal": proposal,
                "note": ("Proposal recorded. Execution requires approver quorum "
                         "then governed runbook-executor pickup (confirmation "
                         "phrase + PNR). Arena does not execute this action.")}

    assert action.handler is not None
    result = action.handler(target=target, params=params, actor=actor,
                            correlation_id=correlation_id, reason=reason)
    return {"executed": True, "governed": False, "result": result}
