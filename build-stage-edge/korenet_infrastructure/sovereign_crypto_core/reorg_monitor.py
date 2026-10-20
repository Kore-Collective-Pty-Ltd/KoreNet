"""Enhancement #40 — Reorg / rollback-safe chain monitor.

Tracks the canonical chain per rail, detects forks/reorganizations, computes
reorg depth, and gates finality so that a transaction is only considered
rollback-safe once it is buried deeper than the configured maximum reorg depth
AND still sits on the canonical chain.

Fail-closed: a transaction whose block is no longer on the canonical chain, or
that is not yet buried beyond ``max_reorg_depth``, is never reported safe.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .errors import SovereignCoreError


class ReorgError(SovereignCoreError):
    code = "REORG_MONITOR_ERROR"
    category = "settlement"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class BlockRef:
    height: int
    block_hash: str
    parent_hash: str

    def __post_init__(self) -> None:
        if self.height < 0:
            raise ReorgError("block height must be non-negative")
        if not self.block_hash:
            raise ReorgError("block_hash is required")


@dataclass(frozen=True)
class ReorgEvent:
    rail: str
    fork_height: int
    depth: int
    dropped_hashes: List[str]
    detected_at: str


class ReorgMonitor:
    def __init__(self, rail: str, *, max_reorg_depth: int) -> None:
        if max_reorg_depth < 1:
            raise ReorgError("max_reorg_depth must be >= 1")
        self._rail = rail
        self._max_reorg_depth = max_reorg_depth
        self._lock = threading.RLock()
        self._chain: Dict[int, BlockRef] = {}
        self._head_height = -1

    @property
    def head_height(self) -> int:
        with self._lock:
            return self._head_height

    def observe(self, block: BlockRef) -> Optional[ReorgEvent]:
        """Record a block; return a ReorgEvent if it replaces canonical history."""
        with self._lock:
            existing = self._chain.get(block.height)
            if self._chain:
                parent = self._chain.get(block.height - 1)
                if parent is not None:
                    if block.parent_hash != parent.block_hash:
                        raise ReorgError("block parent does not match canonical history")
                elif existing is None or block.parent_hash != existing.parent_hash:
                    raise ReorgError("block is disconnected from observed history")
                if existing is not None and existing.block_hash == block.block_hash:
                    if block.parent_hash != existing.parent_hash:
                        raise ReorgError("observed block has conflicting parent")
                    return None
            event: Optional[ReorgEvent] = None
            if existing is not None and existing.block_hash != block.block_hash:
                # Fork at this height — drop everything at/above it.
                dropped = [
                    self._chain[h].block_hash
                    for h in sorted(self._chain)
                    if h >= block.height
                ]
                depth = self._head_height - block.height + 1
                for h in [h for h in list(self._chain) if h >= block.height]:
                    del self._chain[h]
                event = ReorgEvent(
                    rail=self._rail,
                    fork_height=block.height,
                    depth=max(depth, 1),
                    dropped_hashes=dropped,
                    detected_at=_utcnow(),
                )
            self._chain[block.height] = block
            self._head_height = max(self._chain)
            return event

    def is_canonical(self, block_hash: str, height: int) -> bool:
        with self._lock:
            ref = self._chain.get(height)
            return ref is not None and ref.block_hash == block_hash

    def confirmations(self, height: int) -> int:
        with self._lock:
            if height not in self._chain:
                return 0
            return self._head_height - height + 1

    def is_rollback_safe(self, block_hash: str, height: int) -> bool:
        """True only if the block is canonical and buried beyond max reorg depth."""
        with self._lock:
            if not self.is_canonical(block_hash, height):
                return False
            return self.confirmations(height) > self._max_reorg_depth
