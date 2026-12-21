"""Enhancement #6 — Parallel execution planner for settlement workloads.

Given a set of settlement segments that each declare the resources they read
and write, this planner partitions them into ordered batches that may run
concurrently without conflicting, using deterministic conflict detection and a
deterministic lock-acquisition order (to avoid deadlock).

Conflict rule (fail-closed / conservative):
  Two segments conflict if their write-sets intersect, or if one's write-set
  intersects the other's read-set (write-read / read-write hazard). Read-read is
  never a conflict.

Segments within a batch are conflict-free by construction, so a batch may be
executed in parallel; a failure inside a batch only requires compensating the
segments already applied in that batch (rollback safety), never a cross-batch
unwind, because batch N+1 is only started after batch N is durably applied.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import FrozenSet, List

from .errors import SovereignCoreError


class SettlementPlanError(SovereignCoreError):
    code = "SETTLEMENT_PLAN_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class SettlementSegment:
    """A unit of settlement work and the resources it touches."""

    segment_id: str
    reads: FrozenSet[str] = field(default_factory=frozenset)
    writes: FrozenSet[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not self.segment_id:
            raise SettlementPlanError("segment_id is required")
        if not self.reads and not self.writes:
            raise SettlementPlanError(
                f"segment '{self.segment_id}' declares no resources; "
                f"refusing (fail-closed) — a no-op segment hides real hazards"
            )

    def conflicts_with(self, other: "SettlementSegment") -> bool:
        if self.writes & other.writes:
            return True
        if self.writes & other.reads:
            return True
        if self.reads & other.writes:
            return True
        return False

    def lock_order(self) -> List[str]:
        """Deterministic (sorted) resource lock order to prevent deadlock."""
        return sorted(self.reads | self.writes)


class ParallelSettlementPlanner:
    """Partitions segments into deterministic conflict-free parallel batches."""

    def plan(self, segments: List[SettlementSegment]) -> List[List[SettlementSegment]]:
        ids = [s.segment_id for s in segments]
        if len(ids) != len(set(ids)):
            raise SettlementPlanError("duplicate segment_id in plan input")

        # Deterministic input ordering so the plan is reproducible.
        ordered = sorted(segments, key=lambda s: s.segment_id)
        batches: List[List[SettlementSegment]] = []
        for seg in ordered:
            placed = False
            for batch in batches:
                if all(not seg.conflicts_with(existing) for existing in batch):
                    batch.append(seg)
                    placed = True
                    break
            if not placed:
                batches.append([seg])
        return batches

    def detect_conflicts(self, segments: List[SettlementSegment]) -> List[tuple]:
        """Return all conflicting (id_a, id_b) pairs — useful for diagnostics."""
        ordered = sorted(segments, key=lambda s: s.segment_id)
        pairs: List[tuple] = []
        for i in range(len(ordered)):
            for j in range(i + 1, len(ordered)):
                if ordered[i].conflicts_with(ordered[j]):
                    pairs.append((ordered[i].segment_id, ordered[j].segment_id))
        return pairs

    def max_parallelism(self, segments: List[SettlementSegment]) -> int:
        plan = self.plan(segments)
        return max((len(b) for b in plan), default=0)
