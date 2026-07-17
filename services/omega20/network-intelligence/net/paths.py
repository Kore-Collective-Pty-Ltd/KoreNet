"""Deterministic network-path analysis.

Each path is checked for reachability (a required path that is blocked, or an
allowed path that is not required), egress exposure (allowed public egress that
is not allowlisted), and latency breach (P95 over SLA). NSG and route drift are
detected against declared baselines.
"""

from __future__ import annotations

from typing import List, Tuple

from .config import Settings
from .models import (
    NetworkPath,
    NsgRule,
    PathStatus,
    PathStatusLevel,
    Route,
)


def assess_path(p: NetworkPath, settings: Settings) -> PathStatus:
    blocked_required = p.required and not p.allowed
    unexpected_allow = p.allowed and not p.required
    egress_exposed = p.allowed and p.public and not p.allowlisted

    latency_breach = False
    latency_fail = False
    if p.latency_sla_ms > 0 and p.latency_p95_ms > p.latency_sla_ms:
        latency_breach = True
        latency_fail = p.latency_p95_ms > int(
            p.latency_sla_ms * settings.latency_fail_multiplier
        )

    hard_fail = (
        blocked_required
        or egress_exposed
        or latency_fail
        or (unexpected_allow and settings.treat_unexpected_allow_as_fail)
    )
    soft_warn = unexpected_allow or latency_breach

    if hard_fail:
        status = PathStatusLevel.FAIL
    elif soft_warn:
        status = PathStatusLevel.WARN
    else:
        status = PathStatusLevel.OK

    bits: List[str] = []
    if blocked_required:
        bits.append("required path is blocked (reachability gap)")
    if egress_exposed:
        bits.append("allowed public egress is not allowlisted (exposure)")
    if unexpected_allow:
        bits.append("path is allowed but not required (over-permissive)")
    if latency_breach:
        bits.append(f"P95 latency {p.latency_p95_ms}ms over SLA {p.latency_sla_ms}ms")
    rationale = "; ".join(bits) if bits else "Path within reachability and SLA bounds."

    return PathStatus(
        source=p.source,
        dest=p.dest,
        port=p.port,
        status=status,
        blockedRequired=blocked_required,
        unexpectedAllow=unexpected_allow,
        egressExposed=egress_exposed,
        latencyBreach=latency_breach,
        latencyP95Ms=p.latency_p95_ms,
        latencySlaMs=p.latency_sla_ms,
        rationale=rationale,
    )


def assess_paths(paths: List[NetworkPath], settings: Settings) -> List[PathStatus]:
    order = {PathStatusLevel.FAIL: 0, PathStatusLevel.WARN: 1, PathStatusLevel.OK: 2}
    out = [assess_path(p, settings) for p in paths]
    out.sort(key=lambda s: order[s.status])
    return out


def detect_nsg_drift(rules: List[NsgRule]) -> List[str]:
    return sorted(
        f"{r.name}:{r.baseline_access}->{r.access}"
        for r in rules
        if r.baseline_access and r.baseline_access != r.access
    )


def detect_route_drift(routes: List[Route]) -> List[str]:
    return sorted(
        f"{r.name}:{r.baseline_next_hop}->{r.next_hop}"
        for r in routes
        if r.baseline_next_hop and r.baseline_next_hop != r.next_hop
    )


def detect_drift(
    rules: List[NsgRule], routes: List[Route]
) -> Tuple[List[str], List[str]]:
    return detect_nsg_drift(rules), detect_route_drift(routes)
