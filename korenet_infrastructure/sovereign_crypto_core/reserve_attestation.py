"""Enhancement #28 — Reserve / solvency attestation (Merkle proof-of-liabilities).

Builds a deterministic Merkle tree over per-account liability balances, yields a
root plus per-account inclusion proofs, and attests solvency (reserves ≥ total
liabilities). This is the proof-of-reserves + proof-of-liabilities primitive:
a user can verify their balance is included in the attested root without the
attestor revealing every other account.

Fail-closed:
* empty leaf sets, duplicate accounts, or negative balances are rejected;
* ``solvent`` is only true when reserves ≥ summed liabilities.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .errors import SovereignCoreError


class ReserveAttestationError(SovereignCoreError):
    code = "RESERVE_ATTESTATION_ERROR"
    category = "compliance"


@dataclass(frozen=True)
class LiabilityLeaf:
    account_id: str
    balance_minor: int

    def __post_init__(self) -> None:
        if not self.account_id:
            raise ReserveAttestationError("account_id is required")
        if self.balance_minor < 0:
            raise ReserveAttestationError("balance_minor must be non-negative")

    def leaf_hash(self) -> str:
        return hashlib.sha256(
            f"LEAF|{self.account_id}|{self.balance_minor}".encode("utf-8")
        ).hexdigest()


@dataclass(frozen=True)
class ProofNode:
    sibling_hash: str
    sibling_on_right: bool


@dataclass(frozen=True)
class AttestationReport:
    merkle_root: str
    total_liabilities_minor: int
    reserves_minor: int
    solvent: bool
    leaf_count: int


def _pair_hash(left: str, right: str) -> str:
    return hashlib.sha256(f"NODE|{left}|{right}".encode("utf-8")).hexdigest()


class MerkleReserveAttestor:
    def __init__(self) -> None:
        self._leaves: List[LiabilityLeaf] = []
        self._index: Dict[str, int] = {}
        self._levels: List[List[str]] = []
        self._root: str = ""

    def build(
        self, leaves: List[LiabilityLeaf], reserves_minor: int
    ) -> AttestationReport:
        if not leaves:
            raise ReserveAttestationError("at least one leaf is required")
        if reserves_minor < 0:
            raise ReserveAttestationError("reserves_minor must be non-negative")

        # Deterministic order by account_id; reject duplicates.
        ordered = sorted(leaves, key=lambda leaf: leaf.account_id)
        seen = set()
        for leaf in ordered:
            if leaf.account_id in seen:
                raise ReserveAttestationError(
                    f"duplicate account_id: {leaf.account_id}"
                )
            seen.add(leaf.account_id)

        self._leaves = ordered
        self._index = {leaf.account_id: i for i, leaf in enumerate(ordered)}

        level = [leaf.leaf_hash() for leaf in ordered]
        self._levels = [level]
        while len(level) > 1:
            nxt: List[str] = []
            for i in range(0, len(level), 2):
                left = level[i]
                right = level[i + 1] if i + 1 < len(level) else level[i]
                nxt.append(_pair_hash(left, right))
            self._levels.append(nxt)
            level = nxt
        self._root = level[0]

        total = sum(leaf.balance_minor for leaf in ordered)
        return AttestationReport(
            merkle_root=self._root,
            total_liabilities_minor=total,
            reserves_minor=reserves_minor,
            solvent=reserves_minor >= total,
            leaf_count=len(ordered),
        )

    @property
    def root(self) -> str:
        if not self._root:
            raise ReserveAttestationError("tree not built")
        return self._root

    def inclusion_proof(self, account_id: str) -> List[ProofNode]:
        if account_id not in self._index:
            raise ReserveAttestationError(f"unknown account_id: {account_id}")
        idx = self._index[account_id]
        proof: List[ProofNode] = []
        for level in self._levels[:-1]:
            if idx % 2 == 0:
                sibling_idx = idx + 1 if idx + 1 < len(level) else idx
                proof.append(ProofNode(level[sibling_idx], sibling_on_right=True))
            else:
                proof.append(ProofNode(level[idx - 1], sibling_on_right=False))
            idx //= 2
        return proof

    @staticmethod
    def verify_inclusion(
        leaf: LiabilityLeaf, proof: List[ProofNode], root: str
    ) -> bool:
        acc = leaf.leaf_hash()
        for node in proof:
            if node.sibling_on_right:
                acc = _pair_hash(acc, node.sibling_hash)
            else:
                acc = _pair_hash(node.sibling_hash, acc)
        return acc == root
