"""Resilience analysis engine — blast-radius modelling, SPOF detection, drill staleness.

Pure, deterministic graph analysis. No I/O, no side effects. Blast radius is the
count of services that would transitively fail if a node fails (reverse
dependency closure). Fractions use exact :class:`~decimal.Decimal` arithmetic.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Set

from .config import Settings
from .models import (
    NodeAssessment,
    ResilienceState,
    ServiceNode,
    Severity,
)

_RATIO_Q = Decimal("0.0001")


def _reverse_dependents(nodes: List[ServiceNode]) -> Dict[str, Set[str]]:
    """Map each node -> set of nodes that DIRECTLY depend on it."""
    direct: Dict[str, Set[str]] = {n.name: set() for n in nodes}
    known = set(direct)
    for node in nodes:
        for dep in node.dependencies:
            if dep in known:
                direct[dep].add(node.name)
    return direct


def _transitive_dependents(start: str, direct: Dict[str, Set[str]]) -> Set[str]:
    """All services that transitively fail if ``start`` fails (excluding itself)."""
    seen: Set[str] = set()
    stack = list(direct.get(start, set()))
    while stack:
        current = stack.pop()
        if current in seen or current == start:
            continue
        seen.add(current)
        stack.extend(direct.get(current, set()))
    return seen


def assess_nodes(nodes: List[ServiceNode], settings: Settings) -> List[NodeAssessment]:
    fleet_size = len(nodes)
    direct = _reverse_dependents(nodes)
    warn = Decimal(str(settings.blast_radius_warn_fraction))
    critical = Decimal(str(settings.blast_radius_critical_fraction))
    stale_threshold = Decimal(str(settings.drill_stale_ratio))

    assessments: List[NodeAssessment] = []
    for node in nodes:
        reasons: List[str] = []
        dependents = sorted(_transitive_dependents(node.name, direct))
        blast_radius = len(dependents)
        fraction = Decimal(0)
        if fleet_size > 0:
            fraction = (Decimal(blast_radius) / Decimal(fleet_size)).quantize(
                _RATIO_Q, rounding=ROUND_HALF_UP
            )

        redundant = (
            node.replicas >= settings.min_replicas_for_redundancy and node.has_pdb
        )
        is_spof = (not redundant) and blast_radius > 0

        # Drill staleness.
        drill_sla = node.drill_sla_days or settings.default_drill_sla_days
        days_since_drill = node.last_drill_days_ago
        drill_stale_ratio = None
        drill_stale = False
        if days_since_drill is None:
            drill_stale = True
            reasons.append("no resilience drill on record")
        elif drill_sla > 0:
            drill_stale_ratio = (
                Decimal(days_since_drill) / Decimal(drill_sla)
            ).quantize(_RATIO_Q, rounding=ROUND_HALF_UP)
            drill_stale = drill_stale_ratio >= stale_threshold

        # State resolution in strict severity order.
        state = ResilienceState.OK
        severity = Severity.OK

        if is_spof:
            state = ResilienceState.SPOF
            severity = Severity.CRITICAL
            reasons.append(
                f"single point of failure: {blast_radius} dependent(s), "
                f"replicas={node.replicas}, has_pdb={node.has_pdb}"
            )
        elif fraction >= warn:
            state = ResilienceState.HIGH_BLAST_RADIUS
            severity = Severity.CRITICAL if fraction >= critical else Severity.WARNING
            reasons.append(
                f"blast radius {blast_radius}/{fleet_size} (fraction {fraction})"
            )
        elif drill_stale:
            state = ResilienceState.DRILL_STALE
            severity = Severity.WARNING
            if days_since_drill is not None:
                reasons.append(
                    f"{days_since_drill} day(s) since drill vs {drill_sla}d SLA "
                    f"(ratio {drill_stale_ratio})"
                )
        else:
            reasons.append(
                f"redundant, blast radius {blast_radius}/{fleet_size}, drill within SLA"
            )

        # Secondary annotations.
        if state != ResilienceState.SPOF and not redundant and blast_radius > 0:
            reasons.append("not redundant (replicas<min or no PDB)")
        if state == ResilienceState.SPOF and drill_stale:
            reasons.append("drill also stale")

        assessments.append(
            NodeAssessment(
                name=node.name,
                tier=node.tier,
                state=state,
                severity=severity,
                blast_radius=blast_radius,
                blast_radius_fraction=fraction,
                redundant=redundant,
                is_spof=is_spof,
                days_since_drill=days_since_drill,
                drill_sla_days=drill_sla,
                drill_stale_ratio=drill_stale_ratio,
                dependents=dependents,
                reasons=reasons,
            )
        )
    return assessments
