#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run sovereign ecosystem orchestrator go-live cycle (LIVE BPM + parallel apply)."""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.services.ecosystem_parallel_apply import apply_parallel_ecosystem
from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
    _load_registry,
    ecosystem_health,
    monitor,
    orchestrate,
)


def _phase_ok(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False
    return bool(payload.get("success", payload.get("valid", True)))


def main() -> int:
    os.environ.setdefault("KORENET_API_URL", "https://api.korenet.cloud")
    cid = f"ECOSYSTEM-GOLIVE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    reg = _load_registry()
    phases = reg.get("orchestrationPhases") or []
    parallel_cfg = reg.get("parallelApply") or {}
    parallel = int(parallel_cfg.get("parallel", 40))
    repeat = int(parallel_cfg.get("repeat", 5))

    print("=" * 72)
    print("SOVEREIGN ECOSYSTEM ORCHESTRATOR - GO-LIVE")
    print(f"correlationId: {cid}")
    print(f"apiBase: {os.environ.get('KORENET_API_URL')}")
    print(f"phases: {phases}")
    print(f"parallelApply: workers={parallel} repeat={repeat}")
    print("=" * 72)

    outcomes: dict = {"correlationId": cid, "workflows": {}}

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            pool.submit(ecosystem_health, correlation_id=cid): "health",
            pool.submit(
                orchestrate,
                correlation_id=cid,
                phases=phases,
            ): "orchestrate",
            pool.submit(
                apply_parallel_ecosystem,
                correlation_id=cid,
                parallel=parallel,
                repeat=repeat,
            ): "apply_parallel",
        }
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                outcomes["workflows"][name] = fut.result()
            except Exception as exc:
                outcomes["workflows"][name] = {"success": False, "error": str(exc)}

    mon = {}
    try:
        mon = monitor(correlation_id=cid)
    except Exception as exc:
        mon = {"success": False, "error": str(exc)}
    outcomes["workflows"]["monitor"] = mon

    orch = outcomes["workflows"].get("orchestrate") or {}
    apply = outcomes["workflows"].get("apply_parallel") or {}
    health = outcomes["workflows"].get("health") or {}

    summary = {
        "correlationId": cid,
        "healthStatus": health.get("status"),
        "orchestrateSuccess": orch.get("success"),
        "orchestrationId": orch.get("orchestrationId"),
        "bpmSuccess": (orch.get("bpm") or {}).get("success"),
        "phaseResults": {
            k: _phase_ok(v)
            for k, v in (orch.get("results") or {}).items()
        },
        "applyParallelSuccess": apply.get("success"),
        "applyPassRate": apply.get("passRate"),
        "applyTotalPassed": apply.get("totalPassed"),
        "applyTotalFailed": apply.get("totalFailed"),
        "monitorAlerts": mon.get("alerts"),
        "lifeArmedForCutover": (mon.get("life") or {}).get("armedForCutover"),
    }
    outcomes["summary"] = summary

    out_dir = REPO_ROOT / "artifacts" / "ecosystem_orchestration"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{cid}.json"
    out_path.write_text(json.dumps(outcomes, indent=2, default=str), encoding="utf-8")

    print()
    print("SUMMARY")
    print("-" * 40)
    print(json.dumps(summary, indent=2))
    print(f"evidence: {out_path}")

    ok = bool(
        summary.get("orchestrateSuccess")
        and summary.get("applyParallelSuccess")
        and not summary.get("monitorAlerts")
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
