"""Enhancements #19 / #23 / #24 — Treasury Policy Rules Engine.

Encodes the treasury operating doctrine as explicit, testable rules:

  * #19 Treasury Policy Rules Engine — the domain-separation matrix + funding
        boundaries + concentration limits live here as data, not scattered ifs.
  * #23 Treasury Purity Control — operational transaction noise may never hit
        Treasury Core directly; only PREFUND (out) and SWEEP (in) are allowed,
        and both must traverse Clearing.
  * #24 Payroll Ring-Fence — payroll flows are technically isolated: a payroll
        movement may only involve the Payroll domain (+ Clearing + External) and
        can never reference Switch, Settlement or Corporate-Ops accounts.

Every rule failure raises a typed, fail-closed exception carrying an error
category for Service Bus routing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Set, Tuple

from .domains import AccountDomain, DomainRegistry, FlowType
from .errors import (
    PayrollRingFenceViolation,
    PurityViolation,
    TreasuryPolicyViolation,
)
from .money import Money


# Allowed (source_domain, dest_domain) pairs per flow type. Because *every* flow
# is decomposed into two legs through Clearing, the matrix is expressed on the
# clearing-facing leg (the raw source and the raw destination of the business
# instruction). External is the counterparty side.
_MATRIX: Dict[FlowType, Set[Tuple[AccountDomain, AccountDomain]]] = {
    FlowType.INBOUND: {
        (AccountDomain.EXTERNAL, AccountDomain.SWITCH_INFLOW),
    },
    FlowType.OUTBOUND: {
        (AccountDomain.SETTLEMENT_OUT, AccountDomain.EXTERNAL),
        (AccountDomain.CORPORATE_OPS, AccountDomain.EXTERNAL),
    },
    FlowType.PAYROLL: {
        (AccountDomain.PAYROLL, AccountDomain.EXTERNAL),
    },
    FlowType.PREFUND: {
        (AccountDomain.TREASURY_CORE, AccountDomain.SWITCH_INFLOW),
        (AccountDomain.TREASURY_CORE, AccountDomain.SETTLEMENT_OUT),
        (AccountDomain.TREASURY_CORE, AccountDomain.PAYROLL),
        (AccountDomain.TREASURY_CORE, AccountDomain.CORPORATE_OPS),
    },
    FlowType.SWEEP: {
        (AccountDomain.SWITCH_INFLOW, AccountDomain.TREASURY_CORE),
        (AccountDomain.SETTLEMENT_OUT, AccountDomain.TREASURY_CORE),
        (AccountDomain.CORPORATE_OPS, AccountDomain.TREASURY_CORE),
        (AccountDomain.PAYROLL, AccountDomain.TREASURY_CORE),
    },
}


@dataclass
class TreasuryPolicy:
    """Tunable policy parameters (feature-flag friendly)."""

    enforce_purity: bool = True
    enforce_payroll_ringfence: bool = True
    enforce_domain_matrix: bool = True
    # Per-domain idle concentration ceiling in minor units (None = unlimited).
    # Non-core operational domains should sweep, so a positive ceiling flags
    # balances that ought to have been concentrated to Treasury Core.
    concentration_ceilings: Dict[AccountDomain, Optional[int]] = field(
        default_factory=lambda: {
            AccountDomain.SWITCH_INFLOW: None,
            AccountDomain.SETTLEMENT_OUT: None,
            AccountDomain.CORPORATE_OPS: None,
            AccountDomain.PAYROLL: None,
        }
    )

    def to_dict(self) -> dict:
        return {
            "enforce_purity": self.enforce_purity,
            "enforce_payroll_ringfence": self.enforce_payroll_ringfence,
            "enforce_domain_matrix": self.enforce_domain_matrix,
            "concentration_ceilings": {
                d.value: v for d, v in self.concentration_ceilings.items()
            },
        }


class TreasuryPolicyEngine:
    def __init__(self, registry: DomainRegistry, policy: Optional[TreasuryPolicy] = None) -> None:
        self._registry = registry
        self.policy = policy or TreasuryPolicy()

    # ── #23 purity ──────────────────────────────────────────────────────
    def assert_purity(self, flow: FlowType, source_id: str, dest_id: str) -> None:
        """Block operational transaction noise from hitting Treasury Core directly."""
        if not self.policy.enforce_purity:
            return
        src = self._registry.domain_of(source_id) if self._registry.try_get(source_id) else AccountDomain.EXTERNAL
        dst = self._registry.domain_of(dest_id) if self._registry.try_get(dest_id) else AccountDomain.EXTERNAL
        touches_core = AccountDomain.TREASURY_CORE in (src, dst)
        if not touches_core:
            return
        # Treasury Core is only permitted to participate in funding / concentration.
        if flow not in (FlowType.PREFUND, FlowType.SWEEP):
            raise PurityViolation(
                f"Treasury Core may not participate in {flow.value} flows "
                f"({src.value} -> {dst.value}); only PREFUND/SWEEP via Clearing"
            )

    # ── #24 payroll ring-fence ──────────────────────────────────────────
    def assert_payroll_ringfence(self, flow: FlowType, source_id: str, dest_id: str) -> None:
        if not self.policy.enforce_payroll_ringfence:
            return
        src_acct = self._registry.try_get(source_id)
        dst_acct = self._registry.try_get(dest_id)
        src = src_acct.domain if src_acct else AccountDomain.EXTERNAL
        dst = dst_acct.domain if dst_acct else AccountDomain.EXTERNAL
        involves_payroll_domain = AccountDomain.PAYROLL in (src, dst)
        forbidden = {
            AccountDomain.SWITCH_INFLOW,
            AccountDomain.SETTLEMENT_OUT,
            AccountDomain.CORPORATE_OPS,
        }

        if flow is FlowType.PAYROLL:
            # A payroll flow must involve the Payroll domain and nothing from the
            # forbidden operational set.
            if not involves_payroll_domain:
                raise PayrollRingFenceViolation(
                    "PAYROLL flow must originate from a PAYROLL-domain account"
                )
            if src in forbidden or dst in forbidden:
                raise PayrollRingFenceViolation(
                    f"PAYROLL flow may not touch {forbidden & {src, dst}}"
                )
        else:
            # Non-payroll flows may never touch a Payroll account, except the
            # explicit PREFUND(core->payroll) and SWEEP(payroll->core) legs.
            if involves_payroll_domain and flow not in (FlowType.PREFUND, FlowType.SWEEP):
                raise PayrollRingFenceViolation(
                    f"{flow.value} flow may not touch the ring-fenced PAYROLL domain"
                )

    # ── #19 domain-separation matrix ────────────────────────────────────
    def assert_domain_matrix(self, flow: FlowType, source_id: str, dest_id: str) -> None:
        if not self.policy.enforce_domain_matrix:
            return
        src_acct = self._registry.try_get(source_id)
        dst_acct = self._registry.try_get(dest_id)
        src = src_acct.domain if src_acct else AccountDomain.EXTERNAL
        dst = dst_acct.domain if dst_acct else AccountDomain.EXTERNAL
        allowed = _MATRIX.get(flow, set())
        if (src, dst) not in allowed:
            raise TreasuryPolicyViolation(
                f"{flow.value} does not permit {src.value} -> {dst.value}; "
                f"allowed: {sorted((a.value, b.value) for a, b in allowed)}"
            )

    # ── combined gate used by the orchestrator ──────────────────────────
    def validate_flow(self, flow: FlowType, source_id: str, dest_id: str) -> None:
        # Ring-fence and purity first (compliance), then the topology matrix.
        self.assert_payroll_ringfence(flow, source_id, dest_id)
        self.assert_purity(flow, source_id, dest_id)
        self.assert_domain_matrix(flow, source_id, dest_id)

    # ── concentration limits (feeds sweep + KPI dashboards) ─────────────
    def concentration_breaches(self, balances: Dict[str, Money]) -> Dict[str, dict]:
        """Return {account_id: {...}} for accounts over their domain ceiling."""
        breaches: Dict[str, dict] = {}
        for account_id, bal in balances.items():
            acct = self._registry.try_get(account_id)
            if acct is None:
                continue
            ceiling = self.policy.concentration_ceilings.get(acct.domain)
            if ceiling is not None and bal.minor > ceiling:
                breaches[account_id] = {
                    "domain": acct.domain.value,
                    "balance_minor": bal.minor,
                    "ceiling_minor": ceiling,
                    "excess_minor": bal.minor - ceiling,
                    "currency": bal.currency,
                }
        return breaches
