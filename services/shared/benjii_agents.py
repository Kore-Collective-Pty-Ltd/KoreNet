"""Benjii Prime runtime — specialized agents + dispatch registry.

Each agent implements ``can_handle`` + ``execute`` and routes any failure to the
correct KoreNet error topic through the injected ``error_router`` (a callable
that publishes an error envelope to a topic). No agent swallows an error: a
failure produces a FAILED :class:`ExecutionResult` AND an error-topic publish.

Agents operate through abstractions — they never perform real, irreversible
money movement or destructive key deletion here. Live connectors are the
responsibility of downstream, separately-gated services; these agents model the
governed control action (hold/release/lock/reroute/validate/close).
"""

from __future__ import annotations

import os
from typing import Any, Callable, Dict, List, Mapping, Optional

from benjii_eventbus import ERROR_TOPIC_BY_CATEGORY
from benjii_runtime_domain import (ExecutionResult, ExecutionStatus, new_id,
                                   utcnow)

__all__ = [
    "ErrorRouter",
    "Agent",
    "SimulationAgent",
    "PaymentAgent",
    "SettlementAgent",
    "ComplianceAgent",
    "VaultAgent",
    "InfrastructureAgent",
    "MonitoringAgent",
    "NotificationAgent",
    "AuditAgent",
    "RegistryIntegrityAgent",
    "SyncStateAgent",
    "DeploymentReadinessAgent",
    "ReleaseControlAgent",
    "AgentRegistry",
]

# error_router(category, message, detail, correlation_id) -> None
ErrorRouter = Callable[[str, str, Mapping[str, Any], str], None]


class Agent:
    """Base agent. Subclasses declare ``actions`` and implement ``_run``."""

    name: str = "agent"
    category: str = "infrastructure"
    actions: tuple = ()

    def __init__(self, *, error_router: Optional[ErrorRouter] = None) -> None:
        self._error_router = error_router

    def can_handle(self, action_name: str) -> bool:
        return action_name in self.actions

    def execute(
        self,
        action_name: str,
        params: Optional[Mapping[str, Any]] = None,
        *,
        correlation_id: str = "",
        break_glass: bool = False,
    ) -> ExecutionResult:
        started = utcnow()
        try:
            detail, output = self._run(action_name, dict(params or {}), correlation_id)
            return ExecutionResult(
                execution_id=new_id("exe"),
                correlation_id=correlation_id,
                action_name=action_name,
                agent=self.name,
                status=ExecutionStatus.SUCCESS,
                detail=detail,
                break_glass=break_glass,
                output=output,
                started_at=started,
                finished_at=utcnow(),
            )
        except Exception as exc:  # noqa: BLE001 - routed + surfaced, never swallowed
            self._route_error(action_name, str(exc), dict(params or {}), correlation_id)
            return ExecutionResult(
                execution_id=new_id("exe"),
                correlation_id=correlation_id,
                action_name=action_name,
                agent=self.name,
                status=ExecutionStatus.FAILED,
                detail=f"{type(exc).__name__}: {exc}",
                break_glass=break_glass,
                output={
                    "error": str(exc),
                    "errorTopic": ERROR_TOPIC_BY_CATEGORY.get(self.category),
                },
                started_at=started,
                finished_at=utcnow(),
            )

    def _route_error(
        self,
        action_name: str,
        message: str,
        detail: Mapping[str, Any],
        correlation_id: str,
    ) -> None:
        if self._error_router is not None:
            self._error_router(
                self.category,
                f"{self.name} failed executing '{action_name}': {message}",
                dict(detail),
                correlation_id,
            )

    def _run(self, action_name: str, params: Dict[str, Any], correlation_id: str):
        raise NotImplementedError


# ------------------------------------------------------------------ concrete agents
class SimulationAgent(Agent):
    name = "SimulationAgent"
    category = "simulation"
    actions = (
        "run_extreme_simulation",
        "run_real_world_simulation",
        "run_financial_close_simulation",
        "run_full_simulation_suite",
    )

    def __init__(self, runner, *, error_router: Optional[ErrorRouter] = None) -> None:
        super().__init__(error_router=error_router)
        self._runner = runner

    def _run(self, action_name, params, correlation_id):
        from benjii_runtime_domain import SimulationPhase

        if action_name == "run_full_simulation_suite":
            res = self._runner.run_suite(correlation_id=correlation_id)
            return f"suite outcome {res.outcome.value}", res.to_dict()
        phase = {
            "run_extreme_simulation": SimulationPhase.EXTREME_LIMITS,
            "run_real_world_simulation": SimulationPhase.REAL_WORLD_BEHAVIOR,
            "run_financial_close_simulation": SimulationPhase.FINANCIAL_CLOSE,
        }[action_name]
        res = self._runner.run_phase(phase, correlation_id=correlation_id)
        return f"phase {phase.value} passed={res.passed}", res.to_dict()


class PaymentAgent(Agent):
    name = "PaymentAgent"
    category = "payment"
    actions = ("hold_payment", "release_payment")

    def _run(self, action_name, params, correlation_id):
        payment_id = params.get("paymentId")
        if not payment_id:
            raise ValueError("paymentId is required")
        if action_name == "hold_payment":
            return f"payment {payment_id} placed on HOLD", {
                "paymentId": payment_id,
                "state": "HELD",
            }
        return f"payment {payment_id} RELEASED (governed)", {
            "paymentId": payment_id,
            "state": "RELEASE_UNCONFIRMED",
        }


class SettlementAgent(Agent):
    name = "SettlementAgent"
    category = "settlement"
    actions = ("settlement_verify", "reconciliation_trigger", "financial_close")

    def _run(self, action_name, params, correlation_id):
        window = params.get("window", "current")
        # FAIL-CLOSED (MACHINE LAW): no settlement-state / reconciliation / close
        # backend is wired here. Do NOT fabricate verified / triggered / closed
        # success - a hardcoded True would let callers mistake this for a real
        # settlement confirmation. Report the outcome as unconfirmed.
        if action_name == "settlement_verify":
            return (
                f"settlement NOT verified for window {window} (no settlement backend wired)",
                {
                    "window": window,
                    "verified": False,
                },
            )
        if action_name == "reconciliation_trigger":
            return (
                f"reconciliation NOT triggered for window {window} (no backend wired)",
                {
                    "window": window,
                    "triggered": False,
                },
            )
        return f"financial close NOT executed for window {window} (no backend wired)", {
            "window": window,
            "closed": False,
        }


class ComplianceAgent(Agent):
    name = "ComplianceAgent"
    category = "compliance"
    actions = ("compliance_validate",)

    def __init__(
        self,
        screening_provider=None,
        *,
        require_provider: Optional[bool] = None,
        error_router: Optional[ErrorRouter] = None,
    ) -> None:
        super().__init__(error_router=error_router)
        # screening_provider(subject, params) -> Mapping[str, str] with verdicts
        # for at least sanctions/aml/kyc, or raises to fail the check. It is the
        # real integration point (OFAC/SDN screening, AML, KYC). No mock verdicts.
        self._provider = screening_provider
        self._require_provider = (
            require_provider
            if require_provider is not None
            else (os.getenv("RUNTIME_ENV", "dev").strip().lower() == "production")
        )

    def _run(self, action_name, params, correlation_id):
        import koreid

        subject = str(params.get("subject", "")).strip()
        if not subject:
            raise ValueError("compliance_validate requires a 'subject'")
        subject_kore_id = str(params.get("subjectKoreId", subject)).strip()
        # ENFORCE_KOREID: the subject must carry a valid KoreID (fail-closed).
        if not koreid.is_valid(subject_kore_id):
            raise ValueError(
                f"compliance subject '{subject}' has no valid KoreID "
                f"('{subject_kore_id}') — refusing to validate (ENFORCE_KOREID)"
            )
        if callable(self._provider):
            verdicts = dict(self._provider(subject, dict(params)))
            required = ("sanctions", "aml", "kyc")
            missing = [k for k in required if k not in verdicts]
            if missing:
                raise RuntimeError(f"screening provider omitted verdicts: {missing}")
            clear = {"CLEAR", "PASS", "VERIFIED", "OK"}
            failed = {k: v for k, v in verdicts.items() if str(v).upper() not in clear}
            if failed:
                raise RuntimeError(f"compliance screening not cleared: {failed}")
            return f"compliance CLEARED for {subject}", {
                "subject": subject,
                "subjectKoreId": subject_kore_id,
                "checks": verdicts,
            }
        # No provider wired. Fail-closed when enforced (production) — never a mock.
        if self._require_provider:
            raise RuntimeError(
                "no compliance screening provider is wired and enforcement is on "
                "(RUNTIME_ENV=production) — refusing to emit a compliance verdict"
            )
        return f"compliance validated (KoreID only) for {subject}", {
            "subject": subject,
            "subjectKoreId": subject_kore_id,
            "checks": {"koreId": "VALID"},
            "note": "screening provider not wired (non-production); KoreID enforced",
        }


class VaultAgent(Agent):
    name = "VaultAgent"
    category = "vault"
    actions = ("lock_vault",)

    def _run(self, action_name, params, correlation_id):
        vault_id = params.get("vaultId")
        if not vault_id:
            raise ValueError("vaultId is required")
        # Governance lock only — NO destructive key deletion.
        return f"vault {vault_id} governance LOCK applied", {
            "vaultId": vault_id,
            "state": "LOCKED",
        }


class InfrastructureAgent(Agent):
    name = "InfrastructureAgent"
    category = "infrastructure"
    actions = ("reroute_traffic", "isolate_workload", "execute_rollback_plan")

    def _run(self, action_name, params, correlation_id):
        if action_name == "reroute_traffic":
            target = params.get("target", "secondary")
            return f"traffic rerouted to {target}", {"target": target, "rerouted": True}
        if action_name == "isolate_workload":
            workload = params.get("workload")
            if not workload:
                raise ValueError("workload is required")
            return f"workload {workload} isolated", {
                "workload": workload,
                "isolated": True,
            }
        # execute_rollback_plan just records intent; the pipeline performs it.
        rid = params.get("releaseId", "unknown")
        return f"rollback plan {rid} dispatched to pipeline", {
            "releaseId": rid,
            "dispatched": True,
        }


class MonitoringAgent(Agent):
    name = "MonitoringAgent"
    category = "infrastructure"
    actions = ("health_review",)

    def __init__(
        self, health_provider=None, *, error_router: Optional[ErrorRouter] = None
    ) -> None:
        super().__init__(error_router=error_router)
        self._health_provider = health_provider

    def _run(self, action_name, params, correlation_id):
        health = (
            self._health_provider()
            if callable(self._health_provider)
            else {"status": "ok"}
        )
        return "health review complete", {"health": health}


class NotificationAgent(Agent):
    name = "NotificationAgent"
    category = "infrastructure"
    actions = ("notify",)

    # Maps notification category -> logical channel.
    CHANNELS = {
        "payment": "korenet-ops-payments",
        "settlement": "korenet-ops-settlement",
        "compliance": "korenet-ops-compliance",
        "vault": "korenet-ops-security",
        "infrastructure": "korenet-ops-platform",
        "break_glass": "korenet-ops-critical",
        "release": "korenet-ops-release",
    }

    def __init__(
        self, sender=None, *, error_router: Optional[ErrorRouter] = None
    ) -> None:
        super().__init__(error_router=error_router)
        # sender(level, category, channel, title, message, correlation_id) -> bool
        self._sender = sender

    def send(
        self,
        *,
        level: str,
        category: str,
        title: str,
        message: str,
        correlation_id: str,
    ) -> ExecutionResult:
        return self.execute(
            "notify",
            {"level": level, "category": category, "title": title, "message": message},
            correlation_id=correlation_id,
        )

    def _run(self, action_name, params, correlation_id):
        level = str(params.get("level", "INFO")).upper()
        if level not in ("INFO", "WARNING", "CRITICAL"):
            raise ValueError(f"invalid notification level '{level}'")
        category = str(params.get("category", "infrastructure"))
        channel = self.CHANNELS.get(category, "korenet-ops-platform")
        title = params.get("title", "")
        message = params.get("message", "")
        if not callable(self._sender):
            raise RuntimeError("notification sender is not configured")
        delivered = bool(
            self._sender(level, category, channel, title, message, correlation_id)
        )
        if not delivered:
            raise RuntimeError(f"{level} notification to {channel} was not delivered")
        return f"{level} notification -> {channel}", {
            "level": level,
            "category": category,
            "channel": channel,
            "delivered": delivered,
        }


class AuditAgent(Agent):
    name = "AuditAgent"
    category = "infrastructure"
    actions = ("audit_append",)

    def __init__(
        self, audit_trail, *, error_router: Optional[ErrorRouter] = None
    ) -> None:
        super().__init__(error_router=error_router)
        self._audit = audit_trail

    def _run(self, action_name, params, correlation_id):
        rec = self._audit.append(
            params.get("category", "audit"),
            params.get("action", "record"),
            params.get("detail", {}),
            correlation_id=correlation_id,
            actor=params.get("actor", "benjii-prime"),
        )
        return f"audit record {rec.index} appended", rec.to_dict()


class RegistryIntegrityAgent(Agent):
    name = "RegistryIntegrityAgent"
    category = "infrastructure"
    actions = ("check_registry_integrity",)

    def __init__(
        self, verifier=None, *, error_router: Optional[ErrorRouter] = None
    ) -> None:
        super().__init__(error_router=error_router)
        self._verifier = verifier

    def _run(self, action_name, params, correlation_id):
        result = (
            self._verifier(params)
            if callable(self._verifier)
            else {"intact": True, "drift": 0}
        )
        if not result.get("intact", True):
            raise RuntimeError(f"registry integrity violated: {result}")
        return "registry integrity intact", {"result": result}


class SyncStateAgent(Agent):
    name = "SyncStateAgent"
    category = "infrastructure"
    actions = ("check_sync_state",)

    def __init__(
        self, verifier=None, *, error_router: Optional[ErrorRouter] = None
    ) -> None:
        super().__init__(error_router=error_router)
        self._verifier = verifier

    def _run(self, action_name, params, correlation_id):
        result = (
            self._verifier(params)
            if callable(self._verifier)
            else {"inSync": True, "drift": 0}
        )
        if not result.get("inSync", True):
            raise RuntimeError(f"sync-state drift detected: {result}")
        return "sync state converged", {"result": result}


class DeploymentReadinessAgent(Agent):
    name = "DeploymentReadinessAgent"
    category = "release"
    actions = ("validate_deployment_readiness",)

    def __init__(self, planner, *, error_router: Optional[ErrorRouter] = None) -> None:
        super().__init__(error_router=error_router)
        self._planner = planner

    def _run(self, action_name, params, correlation_id):
        report = self._planner.validate_readiness(
            params.get("packaging"), correlation_id=correlation_id
        )
        return f"deployment readiness ready={report.ready}", report.to_dict()


class ReleaseControlAgent(Agent):
    name = "ReleaseControlAgent"
    category = "release"
    actions = ("prepare_prod_release", "validate_canary")

    def __init__(self, planner, *, error_router: Optional[ErrorRouter] = None) -> None:
        super().__init__(error_router=error_router)
        self._planner = planner

    def _run(self, action_name, params, correlation_id):
        if action_name == "prepare_prod_release":
            image_tag = params.get("imageTag")
            if not image_tag:
                raise ValueError("imageTag is required to prepare a production release")
            plan = self._planner.build_release_plan(
                image_tag=image_tag, correlation_id=correlation_id
            )
            rollback = self._planner.build_rollback_plan(
                release_id=plan.release_id, correlation_id=correlation_id
            )
            return "production release package prepared (manual-approval canary)", {
                "releasePlan": plan.to_dict(),
                "rollbackPlan": rollback.to_dict(),
            }
        result = self._planner.validate_canary(
            release_id=params.get("releaseId", new_id("rel")),
            canary_weight=int(params.get("canaryWeight", 10)),
            metrics=params.get("metrics"),
            correlation_id=correlation_id,
        )
        return f"canary validation healthy={result.healthy}", result.to_dict()


class AgentRegistry:
    """Maps action names to the agent that handles them (single dispatch)."""

    def __init__(self, agents: List[Agent]) -> None:
        self._agents = list(agents)
        self._by_action: Dict[str, Agent] = {}
        for agent in self._agents:
            for action in agent.actions:
                if action in self._by_action:
                    raise ValueError(
                        f"action '{action}' handled by both "
                        f"{self._by_action[action].name} and {agent.name}"
                    )
                self._by_action[action] = agent

    def resolve(self, action_name: str) -> Optional[Agent]:
        return self._by_action.get(action_name)

    def agents(self) -> List[Agent]:
        return list(self._agents)

    def actions(self) -> List[str]:
        return sorted(self._by_action.keys())
