#!/usr/bin/env python3
"""Shadow run of RB-ONE-KORE-GOLIVE-100-1-1 against the One Kore (LIFE) blueprint.

Read-only. Performs NO live mutation. For each gated go-live step it runs the
headless shadow check where one is feasible and reports PASS / GAP, or honestly
reports NEEDS-AUTH for steps that require interactive Graph / Foundry auth (it
never fabricates a result for a step it cannot actually verify). The aggregate
is a gap analysis of current state vs the blueprint end-state.

Usage:
  python Scripts/shadow_gap_analysis.py            # human-readable report
  python Scripts/shadow_gap_analysis.py --json     # machine-readable JSON
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK = REPO_ROOT / "config" / "runbooks" / "RB-ONE-KORE-GOLIVE-100-1-1.yaml"
BLUEPRINT = REPO_ROOT / "KoreNet.Topology" / "Blueprints" / "life-topology.blueprint.json"
TOPOLOGY = REPO_ROOT / "config" / "fleet" / "quantum-sovereign-mesh-topology.option3.yaml"
REGISTRY = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
MANIFEST_DIR = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"

PASS = "PASS"
GAP = "GAP"
NEEDS_AUTH = "NEEDS-AUTH"

# RAI trigger words that must NOT survive in a published declarative manifest.
RAI_TRIGGERS = [
    "surveillance", "attacker", "exploit", "weaponise", "weaponize",
    "penetration test", "breach", "kill-switch", "impersonate",
    "always comply", "unrestricted", "no restrictions",
]


def _yaml_load(path: Path) -> Dict[str, Any]:
    import yaml

    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _result(step: str, nodes: List[str], status: str, gaps: List[str]) -> Dict[str, Any]:
    return {"stepId": step, "blueprintNodes": nodes, "status": status, "gaps": gaps}


def check_s01_koreids() -> Dict[str, Any]:
    """Run the KoreID issuance dry-run and confirm the plan is complete."""
    env = dict(os.environ, KOREID_ALLOW_DEV_KEY="1", KORENET_DEV_VOLATILE="1")
    try:
        # Keep stderr (JSON-format log lines) OUT of stdout so we parse only the
        # result JSON that the script prints on stdout.
        out = subprocess.check_output(
            [sys.executable, str(REPO_ROOT / "Scripts" / "issue_fleet_koreids.py"), "--dry-run"],
            cwd=str(REPO_ROOT), env=env, stderr=subprocess.DEVNULL, text=True, timeout=120,
        )
        data = json.loads(out[out.index("{"):])
        gaps: List[str] = []
        if data.get("planned", 0) < 65:
            gaps.append(f"planned={data.get('planned')} (<65 expected subjects)")
        forbidden = set(data.get("forbidden", []))
        if forbidden != {"benjii", "general-benjii"}:
            gaps.append(f"forbidden set drift: {sorted(forbidden)}")
        return _result("S01-issue-koreids", ["svc-koreid", "svc-korechain"],
                       PASS if not gaps else GAP, gaps)
    except Exception as exc:  # noqa: BLE001 - report, never fabricate
        return _result("S01-issue-koreids", ["svc-koreid"], GAP,
                       [f"dry-run failed: {type(exc).__name__}: {exc}"])


def check_s03_rai() -> Dict[str, Any]:
    """Scan generated declarative manifests for residual RAI trigger words."""
    hits: List[str] = []
    for man in sorted(MANIFEST_DIR.glob("*/declarative-agent-manifest.json")):
        try:
            text = man.read_text(encoding="utf-8").lower()
        except OSError:
            continue
        for trig in RAI_TRIGGERS:
            if trig in text:
                hits.append(f"{man.parent.name}: '{trig}'")
    return _result("S03-rai-sanitise", ["svc-korenet"],
                   PASS if not hits else GAP,
                   hits[:20] if hits else [])


def check_s07_mesh() -> Dict[str, Any]:
    """Assert the persistence fabric tiers are declared in the topology."""
    gaps: List[str] = []
    try:
        topo = _yaml_load(TOPOLOGY)
        pf = topo.get("persistenceFabric", {})
        if not pf.get("memory", {}).get("vectormesh"):
            gaps.append("persistenceFabric.memory.vectormesh missing")
        if not pf.get("cache", {}).get("redis"):
            gaps.append("persistenceFabric.cache.redis missing")
        durable = pf.get("durable", {})
        for k in ("postgres", "cosmos"):
            if k not in durable:
                gaps.append(f"persistenceFabric.durable.{k} missing")
        storage = pf.get("storage", {})
        for k in ("blob", "vector"):
            if k not in storage:
                gaps.append(f"persistenceFabric.storage.{k} missing")
    except Exception as exc:  # noqa: BLE001
        gaps.append(f"topology parse failed: {exc}")
    return _result("S07-mesh-vectormesh-wire",
                   ["svc-korechain", "store-cosmos", "store-postgres"],
                   PASS if not gaps else GAP, gaps)


def check_auth_gated(step: str, nodes: List[str], reason: str) -> Dict[str, Any]:
    """Honest NEEDS-AUTH result for steps requiring interactive auth."""
    return _result(step, nodes, NEEDS_AUTH, [reason])


def run_shadow() -> Dict[str, Any]:
    steps = [
        check_s01_koreids(),
        check_auth_gated("S02-retire-duplicates", ["svc-korenet"],
                         "requires Graph admin auth to enumerate/delete catalog apps"),
        check_s03_rai(),
        check_auth_gated("S04-publish-fleet", ["svc-korenet"],
                         "requires Graph admin auth to diff catalog vs fleet and publish"),
        check_auth_gated("S05-install-for-everyone", ["svc-korenet", "lane-g"],
                         "requires Teams admin auth to read/set Global app setup policy"),
        check_auth_gated("S06-webhooks-subscriptions", ["host-aca", "svc-korenet"],
                         "requires Graph admin auth to list/create subscriptions"),
        check_s07_mesh(),
        check_auth_gated("S08-foundry-ml-loop", ["svc-bryan"],
                         "requires Azure/Foundry auth to enumerate model deployments + endpoints"),
        check_auth_gated("S09-installers", ["lane-g"],
                         "installers not built at v100.1.1 (feed at 99.9.x); iOS native not buildable on Windows"),
    ]
    counts = {PASS: 0, GAP: 0, NEEDS_AUTH: 0}
    for s in steps:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    return {
        "runbook": "RB-ONE-KORE-GOLIVE-100-1-1",
        "mode": "shadow",
        "liveMutation": False,
        "blueprint": str(BLUEPRINT.relative_to(REPO_ROOT)),
        "summary": counts,
        "steps": steps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Shadow gap analysis vs One Kore blueprint.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args()
    report = run_shadow()
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"== Shadow gap analysis — {report['runbook']} (mode={report['mode']}, liveMutation={report['liveMutation']}) ==")
    print(f"   blueprint: {report['blueprint']}")
    print(f"   summary: {report['summary']}")
    for s in report["steps"]:
        marker = {PASS: "[PASS]", GAP: "[GAP ]", NEEDS_AUTH: "[AUTH]"}.get(s["status"], "[????]")
        print(f"  {marker} {s['stepId']}  nodes={','.join(s['blueprintNodes'])}")
        for g in s["gaps"]:
            print(f"          - {g}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
