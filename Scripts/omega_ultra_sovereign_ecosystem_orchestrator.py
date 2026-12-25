#!/usr/bin/env python3
"""
Omega sovereign ecosystem orchestrator - CLI entry point.

The default omega-ultra profile enhances, integrates, cross-integrates,
orchestrates, validates, monitors, and optionally deploys every KoreNet
module/component with sovereign-stack preflight.  The omega111-sentinel-supreme
profile is a separate read-only, five-lane verification profile for OmegaSupreme
Totality, Sentinel evidence/SLA/finality contracts, deployment wiring, and
optional live health probes.

Default profiles:
  omega-ultra:                 --parallel 50 --repeat 5
  omega111-sentinel-supreme:   --parallel 5 --repeat 1

Examples:
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --parallel 50 --repeat 5 --full-sovereign-stack
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --live-health --evidence-dir /tmp/kore-evidence
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --profile omega111-sentinel-supreme --parallel 5
  python Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py --profile omega111-sentinel-supreme --live-probes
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
from korenet_infrastructure.orchestration.omega111_sentinel_supreme import (  # noqa: E402
    PROFILE_NAME as OMEGA111_PROFILE_NAME,
    PROFILE_VERSION as OMEGA111_PROFILE_VERSION,
    Omega111SentinelSupremeConfig,
    Omega111SentinelSupremeOrchestrator,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Omega sovereign ecosystem orchestrator"
    )
    parser.add_argument(
        "--profile",
        choices=("omega-ultra", "omega111-sentinel-supreme"),
        default="omega-ultra",
        help="Execution profile (default: omega-ultra)",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=None,
        help="Parallel worker count (omega-ultra default: 50; omega111 default/max: 5)",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=None,
        help="Repeat cycle count (omega-ultra default: 5; omega111 default: 1)",
    )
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
        help="Probe live health during validation (API health for omega-ultra; Sentinel health for omega111)",
    )
    parser.add_argument(
        "--live-probes",
        action="store_true",
        help="omega111: probe live Sentinel and ledger-finality health endpoints",
    )
    parser.add_argument(
        "--sentinel-base-url",
        default=None,
        help="omega111: Sentinel base URL (default: https://sentinel.korenet.cloud)",
    )
    parser.add_argument(
        "--ledger-finality-base-url",
        default=None,
        help="omega111: ledger-finality base URL (default: https://ledger-finality.korenet.cloud)",
    )
    parser.add_argument(
        "--probe-timeout-seconds",
        type=float,
        default=5.0,
        help="omega111: live health probe timeout in seconds (default: 5)",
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
    args = parser.parse_args()
    if args.repeat is not None and args.repeat < 1:
        parser.error("--repeat must be at least 1")
    if args.probe_timeout_seconds <= 0:
        parser.error("--probe-timeout-seconds must be positive")
    if args.profile == "omega111-sentinel-supreme":
        if args.live_deploy:
            parser.error(
                "--live-deploy is not valid for omega111-sentinel-supreme; the profile is read-only"
            )
        if args.parallel is not None and not 1 <= args.parallel <= 5:
            parser.error(
                "omega111-sentinel-supreme parallel width must be between 1 and 5"
            )
    return args


def main() -> int:
    args = parse_args()

    if args.list_modules:
        modules = build_module_catalog()
        print(json.dumps({"module_count": len(modules), "modules": modules}, indent=2))
        return 0

    evidence_dir = args.evidence_dir
    if evidence_dir is None:
        artifact_dir = (
            "omega111_sentinel_supreme"
            if args.profile == "omega111-sentinel-supreme"
            else "omega_ultra_orchestration"
        )
        evidence_dir = REPO_ROOT / "artifacts" / artifact_dir
        evidence_dir.mkdir(parents=True, exist_ok=True)

    if args.profile == "omega111-sentinel-supreme":
        config111 = Omega111SentinelSupremeConfig(
            parallel=args.parallel if args.parallel is not None else 5,
            repeat=args.repeat if args.repeat is not None else 1,
            live_probes=args.live_probes or args.live_health,
            probe_timeout_seconds=args.probe_timeout_seconds,
            sentinel_base_url=args.sentinel_base_url,
            ledger_finality_base_url=args.ledger_finality_base_url,
            evidence_dir=evidence_dir,
            correlation_id=args.correlation_id
            or f"omega111-sentinel-supreme-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        )

        print("=" * 80)
        print("OMEGA111 SENTINEL SUPREME ORCHESTRATOR")
        print(f"Profile: {OMEGA111_PROFILE_NAME} v{OMEGA111_PROFILE_VERSION}")
        print(
            "Verification: "
            f"parallel={config111.parallel} repeat={config111.repeat} "
            f"behavioral_verification={config111.behavioral_verification} "
            f"live_probes={config111.live_probes} operationally_read_only=True"
        )
        print(f"correlationId: {config111.correlation_id}")
        print("=" * 80)

        report = Omega111SentinelSupremeOrchestrator(config111).run()

        print()
        print("SUMMARY")
        print("-" * 40)
        print(f"execution_id:       {report['execution_id']}")
        print(f"success:              {report['success']}")
        print(f"verification_level:   {report['verification_level']}")
        print(
            f"cycles:               {report['cycles_completed']}/{report['cycles_requested']}"
        )
        print(f"duration_seconds:     {report['duration_seconds']:.2f}")
        print(f"evidence_sha256:      {report['evidence_sha256']}")
        if report.get("evidence_pack_path"):
            print(f"evidence_pack:        {report['evidence_pack_path']}")
        print(f"evidence_dir:         {evidence_dir}")
        print("=" * 80)

        return 0 if report["success"] else 1

    config = OrchestratorConfig(
        parallel=max(1, args.parallel) if args.parallel is not None else 50,
        repeat=args.repeat if args.repeat is not None else 5,
        sovereign_stack=not args.no_sovereign_stack,
        live_deploy=args.live_deploy,
        live_health_checks=args.live_health,
        evidence_dir=evidence_dir,
        correlation_id=args.correlation_id
        or f"omega-ultra-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
    )

    print("=" * 80)
    print("OMEGA ULTRA SOVEREIGN ECOSYSTEM ORCHESTRATOR")
    print(f"Tier: {OMEGA_ULTRA_TIER} v{VERSION}")
    print(
        f"Profile: parallel={config.parallel} repeat={config.repeat} sovereign_stack={config.sovereign_stack}"
    )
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
    print(
        f"cycles:             {report['cycles_completed']}/{report['cycles_requested']}"
    )
    print(f"duration_seconds:   {report['duration_seconds']:.2f}")
    print(f"evidence_dir:       {evidence_dir}")

    if report.get("sovereign_stack_preflight"):
        print(
            f"sovereign_phases:   {len(report['sovereign_stack_preflight']['phases'])}"
        )

    print("=" * 80)

    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
