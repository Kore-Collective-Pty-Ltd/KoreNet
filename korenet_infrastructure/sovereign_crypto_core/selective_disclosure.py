"""Enhancement #31 — selective disclosure of attributes (Merkle-based).

Lets a holder commit to a set of named claims and later reveal (disclose) an
arbitrary subset, each with an inclusion proof, without revealing the others.
A verifier checks a disclosed claim against the published Merkle root.

This is the privacy dual of the reserve-attestation Merkle tree: the same
deterministic construction (sorted leaves, duplicate-last for odd nodes), but
over ``(name, value)`` claims for minimal-disclosure verification.

Fail-closed:
  * empty claim set / duplicate claim name → raises at build time;
  * proof for an unknown claim name → raises;
  * ``verify_claim`` returns ``False`` (never raises) on any mismatch so a
    caller cannot accidentally treat a bad proof as valid.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, List, Mapping, Tuple

from .errors import SovereignCoreError


class SelectiveDisclosureError(SovereignCoreError):
    code = "SELECTIVE_DISCLOSURE_ERROR"
    category = "compliance"


def _sha(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Claim:
    name: str
    value: str

    def __post_init__(self) -> None:
        if not self.name:
            raise SelectiveDisclosureError("claim name is required")

    def leaf_hash(self) -> str:
        return _sha(f"CLAIM|{self.name}|{self.value}")


@dataclass(frozen=True)
class ProofNode:
    sibling_hash: str
    sibling_on_right: bool


@dataclass(frozen=True)
class DisclosureBundle:
    root: str
    disclosed: Mapping[str, Tuple[str, Tuple[ProofNode, ...]]]  # name -> (value, proof)

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "disclosed": {
                name: {
                    "value": value,
                    "proof": [
                        {
                            "sibling_hash": p.sibling_hash,
                            "sibling_on_right": p.sibling_on_right,
                        }
                        for p in proof
                    ],
                }
                for name, (value, proof) in self.disclosed.items()
            },
        }


class SelectiveDisclosureCommitment:
    def __init__(self, claims: List[Claim]) -> None:
        if not claims:
            raise SelectiveDisclosureError("at least one claim is required")
        ordered = sorted(claims, key=lambda c: c.name)
        seen: set[str] = set()
        for c in ordered:
            if c.name in seen:
                raise SelectiveDisclosureError(f"duplicate claim name '{c.name}'")
            seen.add(c.name)
        self._claims: Tuple[Claim, ...] = tuple(ordered)
        self._leaves: List[str] = [c.leaf_hash() for c in ordered]
        self._index: Dict[str, int] = {c.name: i for i, c in enumerate(ordered)}
        self._root = self._compute_root(self._leaves)

    @property
    def root(self) -> str:
        return self._root

    @staticmethod
    def _pair(left: str, right: str) -> str:
        return _sha(f"NODE|{left}|{right}")

    @classmethod
    def _compute_root(cls, leaves: List[str]) -> str:
        level = list(leaves)
        while len(level) > 1:
            if len(level) % 2 == 1:
                level.append(level[-1])  # duplicate-last for odd count
            level = [cls._pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        return level[0]

    def inclusion_proof(self, name: str) -> Tuple[ProofNode, ...]:
        if name not in self._index:
            raise SelectiveDisclosureError(f"unknown claim '{name}'")
        idx = self._index[name]
        proof: List[ProofNode] = []
        level = list(self._leaves)
        while len(level) > 1:
            if len(level) % 2 == 1:
                level.append(level[-1])
            if idx % 2 == 0:
                sibling = level[idx + 1]
                proof.append(ProofNode(sibling_hash=sibling, sibling_on_right=True))
            else:
                sibling = level[idx - 1]
                proof.append(ProofNode(sibling_hash=sibling, sibling_on_right=False))
            level = [
                self._pair(level[i], level[i + 1]) for i in range(0, len(level), 2)
            ]
            idx //= 2
        return tuple(proof)

    def disclose(self, names: List[str]) -> DisclosureBundle:
        if not names:
            raise SelectiveDisclosureError("disclose at least one claim (fail-closed)")
        disclosed: Dict[str, Tuple[str, Tuple[ProofNode, ...]]] = {}
        for name in names:
            if name not in self._index:
                raise SelectiveDisclosureError(f"unknown claim '{name}'")
            claim = self._claims[self._index[name]]
            disclosed[name] = (claim.value, self.inclusion_proof(name))
        return DisclosureBundle(root=self._root, disclosed=disclosed)

    @staticmethod
    def verify_claim(claim: Claim, proof: Tuple[ProofNode, ...], root: str) -> bool:
        acc = claim.leaf_hash()
        for node in proof:
            if node.sibling_on_right:
                acc = SelectiveDisclosureCommitment._pair(acc, node.sibling_hash)
            else:
                acc = SelectiveDisclosureCommitment._pair(node.sibling_hash, acc)
        return acc == root
