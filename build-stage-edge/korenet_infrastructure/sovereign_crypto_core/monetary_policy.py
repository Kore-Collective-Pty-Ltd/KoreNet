"""Enhancement #23 — Monetary policy sculpting.

Quorum-gated, bounded expansion / contraction / rebalancing of monetary supply
across named buckets (e.g. ``reserve``, ``circulation``). Total supply is the
sum of bucket balances.

Fail-closed:
* every action requires a distinct-approver quorum;
* a single action may not exceed ``max_single_action_delta``;
* EXPAND/CONTRACT may not push total supply outside ``[min_supply, max_supply]``;
* CONTRACT may not drive a bucket negative;
* REBALANCE conserves total supply exactly (moves between buckets only).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, Optional

from .errors import SovereignCoreError


class MonetaryPolicyError(SovereignCoreError):
    code = "MONETARY_POLICY_ERROR"
    category = "compliance"


class ActionType(str, Enum):
    EXPAND = "EXPAND"
    CONTRACT = "CONTRACT"
    REBALANCE = "REBALANCE"


@dataclass(frozen=True)
class PolicyBounds:
    min_supply: int
    max_supply: int
    max_single_action_delta: int
    quorum_required: int

    def __post_init__(self) -> None:
        if self.min_supply < 0:
            raise MonetaryPolicyError("min_supply must be non-negative")
        if self.max_supply < self.min_supply:
            raise MonetaryPolicyError("max_supply must be >= min_supply")
        if self.max_single_action_delta <= 0:
            raise MonetaryPolicyError("max_single_action_delta must be positive")
        if self.quorum_required < 1:
            raise MonetaryPolicyError("quorum_required must be >= 1")


@dataclass(frozen=True)
class PolicyProposal:
    proposal_id: str
    action: ActionType
    amount: int
    bucket: str
    approvals: FrozenSet[str]
    to_bucket: Optional[str] = None  # required for REBALANCE (source=bucket)

    def __post_init__(self) -> None:
        if not self.proposal_id:
            raise MonetaryPolicyError("proposal_id is required")
        if self.amount <= 0:
            raise MonetaryPolicyError("amount must be positive")
        if not self.bucket:
            raise MonetaryPolicyError("bucket is required")
        if self.action == ActionType.REBALANCE:
            if not self.to_bucket:
                raise MonetaryPolicyError("REBALANCE requires a to_bucket")
            if self.to_bucket == self.bucket:
                raise MonetaryPolicyError("REBALANCE source and target must differ")


@dataclass(frozen=True)
class PolicyReceipt:
    proposal_id: str
    action: ActionType
    total_supply: int
    bucket_balances: Dict[str, int]


class MonetaryPolicyEngine:
    def __init__(
        self, bounds: PolicyBounds, initial_buckets: Optional[Dict[str, int]] = None
    ) -> None:
        self._bounds = bounds
        self._lock = threading.RLock()
        self._buckets: Dict[str, int] = dict(initial_buckets or {})
        for name, bal in self._buckets.items():
            if bal < 0:
                raise MonetaryPolicyError(f"initial bucket '{name}' is negative")
        total = sum(self._buckets.values())
        if not bounds.min_supply <= total <= bounds.max_supply:
            raise MonetaryPolicyError("initial total supply is outside policy bounds")
        self._executed: set[str] = set()

    @property
    def total_supply(self) -> int:
        with self._lock:
            return sum(self._buckets.values())

    def bucket_balance(self, name: str) -> int:
        with self._lock:
            return self._buckets.get(name, 0)

    def execute(self, proposal: PolicyProposal) -> PolicyReceipt:
        with self._lock:
            if proposal.proposal_id in self._executed:
                raise MonetaryPolicyError(
                    f"proposal already executed: {proposal.proposal_id}"
                )
            if len(proposal.approvals) < self._bounds.quorum_required:
                raise MonetaryPolicyError(
                    f"quorum not met: {len(proposal.approvals)} distinct approvals "
                    f"< required {self._bounds.quorum_required}"
                )
            if proposal.amount > self._bounds.max_single_action_delta:
                raise MonetaryPolicyError(
                    f"amount {proposal.amount} exceeds max single action delta "
                    f"{self._bounds.max_single_action_delta}"
                )

            if proposal.action == ActionType.EXPAND:
                self._apply_expand(proposal)
            elif proposal.action == ActionType.CONTRACT:
                self._apply_contract(proposal)
            else:
                self._apply_rebalance(proposal)

            self._executed.add(proposal.proposal_id)
            return PolicyReceipt(
                proposal_id=proposal.proposal_id,
                action=proposal.action,
                total_supply=sum(self._buckets.values()),
                bucket_balances=dict(self._buckets),
            )

    def _apply_expand(self, proposal: PolicyProposal) -> None:
        new_total = sum(self._buckets.values()) + proposal.amount
        if new_total > self._bounds.max_supply:
            raise MonetaryPolicyError(
                f"expansion to {new_total} exceeds max_supply "
                f"{self._bounds.max_supply}"
            )
        self._buckets[proposal.bucket] = (
            self._buckets.get(proposal.bucket, 0) + proposal.amount
        )

    def _apply_contract(self, proposal: PolicyProposal) -> None:
        bal = self._buckets.get(proposal.bucket, 0)
        if proposal.amount > bal:
            raise MonetaryPolicyError(
                f"contraction {proposal.amount} exceeds bucket balance {bal}"
            )
        new_total = sum(self._buckets.values()) - proposal.amount
        if new_total < self._bounds.min_supply:
            raise MonetaryPolicyError(
                f"contraction to {new_total} below min_supply "
                f"{self._bounds.min_supply}"
            )
        self._buckets[proposal.bucket] = bal - proposal.amount

    def _apply_rebalance(self, proposal: PolicyProposal) -> None:
        src_bal = self._buckets.get(proposal.bucket, 0)
        if proposal.amount > src_bal:
            raise MonetaryPolicyError(
                f"rebalance {proposal.amount} exceeds source bucket balance "
                f"{src_bal}"
            )
        assert proposal.to_bucket is not None  # enforced in PolicyProposal
        self._buckets[proposal.bucket] = src_bal - proposal.amount
        self._buckets[proposal.to_bucket] = (
            self._buckets.get(proposal.to_bucket, 0) + proposal.amount
        )
