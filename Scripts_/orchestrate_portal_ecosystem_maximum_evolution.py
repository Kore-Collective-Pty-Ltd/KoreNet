#!/usr/bin/env python3
"""Orchestrate portal ecosystem maximum evolution - validate/monitor/deploy x 3 cycles.

Usage:
  python Scripts/orchestrate_portal_ecosystem_maximum_evolution.py
  python Scripts/orchestrate_portal_ecosystem_maximum_evolution.py --repeat 3 --json
  python Scripts/orchestrate_portal_ecosystem_maximum_evolution.py --full-orchestrate
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_SHARED = _REPO / "services" / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from portal_ecosystem_orchestrator import (  # noqa: E402
    orchestrate_cycle,
    orchestrate_triple_validate_monitor_deploy,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Portal ecosystem maximum evolution orchestrator")
    parser.add_argument("--repeat", type=int, default=3, help="Validate/monitor/deploy cycles")
    parser.add_argument(
        "--full-orchestrate",
        action="store_true",
        help="Run full ENHANCE->VALIDATE->CROSS_INTEGRATE->MONITOR->DEPLOY before triple cycle",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON only")
    parser.add_argument("--correlation-id", default="", help="Correlation ID override")
    args = parser.parse_args()

    cid = args.correlation_id or str(uuid.uuid4())
    results: dict = {"correlationId": cid, "repeat": args.repeat}

    if args.full_orchestrate:
        results["fullOrchestration"] = orchestrate_cycle(correlation_id=cid)

    results["tripleCycle"] = orchestrate_triple_validate_monitor_deploy(
        correlation_id=cid,
        repeat=args.repeat,
    )

    success = results["tripleCycle"].get("success", False)
    results["overallSuccess"] = success

    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        print(f"correlationId={cid}")
        print(f"cycles={args.repeat} allValid={results['tripleCycle'].get('allCyclesValid')}")
        for cycle in results["tripleCycle"].get("cycleResults") or []:
            n = cycle.get("cycle")
            print(
                f"  cycle {n}: valid={cycle.get('valid')} "
                f"monitor={cycle.get('monitorStatus')} deploy={cycle.get('deploySuccess')}"
            )
        print(f"overallSuccess={success}")

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
