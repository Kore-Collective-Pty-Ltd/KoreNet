"""CLI entry point: ``python -m supernode_autoops [--dry-run] [--no-probes]``.

Runs one reconciliation cycle and exits; the Kubernetes CronJob provides the
schedule, so the controller keeps running after any interactive session ends.
Exit codes: 0 cycle completed (or halted by the kill-switch), 1 a sink or
publish failure, 2 invalid registry.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

from .controller import Settings, run_cycle
from .events import EventPublisher
from .gates import read_kill_switch
from .omegaprime import OmegaPrimeSink
from .probes import probe

REGISTRY_REL = Path("config/supernodes/supernode-registry.v1.yaml")
MATRIX_REL = Path("config/supernodes/certification-matrix.v1.json")


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in ("1", "true", "yes")


def _default(rel: Path) -> Path:
    here = Path(__file__).resolve()
    candidates = [Path("/app") / rel]
    if len(here.parents) > 3:
        candidates.append(here.parents[3] / rel)
    return next((c for c in candidates if c.exists()), candidates[0])


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--registry",
        type=Path,
        default=os.environ.get("AUTOOPS_REGISTRY_PATH") or _default(REGISTRY_REL),
    )
    p.add_argument(
        "--matrix",
        type=Path,
        default=os.environ.get("AUTOOPS_MATRIX_PATH") or _default(MATRIX_REL),
    )
    p.add_argument("--no-probes", action="store_true", help="skip health probes")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="no OmegaPrime or Service Bus writes; gate treated as observe-only",
    )
    p.add_argument("--output", type=Path, help="write the cycle report JSON here")
    p.add_argument(
        "--intel",
        action="store_true",
        help="KoreNode Intelligence Engine: compute the read-only estate "
             "assessment and exit (no probes, no work orders, no writes)",
    )
    p.add_argument(
        "--state",
        type=Path,
        default=None,
        help="optional infrastructure-state.v1.json to merge stage data",
    )
    args = p.parse_args(argv)

    if args.intel:
        from .intel import run_intel

        report = run_intel(
            Path(args.registry),
            Path(args.matrix) if args.matrix else None,
            Path(args.state) if args.state else None,
        )
        text = json.dumps(report, indent=2, default=str)
        if args.output:
            args.output.write_text(text + "\n", encoding="utf-8")
        sys.stdout.write(text + "\n")
        return 0

    settings = Settings(
        registry_path=Path(args.registry),
        matrix_path=Path(args.matrix) if args.matrix else None,
        probe_suffixes=tuple(
            s.strip()
            for s in os.environ.get("AUTOOPS_PROBE_SUFFIXES", "korenet.cloud").split(
                ","
            )
            if s.strip()
        ),
        probe_enabled=not args.no_probes and _bool("AUTOOPS_PROBES_ENABLED", True),
        cert_warn_days=int(os.environ.get("AUTOOPS_CERT_WARN_DAYS", "21")),
        cert_critical_days=int(os.environ.get("AUTOOPS_CERT_CRITICAL_DAYS", "7")),
        max_work_orders=int(os.environ.get("AUTOOPS_MAX_WORKORDERS", "25")),
        work_orders_enabled=not args.dry_run
        and _bool("AUTOOPS_WORKORDERS_ENABLED", True),
    )
    timeout = float(os.environ.get("AUTOOPS_PROBE_TIMEOUT_S", "8"))
    sb = "" if args.dry_run else os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "")
    publisher = EventPublisher(sb, stream=sys.stderr)
    if _bool("AUTOOPS_REQUIRE_EVENTBUS", False) and not publisher.enabled():
        sys.stderr.write(
            "AUTOOPS_REQUIRE_EVENTBUS=1 but Service Bus is not configured\n"
        )
        return 1
    sink = (
        None
        if args.dry_run
        else OmegaPrimeSink(
            os.environ.get("OMEGAPRIME_URL", ""),
            program_id=os.environ.get("OMEGAPRIME_PROGRAM_ID", "OMEGAPRIME"),
        )
    )
    result = run_cycle(
        settings,
        gate=lambda: read_kill_switch(
            os.environ.get("PNR_STATUS_URL", ""),
            os.environ.get("PNR_STATUS_TOKEN", ""),
            required=_bool("PNR_REQUIRED", True),
        ),
        probe_fn=lambda t: probe(t, timeout=timeout),
        sink=sink,
        publisher=publisher,
    )
    text = json.dumps(result.report, indent=2, default=str)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
