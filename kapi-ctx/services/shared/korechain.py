"""KoreChain — the GENESIS-07 rooted, hash-chained ledger for KoreNet.

Doctrine:
    CHAIN_ENGINE=KoreChain, CHAIN_ROOT=GENESIS-07, TRACE_REQUIRED,
    NO_CHAIN_LINK_NO_VALID_STATE, plus field-level KoreID enforcement
    (ENFORCE_KOREID) and hash chaining + parent linkage.

Every block commits to:
  * its own ``kore_id`` (which must be a valid KoreID — ENFORCE_KOREID),
  * a ``payload_hash`` (sha256 over the canonical payload),
  * the previous block's ``block_hash`` as ``parent_hash`` (hash chaining), and
  * a ``block_hash`` = sha256(index . parent_hash . kore_id . payload_hash . ts).

Block 0 is the genesis block; its ``parent_hash`` is the chain root ``GENESIS-07``.
``validate_chain`` recomputes every hash and verifies the parent linkage so any
tamper — to a payload, a kore_id, an ordering, or a link — is detected
(NO_CHAIN_LINK_NO_VALID_STATE, fail-closed).

Pure standard library, offline-testable. The clock is injectable.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from typing import Any, Callable, List, Optional, Sequence

import koreid
from koreid import GENESIS_ROOT

__all__ = ["GENESIS_PARENT", "KoreChainError", "Block", "KoreChain"]

# The chain root every lineage links back to (CHAIN_ROOT = GENESIS-07).
GENESIS_PARENT = GENESIS_ROOT

Clock = Callable[[], datetime]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KoreChainError(Exception):
    """Raised on an invalid append or a broken chain (fail-closed)."""


@dataclass(frozen=True)
class Block:
    index: int
    kore_id: str
    parent_hash: str
    payload_hash: str
    timestamp: str
    block_hash: str


def _sha(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def _payload_hash(payload: Any) -> str:
    return hashlib.sha256(koreid.canonical_payload(payload)).hexdigest()


def _block_hash(
    index: int, parent_hash: str, kore_id: str, payload_hash: str, timestamp: str
) -> str:
    return _sha(str(index), parent_hash, kore_id, payload_hash, timestamp)


class KoreChain:
    """An append-only, hash-chained ledger rooted at GENESIS-07."""

    def __init__(
        self,
        *,
        clock: Clock = _utcnow,
        genesis_kore_id: Optional[str] = None,
        path: Optional[str] = None,
    ) -> None:
        self._clock = clock
        self._path = path
        # Durable path: load an existing chain from disk and validate it, failing
        # closed on any tamper (NO_CHAIN_LINK_NO_VALID_STATE). Survives restarts.
        if path and os.path.exists(path) and os.path.getsize(path) > 0:
            loaded = self._load(path)
            if not self.validate_chain(loaded):
                raise KoreChainError(
                    f"persisted chain at {path!r} failed validation (tamper detected)"
                )
            self._blocks: List[Block] = loaded
            return
        gk = genesis_kore_id or koreid.mint(
            "BLK",
            "CHAIN",
            {"genesis": GENESIS_PARENT},
            parent=GENESIS_PARENT,
            when=clock(),
        )
        if not koreid.is_valid(gk):
            raise KoreChainError(f"invalid genesis KoreID: {gk!r}")
        ts = clock().astimezone(timezone.utc).isoformat()
        ph = _payload_hash({"genesis": GENESIS_PARENT})
        genesis = Block(
            index=0,
            kore_id=gk,
            parent_hash=GENESIS_PARENT,
            payload_hash=ph,
            timestamp=ts,
            block_hash=_block_hash(0, GENESIS_PARENT, gk, ph, ts),
        )
        self._blocks = [genesis]
        if path:
            self._persist(genesis)

    @staticmethod
    def _load(path: str) -> List[Block]:
        blocks: List[Block] = []
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                blocks.append(
                    Block(
                        index=int(d["index"]),
                        kore_id=d["kore_id"],
                        parent_hash=d["parent_hash"],
                        payload_hash=d["payload_hash"],
                        timestamp=d["timestamp"],
                        block_hash=d["block_hash"],
                    )
                )
        return blocks

    def _persist(self, block: Block) -> None:
        if not self._path:
            return
        parent = os.path.dirname(self._path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self._path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(block)) + "\n")

    def append(self, kore_id: str, payload: Any) -> Block:
        """Append a KoreID-committed, parent-linked block. ENFORCE_KOREID."""
        if not koreid.is_valid(kore_id):
            raise KoreChainError(
                f"invalid KoreID for block: {kore_id!r} (ENFORCE_KOREID)"
            )
        parent = self._blocks[-1].block_hash
        index = len(self._blocks)
        ph = _payload_hash(payload)
        ts = self._clock().astimezone(timezone.utc).isoformat()
        block = Block(
            index=index,
            kore_id=kore_id,
            parent_hash=parent,
            payload_hash=ph,
            timestamp=ts,
            block_hash=_block_hash(index, parent, kore_id, ph, ts),
        )
        self._blocks.append(block)
        self._persist(block)
        return block

    def head(self) -> Block:
        return self._blocks[-1]

    def blocks(self) -> List[Block]:
        return list(self._blocks)

    def __len__(self) -> int:
        return len(self._blocks)

    def verify_entry(self, index: int, payload: Any) -> bool:
        """True iff the block at ``index`` commits to exactly ``payload``."""
        if not 0 <= index < len(self._blocks):
            return False
        return self._blocks[index].payload_hash == _payload_hash(payload)

    def validate(self) -> bool:
        return self.validate_chain(self._blocks)

    @staticmethod
    def validate_chain(blocks: Sequence[Block]) -> bool:
        """Recompute hashes + verify parent linkage. NO_CHAIN_LINK_NO_VALID_STATE."""
        if not blocks:
            return False
        for i, b in enumerate(blocks):
            if b.index != i:
                return False
            expected_parent = GENESIS_PARENT if i == 0 else blocks[i - 1].block_hash
            if b.parent_hash != expected_parent:  # hash chaining / parent linkage
                return False
            if not koreid.is_valid(b.kore_id):  # field-level KoreID
                return False
            if (
                _block_hash(
                    b.index, b.parent_hash, b.kore_id, b.payload_hash, b.timestamp
                )
                != b.block_hash
            ):
                return False
        return True
