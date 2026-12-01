#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""UETR + UV + KoreID unification orchestrator with fleet quorum and failover validation."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "evidence" / "uetr-uv-koreid-unification"
ARTIFACTS = REPO / "artifacts" / "uetr_uv_koreid_unification"

ORCHESTRATOR_ID = "uetr-uv-koreid-unification-v1"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_report(report: Dict[str, Any], output_json: str) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ts = _utcnow()[:10].replace("-", "")
    sealed = EVIDENCE / f"unification-{ts}-{uuid.uuid4().hex[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    out = Path(output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (EVIDENCE / "unification-latest.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )


def step_fleet_quorum(correlation_id: str) -> Dict[str, Any]:
    sys.path.insert(0, str(REPO))
    from korenet_infrastructure.sovereign.fleet_production_quorum import (
        build_fleet_quorum_envelope,
        load_fleet_quorum_config,
        validate_fleet_quorum_coverage,
        write_quorum_evidence,
    )

    cfg = load_fleet_quorum_config()
    ok, errors, summary = validate_fleet_quorum_coverage(cfg)
    envelope = build_fleet_quorum_envelope(
        correlation_id=correlation_id,
        orchestrator_id=ORCHESTRATOR_ID,
        active_phase="UETR_UV_KOREID_UNIFICATION",
        config=cfg,
    )
    evidence_path = write_quorum_evidence(envelope)
    return {
        "ok": ok,
        "errors": errors,
        "summary": summary,
        "envelope": envelope,
        "evidencePath": str(evidence_path),
        "exitCode": 0 if ok else 1,
    }


def step_sync_rails_orchestrator(correlation_id: str) -> Dict[str, Any]:
    cmd = [
        sys.executable,
        str(REPO / "Scripts/run_sync_rails_uetr_uv_orchestrator.py"),
        "--correlation-id",
        correlation_id,
    ]
    proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, timeout=600)
    return {
        "exitCode": proc.returncode,
        "stdout": proc.stdout[-4000:] if proc.stdout else "",
        "stderr": proc.stderr[-2000:] if proc.stderr else "",
    }


async def _async_backfill(limit: int, correlation_id: str) -> Dict[str, Any]:
    sys.path.insert(0, str(REPO))
    from korenet_infrastructure.uv_search import backfill_from_visibility_settlements

    return await backfill_from_visibility_settlements(
        correlation_id=correlation_id,
        limit=limit if limit > 0 else None,
    )


def step_backfill_visibility_settlements(
    *,
    limit: int,
    correlation_id: str,
    dry_run: bool,
) -> Dict[str, Any]:
    if dry_run:
        path = REPO / "config" / "portal" / "visibility_settlements.json"
        if not path.is_file():
            return {"exitCode": 1, "error": f"missing {path}"}
        payload = json.loads(path.read_text(encoding="utf-8"))
        settlements = payload.get("settlements") or []
        with_uetr = sum(1 for s in settlements if s.get("uetr"))
        return {
            "exitCode": 0,
            "dryRun": True,
            "sourcePath": str(path),
            "totalSettlements": len(settlements),
            "withUetr": with_uetr,
            "sampleLimit": limit or "all",
        }

    import asyncio

    report = asyncio.run(_async_backfill(limit, correlation_id))
    return {"exitCode": 0 if report.get("ok") else 1, "backfill": report}


async def _async_probe_search(sample_uetr: str, sample_kore_id: str) -> Dict[str, Any]:
    sys.path.insert(0, str(REPO))
    from korenet_infrastructure.uv_search import search_by_kore_id, search_by_uetr
    from korenet_infrastructure.uetr_search import search_by_uetr_with_failover

    out: Dict[str, Any] = {}
    if sample_uetr:
        out["uvSearch"] = await search_by_uetr(sample_uetr, source=ORCHESTRATOR_ID)
        out["uetrFailoverSearch"] = await search_by_uetr_with_failover(
            sample_uetr, source=ORCHESTRATOR_ID
        )
    if sample_kore_id:
        out["koreIdUvSearch"] = await search_by_kore_id(sample_kore_id, source=ORCHESTRATOR_ID)
    return out


def step_validate_search(
    *,
    sample_uetr: str,
    sample_kore_id: str,
) -> Dict[str, Any]:
    import asyncio

    probe = asyncio.run(_async_probe_search(sample_uetr, sample_kore_id))
    uv_ok = bool((probe.get("uvSearch") or {}).get("success"))
    return {"exitCode": 0, "probe": probe, "uvSearchable": uv_ok}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=ORCHESTRATOR_ID)
    parser.add_argument(
        "--correlation-id",
        default=os.getenv("CORRELATION_ID", str(uuid.uuid4())),
    )
    parser.add_argument("--execute", action="store_true", help="Run live backfill (not probe only)")
    parser.add_argument(
        "--backfill-limit",
        type=int,
        default=0,
        help="Limit visibility settlement backfill (0 = all with UETR)",
    )
    parser.add_argument(
        "--sample-uetr",
        default=os.getenv("UETR_UV_SAMPLE_UETR", ""),
        help="Optional UETR for post-backfill search probe",
    )
    parser.add_argument(
        "--sample-kore-id",
        default=os.getenv("UETR_UV_SAMPLE_KORE_ID", ""),
        help="Optional KoreID for post-backfill search probe",
    )
    parser.add_argument(
        "--skip-sync-rails",
        action="store_true",
        help="Skip LICK-sealed SyncRailsUETRUVOrchestrator step (when deps unavailable)",
    )
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "unification-latest.json"),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = not args.execute
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    report: Dict[str, Any] = {
        "orchestratorId": ORCHESTRATOR_ID,
        "correlationId": args.correlation_id,
        "mode": "dry_run_probe" if dry_run else "production_live",
        "startedAt": _utcnow(),
        "steps": {},
    }

    quorum = step_fleet_quorum(args.correlation_id)
    report["steps"]["fleetQuorum"] = quorum
    if quorum.get("exitCode", 0) != 0:
        report["status"] = "FAILED_FLEET_QUORUM"
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 1

    if not args.skip_sync_rails:
        sync_step = step_sync_rails_orchestrator(args.correlation_id)
        report["steps"]["syncRailsUetrUv"] = sync_step
        if sync_step.get("exitCode", 0) != 0:
            report["steps"]["syncRailsUetrUv"]["skippedAfterFailure"] = True
            report["warnings"] = report.get("warnings", []) + [
                "SyncRailsUETRUVOrchestrator failed; continuing with visibility backfill"
            ]

    backfill = step_backfill_visibility_settlements(
        limit=args.backfill_limit,
        correlation_id=args.correlation_id,
        dry_run=dry_run,
    )
    report["steps"]["visibilitySettlementsBackfill"] = backfill
    if backfill.get("exitCode", 0) != 0:
        report["status"] = "FAILED_BACKFILL"
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 1

    if args.sample_uetr or args.sample_kore_id:
        validate = step_validate_search(
            sample_uetr=args.sample_uetr,
            sample_kore_id=args.sample_kore_id,
        )
        report["steps"]["searchValidation"] = validate

    if dry_run:
        report["status"] = "PROBE_READY"
        report["operatorNext"] = [
            "Re-run with --execute to backfill visibility settlements into PG/UV failover store",
            "Optional: --backfill-limit 50 for staged backfill",
            "Optional: --sample-uetr <uuid> --sample-kore-id <kid> for post-run search probe",
            "Wire into remaining orchestrator: --include-uetr-uv-unification",
        ]
    else:
        report["status"] = "NOT_EVIDENCED"

    report["finishedAt"] = _utcnow()
    _write_report(report, args.output_json)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
