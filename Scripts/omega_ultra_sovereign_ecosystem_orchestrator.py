#!/usr/bin/env python3
"""
Omega Ultra Sovereign Ecosystem Orchestrator - CLI entry point.

Enhance, integrate, cross-integrate, orchestrate, validate, monitor, and deploy
every KoreNet module/component through Omega Ultra tier with full sovereign stack
preflight.

Default profile: --parallel 50 --repeat 5

Examples:
<<<<<<< Updated upstream
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --parallel 50 --repeat 5 --full-sovereign-stack
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --live-health --evidence-dir /tmp/kore-evidence
=======
  python scripts/omega_ultra_sovereign_ecosystem_orchestrator.py
  python scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --parallel 50 --repeat 5 --full-sovereign-stack
  python scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --live-health --evidence-dir /tmp/kore-evidence
>>>>>>> Stashed changes
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.orchestration.omega_ultra_ecosystem_orchestrator import (  # noqa: E402
    OMEGA_ULTRA_TIER,
    VERSION,
    OmegaUltraEcosystemOrchestrator,
    OrchestratorConfig,
    build_module_catalog,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Omega Ultra sovereign ecosystem orchestrator")
    parser.add_argument("--parallel", type=int, default=50, help="Parallel worker count (default: 50)")
    parser.add_argument("--repeat", type=int, default=5, help="Repeat full 7-step cycle count (default: 5)")
    parser.add_argument(
        "--full-sovereign-stack",
        action="store_true",
        default=True,
        help="Include sovereign stack preflight (PR-14..15) (default: on)",
    )
    parser.add_argument(
        "--no-sovereign-stack",
        action="store_true",
        help="Skip sovereign stack preflight block",
    )
    parser.add_argument(
        "--live-deploy",
        action="store_true",
        help="Execute TLS sync + helm umbrella deploy (requires kubectl/az)",
    )
    parser.add_argument(
        "--live-health",
        action="store_true",
        help="Probe https://api.korenet.cloud/health/ready during VALIDATE",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=None,
        help="Directory for LICK-signed JSON evidence artifacts",
    )
    parser.add_argument(
        "--correlation-id",
        default=None,
        help="correlationId for structured logs and evidence",
    )
    parser.add_argument(
        "--list-modules",
        action="store_true",
        help="Print discovered module catalog and exit",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.list_modules:
        modules = build_module_catalog()
        print(json.dumps({"module_count": len(modules), "modules": modules}, indent=2))
        return 0

    evidence_dir = args.evidence_dir
    if evidence_dir is None:
        evidence_dir = REPO_ROOT / "artifacts" / "omega_ultra_orchestration"
        evidence_dir.mkdir(parents=True, exist_ok=True)

    config = OrchestratorConfig(
        parallel=max(1, args.parallel),
        repeat=max(1, args.repeat),
        sovereign_stack=not args.no_sovereign_stack,
        live_deploy=args.live_deploy,
        live_health_checks=args.live_health,
        evidence_dir=evidence_dir,
        correlation_id=args.correlation_id or f"omega-ultra-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
    )

    print("=" * 80)
    print("OMEGA ULTRA SOVEREIGN ECOSYSTEM ORCHESTRATOR")
    print(f"Tier: {OMEGA_ULTRA_TIER} v{VERSION}")
    print(f"Profile: parallel={config.parallel} repeat={config.repeat} sovereign_stack={config.sovereign_stack}")
    print(f"Modules: {len(build_module_catalog())}")
    print(f"correlationId: {config.correlation_id}")
    print("=" * 80)

    orchestrator = OmegaUltraEcosystemOrchestrator(config)
    report = orchestrator.run()

    print()
    print("SUMMARY")
    print("-" * 40)
    print(f"execution_id:     {report['execution_id']}")
    print(f"success:            {report['success']}")
    print(f"cycles:             {report['cycles_completed']}/{report['cycles_requested']}")
    print(f"duration_seconds:   {report['duration_seconds']:.2f}")
    print(f"evidence_dir:       {evidence_dir}")

    if report.get("sovereign_stack_preflight"):
        print(f"sovereign_phases:   {len(report['sovereign_stack_preflight']['phases'])}")

    print("=" * 80)

    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
