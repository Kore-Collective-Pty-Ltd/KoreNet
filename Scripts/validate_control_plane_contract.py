#!/usr/bin/env python3
"""Validate the Benjii Prime control-plane integration contract for consistency.

Read-only. Cross-checks
``config/fleet/benjii-prime-control-plane-integration.option3.yaml`` against the
canonical fleet registry and the quantum-sovereign mesh topology so the declared
integration cannot silently drift from ground truth.

Checks:
  1. All required top-level contract sections are present.
  2. Command model declares commander + treasurer + >=1 operator, each named.
  3. fleet.discovery.expectedAgents == agent count in
     infra/agent-registry/agents.yaml.
  4. runtime binding declares all required control-plane targets.
  5. Reads are read-only via postgres-mcp; writes go via the fabric-proxy-mcp
     controlled gateway.
  6. Unified memory is VectorMesh AND VectorMesh is declared in the mesh
     topology persistenceFabric.
  7. GitHub runner mode is github-hosted-default.

Usage:
    python Scripts/validate_control_plane_contract.py [--json]

Exit 0 = consistent, 1 = inconsistencies found, 2 = usage/parse error.
Never mutates anything.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    print("ERROR: PyYAML is required (pip install pyyaml)", file=sys.stderr)
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT = (
    REPO_ROOT
    / "config"
    / "fleet"
    / "benjii-prime-control-plane-integration.option3.yaml"
)
REGISTRY = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
MESH = REPO_ROOT / "config" / "fleet" / "quantum-sovereign-mesh-topology.option3.yaml"

REQUIRED_SECTIONS = [
    "metadata",
    "commandModel",
    "separationOfDuties",
    "platformTopology",
    "authentication",
    "dataAndExecution",
    "fleet",
    "authorityLayer",
    "eventing",
    "microsoftGraph",
    "unifiedMemory",
    "github",
    "runtimeMemoryAndControlPlaneBinding",
    "executionPlan",
    "successCriteria",
    "failureHandling",
    "operatingMode",
]

REQUIRED_BINDINGS = {
    "queryFleet",
    "routeToAgent",
    "EventBus",
    "EventGrid",
    "postgres-mcp",
    "fabric-proxy-mcp",
    "Microsoft Graph",
    "VectorMesh",
}


def _load(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _check(results: list[tuple[bool, str]], ok: bool, msg: str) -> None:
    results.append((ok, msg))


def validate() -> list[tuple[bool, str]]:
    results: list[tuple[bool, str]] = []

    if not CONTRACT.is_file():
        _check(results, False, f"contract not found: {CONTRACT}")
        return results
    contract = _load(CONTRACT)
    if not isinstance(contract, dict):
        _check(results, False, "contract is not a mapping")
        return results

    # 1. required sections
    for sec in REQUIRED_SECTIONS:
        _check(results, sec in contract, f"section present: {sec}")

    # 2. command model
    cm = contract.get("commandModel", {}) or {}
    commander = (cm.get("commander") or {}).get("name")
    treasurer = (cm.get("treasurer") or {}).get("name")
    operators = cm.get("operators") or []
    _check(results, bool(commander), f"commander named: {commander!r}")
    _check(results, bool(treasurer), f"treasurer named: {treasurer!r}")
    named_ops = [
        o.get("name") for o in operators if isinstance(o, dict) and o.get("name")
    ]
    _check(
        results,
        len(named_ops) >= 1,
        f"operators named ({len(named_ops)}): {named_ops}",
    )

    # 3. fleet count vs registry
    declared = ((contract.get("fleet") or {}).get("discovery") or {}).get(
        "expectedAgents"
    )
    reg_count = None
    if REGISTRY.is_file():
        reg = _load(REGISTRY)
        agents = reg.get("agents") if isinstance(reg, dict) else None
        if isinstance(agents, list):
            reg_count = len(agents)
    _check(
        results,
        declared is not None and declared == reg_count,
        f"fleet.expectedAgents ({declared}) == registry agent count ({reg_count})",
    )

    # 4. runtime bindings
    binds = set(
        (contract.get("runtimeMemoryAndControlPlaneBinding") or {}).get(
            "bindBenjiiPrimeTo"
        )
        or []
    )
    missing = REQUIRED_BINDINGS - binds
    _check(
        results,
        not missing,
        f"all required control-plane bindings present (missing: {sorted(missing)})",
    )

    # 5. read/write data doctrine
    de = contract.get("dataAndExecution", {}) or {}
    reads = de.get("reads", {}) or {}
    writes = de.get("writes", {}) or {}
    _check(
        results,
        reads.get("source") == "postgres-mcp" and reads.get("mode") == "read-only",
        f"reads via postgres-mcp read-only (source={reads.get('source')}, mode={reads.get('mode')})",
    )
    _check(
        results,
        writes.get("source") == "fabric-proxy-mcp"
        and writes.get("mode") == "controlled_gateway",
        f"writes via fabric-proxy-mcp controlled gateway "
        f"(source={writes.get('source')}, mode={writes.get('mode')})",
    )

    # 6. VectorMesh unified memory + present in mesh topology persistenceFabric
    um = contract.get("unifiedMemory", {}) or {}
    _check(
        results,
        um.get("provider") == "VectorMesh",
        f"unified memory provider is VectorMesh (got {um.get('provider')})",
    )
    mesh_has_vectormesh = False
    if MESH.is_file():
        mesh = _load(MESH)
        pf = (mesh.get("persistenceFabric") or {}) if isinstance(mesh, dict) else {}
        mem = pf.get("memory") or {}
        mesh_has_vectormesh = "vectormesh" in mem or "vectormesh" in str(pf).lower()
    _check(
        results,
        mesh_has_vectormesh,
        "VectorMesh declared in mesh topology persistenceFabric",
    )

    # 7. github-hosted-default runners (owner decision 2026-09-22)
    runner_mode = (
        ((contract.get("github") or {}).get("actions") or {}).get("runners") or {}
    ).get("mode")
    _check(
        results,
        runner_mode == "github-hosted-default",
        f"github runner mode is github-hosted-default (got {runner_mode})",
    )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()

    results = validate()
    failures = [m for ok, m in results if not ok]

    if args.json:
        print(
            json.dumps(
                {
                    "contract": CONTRACT.relative_to(REPO_ROOT).as_posix(),
                    "checks": [{"ok": ok, "check": m} for ok, m in results],
                    "consistent": not failures,
                },
                indent=2,
            )
        )
        return 1 if failures else 0

    print("Benjii Prime control-plane contract consistency check")
    print(f"  contract: {CONTRACT.relative_to(REPO_ROOT).as_posix()}")
    print(f"  registry: {REGISTRY.relative_to(REPO_ROOT).as_posix()}")
    print(f"  mesh:     {MESH.relative_to(REPO_ROOT).as_posix()}")
    print()
    for ok, msg in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {msg}")
    print()
    if failures:
        print(f"FAIL: {len(failures)} inconsistency(ies) found.")
        return 1
    print("PASS: control-plane contract is internally + cross-source consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
