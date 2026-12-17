"""Enhancement #14 — sequencer / relay failover.

Maintains an ordered set of sequencers (or relays / RPC endpoints) per chain and
selects the highest-priority *healthy* one. Health marks are explicit and sticky
until cleared, so a flapping upstream does not silently route traffic back to a
degraded sequencer without an operator (or health check) clearing the mark.

Fail-closed:
  * no sequencer registered for the chain → raises;
  * every sequencer for the chain is marked down → raises (never silently
    falls back to an unknown / unregistered endpoint).

Pure-stdlib, deterministic priority + tie-break.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .errors import SovereignCoreError


class SequencerFailoverError(SovereignCoreError):
    code = "SEQUENCER_FAILOVER_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class Sequencer:
    sequencer_id: str
    chain_id: str
    priority: int  # higher = preferred
    endpoint: str

    def __post_init__(self) -> None:
        if not self.sequencer_id or not self.chain_id or not self.endpoint:
            raise SequencerFailoverError(
                "sequencer_id, chain_id and endpoint are required"
            )


class SequencerFailover:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sequencers: Dict[str, Dict[str, Sequencer]] = {}
        self._down: set[Tuple[str, str]] = set()

    def register(self, sequencer: Sequencer) -> None:
        with self._lock:
            per_chain = self._sequencers.setdefault(sequencer.chain_id, {})
            if sequencer.sequencer_id in per_chain:
                raise SequencerFailoverError(
                    f"duplicate sequencer "
                    f"{sequencer.chain_id}/{sequencer.sequencer_id}"
                )
            per_chain[sequencer.sequencer_id] = sequencer

    def mark_down(self, chain_id: str, sequencer_id: str) -> None:
        self._require(chain_id, sequencer_id)
        with self._lock:
            self._down.add((chain_id, sequencer_id))

    def mark_up(self, chain_id: str, sequencer_id: str) -> None:
        self._require(chain_id, sequencer_id)
        with self._lock:
            self._down.discard((chain_id, sequencer_id))

    def is_healthy(self, chain_id: str, sequencer_id: str) -> bool:
        self._require(chain_id, sequencer_id)
        with self._lock:
            return (chain_id, sequencer_id) not in self._down

    def select(self, chain_id: str) -> Sequencer:
        with self._lock:
            per_chain = self._sequencers.get(chain_id)
            if not per_chain:
                raise SequencerFailoverError(
                    f"no sequencer registered for chain '{chain_id}'"
                )
            healthy = [
                s
                for s in per_chain.values()
                if (chain_id, s.sequencer_id) not in self._down
            ]
            if not healthy:
                raise SequencerFailoverError(
                    f"all sequencers for chain '{chain_id}' are down"
                )
            return self._best(healthy)

    def _require(self, chain_id: str, sequencer_id: str) -> None:
        with self._lock:
            per_chain = self._sequencers.get(chain_id)
            if not per_chain or sequencer_id not in per_chain:
                raise SequencerFailoverError(
                    f"no sequencer {chain_id}/{sequencer_id} registered"
                )

    @staticmethod
    def _best(sequencers: List[Sequencer]) -> Sequencer:
        # Highest priority; deterministic tie-break by sequencer_id.
        return sorted(sequencers, key=lambda s: (-s.priority, s.sequencer_id))[0]
