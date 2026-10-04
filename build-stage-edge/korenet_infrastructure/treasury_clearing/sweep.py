"""Enhancement #3 — End-of-Day Sweep / ZBA Engine.

Concentrates idle balances from non-core operational domains back to Treasury
Core, through Clearing (never directly — purity control #23). Produces a sweep
plan (dry-run) and can execute it via the Clearing Control Orchestrator so the
same governance, no-bypass and zero-balance guarantees apply to sweeps as to any
other flow.

After a full sweep, every non-core operational account should be at zero (ZBA)
and Clearing should net to zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingControlOrchestrator
from .domains import AccountDomain, DomainRegistry, FlowType
from .money import Money
from .store import LedgerStore
from .telemetry import TelemetryEmitter


@dataclass
class SweepLeg:
    source_account_id: str
    domain: str
    target_account_id: str
    amount_minor: int
    currency: str

    def to_dict(self) -> dict:
        return {
            "source_account_id": self.source_account_id,
            "domain": self.domain,
            "target_account_id": self.target_account_id,
            "amount_minor": self.amount_minor,
            "amount_display": str(Money(self.amount_minor, self.currency).as_decimal()),
            "currency": self.currency,
        }


@dataclass
class SweepPlan:
    generated_at: str
    legs: List[SweepLeg] = field(default_factory=list)

    @property
    def total_minor(self) -> int:
        return sum(l.amount_minor for l in self.legs)

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "leg_count": len(self.legs),
            "total_minor": self.total_minor,
            "legs": [l.to_dict() for l in self.legs],
        }


# Domains that are swept to Treasury Core at EOD. Payroll is included so its
# residual (post-payroll) funding is returned; the ring-fence still applies via
# the policy engine on the SWEEP leg.
_SWEEPABLE = (
    AccountDomain.SWITCH_INFLOW,
    AccountDomain.SETTLEMENT_OUT,
    AccountDomain.CORPORATE_OPS,
    AccountDomain.PAYROLL,
)


class EndOfDaySweepEngine:
    def __init__(
        self,
        registry: DomainRegistry,
        ledger: LedgerStore,
        orchestrator: ClearingControlOrchestrator,
        telemetry: TelemetryEmitter,
        *,
        min_sweep_minor: int = 1,
    ) -> None:
        self._registry = registry
        self._ledger = ledger
        self._orchestrator = orchestrator
        self._telemetry = telemetry
        self._min_sweep_minor = max(1, min_sweep_minor)

    def build_plan(self) -> SweepPlan:
        plan = SweepPlan(generated_at=datetime.now(timezone.utc).isoformat())
        for domain in _SWEEPABLE:
            for acct in self._registry.accounts_in(domain):
                bal = self._ledger.balance(acct.account_id, acct.currency)
                if bal.minor >= self._min_sweep_minor:
                    target = self._registry.treasury_core_target(acct.currency)
                    plan.legs.append(
                        SweepLeg(
                            source_account_id=acct.account_id,
                            domain=domain.value,
                            target_account_id=target.account_id,
                            amount_minor=bal.minor,
                            currency=acct.currency,
                        )
                    )
        self._telemetry.emit(
            "sweep.plan_built",
            correlation_id="eod-sweep",
            payload=plan.to_dict(),
        )
        return plan

    def execute(self, plan: Optional[SweepPlan] = None, *, correlation_id: Optional[str] = None) -> Dict[str, dict]:
        plan = plan or self.build_plan()
        results: Dict[str, dict] = {}
        for leg in plan.legs:
            amount = Money(leg.amount_minor, leg.currency)
            inst = self._orchestrator.receive(
                flow_type=FlowType.SWEEP,
                source_id=leg.source_account_id,
                dest_id=leg.target_account_id,
                amount=amount,
                correlation_id=correlation_id,
                rail="INTERNAL_SWEEP",
            )
            self._orchestrator.process(inst.clearing_id)
            results[leg.source_account_id] = self._orchestrator.get(inst.clearing_id).to_dict()
        self._telemetry.emit(
            "sweep.executed",
            correlation_id=correlation_id or "eod-sweep",
            payload={"swept_accounts": list(results.keys()), "total_minor": plan.total_minor},
        )
        return results

    def verify_zba(self) -> Dict[str, int]:
        """Return any non-core operational account still holding a balance (should be empty)."""
        residual: Dict[str, int] = {}
        for domain in _SWEEPABLE:
            for acct in self._registry.accounts_in(domain):
                bal = self._ledger.balance(acct.account_id, acct.currency)
                if bal.minor != 0:
                    residual[acct.account_id] = bal.minor
        return residual
