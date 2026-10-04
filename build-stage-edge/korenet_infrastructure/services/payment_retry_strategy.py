"""
Payment Retry Strategy - Round 15 Feature 3.
Configurable retry strategies with backoff and rail failover.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class RetryStrategy(Enum):
    FIXED = "FIXED"
    EXPONENTIAL = "EXPONENTIAL"
    LINEAR = "LINEAR"

class RetryOutcome(Enum):
    SUCCESS = "SUCCESS"
    RETRY = "RETRY"
    EXHAUSTED = "EXHAUSTED"
    RAIL_FAILOVER = "RAIL_FAILOVER"

@dataclass
class RetryPolicy:
    policy_id: str = field(default_factory=lambda: f"RTP-{uuid.uuid4().hex[:10]}")
    name: str = ""
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL
    max_retries: int = 3
    base_delay_seconds: int = 5
    max_delay_seconds: int = 300
    failover_rails: List[str] = field(default_factory=list)
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"policy_id": self.policy_id, "name": self.name, "strategy": self.strategy.value, "max_retries": self.max_retries, "base_delay_seconds": self.base_delay_seconds, "max_delay_seconds": self.max_delay_seconds, "failover_rails": self.failover_rails, "enabled": self.enabled, "created_at": self.created_at}

@dataclass
class RetryAttempt:
    attempt_id: str = field(default_factory=lambda: f"RTA-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    policy_id: str = ""
    attempt_number: int = 0
    rail_used: str = ""
    outcome: RetryOutcome = RetryOutcome.RETRY
    delay_seconds: int = 0
    error_message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"attempt_id": self.attempt_id, "kore_id": self.kore_id, "attempt_number": self.attempt_number, "rail_used": self.rail_used, "outcome": self.outcome.value, "delay_seconds": self.delay_seconds, "created_at": self.created_at}

class PaymentRetryStrategyManager:
    """Configurable retry strategies with rail failover."""
    def __init__(self) -> None:
        self._policies: Dict[str, RetryPolicy] = {}
        self._attempts: List[RetryAttempt] = []
        self._payment_attempts: Dict[str, int] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_policy(self, name: str, strategy: str = "EXPONENTIAL", max_retries: int = 3, base_delay_seconds: int = 5, failover_rails: Optional[List[str]] = None) -> RetryPolicy:
        policy = RetryPolicy(name=name, strategy=RetryStrategy(strategy), max_retries=max_retries, base_delay_seconds=base_delay_seconds, failover_rails=failover_rails or [])
        self._policies[policy.policy_id] = policy
        return policy

    def _calc_delay(self, policy: RetryPolicy, attempt: int) -> int:
        if policy.strategy == RetryStrategy.FIXED:
            return policy.base_delay_seconds
        elif policy.strategy == RetryStrategy.LINEAR:
            return min(policy.base_delay_seconds * attempt, policy.max_delay_seconds)
        else:
            return min(policy.base_delay_seconds * (2 ** (attempt - 1)), policy.max_delay_seconds)

    def attempt_retry(self, kore_id: str, policy_id: str, rail: str = "", error_message: str = "") -> RetryAttempt:
        if policy_id not in self._policies: raise ValueError(f"Policy {policy_id} not found")
        policy = self._policies[policy_id]
        attempt_num = self._payment_attempts.get(kore_id, 0) + 1
        self._payment_attempts[kore_id] = attempt_num
        if attempt_num > policy.max_retries:
            if policy.failover_rails:
                rail_idx = (attempt_num - policy.max_retries - 1) % len(policy.failover_rails)
                attempt = RetryAttempt(kore_id=kore_id, policy_id=policy_id, attempt_number=attempt_num, rail_used=policy.failover_rails[rail_idx], outcome=RetryOutcome.RAIL_FAILOVER, delay_seconds=self._calc_delay(policy, attempt_num))
            else:
                attempt = RetryAttempt(kore_id=kore_id, policy_id=policy_id, attempt_number=attempt_num, rail_used=rail, outcome=RetryOutcome.EXHAUSTED, error_message=error_message)
        else:
            delay = self._calc_delay(policy, attempt_num)
            attempt = RetryAttempt(kore_id=kore_id, policy_id=policy_id, attempt_number=attempt_num, rail_used=rail, outcome=RetryOutcome.RETRY, delay_seconds=delay, error_message=error_message)
        self._attempts.append(attempt)
        return attempt

    def mark_success(self, kore_id: str, policy_id: str) -> RetryAttempt:
        attempt = RetryAttempt(kore_id=kore_id, policy_id=policy_id, attempt_number=self._payment_attempts.get(kore_id, 0), outcome=RetryOutcome.SUCCESS)
        self._attempts.append(attempt)
        return attempt

    def list_attempts(self, kore_id: Optional[str] = None, limit: int = 100) -> List[RetryAttempt]:
        attempts = self._attempts
        if kore_id: attempts = [a for a in attempts if a.kore_id == kore_id]
        return attempts[-limit:]

    def list_policies(self) -> List[RetryPolicy]:
        return list(self._policies.values())

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_policies": len(self._policies), "total_attempts": len(self._attempts), "successes": sum(1 for a in self._attempts if a.outcome == RetryOutcome.SUCCESS), "exhausted": sum(1 for a in self._attempts if a.outcome == RetryOutcome.EXHAUSTED), "rail_failovers": sum(1 for a in self._attempts if a.outcome == RetryOutcome.RAIL_FAILOVER), "initialized_at": self._initialized_at}
