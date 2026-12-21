"""
Benjii Brain-layer fan-in — maps brain-layer memory + the dream cycle onto the
shared VectorMesh corpus.

The KoreNet brain layer (memory-mcp / dream-mcp / knowledge-graph-mcp / … — the
separate MCP servers) shares the VectorMesh unified-memory substrate. This
module provides the two concrete integration points onto the in-app corpus,
without reimplementing those servers:

  * ``fan_in_memory_records`` — adapts ``memory-mcp`` memory records (content +
    memory-type) into the corpus via the standard KoreID-gated ingest contract.
  * ``run_dream_cycle`` — runs the ``dream-mcp`` maintenance cycle over the
    corpus: reinforce (already applied on recall) + decay stale + distill
    duplicates. ``dry_run`` (default) computes the effect without mutating.

Both keep the fail-closed KoreID gate: only ALIGNED + valid-KoreID data trains
the recallable corpus.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .benjii_vectormesh import MEMORY_KINDS, BenjiiVectorMesh

# memory-mcp memory-type -> VectorMesh kind. memory-mcp models the same five
# brain-memory tiers; map any unknown type to "semantic" as the safe default.
_MEMORY_TYPE_MAP = {
    "episodic": "episodic",
    "semantic": "semantic",
    "procedural": "procedural",
    "economic": "economic",
    "collective": "collective",
}


def _to_entry(record: Dict[str, Any]) -> Dict[str, Any]:
    """Adapt a memory-mcp record to a VectorMesh ingest entry."""
    text = str(record.get("content") or record.get("text") or "").strip()
    mem_type = str(record.get("memoryType") or record.get("kind") or "semantic").lower()
    kind = _MEMORY_TYPE_MAP.get(mem_type, "semantic")
    if kind not in MEMORY_KINDS:  # defensive
        kind = "semantic"
    return {
        "text": text,
        "kind": kind,
        "metadata": {
            "brainSource": "memory-mcp",
            "originalMemoryType": mem_type,
            **(record.get("metadata") or {}),
        },
        "supersedes": record.get("supersedes"),
    }


def fan_in_memory_records(
    vm: BenjiiVectorMesh,
    *,
    instance_id: str,
    kore_id: Optional[str],
    aligned: bool,
    records: List[Dict[str, Any]],
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Fan brain-layer (memory-mcp) records into the shared corpus."""
    entries = [_to_entry(r) for r in records]
    result = vm.ingest(
        instance_id=instance_id,
        kore_id=kore_id,
        aligned=aligned,
        entries=entries,
        correlation_id=correlation_id,
    )
    result["brainSource"] = "memory-mcp"
    return result


def run_dream_cycle(
    vm: BenjiiVectorMesh,
    *,
    max_idle_seconds: int = 86_400,
    min_reinforcement: int = 2,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Run the dream-mcp maintenance cycle over the corpus (decay + distill).

    ``dry_run`` (default) reports what would change without mutating, matching
    dream-mcp's dryRun-default posture.
    """
    before = vm.stats()["recallableEntries"]
    if dry_run:
        # Compute duplicate groups without mutating.
        snap = vm.snapshot()["corpus"]
        seen: Dict[tuple, int] = {}
        for m in snap:
            import re as _re

            key = (m["kind"], " ".join(_re.findall(r"[A-Za-z0-9]+", m["text"].lower())))
            seen[key] = seen.get(key, 0) + 1
        would_distill = sum(c - 1 for c in seen.values() if c > 1)
        return {
            "dryRun": True,
            "recallableBefore": before,
            "wouldDistill": would_distill,
            "note": "no mutation performed (dream-mcp dryRun default)",
        }
    decay = vm.decay_stale(
        max_idle_seconds=max_idle_seconds, min_reinforcement=min_reinforcement
    )
    distill = vm.distill_duplicates()
    after = vm.stats()["recallableEntries"]
    return {
        "dryRun": False,
        "recallableBefore": before,
        "recallableAfter": after,
        "decayed": decay["evicted"],
        "distilled": distill["collapsed"],
    }
