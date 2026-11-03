"""Benjii Prime runtime — the Prime loop (Brain + Executor + orchestration).

Wires every component into the canonical flow:

    Inbound Event -> Normalization -> Brain -> Policy -> Approval Check ->
    Break-Glass Check -> Execute -> Audit -> EventBus -> Notification -> Metrics

The loop is fully offline-testable: pass an :class:`InMemoryEventBus` and drive
it with :meth:`PrimeLoop.handle_command`. In production the same
:meth:`handle_command` is fed by a Service Bus peek-lock consumer (see app.py).

Guarantees:
  * unknown actions are blocked by default (policy default-deny);
  * missing approvals create an approval request and DO NOT execute;
  * break-glass is time-limited, audited, and still blocks unknown actions;
  * every critical step emits an audit record + status/error event;
  * no error is silently swallowed — failures route to the mapped error topic.
"""

from __future__ import annotations

import threading
from typing import Any, Callable, Dict, List, Mapping, Optional

from benjii_agents import AgentRegistry, NotificationAgent
from benjii_approvals import ApprovalManager
from benjii_audit import AuditTrail
from benjii_breakglass import BreakGlassManager
from benjii_eventbus import ERROR_TOPIC_BY_CATEGORY, TOPICS, EventBus
from benjii_policy import PolicyEngine
from benjii_runtime_domain import (
    ApprovalDecision,
    CommandClass,
    Decision,
    EventEnvelope,
    ExecutionResult,
    ExecutionStatus,
    new_id,
    utcnow,
)

__all__ = ["Brain", "Executor", "PrimeLoop", "PrimeMetrics"]


# Command class -> internal action name (the Brain's mapping table).
_COMMAND_TO_ACTION: Dict[str, str] = {
    CommandClass.RUN_EXTREME_SIMULATION.value: "run_extreme_simulation",
    CommandClass.RUN_REAL_WORLD.value: "run_real_world_simulation",
    CommandClass.RUN_FINANCIAL_CLOSE.value: "run_financial_close_simulation",
    CommandClass.RUN_FULL_SIMULATION_SUITE.value: "run_full_simulation_suite",
    CommandClass.HOLD_PAYMENT.value: "hold_payment",
    CommandClass.RELEASE_PAYMENT.value: "release_payment",
    CommandClass.LOCK_VAULT.value: "lock_vault",
    CommandClass.REROUTE_TRAFFIC.value: "reroute_traffic",
    CommandClass.VALIDATE_DEPLOYMENT_READINESS.value: "validate_deployment_readiness",
    CommandClass.PREPARE_PROD_RELEASE.value: "prepare_prod_release",
    CommandClass.VALIDATE_CANARY.value: "validate_canary",
    CommandClass.EXECUTE_ROLLBACK_PLAN.value: "execute_rollback_plan",
}

# Commands handled directly by the loop (not dispatched to an executor agent).
_CONTROL_COMMANDS = {
    CommandClass.ACTIVATE_BREAK_GLASS.value,
    CommandClass.DEACTIVATE_BREAK_GLASS.value,
    CommandClass.REQUEST_APPROVAL.value,
    CommandClass.APPROVAL_GRANTED.value,
    CommandClass.APPROVAL_REJECTED.value,
}


class BrainError(Exception):
    """Raised when an inbound command cannot be normalized/mapped."""


class Brain:
    """Normalizes inbound commands and maps them to intended internal actions."""

    def normalize(self, raw: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(raw, Mapping):
            raise BrainError("inbound command must be an object")
        command = str(raw.get("command") or raw.get("commandClass") or "").strip()
        if not command:
            raise BrainError("inbound command is missing 'command'")
        if command not in CommandClass.__members__ and command not in {
            c.value for c in CommandClass
        }:
            raise BrainError(f"unrecognised command class '{command}'")
        return {
            "command": command,
            "params": dict(raw.get("params") or {}),
            "correlationId": str(raw.get("correlationId") or new_id("cor")),
            "eventId": str(raw.get("eventId") or new_id("evt")),
            "requestedBy": str(raw.get("requestedBy") or "unknown"),
        }

    def decide(self, normalized: Mapping[str, Any]) -> Optional[Decision]:
        command = normalized["command"]
        action = _COMMAND_TO_ACTION.get(command)
        if action is None:
            return None  # control command, handled by the loop
        return Decision(
            decision_id=new_id("dec"),
            correlation_id=normalized["correlationId"],
            source_event_id=normalized["eventId"],
            action_name=action,
            command_class=command,
            params=dict(normalized["params"]),
            rationale=f"command {command} maps to action {action}",
        )


class Executor:
    """Dispatches an approved action to the resolving agent."""

    def __init__(self, registry: AgentRegistry) -> None:
        self._registry = registry

    def execute(
        self, decision: Decision, *, break_glass: bool = False
    ) -> ExecutionResult:
        agent = self._registry.resolve(decision.action_name)
        if agent is None:
            # Should never happen: policy already vetted the action is known.
            return ExecutionResult(
                execution_id=new_id("exe"),
                correlation_id=decision.correlation_id,
                action_name=decision.action_name,
                agent="none",
                status=ExecutionStatus.BLOCKED,
                detail=f"no agent registered for action '{decision.action_name}'",
                break_glass=break_glass,
            )
        return agent.execute(
            decision.action_name,
            decision.params,
            correlation_id=decision.correlation_id,
            break_glass=break_glass,
        )


class PrimeMetrics:
    """Simple in-process metrics (exposed via /metrics style scrape)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.commands_total = 0
        self.executions_success = 0
        self.executions_failed = 0
        self.policy_blocks = 0
        self.approval_requests = 0
        self.errors_total = 0
        self.break_glass_activations = 0
        self.simulation_runs = 0

    def snapshot(
        self, *, approvals_pending: int, break_glass_active: bool
    ) -> Dict[str, Any]:
        with self._lock:
            return {
                "benjii_commands_total": self.commands_total,
                "benjii_executions_success_total": self.executions_success,
                "benjii_executions_failed_total": self.executions_failed,
                "benjii_policy_blocks_total": self.policy_blocks,
                "benjii_approval_requests_total": self.approval_requests,
                "benjii_approvals_pending": approvals_pending,
                "benjii_errors_total": self.errors_total,
                "benjii_break_glass_activations_total": self.break_glass_activations,
                "benjii_break_glass_active": 1 if break_glass_active else 0,
                "benjii_simulation_runs_total": self.simulation_runs,
            }

    def _inc(self, attr: str) -> None:
        with self._lock:
            setattr(self, attr, getattr(self, attr) + 1)


class PrimeLoop:
    """The Benjii Prime runtime loop orchestrator."""

    def __init__(
        self,
        *,
        event_bus: EventBus,
        policy: PolicyEngine,
        approvals: ApprovalManager,
        break_glass: BreakGlassManager,
        audit: AuditTrail,
        registry: AgentRegistry,
        notifier: Optional[NotificationAgent] = None,
        metrics: Optional[PrimeMetrics] = None,
        source: str = "benjii-prime",
    ) -> None:
        self._bus = event_bus
        self._policy = policy
        self._approvals = approvals
        self._break_glass = break_glass
        self._audit = audit
        self._executor = Executor(registry)
        self._registry = registry
        self._notifier = notifier
        self._metrics = metrics or PrimeMetrics()
        self._brain = Brain()
        self._source = source

    # ------------------------------------------------------------------ public
    @property
    def metrics(self) -> PrimeMetrics:
        return self._metrics

    def handle_envelope(self, envelope: EventEnvelope) -> Dict[str, Any]:
        """Entry point for a Service Bus peek-lock consumer."""
        payload = dict(envelope.payload)
        payload.setdefault("correlationId", envelope.correlation_id)
        payload.setdefault("eventId", envelope.event_id)
        return self.handle_command(payload)

    def handle_command(self, raw: Mapping[str, Any]) -> Dict[str, Any]:
        """Run one command through the full flow. Never raises for business
        outcomes — every branch produces a structured, audited result."""
        self._metrics._inc("commands_total")
        # 1) Normalize + audit intake.
        try:
            normalized = self._brain.normalize(raw)
        except BrainError as exc:
            return self._reject_malformed(raw, str(exc))

        cid = normalized["correlationId"]
        command = normalized["command"]
        self._audit.append(
            "command",
            "inbound",
            {"command": command, "params": normalized["params"]},
            correlation_id=cid,
            actor=normalized["requestedBy"],
        )
        self._publish(
            TOPICS["command_intake"], "command.received", {"command": command}, cid
        )

        # 2) Control commands (break-glass + approval intake) handled inline.
        if command in _CONTROL_COMMANDS:
            return self._handle_control(command, normalized)

        # 3) Brain maps to an action.
        decision = self._brain.decide(normalized)
        if decision is None:  # pragma: no cover - guarded by _CONTROL_COMMANDS
            return self._reject_malformed(raw, f"no action mapping for '{command}'")
        self._audit.append("decision", "mapped", decision.to_dict(), correlation_id=cid)

        # 4) Policy evaluation.
        bg_active = self._break_glass.is_active()
        policy = self._policy.evaluate(
            decision.action_name, break_glass_active=bg_active
        )
        self._audit.append("policy", "evaluated", policy.to_dict(), correlation_id=cid)

        if not policy.allowed and not policy.requires_approval:
            return self._block(decision, policy, cid)

        # 5) Approval check.
        if policy.requires_approval and not bg_active:
            return self._require_approval(
                decision, policy, cid, normalized["requestedBy"]
            )

        # 6) Break-glass known-action path is allowed here; unknown was already
        #    denied in step 4 (policy denies unknown even under break-glass).
        return self._dispatch(decision, policy, cid, break_glass=bg_active)

    def rehydrate_and_execute(self, action_id: str) -> Optional[Dict[str, Any]]:
        """Re-evaluate a pending action once its approvals have arrived."""
        state = self._approvals.get(action_id)
        if state is None or state.status.value != "APPROVED":
            return None
        cid = state.correlation_id
        decision = Decision(
            decision_id=new_id("dec"),
            correlation_id=cid,
            source_event_id=state.source_event_id,
            action_name=state.action_name,
            command_class="APPROVAL_GRANTED",
            params=dict(state.params),
            rationale=f"approvals satisfied for {action_id}",
        )
        policy = self._policy.evaluate(decision.action_name, break_glass_active=False)
        self._audit.append(
            "approval",
            "satisfied",
            {"actionId": action_id, "policy": policy.to_dict()},
            correlation_id=cid,
        )
        # After approvals, execute even though policy.requires_approval is True.
        return self._dispatch(
            decision, policy, cid, break_glass=False, post_approval=True
        )

    def sweep_expired_approvals(self) -> List[Dict[str, Any]]:
        out = []
        for state in self._approvals.expire_stale():
            self._publish(
                TOPICS["approval_status"],
                "approval.expired",
                state.to_dict(),
                state.correlation_id,
                severity="WARNING",
            )
            self._audit.append(
                "approval",
                "expired",
                state.to_dict(),
                correlation_id=state.correlation_id,
            )
            self._notify(
                "WARNING",
                "infrastructure",
                "Approval expired",
                f"approval {state.action_id} for {state.action_name} expired",
                state.correlation_id,
            )
            out.append(state.to_dict())
        return out

    def metrics_snapshot(self) -> Dict[str, Any]:
        return self._metrics.snapshot(
            approvals_pending=self._approvals.pending_count(),
            break_glass_active=self._break_glass.is_active(),
        )

    # ---------------------------------------------------------------- internals
    def _handle_control(
        self, command: str, normalized: Mapping[str, Any]
    ) -> Dict[str, Any]:
        cid = normalized["correlationId"]
        params = normalized["params"]
        actor = normalized["requestedBy"]
        if command == CommandClass.ACTIVATE_BREAK_GLASS.value:
            state = self._break_glass.activate(
                activated_by=actor,
                reason=str(params.get("reason", "unspecified")),
                correlation_id=cid,
                ttl_seconds=params.get("ttlSeconds"),
            )
            self._metrics._inc("break_glass_activations")
            self._audit.append(
                "break_glass",
                "activated",
                state.to_dict(),
                correlation_id=cid,
                actor=actor,
            )
            self._publish(
                TOPICS["infrastructure_status"],
                "breakglass.activated",
                state.to_dict(),
                cid,
                severity="CRITICAL",
            )
            self._notify(
                "CRITICAL",
                "break_glass",
                "BREAK-GLASS ACTIVATED",
                f"activated by {actor}: {state.reason} (expires {state.expires_at})",
                cid,
            )
            return {"status": "BREAK_GLASS_ACTIVE", "state": state.to_dict()}
        if command == CommandClass.DEACTIVATE_BREAK_GLASS.value:
            state = self._break_glass.deactivate(
                deactivated_by=actor, correlation_id=cid
            )
            self._audit.append(
                "break_glass",
                "deactivated",
                state.to_dict(),
                correlation_id=cid,
                actor=actor,
            )
            self._publish(
                TOPICS["infrastructure_status"],
                "breakglass.deactivated",
                state.to_dict(),
                cid,
                severity="WARNING",
            )
            self._notify(
                "WARNING",
                "break_glass",
                "Break-glass deactivated",
                f"deactivated by {actor}",
                cid,
            )
            return {"status": "BREAK_GLASS_INACTIVE", "state": state.to_dict()}
        if command in (
            CommandClass.APPROVAL_GRANTED.value,
            CommandClass.APPROVAL_REJECTED.value,
        ):
            return self._apply_approval_decision(command, normalized)
        # REQUEST_APPROVAL — explicit external approval request.
        required = list(params.get("requiredApprovals") or ["security"])
        req = self._approvals.create_request(
            action_name=str(params.get("actionName", "manual")),
            source_event_id=normalized["eventId"],
            correlation_id=cid,
            required_approvals=required,
            requested_by=actor,
            params=params,
        )
        self._metrics._inc("approval_requests")
        self._audit.append(
            "approval", "requested", req.to_dict(), correlation_id=cid, actor=actor
        )
        self._publish(
            TOPICS["approval_requests"],
            "approval.requested",
            req.to_dict(),
            cid,
            severity="WARNING",
        )
        self._notify(
            "WARNING",
            "infrastructure",
            "Approval requested",
            f"{req.action_name} needs {required}",
            cid,
        )
        return {"status": "APPROVAL_REQUESTED", "request": req.to_dict()}

    def _apply_approval_decision(
        self, command: str, normalized: Mapping[str, Any]
    ) -> Dict[str, Any]:
        cid = normalized["correlationId"]
        params = normalized["params"]
        action_id = str(params.get("actionId", "")).strip()
        if not action_id:
            return self._reject_malformed(
                dict(normalized), "approval decision missing actionId"
            )
        decision = ApprovalDecision(
            action_id=action_id,
            correlation_id=cid,
            approver=str(params.get("approver", "unknown")),
            approver_role=str(params.get("approverRole", "security")),
            granted=(command == CommandClass.APPROVAL_GRANTED.value),
            reason=str(params.get("reason", "")),
        )
        try:
            state = self._approvals.record_decision(decision)
        except Exception as exc:  # noqa: BLE001 - surfaced to error topic
            self._route_error(
                "infrastructure", f"approval decision failed: {exc}", dict(params), cid
            )
            return {"status": "APPROVAL_ERROR", "error": str(exc)}
        self._audit.append(
            "approval",
            "decided",
            {"decision": decision.to_dict(), "state": state.to_dict()},
            correlation_id=cid,
        )
        self._publish(
            TOPICS["approval_decisions"], "approval.decided", decision.to_dict(), cid
        )
        self._publish(
            TOPICS["approval_status"], "approval.status", state.to_dict(), cid
        )
        if state.status.value == "APPROVED":
            executed = self.rehydrate_and_execute(action_id)
            return {
                "status": "APPROVED_AND_EXECUTED",
                "state": state.to_dict(),
                "execution": executed,
            }
        if state.status.value == "REJECTED":
            self._notify(
                "WARNING",
                "infrastructure",
                "Action rejected",
                f"{state.action_name} rejected by {decision.approver}",
                cid,
            )
        return {"status": state.status.value, "state": state.to_dict()}

    def _require_approval(
        self, decision: Decision, policy, cid: str, requested_by: str
    ) -> Dict[str, Any]:
        req = self._approvals.create_request(
            action_name=decision.action_name,
            source_event_id=decision.source_event_id,
            correlation_id=cid,
            required_approvals=policy.required_approvals,
            requested_by=requested_by,
            params=decision.params,
        )
        self._metrics._inc("approval_requests")
        self._audit.append(
            "approval",
            "requested",
            req.to_dict(),
            correlation_id=cid,
            actor=requested_by,
        )
        self._publish(
            TOPICS["approval_requests"],
            "approval.requested",
            req.to_dict(),
            cid,
            severity="WARNING",
        )
        self._publish(
            TOPICS["approval_status"],
            "approval.pending",
            {
                "actionId": req.action_id,
                "actionName": decision.action_name,
                "required": list(policy.required_approvals),
            },
            cid,
        )
        self._notify(
            "WARNING",
            "infrastructure",
            "Approval required",
            f"{decision.action_name} requires {list(policy.required_approvals)}",
            cid,
        )
        return {
            "status": ExecutionStatus.PENDING_APPROVAL.value,
            "actionId": req.action_id,
            "policy": policy.to_dict(),
            "request": req.to_dict(),
        }

    def _block(self, decision: Decision, policy, cid: str) -> Dict[str, Any]:
        self._metrics._inc("policy_blocks")
        detail = {"action": decision.action_name, "policy": policy.to_dict()}
        self._audit.append("policy", "blocked", detail, correlation_id=cid)
        # Policy block is an infrastructure-status + error signal (never silent).
        self._publish(
            TOPICS["infrastructure_status"],
            "policy.blocked",
            detail,
            cid,
            severity="WARNING",
        )
        self._route_error(
            "infrastructure",
            f"policy blocked '{decision.action_name}': {policy.reason}",
            detail,
            cid,
        )
        self._notify(
            "WARNING", "infrastructure", "Action blocked by policy", policy.reason, cid
        )
        return {"status": ExecutionStatus.BLOCKED.value, "policy": policy.to_dict()}

    def _dispatch(
        self,
        decision: Decision,
        policy,
        cid: str,
        *,
        break_glass: bool,
        post_approval: bool = False,
    ) -> Dict[str, Any]:
        self._audit.append(
            "execution",
            "started",
            {
                "action": decision.action_name,
                "breakGlass": break_glass,
                "postApproval": post_approval,
            },
            correlation_id=cid,
        )
        if decision.action_name in (
            "run_extreme_simulation",
            "run_real_world_simulation",
            "run_financial_close_simulation",
            "run_full_simulation_suite",
        ):
            self._metrics._inc("simulation_runs")
        result = self._executor.execute(decision, break_glass=break_glass)
        self._audit.append(
            "execution", "finished", result.to_dict(), correlation_id=cid
        )
        if result.status == ExecutionStatus.SUCCESS:
            self._metrics._inc("executions_success")
            self._publish(
                TOPICS["infrastructure_status"],
                "execution.success",
                result.to_dict(),
                cid,
                severity="CRITICAL" if break_glass else "INFO",
            )
            self._notify(
                "CRITICAL" if break_glass else "INFO",
                "break_glass" if break_glass else "infrastructure",
                f"Executed {decision.action_name}",
                result.detail,
                cid,
            )
        else:
            self._metrics._inc("executions_failed")
            # Agent already routed the category error; add status + notify.
            self._publish(
                TOPICS["infrastructure_status"],
                "execution.failed",
                result.to_dict(),
                cid,
                severity="HIGH",
            )
            self._notify(
                "CRITICAL",
                "infrastructure",
                f"Execution failed: {decision.action_name}",
                result.detail,
                cid,
            )
        return {
            "status": result.status.value,
            "execution": result.to_dict(),
            "breakGlass": break_glass,
        }

    def _reject_malformed(self, raw: Mapping[str, Any], reason: str) -> Dict[str, Any]:
        cid = str(raw.get("correlationId") or new_id("cor"))
        self._audit.append(
            "command",
            "rejected",
            {"reason": reason, "raw": dict(raw)},
            correlation_id=cid,
        )
        self._route_error(
            "infrastructure", f"malformed command rejected: {reason}", dict(raw), cid
        )
        return {"status": "REJECTED", "reason": reason}

    # -------------------------------------------------------- bus / audit utils
    def _publish(
        self,
        topic: str,
        event_type: str,
        payload: Mapping[str, Any],
        cid: str,
        *,
        severity: str = "INFO",
    ) -> None:
        env = EventEnvelope.create(
            topic,
            event_type,
            payload,
            correlation_id=cid,
            source=self._source,
            severity=severity,
        )
        try:
            self._bus.publish(env)
        except Exception as exc:  # noqa: BLE001 - surfaced to audit; never silent
            self._metrics._inc("errors_total")
            self._audit.append(
                "eventbus",
                "publish_failed",
                {"topic": topic, "eventType": event_type, "error": str(exc)},
                correlation_id=cid,
            )

    def _route_error(
        self, category: str, message: str, detail: Mapping[str, Any], cid: str
    ) -> None:
        self._metrics._inc("errors_total")
        topic = ERROR_TOPIC_BY_CATEGORY.get(category, TOPICS["infrastructure_errors"])
        env = EventEnvelope.create(
            topic,
            "error",
            {"category": category, "message": message, "detail": dict(detail)},
            correlation_id=cid,
            source=self._source,
            severity="HIGH",
        )
        try:
            self._bus.publish(env)
        except Exception as exc:  # noqa: BLE001 - last-resort audit, never silent
            self._audit.append(
                "eventbus",
                "error_publish_failed",
                {"topic": topic, "error": str(exc), "original": message},
                correlation_id=cid,
            )

    def _notify(
        self, level: str, category: str, title: str, message: str, cid: str
    ) -> None:
        if self._notifier is None:
            return
        result = self._notifier.send(
            level=level,
            category=category,
            title=title,
            message=message,
            correlation_id=cid,
        )
        if result.status != ExecutionStatus.SUCCESS:
            # Notification failure is itself routed (never suppressed).
            self._route_error(
                "infrastructure",
                f"notification failed: {result.detail}",
                {"level": level, "category": category, "title": title},
                cid,
            )
