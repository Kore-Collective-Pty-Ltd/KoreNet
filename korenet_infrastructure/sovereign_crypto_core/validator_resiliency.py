"""Enhancement #43 — multi-region validator resiliency.

Tracks a weighted validator set spread across regions and answers the only
question that matters for a fail-closed system: *do we currently have quorum?*

Quorum requires BOTH:
  * total healthy weight ``>= required_weight``; and
  * healthy validators spanning ``>= min_regions`` distinct regions (so a whole
    region outage cannot silently be masked by piling weight into one region).

Health marks are explicit and sticky. ``assert_quorum`` raises when quorum is
not met — callers gate settlement/finality behind it and therefore fail closed
during a partition or multi-region outage.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple

from .errors import SovereignCoreError


class ValidatorResiliencyError(SovereignCoreError):
    code = "VALIDATOR_RESILIENCY_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class Validator:
    validator_id: str
    region: str
    weight: int

    def __post_init__(self) -> None:
        if not self.validator_id or not self.region:
            raise ValidatorResiliencyError("validator_id and region are required")
        if self.weight <= 0:
            raise ValidatorResiliencyError("weight must be positive")


@dataclass(frozen=True)
class QuorumStatus:
    healthy_weight: int
    total_weight: int
    required_weight: int
    healthy_regions: FrozenSet[str]
    min_regions: int
    has_quorum: bool

    def to_dict(self) -> dict:
        return {
            "healthy_weight": self.healthy_weight,
            "total_weight": self.total_weight,
            "required_weight": self.required_weight,
            "healthy_regions": sorted(self.healthy_regions),
            "min_regions": self.min_regions,
            "has_quorum": self.has_quorum,
        }


class ValidatorSet:
    def __init__(self, required_weight: int, min_regions: int = 1) -> None:
        if required_weight <= 0:
            raise ValidatorResiliencyError("required_weight must be positive")
        if min_regions <= 0:
            raise ValidatorResiliencyError("min_regions must be positive")
        self._lock = threading.RLock()
        self._validators: Dict[str, Validator] = {}
        self._down: set[str] = set()
        self._required_weight = required_weight
        self._min_regions = min_regions

    def register(self, validator: Validator) -> None:
        with self._lock:
            if validator.validator_id in self._validators:
                raise ValidatorResiliencyError(
                    f"duplicate validator '{validator.validator_id}'"
                )
            self._validators[validator.validator_id] = validator

    def mark_down(self, validator_id: str) -> None:
        self._require(validator_id)
        with self._lock:
            self._down.add(validator_id)

    def mark_up(self, validator_id: str) -> None:
        self._require(validator_id)
        with self._lock:
            self._down.discard(validator_id)

    def _require(self, validator_id: str) -> None:
        with self._lock:
            if validator_id not in self._validators:
                raise ValidatorResiliencyError(
                    f"unknown validator '{validator_id}'"
                )

    def status(self) -> QuorumStatus:
        with self._lock:
            total = sum(v.weight for v in self._validators.values())
            healthy = [
                v
                for v in self._validators.values()
                if v.validator_id not in self._down
            ]
            healthy_weight = sum(v.weight for v in healthy)
            regions = frozenset(v.region for v in healthy)
            has_quorum = (
                healthy_weight >= self._required_weight
                and len(regions) >= self._min_regions
            )
            return QuorumStatus(
                healthy_weight=healthy_weight,
                total_weight=total,
                required_weight=self._required_weight,
                healthy_regions=regions,
                min_regions=self._min_regions,
                has_quorum=has_quorum,
            )

    def has_quorum(self) -> bool:
        return self.status().has_quorum

    def assert_quorum(self) -> QuorumStatus:
        st = self.status()
        if not st.has_quorum:
            raise ValidatorResiliencyError(
                f"quorum unavailable: weight {st.healthy_weight}/"
                f"{st.required_weight}, regions {len(st.healthy_regions)}/"
                f"{st.min_regions}"
            )
        return st

    def healthy_by_region(self) -> Tuple[Tuple[str, int], ...]:
        with self._lock:
            by_region: Dict[str, int] = {}
            for v in self._validators.values():
                if v.validator_id not in self._down:
                    by_region[v.region] = by_region.get(v.region, 0) + v.weight
            return tuple(sorted(by_region.items()))
