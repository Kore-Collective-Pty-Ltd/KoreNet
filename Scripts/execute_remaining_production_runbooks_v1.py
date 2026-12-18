#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Execute remaining production runbooks after sovereign cutover + liquidity deploy.

Assumes Batch A steps 1-2 are already sealed:
  - sovereign-cutover-v1 (CUTOVER_FULLY_COMPLETE)
  - sovereign-liquidity-production-deploy-v1 (PRODUCTION_CLOSED)

Runs (in order, fail-closed on hard steps):
  1. PNR preflight (+ optional kubectl SENTINEL_BEARER bootstrap)
  2. RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 Phase 0 (LIFE + PNR probe)
  3. [optional] Fleet manifest sync to cluster (Sync-FleetAgentManifestsToCluster.ps1)
  4. [optional] Master vault + topology hydrate (master_vault_hydrate_topology.py)
  5. RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 live (--execute)
  6. Batch B: ULL primary runbooks + RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001
  7. [optional] Godmode autonomous orchestrator (state-changing; off by default)

Dry-run (default): Phase 0 probe + prerequisite verification only.

Live execution requires --execute and PNR Armed (kill-switch disarmed).

Usage:
  export SENTINEL_BEARER="$(kubectl -n korenet get secret pnr-ops-auth \\
    -o jsonpath='{.data.SENTINEL_BEARER}' | base64 -d)"

  python3 Scripts/execute_remaining_production_runbooks_v1.py

  python3 Scripts/execute_remaining_production_runbooks_v1.py \\
    --execute \\
    --apex-sovereign-profile \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0 \\
    --refresh-portal-configmap \\
    --include-fleet-manifest-sync \\
    --include-master-vault-sync

Apex sovereign profile (default on for --execute) arms Omega777, Godmode, Eternal,
Supreme Satoshi, Genesis, LIFE, Celestial, Transcendental, Apex, Sovereign,
Primeval Grandmaster, Totality, Passport, Symbolic, Infinity, and
Omega-Ultra-Prime-Infinity+++ across all subprocess steps.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "evidence" / "remaining-production-orchestration"
ARTIFACTS = REPO / "artifacts" / "remaining_production_orchestration"

ORCHESTRATOR_ID = "remaining-production-runbooks-v1"

CONFIRM_CUSTOMER_VISIBLE = (
    "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
)
CONFIRM_FORCE_LIFT = (
    "CONFIRM RUNBOOK EXECUTION: RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001"
)

PRIOR_EVIDENCE = {
    "sovereign-cutover-v1": REPO / "evidence/sovereign-cutover-v1/run-summary-v1.json",
    "sovereign-liquidity-production-deploy-v1": REPO
    / "evidence/sovereign-liquidity/production-deploy-summary-v1.json",
}


def _load_sovereign_stack_helpers() -> tuple[Any, Any, Any, Any, Any]:
    sys.path.insert(0, str(REPO / "Scripts"))
    from sovereign_stack_protocols import (  # noqa: WPS433
        APEX_AUTH_TIERS,
        APEX_MAXIMUM_SOVEREIGN_STACK,
        apex_sovereign_enhancement_env,
        parse_sovereign_stack,
        sovereign_stack_parameters,
    )

    return (
        APEX_AUTH_TIERS,
        APEX_MAXIMUM_SOVEREIGN_STACK,
        apex_sovereign_enhancement_env,
        parse_sovereign_stack,
        sovereign_stack_parameters,
    )


def apply_apex_sovereign_profile(*, enabled: bool) -> dict[str, Any]:
    """Arm maximum apex sovereign stack env for orchestrator + child runbooks."""
    (
        apex_auth_tiers,
        apex_stack,
        apex_env_fn,
        parse_stack,
        stack_params_fn,
    ) = _load_sovereign_stack_helpers()

    if not enabled:
        return {
            "enabled": False,
            "stack": parse_stack(),
            "profile": "default",
        }

    env = apex_env_fn(list(apex_stack))
    os.environ.update(env)
    stack = parse_stack()
    params = stack_params_fn()
    return {
        "enabled": True,
        "profile": "apex-maximum-sovereign",
        "stack": stack,
        "authTiers": list(apex_auth_tiers),
        "parameters": params,
        "envKeys": sorted(env.keys()),
    }


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _decode_k8s_secret_b64(value: str) -> str:
    """Decode kubectl secret jsonpath output on Windows and Unix."""
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        return base64.b64decode(raw).decode("utf-8").strip()
    except Exception:
        return ""


def bootstrap_bearer_from_cluster() -> dict[str, Any]:
    """Best-effort: load pnr-ops-auth SENTINEL_BEARER when not already set."""
    if os.getenv("SENTINEL_BEARER") or os.getenv("PNR_BEARER_TOKEN"):
        return {"status": "SKIP", "reason": "bearer already in environment"}
    kubectl = subprocess.run(
        [
            "kubectl",
            "-n",
            "korenet",
            "get",
            "secret",
            "pnr-ops-auth",
            "-o",
            "jsonpath={.data.SENTINEL_BEARER}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if kubectl.returncode != 0 or not kubectl.stdout.strip():
        return {"status": "SKIP", "reason": "kubectl secret unavailable"}
    token = _decode_k8s_secret_b64(kubectl.stdout)
    if not token:
        return {"status": "SKIP", "reason": "empty token from secret"}
    os.environ["SENTINEL_BEARER"] = token
    os.environ.setdefault("PNR_BEARER_TOKEN", token)
    return {"status": "OK", "source": "kubectl:pnr-ops-auth:SENTINEL_BEARER"}


def check_pnr() -> dict[str, Any]:
    sys.path.insert(0, str(REPO / "Scripts"))
    from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

    return check_pnr_preflight()


def verify_prior_completion(report: dict[str, Any]) -> bool:
    checks: dict[str, Any] = {}
    ok = True
    for runbook_id, path in PRIOR_EVIDENCE.items():
        data = _load_json(path)
        if not data:
            checks[runbook_id] = {"ok": False, "reason": f"missing evidence: {path}"}
            ok = False
            continue
        status = (
            data.get("executionStatus")
            or data.get("overallStatus")
            or data.get("status")
        )
        if runbook_id == "sovereign-cutover-v1":
            good = status in ("CUTOVER_FULLY_COMPLETE", "CUTOVER_COMPLETE")
        elif runbook_id == "sovereign-liquidity-production-deploy-v1":
            good = status == "PRODUCTION_CLOSED" and data.get("spendable") is True
        else:
            good = bool(status)
        checks[runbook_id] = {"ok": good, "status": status, "path": str(path)}
        ok = ok and good
    report["priorCompletion"] = checks
    return ok


def run_python_script(
    script: Path,
    *,
    runbook_id: str,
    correlation_id: str,
    confirmation: str = "",
    extra_args: list[str] | None = None,
    env_extra: dict[str, str] | None = None,
    timeout_s: int = 7200,
) -> dict[str, Any]:
    if not script.is_file():
        return {"exitCode": 2, "error": f"missing script: {script}", "runbookId": runbook_id}
    cmd = [sys.executable, str(script)]
    if confirmation:
        cmd.extend(["--confirmation-phrase", confirmation])
    if "--correlation-id" not in (extra_args or []):
        cmd.extend(["--correlation-id", correlation_id])
    if extra_args:
        cmd.extend(extra_args)
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_RUNBOOK_ID": runbook_id,
        "KORENET_CORRELATION_ID": correlation_id,
        **(env_extra or {}),
    }
    if confirmation:
        env["KORENET_CONFIRMATION_PHRASE"] = confirmation
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_s,
    )
    result: dict[str, Any] = {
        "runbookId": runbook_id,
        "script": str(script.relative_to(REPO)),
        "exitCode": proc.returncode,
        "stderrTail": (proc.stderr or "")[-3000:],
    }
    try:
        result["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["stdoutTail"] = (proc.stdout or "")[-6000:]
    return result


def run_pwsh_script(
    script_rel: str,
    *,
    step_id: str,
    extra_args: list[str] | None = None,
    env_extra: dict[str, str] | None = None,
    timeout_s: int = 1800,
) -> dict[str, Any]:
    script = REPO / script_rel.replace("\\", "/")
    if not script.is_file():
        return {"stepId": step_id, "exitCode": 2, "error": f"missing script: {script}"}
    pwsh = "pwsh" if subprocess.run(["which", "pwsh"], capture_output=True).returncode == 0 else None
    if not pwsh:
        return {"stepId": step_id, "exitCode": 2, "error": "pwsh not found on PATH"}
    args = [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    if extra_args:
        args.extend(extra_args)
    proc = subprocess.run(
        args,
        cwd=str(REPO),
        env={**os.environ, **(env_extra or {})},
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_s,
    )
    return {
        "stepId": step_id,
        "script": script_rel,
        "exitCode": proc.returncode,
        "stdoutTail": (proc.stdout or "")[-4000:],
        "stderrTail": (proc.stderr or "")[-2000:],
    }


def _apex_env_extra() -> dict[str, str]:
    stack = os.getenv("KORENET_SOVEREIGN_STACK", "").strip()
    if not stack:
        return {}
    return {"KORENET_SOVEREIGN_STACK": stack}


def step_customer_visible_phase0(correlation_id: str) -> dict[str, Any]:
    return run_python_script(
        REPO / "Scripts/execute_customer_visible_full_stack_go_live_v1.py",
        runbook_id="RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1",
        correlation_id=correlation_id,
        confirmation=CONFIRM_CUSTOMER_VISIBLE,
        extra_args=["--phase0-only"],
        env_extra=_apex_env_extra(),
        timeout_s=600,
    )


def step_customer_visible_execute(
    correlation_id: str,
    *,
    refresh_configmap: bool,
    post_client_apps: bool,
) -> dict[str, Any]:
    extra = ["--execute"]
    if refresh_configmap:
        extra.append("--refresh-portal-configmap")
    if post_client_apps:
        extra.append("--post-client-apps")
    return run_python_script(
        REPO / "Scripts/execute_customer_visible_full_stack_go_live_v1.py",
        runbook_id="RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1",
        correlation_id=correlation_id,
        confirmation=CONFIRM_CUSTOMER_VISIBLE,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=3600,
    )


def step_fleet_manifest_sync() -> dict[str, Any]:
    return run_pwsh_script(
        "Scripts/Sync-FleetAgentManifestsToCluster.ps1",
        step_id="fleet-manifest-sync",
        env_extra=_apex_env_extra(),
    )


def step_master_vault_topology(correlation_id: str, *, skip_deploy: bool = True) -> dict[str, Any]:
    script = REPO / "Scripts/master_vault_hydrate_topology.py"
    extra: list[str] = ["--correlation-id", correlation_id]
    if skip_deploy:
        extra.append("--skip-deploy")
    return run_python_script(
        script,
        runbook_id="master-vault-topology-hydrate",
        correlation_id=correlation_id,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=3600,
    )


def step_batch_b_ull_and_force_lift(*, execute: bool) -> dict[str, Any]:
    extra = ["--include-circuit-breaker"]
    if execute:
        extra.append("--execute")
    stack = os.getenv("KORENET_SOVEREIGN_STACK", "").strip()
    if stack:
        extra.extend(["--sovereign-stack", stack])
    return run_python_script(
        REPO / "Scripts/execute_sovereign_stack_ull_and_force_lift.py",
        runbook_id="batch-b-ull-and-force-lift",
        correlation_id=str(uuid.uuid4()),
        confirmation=CONFIRM_FORCE_LIFT if execute else "",
        extra_args=extra,
        env_extra={
            **_apex_env_extra(),
            "KORENET_RUNBOOK_ID": "RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001",
            "KORENET_CONFIRMATION_PHRASE": CONFIRM_FORCE_LIFT if execute else "",
        },
        timeout_s=7200,
    )


def step_godmode_autonomous() -> dict[str, Any]:
    return run_python_script(
        REPO / "Scripts/execute_godmode_autonomous_orchestrator.py",
        runbook_id="godmode-autonomous-orchestrator",
        correlation_id=str(uuid.uuid4()),
        env_extra=_apex_env_extra(),
        timeout_s=14400,
    )


def step_bank_integrations_and_onboarding(
    correlation_id: str,
    *,
    execute: bool,
    include_full_onboarding: bool,
) -> dict[str, Any]:
    extra: list[str] = []
    if execute:
        extra.append("--execute")
    if include_full_onboarding:
        extra.append("--include-full-onboarding")
    return run_python_script(
        REPO / "Scripts/execute_bank_integrations_and_onboarding_v1.py",
        runbook_id="bank-integrations-and-onboarding-v1",
        correlation_id=correlation_id,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=14400,
    )


def step_uetr_uv_koreid_unification(
    correlation_id: str,
    *,
    execute: bool,
    backfill_limit: int = 0,
) -> dict[str, Any]:
    extra: list[str] = []
    if execute:
        extra.append("--execute")
    else:
        extra.append("--skip-sync-rails")
    if backfill_limit > 0:
        extra.extend(["--backfill-limit", str(backfill_limit)])
    return run_python_script(
        REPO / "Scripts/execute_uetr_uv_koreid_unification_v1.py",
        runbook_id="uetr-uv-koreid-unification-v1",
        correlation_id=correlation_id,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=7200,
    )


def step_unified_ecosystem_master(
    correlation_id: str,
    *,
    execute: bool,
) -> dict[str, Any]:
    extra: list[str] = []
    if execute:
        extra.append("--execute")
    return run_python_script(
        REPO / "Scripts/execute_unified_ecosystem_master_orchestrator_v1.py",
        runbook_id="unified-ecosystem-master-v1",
        correlation_id=correlation_id,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=14400,
    )


def step_ingress_tls_godaddy(
    correlation_id: str,
    *,
    execute: bool,
    verify_hosts: bool,
) -> dict[str, Any]:
    extra = ["--fix-manifests"]
    if execute:
        extra.append("--apply-cluster")
        if verify_hosts:
            extra.append("--verify-hosts")
        else:
            extra.append("--skip-verify")
    else:
        extra.append("--skip-verify")
    return run_python_script(
        REPO / "Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py",
        runbook_id="ensure-godaddy-wildcard-ingress-tls-v1",
        correlation_id=correlation_id,
        extra_args=extra,
        env_extra=_apex_env_extra(),
        timeout_s=3600,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=ORCHESTRATOR_ID)
    parser.add_argument(
        "--correlation-id",
        default=os.getenv(
            "KORENET_CORRELATION_ID", "e19d8754-dba6-4388-b485-7bc52e6374e0"
        ),
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Live mode: run customer-visible execute + Batch B (+ optional polish)",
    )
    parser.add_argument(
        "--skip-prior-check",
        action="store_true",
        help="Do not require cutover + liquidity evidence on disk",
    )
    parser.add_argument(
        "--skip-phase0",
        action="store_true",
        help="Skip customer-visible Phase 0 probe",
    )
    parser.add_argument(
        "--skip-customer-visible",
        action="store_true",
        help="Skip customer-visible --execute",
    )
    parser.add_argument(
        "--skip-batch-b",
        action="store_true",
        help="Skip ULL + force lift batch",
    )
    parser.add_argument(
        "--include-fleet-manifest-sync",
        action="store_true",
        help="Run Sync-FleetAgentManifestsToCluster.ps1 before customer-visible live",
    )
    parser.add_argument(
        "--include-master-vault-sync",
        action="store_true",
        help="Run master_vault_hydrate_topology.py before customer-visible live",
    )
    parser.add_argument(
        "--refresh-portal-configmap",
        action="store_true",
        help="Pass --refresh-portal-configmap to customer-visible execute",
    )
    parser.add_argument(
        "--post-client-apps",
        action="store_true",
        help="Pass --post-client-apps to customer-visible execute",
    )
    parser.add_argument(
        "--include-godmode-autonomous",
        action="store_true",
        help="Run execute_godmode_autonomous_orchestrator.py after Batch B (heavy)",
    )
    parser.add_argument(
        "--include-bank-integrations",
        action="store_true",
        help=(
            "Run bank integrations / activations / outstanding onboarding "
            "(execute_bank_integrations_and_onboarding_v1.py; full 43-agent fleet quorum)"
        ),
    )
    parser.add_argument(
        "--include-full-bank-onboarding",
        action="store_true",
        help="With --include-bank-integrations: run full 16-step onboarding for outstanding banks",
    )
    parser.add_argument(
        "--include-uetr-uv-unification",
        action="store_true",
        help=(
            "Run UETR + UV + KoreID unification "
            "(execute_uetr_uv_koreid_unification_v1.py; visibility settlement backfill + failover search)"
        ),
    )
    parser.add_argument(
        "--uetr-uv-backfill-limit",
        type=int,
        default=0,
        help="With --include-uetr-uv-unification: limit visibility settlement backfill count (0 = all)",
    )
    parser.add_argument(
        "--include-unified-ecosystem-master",
        action="store_true",
        help=(
            "Run unified ecosystem master (LIFE gate + General Benjii quorum + "
            "enhance/validate/cross-integrate/monitor/deploy/self-heal)"
        ),
    )
    parser.add_argument(
        "--include-ingress-tls-godaddy",
        action="store_true",
        help=(
            "Ensure GoDaddy wildcard full-chain TLS on all ingress manifests "
            "(wildcardcloudcert-fullchain; optional cluster apply with --execute)"
        ),
    )
    parser.add_argument(
        "--include-e2e-production",
        action="store_true",
        help="Run full e2e production orchestrator (General Benjii triad + payroll + TLS)",
    )
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "orchestration-latest.json"),
    )
    parser.add_argument(
        "--apex-sovereign-profile",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Arm maximum apex sovereign stack (Omega777, Godmode, Eternal, LIFE, "
            "Genesis, Supreme Satoshi, Celestial, Transcendental, Apex, Sovereign, "
            "Primeval Grandmaster, Totality, Passport, Symbolic, Infinity, "
            "Omega-Ultra-Prime-Infinity+++). Default: on for --execute, off for dry-run."
        ),
    )
    return parser.parse_args()


def _step_failed(step: dict[str, Any]) -> bool:
    return step.get("exitCode", 0) != 0


def main() -> int:
    args = parse_args()
    correlation_id = args.correlation_id
    execute = args.execute
    apex_enabled = args.apex_sovereign_profile
    if apex_enabled is None:
        apex_enabled = execute

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "orchestratorId": ORCHESTRATOR_ID,
        "correlationId": correlation_id,
        "mode": "production_live" if execute else "dry_run_probe",
        "startedAt": _utcnow(),
        "steps": {},
        "plannedSteps": [
            "pnrPreflight",
            "priorCompletionCheck",
            "customerVisiblePhase0",
            "fleetManifestSync (optional)",
            "masterVaultTopologySync (optional)",
            "customerVisibleExecute",
            "batchBUllAndForceLift",
            "bankIntegrationsAndOnboarding (optional)",
            "uetrUvKoreidUnification (optional)",
            "unifiedEcosystemMaster (optional)",
            "godmodeAutonomous (optional)",
        ],
    }

    report["sovereignStackProfile"] = apply_apex_sovereign_profile(enabled=apex_enabled)

    report["bearerBootstrap"] = bootstrap_bearer_from_cluster()

    pnr = check_pnr()
    report["pnrPreflight"] = pnr
    if execute and not pnr.get("allowed"):
        report["status"] = "BLOCKED_PNR"
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 2

    if not args.skip_prior_check:
        if not verify_prior_completion(report):
            report["status"] = "BLOCKED_PRIOR_INCOMPLETE"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 2

    if not args.skip_phase0:
        step = step_customer_visible_phase0(correlation_id)
        report["steps"]["customerVisiblePhase0"] = step
        if _step_failed(step):
            report["status"] = "FAILED_CUSTOMER_VISIBLE_PHASE0"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1
        life = (step.get("output") or {}).get("life") or {}
        if not life.get("ok") and not os.getenv("LIFE_ALLOW_AMBER"):
            report["status"] = "BLOCKED_LIFE"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 2

    if not execute:
        if args.include_bank_integrations:
            step = step_bank_integrations_and_onboarding(
                correlation_id,
                execute=False,
                include_full_onboarding=False,
            )
            report["steps"]["bankIntegrationsAndOnboarding"] = step
            if _step_failed(step):
                report["status"] = "FAILED_BANK_INTEGRATIONS_PROBE"
                report["finishedAt"] = _utcnow()
                _write_report(report, args.output_json)
                print(json.dumps(report, indent=2))
                return 1
        if args.include_uetr_uv_unification:
            step = step_uetr_uv_koreid_unification(
                correlation_id,
                execute=False,
                backfill_limit=args.uetr_uv_backfill_limit,
            )
            report["steps"]["uetrUvKoreidUnification"] = step
            if _step_failed(step):
                report["status"] = "FAILED_UETR_UV_UNIFICATION_PROBE"
                report["finishedAt"] = _utcnow()
                _write_report(report, args.output_json)
                print(json.dumps(report, indent=2))
                return 1
        if args.include_unified_ecosystem_master:
            step = step_unified_ecosystem_master(correlation_id, execute=False)
            report["steps"]["unifiedEcosystemMaster"] = step
            if _step_failed(step):
                report["status"] = "FAILED_UNIFIED_ECOSYSTEM_PROBE"
                report["finishedAt"] = _utcnow()
                _write_report(report, args.output_json)
                print(json.dumps(report, indent=2))
                return 1
        if args.include_ingress_tls_godaddy:
            step = step_ingress_tls_godaddy(
                correlation_id,
                execute=False,
                verify_hosts=False,
            )
            report["steps"]["ingressTlsGodaddy"] = step
            if _step_failed(step):
                report["status"] = "FAILED_INGRESS_TLS_PROBE"
                report["finishedAt"] = _utcnow()
                _write_report(report, args.output_json)
                print(json.dumps(report, indent=2))
                return 1
        if args.include_e2e_production:
            step = run_python_script(
                REPO / "Scripts/execute_e2e_production_orchestrator_v1.py",
                runbook_id="e2e-production-orchestrator-v1",
                correlation_id=correlation_id,
                extra_args=[],
                env_extra=_apex_env_extra(),
                timeout_s=14400,
            )
            report["steps"]["e2eProductionOrchestrator"] = step
            if _step_failed(step):
                report["status"] = "FAILED_E2E_PRODUCTION_PROBE"
                report["finishedAt"] = _utcnow()
                _write_report(report, args.output_json)
                print(json.dumps(report, indent=2))
                return 1
        report["status"] = "PHASE0_READY"
        report["operatorNext"] = [
            "Re-run with --execute to run customer-visible live + Batch B",
            "Use --apex-sovereign-profile to arm full Omega777/Godmode/Eternal/LIFE/Genesis/"
            "Supreme Satoshi/Celestial/Transcendental/Apex/Sovereign/Primeval Grandmaster/"
            "Totality/Passport/Symbolic/Infinity/Omega-Ultra-Prime-Infinity+++ stack",
            f'Confirmation: "{CONFIRM_CUSTOMER_VISIBLE}"',
            f'Confirmation: "{CONFIRM_FORCE_LIFT}"',
            "Optional: --include-fleet-manifest-sync --include-master-vault-sync",
            "Optional: --include-bank-integrations (43-agent fleet quorum + outstanding onboarding probe)",
            "Optional: --include-uetr-uv-unification (UETR + UV + KoreID persistence/search/failover probe)",
            "Optional: --include-unified-ecosystem-master (LIFE + General Benjii + full ecosystem probe)",
            "Optional: --include-ingress-tls-godaddy (GoDaddy wildcard full-chain manifest lint/fix)",
            "Optional: --include-e2e-production (full E2E orchestrator dry-run probe)",
        ]
        report["finishedAt"] = _utcnow()
        _write_report(report, args.output_json)
        print(json.dumps(report, indent=2))
        return 0

    if args.include_fleet_manifest_sync:
        step = step_fleet_manifest_sync()
        report["steps"]["fleetManifestSync"] = step
        if _step_failed(step):
            report["status"] = "FAILED_FLEET_MANIFEST_SYNC"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_master_vault_sync:
        step = step_master_vault_topology(correlation_id, skip_deploy=True)
        report["steps"]["masterVaultTopologySync"] = step
        if _step_failed(step):
            report["status"] = "FAILED_MASTER_VAULT_SYNC"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_customer_visible:
        step = step_customer_visible_execute(
            correlation_id,
            refresh_configmap=args.refresh_portal_configmap,
            post_client_apps=args.post_client_apps,
        )
        report["steps"]["customerVisibleExecute"] = step
        if _step_failed(step):
            report["status"] = "FAILED_CUSTOMER_VISIBLE_EXECUTE"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_batch_b:
        step = step_batch_b_ull_and_force_lift(execute=True)
        report["steps"]["batchBUllAndForceLift"] = step
        if _step_failed(step):
            report["status"] = "FAILED_BATCH_B"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_bank_integrations:
        step = step_bank_integrations_and_onboarding(
            correlation_id,
            execute=True,
            include_full_onboarding=args.include_full_bank_onboarding,
        )
        report["steps"]["bankIntegrationsAndOnboarding"] = step
        if _step_failed(step):
            report["status"] = "FAILED_BANK_INTEGRATIONS"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_uetr_uv_unification:
        step = step_uetr_uv_koreid_unification(
            correlation_id,
            execute=True,
            backfill_limit=args.uetr_uv_backfill_limit,
        )
        report["steps"]["uetrUvKoreidUnification"] = step
        if _step_failed(step):
            report["status"] = "FAILED_UETR_UV_UNIFICATION"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_unified_ecosystem_master:
        step = step_unified_ecosystem_master(correlation_id, execute=True)
        report["steps"]["unifiedEcosystemMaster"] = step
        if _step_failed(step):
            report["status"] = "FAILED_UNIFIED_ECOSYSTEM"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_ingress_tls_godaddy:
        step = step_ingress_tls_godaddy(
            correlation_id,
            execute=True,
            verify_hosts=True,
        )
        report["steps"]["ingressTlsGodaddy"] = step
        if _step_failed(step):
            report["status"] = "FAILED_INGRESS_TLS"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_e2e_production:
        step = run_python_script(
            REPO / "Scripts/execute_e2e_production_orchestrator_v1.py",
            runbook_id="e2e-production-orchestrator-v1",
            correlation_id=correlation_id,
            extra_args=["--execute"],
            env_extra=_apex_env_extra(),
            timeout_s=14400,
        )
        report["steps"]["e2eProductionOrchestrator"] = step
        if _step_failed(step):
            report["status"] = "FAILED_E2E_PRODUCTION"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    if args.include_godmode_autonomous:
        step = step_godmode_autonomous()
        report["steps"]["godmodeAutonomous"] = step
        if _step_failed(step):
            report["status"] = "FAILED_GODMODE_AUTONOMOUS"
            report["finishedAt"] = _utcnow()
            _write_report(report, args.output_json)
            print(json.dumps(report, indent=2))
            return 1

    report["status"] = "NOT_EVIDENCED"
    report["finishedAt"] = _utcnow()
    _write_report(report, args.output_json)
    print(json.dumps(report, indent=2))
    return 0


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


if __name__ == "__main__":
    raise SystemExit(main())
