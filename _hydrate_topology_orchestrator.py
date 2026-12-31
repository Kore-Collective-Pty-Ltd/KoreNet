#!/usr/bin/env python3
"""
KoreNet Topology Orchestrator Hydration Runner
===============================================
Runs full deploy + hydrate + sync + ULL broadcast across all global regions,
then executes the live Global Topology Orchestrator (6-phase API pipeline).
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))

# Env setup
os.environ.setdefault("GODMODE_JWT_SECRET", os.environ.get("JWT_SECRET", ""))
if not os.environ.get("GODMODE_JWT_SECRET"):
    raise RuntimeError(
        "JWT_SECRET (or GODMODE_JWT_SECRET) env var is required (W26 — no hardcoded fallback)"
    )
os.environ.setdefault("LICK_HMAC_KEY", os.environ.get("KORE_LICK_HMAC_KEY", ""))
if not os.environ.get("LICK_HMAC_KEY"):
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY env var is required (W26 — no hardcoded fallback)"
    )
os.environ.setdefault("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
    datefmt="%H:%M:%SZ",
)
logger = logging.getLogger("topology-hydrator")

# ── Phase 1: Sovereign TopologyOrchestrator (in-memory deploy + hydrate + sync) ──────────

print("\n" + "=" * 70)
print("  PHASE 1: Sovereign Topology Orchestrator — Deploy + Hydrate + Sync")
print("=" * 70)

import importlib.util as _ilu


def _load(path):
    name = "_direct_" + os.path.splitext(os.path.basename(path))[0]
    spec = _ilu.spec_from_file_location(name, path)
    mod = _ilu.module_from_spec(spec)
    sys.modules[name] = mod  # must be in sys.modules before exec (dataclasses need it)
    spec.loader.exec_module(mod)
    return mod


_topo_mod = _load(
    os.path.join(
        os.path.dirname(__file__),
        "korenet_infrastructure",
        "sovereign",
        "topology_orchestrator.py",
    )
)
TopologyOrchestrator = _topo_mod.TopologyOrchestrator
REGIONS = _topo_mod.REGIONS

topo = TopologyOrchestrator()
result = topo.full_deploy_hydrate_sync()

dep = result["deployment"]
hyd = result["hydration"]
sync = result["sync"]
ull = result["ull_broadcast"]
dash = topo.get_dashboard()

print(f"\n  Deployment:")
print(f"    Regions deployed:     {dep['regions_deployed']}")
print(f"    Total banks:          {dep['total_banks']}")
print(f"    Total corridors:      {dep['total_corridors']}")
print(f"    Total vault liquidity: ${dep['total_vault_liquidity']:,.0f}")
print(f"    Status:               {dep['status']}")

print(f"\n  Hydration:")
print(f"    Regions hydrated:     {hyd['regions_hydrated']}")
print(f"    Total global liquidity: ${hyd['total_global_liquidity']:,.0f}")
print(f"    Status:               {hyd['status']}")

print(f"\n  Per-region hydration:")
for region_key, rdata in sorted(hyd["regions"].items()):
    config = REGIONS.get(region_key, {})
    print(
        f"    {region_key:22} | banks={rdata['banks_hydrated']:3} | "
        f"liquidity=${rdata['total_liquidity']:>18,.0f} {rdata['currency']} | {rdata['status']}"
    )

print(f"\n  Sync:")
print(f"    Nodes synced:         {sync['total_nodes_synced']}")
print(f"    Regulators:           {sync['total_regulators']}")
print(f"    Status:               {sync['status']}")

print(f"\n  ULL Broadcast:")
print(f"    Corridors broadcast:  {ull['corridors_broadcast']}")
print(f"    Latency target:       {ull['latency_target_ms']}ms")
print(f"    Status:               {ull['status']}")

print(f"\n  Dashboard summary:")
print(f"    Regions:              {dash['total_regions']}")
print(f"    Banks:                {dash['total_banks']}")
print(f"    Corridors:            {dash['total_corridors']}")
print(f"    Rails:                {dash['total_rails']} unique")
print(f"    Overall:              {dash['status']}")
print(f"\n  Overall status:       {result['overall_status']}")

# ── Phase 2: Global Topology Orchestrator (live API calls) ───────────────────

print("\n" + "=" * 70)
print("  PHASE 2: Global Topology Orchestrator — Live API Pipeline")
print("=" * 70)
print(f"    API: {os.environ['KORENET_API_URL']}")
print()

_global_mod = _load(
    os.path.join(
        os.path.dirname(__file__),
        "korenet_infrastructure",
        "services",
        "topology_global_orchestrator.py",
    )
)
TopologyGlobalOrchestrator = _global_mod.TopologyGlobalOrchestrator

global_orch = TopologyGlobalOrchestrator()
global_result = global_orch.orchestrate()

print(f"\n  Execution ID:    {global_result['execution_id']}")
print(f"  Started:         {global_result['started_at']}")
print(f"  Completed:       {global_result['completed_at']}")
print(f"  Hydration OK:    {global_result['hydration_ok']}")
print(f"  Overall status:  {global_result['overall_status']}")

print(f"\n  Phase results:")
ok_count = 0
warn_count = 0
for phase in global_result["phases"]:
    icon = "✓" if phase["ok"] else "✗"
    status = "OK" if phase["ok"] else f"HTTP {phase['http_status']}"
    print(f"    {icon} {phase['phase']:25} → /{phase['endpoint']:40} [{status}]")
    if phase["ok"]:
        ok_count += 1
    else:
        warn_count += 1

if global_result["errors"]:
    print(f"\n  Warnings ({len(global_result['errors'])}):")
    for e in global_result["errors"]:
        print(f"    ! {e}")

print(
    f"\n  API phases:   {ok_count} OK, {warn_count} non-200 (non-200 = warnings, not failures)"
)

# ── Summary ──────────────────────────────────────────────────────────────────

print("\n" + "=" * 70)
print("  TOPOLOGY HYDRATION COMPLETE")
print("=" * 70)
print(f"  Sovereign orchestrator:  {result['overall_status']}")
print(f"  Global API orchestrator: {global_result['overall_status']}")
print(f"  Banks hydrated:          {dep['total_banks']}")
print(f"  Global liquidity:        ${hyd['total_global_liquidity']:,.0f}")
print(f"  Corridors (ULL):         {ull['corridors_broadcast']}")
print(f"  Completed at:            {datetime.now(timezone.utc).isoformat()}")
print()
