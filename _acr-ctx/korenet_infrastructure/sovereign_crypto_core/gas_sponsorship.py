"""Enhancement #4 — Gas abstraction / sponsorship.

A paymaster-style sponsor that covers operation (gas) costs on behalf of
accounts, bounded by a per-account budget, a global budget, an optional account
allowlist, and a per-operation cap. Amounts are integer minor units.

Fail-closed:
* an account outside the allowlist (when set) is refused;
* a single op above the per-op cap is refused;
* an op that would exceed the per-account or global budget is refused and NOT
  charged.
All accepted sponsorships deduct from both the account and global budgets
atomically.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, FrozenSet, Optional

from .errors import SovereignCoreError


class GasSponsorError(SovereignCoreError):
    code = "GAS_SPONSOR_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class SponsorPolicy:
    sponsor_id: str
    global_budget_minor: int
    per_account_budget_minor: int
    max_single_op_minor: int
    allowlisted_accounts: Optional[FrozenSet[str]] = None

    def __post_init__(self) -> None:
        if not self.sponsor_id:
            raise GasSponsorError("sponsor_id is required")
        if self.global_budget_minor <= 0:
            raise GasSponsorError("global_budget_minor must be positive")
        if self.per_account_budget_minor <= 0:
            raise GasSponsorError("per_account_budget_minor must be positive")
        if self.max_single_op_minor <= 0:
            raise GasSponsorError("max_single_op_minor must be positive")
        if self.allowlisted_accounts is not None and not self.allowlisted_accounts:
            raise GasSponsorError("allowlisted_accounts must be non-empty when set")


@dataclass(frozen=True)
class SponsorshipResult:
    sponsor_id: str
    account_id: str
    sponsored: bool
    charged_minor: int
    remaining_global_minor: int
    remaining_account_minor: int
    reason: str


class GasSponsor:
    def __init__(self, policy: SponsorPolicy) -> None:
        self._policy = policy
        self._lock = threading.RLock()
        self._global_spent = 0
        self._account_spent: Dict[str, int] = {}

    def remaining_global(self) -> int:
        with self._lock:
            return self._policy.global_budget_minor - self._global_spent

    def remaining_for_account(self, account_id: str) -> int:
        with self._lock:
            return self._policy.per_account_budget_minor - self._account_spent.get(
                account_id, 0
            )

    def sponsor(self, account_id: str, gas_cost_minor: int) -> SponsorshipResult:
        with self._lock:
            rem_global = self._policy.global_budget_minor - self._global_spent
            rem_account = self._policy.per_account_budget_minor - (
                self._account_spent.get(account_id, 0)
            )

            def deny(reason: str) -> SponsorshipResult:
                return SponsorshipResult(
                    sponsor_id=self._policy.sponsor_id,
                    account_id=account_id,
                    sponsored=False,
                    charged_minor=0,
                    remaining_global_minor=rem_global,
                    remaining_account_minor=rem_account,
                    reason=reason,
                )

            if not account_id:
                return deny("account_id is required")
            if gas_cost_minor <= 0:
                return deny("gas_cost_minor must be positive")
            if (
                self._policy.allowlisted_accounts is not None
                and account_id not in self._policy.allowlisted_accounts
            ):
                return deny("account not sponsored (allowlist)")
            if gas_cost_minor > self._policy.max_single_op_minor:
                return deny("gas cost exceeds per-operation cap")
            if gas_cost_minor > rem_account:
                return deny("per-account budget exhausted")
            if gas_cost_minor > rem_global:
                return deny("global budget exhausted")

            # Commit deduction atomically.
            self._global_spent += gas_cost_minor
            self._account_spent[account_id] = (
                self._account_spent.get(account_id, 0) + gas_cost_minor
            )
            return SponsorshipResult(
                sponsor_id=self._policy.sponsor_id,
                account_id=account_id,
                sponsored=True,
                charged_minor=gas_cost_minor,
                remaining_global_minor=self._policy.global_budget_minor
                - self._global_spent,
                remaining_account_minor=self._policy.per_account_budget_minor
                - self._account_spent[account_id],
                reason="sponsored",
            )
