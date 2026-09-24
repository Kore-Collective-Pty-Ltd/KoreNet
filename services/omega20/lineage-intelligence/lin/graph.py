"""Lineage graph construction and per-asset health scoring.

Builds a directed lineage graph from an inventory, computes in/out degrees,
transitive downstream impact and upstream depth, classifies orphan and
single-point-of-dependency nodes, and scores every asset across five weighted
dimensions (documentation, connectivity, provenance, freshness, resilience).
All arithmetic is exact ``Decimal`` maths quantised to four places.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Set

from .config import Settings
from .models import (
    AssetLineage,
    DataAsset,
    DimensionScores,
    LineageInventory,
    LineageStatus,
)

_Q4 = Decimal("0.0001")
_ONE = Decimal("1")
_ZERO = Decimal("0")
_SECONDS_PER_HOUR = Decimal("3600")

# Asset types that legitimately have no upstream lineage.
SOURCE_TYPES = {"source", "external", "ingestion", "stream", "feed"}
# Asset types that legitimately have no downstream lineage.
TERMINAL_TYPES = {"report", "dashboard", "export", "extract"}


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_Q4, rounding=ROUND_HALF_UP)


def _clamp01(value: Decimal) -> Decimal:
    if value < _ZERO:
        return _ZERO
    if value > _ONE:
        return _ONE
    return value


@dataclass
class NodeFacts:
    """Structural facts computed for a single lineage node."""

    asset: DataAsset
    in_degree: int = 0
    out_degree: int = 0
    downstream_impact: int = 0
    upstream_depth: int = 0
    has_upstream_edge: bool = False
    has_downstream_edge: bool = False
    has_dangling_upstream: bool = False
    has_dangling_downstream: bool = False
    is_single_point: bool = False
    orphan_source: bool = False
    orphan_sink: bool = False
    downstream_ids: Set[str] = field(default_factory=set)


@dataclass
class LineageGraph:
    """The scored lineage graph."""

    nodes: Dict[str, NodeFacts]
    assets: List[AssetLineage]
    edge_count: int
    orphan_count: int


def _now(now: Optional[datetime]) -> datetime:
    if now is not None:
        return now
    return datetime.now(timezone.utc)


def _reachable(start: str, adjacency: Dict[str, Set[str]]) -> int:
    """Return the count of distinct nodes reachable from ``start`` (excluding
    ``start`` itself) via the given adjacency mapping."""

    seen: Set[str] = set()
    stack: List[str] = list(adjacency.get(start, set()))
    while stack:
        node = stack.pop()
        if node in seen or node == start:
            continue
        seen.add(node)
        stack.extend(adjacency.get(node, set()))
    seen.discard(start)
    return len(seen)


def build_graph(
    inventory: LineageInventory,
    settings: Settings,
    now: Optional[datetime] = None,
) -> LineageGraph:
    """Construct and score the lineage graph from an inventory snapshot."""

    moment = _now(now)
    assets_by_id: Dict[str, DataAsset] = {
        asset.asset_id: asset for asset in inventory.assets
    }
    present: Set[str] = set(assets_by_id.keys())

    # Present-only adjacency for transitive traversal.
    downstream_adj: Dict[str, Set[str]] = {aid: set() for aid in present}
    upstream_adj: Dict[str, Set[str]] = {aid: set() for aid in present}

    facts: Dict[str, NodeFacts] = {
        aid: NodeFacts(asset=asset) for aid, asset in assets_by_id.items()
    }

    for edge in inventory.edges:
        up = edge.upstream
        down = edge.downstream
        up_present = up in present
        down_present = down in present

        if down_present:
            node = facts[down]
            node.has_upstream_edge = True
            if up_present:
                node.in_degree += 1
                upstream_adj[down].add(up)
            else:
                node.has_dangling_upstream = True

        if up_present:
            node = facts[up]
            node.has_downstream_edge = True
            if down_present:
                node.out_degree += 1
                node.downstream_ids.add(down)
                downstream_adj[up].add(down)
            else:
                node.has_dangling_downstream = True

    # Transitive closures and orphan/single-point classification.
    for aid, node in facts.items():
        node.downstream_impact = _reachable(aid, downstream_adj)
        node.upstream_depth = _reachable(aid, upstream_adj)

        asset_type = (node.asset.asset_type or "").strip().lower()
        node.orphan_source = (
            not node.has_upstream_edge and asset_type not in SOURCE_TYPES
        )
        node.orphan_sink = (
            not node.has_downstream_edge and asset_type not in TERMINAL_TYPES
        )

    for aid, node in facts.items():
        if node.out_degree >= settings.single_point_min_consumers:
            consumers = node.downstream_ids
            node.is_single_point = bool(consumers) and all(
                facts[c].in_degree == 1 for c in consumers
            )

    scored: List[AssetLineage] = []
    orphan_count = 0
    for aid, node in facts.items():
        record = _score_asset(node, settings, moment)
        scored.append(record)
        if record.is_orphan:
            orphan_count += 1

    scored.sort(key=lambda rec: (rec.lineage_score, rec.asset_id))

    return LineageGraph(
        nodes=facts,
        assets=scored,
        edge_count=len(inventory.edges),
        orphan_count=orphan_count,
    )


def _freshness(asset: DataAsset, settings: Settings, moment: datetime) -> Decimal:
    if asset.last_updated_at is None:
        return _ZERO
    updated = asset.last_updated_at
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    age_seconds = Decimal(str((moment - updated).total_seconds()))
    age_hours = age_seconds / _SECONDS_PER_HOUR
    max_age = Decimal(settings.stale_max_age_hours)
    if max_age <= _ZERO:
        return _ZERO
    return _clamp01((Decimal("2") * max_age - age_hours) / max_age)


def _score_asset(node: NodeFacts, settings: Settings, moment: datetime) -> AssetLineage:
    asset = node.asset
    asset_type = (asset.asset_type or "").strip().lower()

    documentation = _ONE if asset.documented else _ZERO
    connectivity = _ZERO if (node.orphan_source or node.orphan_sink) else _ONE
    provenance = _ONE if (asset_type in SOURCE_TYPES or node.in_degree >= 1) else _ZERO
    freshness = _freshness(asset, settings, moment)
    resilience = _ZERO if node.is_single_point else _ONE

    weighted = (
        settings.weight_documentation * documentation
        + settings.weight_connectivity * connectivity
        + settings.weight_provenance * provenance
        + settings.weight_freshness * freshness
        + settings.weight_resilience * resilience
    )
    score = _q4(weighted)

    dimensions = DimensionScores(
        documentation=_q4(documentation),
        connectivity=_q4(connectivity),
        provenance=_q4(provenance),
        freshness=_q4(freshness),
        resilience=_q4(resilience),
    )

    perfect = (
        documentation == _ONE
        and connectivity == _ONE
        and provenance == _ONE
        and freshness == _ONE
        and resilience == _ONE
    )
    status = _classify(score, perfect, settings)

    return AssetLineage(
        asset_id=asset.asset_id,
        name=asset.name or asset.asset_id,
        asset_type=asset.asset_type or "dataset",
        owner=asset.owner,
        documented=asset.documented,
        in_degree=node.in_degree,
        out_degree=node.out_degree,
        downstream_impact=node.downstream_impact,
        upstream_depth=node.upstream_depth,
        is_source=node.in_degree == 0,
        is_sink=node.out_degree == 0,
        is_orphan=(node.orphan_source or node.orphan_sink),
        is_single_point=node.is_single_point,
        stale=freshness < _ONE,
        lineage_score=score,
        status=status,
        dimensions=dimensions,
        last_updated_at=asset.last_updated_at,
    )


def _classify(score: Decimal, perfect: bool, settings: Settings) -> LineageStatus:
    if score >= settings.healthy_floor and perfect:
        return LineageStatus.HEALTHY
    if score < settings.degraded_floor:
        return LineageStatus.FAILING
    return LineageStatus.DEGRADED
