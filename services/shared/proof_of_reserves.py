"""Merkle proof-of-reserves & anchoring for KoreNet (E075 / E076).

A binary Merkle tree over KoreID-anchored leaves, plus two attestations:

  * ``MerkleTree`` (E075) -- deterministic SHA-256 Merkle tree with inclusion
    proofs. A single root can be periodically anchored to an external chain; a
    verifier confirms a leaf is committed to the root without seeing other leaves.
  * ``ProofOfReserves`` (E076) -- proves that a set of per-holder balances sums to
    a claimed total reserve AND that each holder is committed to the published
    root, so a holder can verify their balance is in the reserve set without
    revealing the whole book (privacy-preserving solvency proof).

Odd levels duplicate the last node (Bitcoin-style) for a canonical, deterministic
tree. Pure standard library, exact ``Decimal`` maths, fail-closed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "MerkleError",
    "MerkleTree",
    "ProofOfReserves",
]


class MerkleError(Exception):
    """Raised on any Merkle / proof-of-reserves rule violation. Fail-closed."""


def _h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _leaf_hash(value: Any) -> str:
    # Domain-separated leaf hash (0x00 prefix) to prevent second-preimage attacks.
    canon = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")
    return _h(b"\x00" + canon)


def _node_hash(left: str, right: str) -> str:
    # Domain-separated internal node hash (0x01 prefix).
    return _h(b"\x01" + bytes.fromhex(left) + bytes.fromhex(right))


class MerkleTree:
    """A deterministic binary Merkle tree with inclusion proofs (E075)."""

    def __init__(self, leaves: Sequence[Any]) -> None:
        if not leaves:
            raise MerkleError("a Merkle tree requires at least one leaf")
        self._leaf_hashes = [_leaf_hash(v) for v in leaves]
        self._levels: List[List[str]] = self._build(self._leaf_hashes)

    @staticmethod
    def _build(leaf_hashes: Sequence[str]) -> List[List[str]]:
        levels: List[List[str]] = [list(leaf_hashes)]
        current = list(leaf_hashes)
        while len(current) > 1:
            if len(current) % 2 == 1:
                current = current + [current[-1]]  # duplicate last (Bitcoin-style)
            nxt = [
                _node_hash(current[i], current[i + 1])
                for i in range(0, len(current), 2)
            ]
            levels.append(nxt)
            current = nxt
        return levels

    @property
    def root(self) -> str:
        return self._levels[-1][0]

    def __len__(self) -> int:
        return len(self._leaf_hashes)

    def proof(self, index: int) -> List[Dict[str, str]]:
        """Return the inclusion proof (sibling path) for the leaf at ``index``."""
        if not (0 <= index < len(self._leaf_hashes)):
            raise MerkleError(f"leaf index out of range: {index}")
        path: List[Dict[str, str]] = []
        idx = index
        for level in self._levels[:-1]:
            nodes = list(level)
            if len(nodes) % 2 == 1:
                nodes = nodes + [nodes[-1]]
            if idx % 2 == 0:
                sibling, side = nodes[idx + 1], "right"
            else:
                sibling, side = nodes[idx - 1], "left"
            path.append({"hash": sibling, "side": side})
            idx //= 2
        return path

    @staticmethod
    def verify(
        leaf: Any, index: int, proof: Sequence[Mapping[str, str]], root: str
    ) -> bool:
        """Verify that ``leaf`` at ``index`` is committed to ``root`` via ``proof``."""
        computed = _leaf_hash(leaf)
        for node in proof:
            sib = node["hash"]
            if node["side"] == "right":
                computed = _node_hash(computed, sib)
            elif node["side"] == "left":
                computed = _node_hash(sib, computed)
            else:  # pragma: no cover - defensive
                raise MerkleError("invalid proof node side")
        return computed == root


class ProofOfReserves:
    """Merkle-committed proof that reserves cover the sum of holder balances (E076)."""

    def __init__(self, balances: Mapping[str, Any]) -> None:
        if not balances:
            raise MerkleError("proof of reserves requires at least one balance")
        parsed: Dict[str, Decimal] = {}
        for holder, amount in balances.items():
            koreid.validate(holder)
            value = Decimal(str(amount))
            if value < 0:
                raise MerkleError(f"balance for {holder} must be non-negative")
            parsed[holder] = value
        # Deterministic leaf ordering by holder id.
        self._holders = sorted(parsed)
        self._balances = parsed
        self._leaves = [{"holder": h, "balance": str(parsed[h])} for h in self._holders]
        self._tree = MerkleTree(self._leaves)

    @property
    def root(self) -> str:
        return self._tree.root

    @property
    def total(self) -> Decimal:
        return sum(self._balances.values(), Decimal(0))

    def attest(self, claimed_reserve: Any) -> Dict[str, Any]:
        """Attest solvency: claimed reserve must be >= sum of holder balances."""
        reserve = Decimal(str(claimed_reserve))
        if reserve < 0:
            raise MerkleError("claimed reserve must be non-negative")
        solvent = reserve >= self.total
        attestation = {
            "root": self.root,
            "liabilities": str(self.total),
            "claimed_reserve": str(reserve),
            "solvent": solvent,
            "holder_count": len(self._holders),
        }
        if not solvent:
            raise MerkleError(
                f"INSOLVENT: reserve {reserve} < liabilities {self.total}"
            )
        return attestation

    def holder_proof(self, holder: str) -> Dict[str, Any]:
        """A single holder's proof that their balance is in the committed root."""
        koreid.validate(holder)
        if holder not in self._balances:
            raise MerkleError(f"unknown holder: {holder}")
        index = self._holders.index(holder)
        leaf = self._leaves[index]
        return {
            "leaf": leaf,
            "index": index,
            "proof": self._tree.proof(index),
            "root": self.root,
        }

    @staticmethod
    def verify_holder(holder_proof: Mapping[str, Any]) -> bool:
        """Verify a holder proof against its root (privacy-preserving check)."""
        return MerkleTree.verify(
            holder_proof["leaf"],
            holder_proof["index"],
            holder_proof["proof"],
            holder_proof["root"],
        )
