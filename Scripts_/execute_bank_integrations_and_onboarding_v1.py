#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Bank integrations, activations, and outstanding account onboarding orchestrator.

Runs fail-closed steps under full fleet production quorum (all 43 agents including
Sovereign Cloud, Admiral Togo, Eternal Dragon Kingdom, Emperor Satoshi, King Kong,
Hachiko, Tokoloshe, General Benjii, MASS, KoreNet Prime, and the rest of the fleet).

Steps (default order):
  1. Fleet quorum envelope + coverage validation
  2. Probe welcome-pack onboarding status (outstanding vs complete)
  3. SA bank activation bundle (FNB OD, treasury link, CoreLedger audit)
  4. Global sovereign activations (overdraft, cards, pools, unity, credentials)
  5. Backfill / re-initiate outstanding bank onboarding workflows
  6. Full sovereign bank onboarding for outstanding slugs only (optional)

Dry-run (default): probe + quorum only; no state-changing API calls.

Usage:
  python3 Scripts/execute_bank_integrations_and_onboarding_v1.py \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0

  python3 Scripts/execute_bank_integrations_and_onboarding_v1.py \\
    --execute \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0 \\
    --include-full-onboarding \\
    --banks standard-bank,fnb,absa,capitec
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "evidence" / "bank-integrations-orchestration"
ARTIFACTS = REPO / "artifacts" / "bank_integrations_orchestration"
ORCHESTRATOR_ID = "bank-integrations-and-onboarding-v1"

sys.path.insert(0, str(REPO))


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_quorum_helpers() -> tuple[Any, Any, Any, Any]:
    from korenet_infrastructure.sovereign.fleet_production_quorum import (  # noqa: WPS433
        agents_for_bank_step,
        build_fleet_quorum_envelope,
        load_fleet_quorum_config,
        validate_fleet_quorum_coverage,
        write_quorum_evidence,
    )

    return (
        agents_for_bank_step,
        build_fleet_quorum_envelope,
        load_fleet_quorum_config,
        validate_fleet_quorum_coverage,
        write_quorum_evidence,
    )


def step_fleet_quorum(correlation_id: str) -> dict[str, Any]:
    (
        _agents_for_bank_step,
        build_envelope,
        load_config,
        validate_coverage,
        write_evidence,
    ) = _load_quorum_helpers()
    cfg = load_config()
    ok, errors, summary = validate_coverage(cfg)
    envelope = build_envelope(
        correlation_id=correlation_id,
        orchestrator_id=ORCHESTRATOR_ID,
        active_phase="BANK_INTEGRATION",
        config=cfg,
    )
    evidence_path = write_evidence(envelope)
    return {
        "exitCode": 0 if ok else 2,
        "quorumValid": ok,
        "quorumErrors": errors,
        "summary": summary,
        "evidencePath": str(evidence_path),
        "envelope": envelope,
    }


def _run_script(
    script: Path,
    *,
    step_id: str,
    correlation_id: str,
    extra_args: list[str] | None = None,
    timeout_s: int = 7200,
) -> dict[str, Any]:
    if not script.is_file():
        return {"stepId": step_id, "exitCode": 2, "error": f"missing script: {script}"}
    cmd = [sys.executable, str(script), "--correlation-id", correlation_id]
    if extra_args:
        cmd.extend(extra_args)
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env={
            **os.environ,
            "REPO_ROOT": str(REPO),
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_RUNBOOK_ID": ORCHESTRATOR_ID,
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_s,
    )
    result: dict[str, Any] = {
        "stepId": step_id,
        "script": str(script.relative_to(REPO)),
        "exitCode": proc.returncode,
        "stderrTail": (proc.stderr or "")[-3000:],
    }
    try:
        result["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["stdoutTail"] = (proc.stdout or "")[-6000:]
    return result


def step_probe_outstanding(correlation_id: str, *, bank_filter: str) -> dict[str, Any]:
    script = REPO / "Scripts" / "probe_outstanding_bank_onboarding_v1.py"
    extra = ["--output-json", str(ARTIFACTS / "outstanding-banks-latest.json")]
    if bank_filter:
        extra.extend(["--banks", bank_filter])
    return _run_script(
        script,
        step_id="probeOutstanding",
        correlation_id=correlation_id,
        extra_args=extra,
        timeout_s=900,
    )


def step_sa_bank_activation(*, dry_run: bool) -> dict[str, Any]:
    script = REPO / "Scripts" / "complete_sovereign_sa_bank_activation.py"
    extra = ["--skip-deploy"]
    if dry_run:
        extra.append("--dry-run")
    proc = subprocess.run(
        [sys.executable, str(script), *extra],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        check=False,
        timeout=3600,
    )
    result: dict[str, Any] = {
        "stepId": "saBankActivation",
        "script": str(script.relative_to(REPO)),
        "exitCode": proc.returncode,
        "stderrTail": (proc.stderr or "")[-2000:],
    }
    try:
        result["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["stdoutTail"] = (proc.stdout or "")[-4000:]
    return result


def step_global_activations(correlation_id: str, *, dry_run: bool, bank_filter: str) -> dict[str, Any]:
    script = REPO / "scripts" / "run_sovereign_stack_global_activations.py"
    extra = ["--mode", "all", "--skip-deploy"]
    if dry_run:
        extra.append("--dry-run")
    if bank_filter:
        extra.extend(["--banks", bank_filter])
    return _run_script(
        script,
        step_id="globalActivations",
        correlation_id=correlation_id,
        extra_args=extra,
        timeout_s=7200,
    )


def step_onboarding_backfill(
    correlation_id: str,
    *,
    dry_run: bool,
    bank_filter: str,
    outstanding_only: bool,
) -> dict[str, Any]:
    script = REPO / "Scripts" / "backfill_sovereign_bank_onboarding_orchestration.py"
    extra: list[str] = []
    if dry_run:
        extra.append("--dry-run")
    if bank_filter:
        extra.extend(["--banks", bank_filter])
    if outstanding_only:
        outstanding_path = ARTIFACTS / "outstanding-banks-latest.json"
        if outstanding_path.is_file():
            data = json.loads(outstanding_path.read_text(encoding="utf-8"))
            slugs = data.get("outstandingSlugs") or []
            if slugs:
                extra.extend(["--banks", ",".join(slugs)])
            elif data.get("outstandingCount", 0) == 0:
                return {
                    "stepId": "onboardingBackfill",
                    "exitCode": 0,
                    "skipped": True,
                    "reason": "no_outstanding_banks",
                }
    return _run_script(
        script,
        step_id="onboardingBackfill",
        correlation_id=correlation_id,
        extra_args=extra,
        timeout_s=7200,
    )


def step_full_onboarding(
    correlation_id: str,
    *,
    dry_run: bool,
    bank_filter: str,
    outstanding_only: bool,
) -> dict[str, Any]:
    script = REPO / "Scripts" / "run_full_sovereign_bank_onboarding_all.py"
    extra: list[str] = []
    if dry_run:
        extra.append("--dry-run")
    banks = bank_filter
    if outstanding_only and not banks:
        outstanding_path = ARTIFACTS / "outstanding-banks-latest.json"
        if outstanding_path.is_file():
            data = json.loads(outstanding_path.read_text(encoding="utf-8"))
            slugs = data.get("outstandingSlugs") or []
            if not slugs:
                return {
                    "stepId": "fullBankOnboarding",
                    "exitCode": 0,
                    "skipped": True,
                    "reason": "no_outstanding_banks",
                }
            banks = ",".join(slugs)
    if banks:
        extra.extend(["--banks", banks])
    return _run_script(
        script,
        step_id="fullBankOnboarding",
        correlation_id=correlation_id,
        extra_args=extra,
        timeout_s=14400,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=ORCHESTRATOR_ID)
    parser.add_argument(
        "--correlation-id",
        default=os.getenv("KORENET_CORRELATION_ID", str(uuid.uuid4())),
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Live mode: run activations and onboarding (not dry-run)",
    )
    parser.add_argument(
        "--banks",
        default="",
        help="Comma-separated welcome-pack slugs (default: all / probe-driven)",
    )
    parser.add_argument(
        "--skip-sa-activation",
        action="store_true",
        help="Skip complete_sovereign_sa_bank_activation.py",
    )
    parser.add_argument(
        "--skip-global-activations",
        action="store_true",
        help="Skip run_sovereign_stack_global_activations.py",
    )
    parser.add_argument(
        "--skip-onboarding-backfill",
        action="store_true",
        help="Skip backfill_sovereign_bank_onboarding_orchestration.py",
    )
    parser.add_argument(
        "--include-full-onboarding",
        action="store_true",
        help="Run full sovereign bank onboarding for outstanding slugs",
    )
    parser.add_argument(
        "--all-banks-onboarding",
        action="store_true",
        help="Onboard all welcome-pack banks (ignore outstanding-only filter)",
    )
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "orchestration-latest.json"),
    )
    return parser.parse_args()


def _write_report(report: dict[str, Any], output_json: str) -> None:
    ts = _utcnow()[:10].replace("-", "")
    sealed = EVIDENCE / f"orchestration-{ts}-{uuid.uuid4().hex[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    out = Path(output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (EVIDENCE / "orchestration-latest.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    args = parse_args()
    correlation_id = args.correlation_id
    execute = args.execute
    dry_run = not execute
    outstanding_only = not args.all_banks_onboarding

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "orchestratorId": ORCHESTRATOR_ID,
        "correlationId": correlation_id,
        "mode": "production_live" if execute else "dry_run_probe",
        "startedAt": _utcnow(),
        "steps": {},
        "fleetQuorum": {},
    }

    quorum = step_fleet_quorum(correlation_id)
    report["fleetQuorum"] = quorum
    report["steps"]["fleetQuorum"] = quorum
    if quorum.get("exitCode", 0) != 0:
        report["status"] = "BLOCKED_FLEET_QUORUM"
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 2

    probe = step_probe_outstanding(correlation_id, bank_filter=args.banks)
    report["steps"]["probeOutstanding"] = probe
    if probe.get("exitCode", 0) != 0 and not dry_run:
        report["status"] = "FAILED_PROBE"
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 1

    if dry_run:
        report["status"] = "PROBE_READY"
        report["operatorNext"] = [
            "Re-run with --execute to activate SA banks, global activations, and onboard outstanding accounts",
            "Optional: --include-full-onboarding for full 16-step pipeline on outstanding slugs",
            "Optional: --banks standard-bank,fnb,absa for partial corridor activation",
            "Fleet quorum covers all 43 agents (Sovereign Cloud, Admiral Togo, Eternal Dragon Kingdom, "
            "Emperor Satoshi, King Kong, Hachiko, Tokoloshe, General Benjii, MASS, KoreNet Prime, ...)",
        ]
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 0

    if not args.skip_sa_activation:
        step = step_sa_bank_activation(dry_run=False)
        report["steps"]["saBankActivation"] = step
        if step.get("exitCode", 0) != 0:
            report["status"] = "FAILED_SA_ACTIVATION"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_global_activations:
        step = step_global_activations(
            correlation_id,
            dry_run=False,
            bank_filter=args.banks,
        )
        report["steps"]["globalActivations"] = step
        if step.get("exitCode", 0) != 0:
            report["status"] = "FAILED_GLOBAL_ACTIVATIONS"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_onboarding_backfill:
        step = step_onboarding_backfill(
            correlation_id,
            dry_run=False,
            bank_filter=args.banks,
            outstanding_only=outstanding_only,
        )
        report["steps"]["onboardingBackfill"] = step
        if step.get("exitCode", 0) != 0 and not step.get("skipped"):
            report["status"] = "FAILED_ONBOARDING_BACKFILL"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_full_onboarding:
        step = step_full_onboarding(
            correlation_id,
            dry_run=False,
            bank_filter=args.banks,
            outstanding_only=outstanding_only,
        )
        report["steps"]["fullBankOnboarding"] = step
        if step.get("exitCode", 0) != 0 and not step.get("skipped"):
            report["status"] = "FAILED_FULL_ONBOARDING"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    report["status"] = "NOT_EVIDENCED"
    report["finishedAt"] = _utcnow()
    _write_report(report, args.output_json)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
