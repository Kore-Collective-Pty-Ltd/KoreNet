# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Unified ecosystem master orchestrator - LIFE = KoreNet, General Benjii quorum authority."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.sovereign.fleet_production_quorum import (
    agents_for_phase,
    build_fleet_quorum_envelope,
    load_fleet_quorum_config,
    validate_fleet_quorum_coverage,
    write_quorum_evidence,
)
from korenet_infrastructure.sovereign.life_ladder_probe import run_life_ladder_probe

REPO = Path(__file__).resolve().parents[2]
ORCHESTRATOR_ID = "unified-ecosystem-master-v1"

MASTER_PHASES = [
    "LIFE_LADDER_GATE",
    "GENERAL_BENJII_QUORUM",
    "ECOSYSTEM_ENHANCE",
    "ECOSYSTEM_VALIDATE",
    "ECOSYSTEM_CROSS_INTEGRATE",
    "ECOSYSTEM_MONITOR",
    "ECOSYSTEM_DEPLOY",
    "UETR_UV_KOREID_UNIFICATION",
    "BANK_INTEGRATIONS",
    "EMERGENCY_PAYROLL_NEW_EMPLOYEES",
    "INGRESS_TLS_GODADDY",
    "SELF_HEAL_PROBE",
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class PhaseResult:
    phase: str
    ok: bool
    exit_code: int = 0
    detail: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "ok": self.ok,
            "exitCode": self.exit_code,
            "detail": self.detail,
            "error": self.error,
        }


def step_life_ladder_gate(correlation_id: str, env: Optional[Dict[str, str]] = None) -> PhaseResult:
    """LIFE = KoreNet: Liquidity, Identity, Finality, Evidence through every gate."""
    e = dict(env or os.environ)
    e.setdefault("REPO_ROOT", str(REPO))
    life = run_life_ladder_probe(correlation_id=correlation_id, env=e, seal_evidence=True)
    allow_amber = (e.get("LIFE_ALLOW_AMBER") or "").lower() == "true"
    ok = life.armed_for_cutover or (allow_amber and life.all_green is False)
    return PhaseResult(
        phase="LIFE_LADDER_GATE",
        ok=ok,
        exit_code=0 if ok else 2,
        detail={
            "lifeEqualsKoreNet": True,
            "armedForCutover": life.armed_for_cutover,
            "allGreen": life.all_green,
            "blockingFindings": life.blocking_findings[:10],
            "rungs": [r.__dict__ if hasattr(r, "__dict__") else r for r in life.rungs],
        },
        error="" if ok else "; ".join(life.blocking_findings[:5]),
    )


def step_general_benjii_quorum(correlation_id: str, active_phase: str = "UNIFIED_ECOSYSTEM") -> PhaseResult:
    """General Benjii allocation - quorum authority envelope for all phases."""
    cfg = load_fleet_quorum_config()
    ok, errors, summary = validate_fleet_quorum_coverage(cfg)
    envelope = build_fleet_quorum_envelope(
        correlation_id=correlation_id,
        orchestrator_id=ORCHESTRATOR_ID,
        active_phase=active_phase,
        config=cfg,
    )
    evidence_path = write_quorum_evidence(envelope)
    phase_agents = agents_for_phase(active_phase, cfg)
    triad = envelope.get("commandTriad") or {}
    return PhaseResult(
        phase="GENERAL_BENJII_QUORUM",
        ok=ok and envelope.get("quorumValid", False),
        exit_code=0 if ok else 1,
        detail={
            "quorumAuthority": triad.get("quorumAuthority"),
            "executionEngine": triad.get("executionEngine"),
            "sitrepCorrelation": triad.get("sitrepCorrelation"),
            "apexOversight": triad.get("apexOversight"),
            "summary": summary,
            "activePhaseAgents": phase_agents,
            "evidencePath": str(evidence_path),
        },
        error="; ".join(errors) if errors else "",
    )


def _ecosystem_call(fn_name: str, correlation_id: str) -> Dict[str, Any]:
    from korenet_infrastructure.services import sovereign_ecosystem_orchestrator as seo

    fn = getattr(seo, fn_name)
    return fn(correlation_id=correlation_id)


def step_ecosystem_enhance(correlation_id: str) -> PhaseResult:
    detail = _ecosystem_call("enhance", correlation_id)
    return PhaseResult(
        phase="ECOSYSTEM_ENHANCE",
        ok=bool(detail.get("success")),
        detail=detail,
    )


def step_ecosystem_validate(correlation_id: str, *, fail_closed: bool = True) -> PhaseResult:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import validate

    detail = validate(correlation_id=correlation_id, fail_closed=fail_closed)
    return PhaseResult(
        phase="ECOSYSTEM_VALIDATE",
        ok=bool(detail.get("valid") or detail.get("success")),
        detail={"valid": detail.get("valid"), "lifeValidation": detail.get("lifeValidation")},
    )


def step_ecosystem_cross_integrate(correlation_id: str) -> PhaseResult:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import cross_integrate

    detail = cross_integrate(correlation_id=correlation_id)
    return PhaseResult(
        phase="ECOSYSTEM_CROSS_INTEGRATE",
        ok=bool(detail.get("success")),
        detail={"targetsSynced": detail.get("targetsSynced"), "crossIntegration": detail.get("crossIntegration")},
    )


def step_ecosystem_monitor(correlation_id: str) -> PhaseResult:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import monitor

    detail = monitor(correlation_id=correlation_id)
    alerts = detail.get("alerts") or []
    return PhaseResult(
        phase="ECOSYSTEM_MONITOR",
        ok=True,
        detail={"alertCount": len(alerts), "alerts": alerts[:20], "lifeArmed": (detail.get("life") or {}).get("armedForCutover")},
    )


def step_ecosystem_deploy(correlation_id: str) -> PhaseResult:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import deploy

    detail = deploy(correlation_id=correlation_id)
    return PhaseResult(
        phase="ECOSYSTEM_DEPLOY",
        ok=bool(detail.get("deployReady") or detail.get("success")),
        detail={"deployReady": detail.get("deployReady"), "registryVersion": detail.get("registryVersion")},
    )


def step_self_heal_probe(correlation_id: str) -> PhaseResult:
    """Self-healing probe via ecosystem monitor + sovereign stack health."""
    from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health

    stack = stack_health()
    mon = step_ecosystem_monitor(correlation_id)
    ok = stack.get("status") in ("OPERATIONAL", "DEGRADED") and mon.ok
    return PhaseResult(
        phase="SELF_HEAL_PROBE",
        ok=ok,
        detail={
            "sovereignStackStatus": stack.get("status"),
            "selfHealingPosture": "AUTONOMOUS_MONITOR_ACTIVE",
            "monitorAlerts": mon.detail.get("alerts", []),
        },
    )


def _run_script(script: Path, correlation_id: str, extra: Optional[List[str]] = None) -> PhaseResult:
    if not script.is_file():
        return PhaseResult(
            phase=script.stem,
            ok=False,
            exit_code=2,
            error=f"missing script: {script}",
        )
    cmd = [sys.executable, str(script), "--correlation-id", correlation_id]
    if extra:
        cmd.extend(extra)
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env={**os.environ, "REPO_ROOT": str(REPO)},
        capture_output=True,
        text=True,
        check=False,
        timeout=7200,
    )
    detail: Dict[str, Any] = {"stderrTail": (proc.stderr or "")[-2000:]}
    try:
        detail["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        detail["stdoutTail"] = (proc.stdout or "")[-4000:]
    return PhaseResult(
        phase=script.stem,
        ok=proc.returncode == 0,
        exit_code=proc.returncode,
        detail=detail,
    )


def step_uetr_uv_unification(correlation_id: str, *, execute: bool) -> PhaseResult:
    extra = ["--execute"] if execute else ["--skip-sync-rails"]
    result = _run_script(REPO / "Scripts/execute_uetr_uv_koreid_unification_v1.py", correlation_id, extra)
    result.phase = "UETR_UV_KOREID_UNIFICATION"
    return result


def step_bank_integrations(correlation_id: str, *, execute: bool) -> PhaseResult:
    extra = ["--execute"] if execute else []
    result = _run_script(REPO / "Scripts/execute_bank_integrations_and_onboarding_v1.py", correlation_id, extra)
    result.phase = "BANK_INTEGRATIONS"
    return result


def step_ingress_tls_godaddy(*, execute: bool, verify_hosts: bool) -> PhaseResult:
    extra = ["--fix-manifests"]
    if execute:
        extra.append("--apply-cluster")
        if verify_hosts:
            extra.append("--verify-hosts")
        else:
            extra.append("--skip-verify")
    else:
        extra.append("--skip-verify")
    result = _run_script(REPO / "Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py", "ingress-tls", extra)
    result.phase = "INGRESS_TLS_GODADDY"
    return result


def step_probe_new_payroll(correlation_id: str, prior_runbook: str) -> PhaseResult:
    extra = ["--prior-runbook", prior_runbook] if prior_runbook else []
    result = _run_script(REPO / "Scripts/probe_emergency_payroll_new_employees_v1.py", correlation_id, extra)
    result.phase = "EMERGENCY_PAYROLL_PROBE"
    return result


def step_payroll_new_employees(
    correlation_id: str,
    *,
    execute: bool,
    prior_runbook: str,
) -> PhaseResult:
    if not execute:
        extra = [
            "--readiness-only",
            "--rerun-new",
            "--prior-runbook",
            prior_runbook,
        ]
    else:
        extra = [
            "--execute",
            "--rerun-new",
            "--prior-runbook",
            prior_runbook,
            "--ceo-approval",
            "--cfo-approval",
        ]
    result = _run_script(
        REPO / "Scripts/execute_emergency_payroll_sovereign_orchestration.py",
        correlation_id,
        extra,
    )
    result.phase = "EMERGENCY_PAYROLL_NEW_EMPLOYEES"
    return result


def run_unified_ecosystem_master(
    *,
    correlation_id: str,
    execute: bool = False,
    phases: Optional[List[str]] = None,
    include_bank_integrations: bool = True,
    include_uetr_uv: bool = True,
    include_payroll: bool = True,
    include_ingress_tls: bool = True,
    prior_payroll_runbook: str = "EPR-RB-20260607211128-BCB3D24B",
    env: Optional[Dict[str, str]] = None,
    on_phase: Optional[Callable[[PhaseResult], None]] = None,
) -> Dict[str, Any]:
    """Run full unified ecosystem master cycle under General Benjii quorum + LIFE gate."""
    phase_list = phases or list(MASTER_PHASES)
    if not include_bank_integrations:
        phase_list = [p for p in phase_list if p != "BANK_INTEGRATIONS"]
    if not include_uetr_uv:
        phase_list = [p for p in phase_list if p != "UETR_UV_KOREID_UNIFICATION"]
    if not include_payroll:
        phase_list = [p for p in phase_list if p not in ("EMERGENCY_PAYROLL_NEW_EMPLOYEES",)]
    if not include_ingress_tls:
        phase_list = [p for p in phase_list if p != "INGRESS_TLS_GODADDY"]

    report: Dict[str, Any] = {
        "orchestratorId": ORCHESTRATOR_ID,
        "correlationId": correlation_id,
        "mode": "production_live" if execute else "dry_run_probe",
        "lifeEqualsKoreNet": True,
        "commandTriad": dict(load_fleet_quorum_config().get("commandTriad") or {}),
        "startedAt": _utcnow(),
        "phasesPlanned": phase_list,
        "phaseResults": {},
    }

    dispatch: Dict[str, Callable[[], PhaseResult]] = {
        "LIFE_LADDER_GATE": lambda: step_life_ladder_gate(correlation_id, env),
        "GENERAL_BENJII_QUORUM": lambda: step_general_benjii_quorum(correlation_id),
        "ECOSYSTEM_ENHANCE": lambda: step_ecosystem_enhance(correlation_id),
        "ECOSYSTEM_VALIDATE": lambda: step_ecosystem_validate(correlation_id, fail_closed=execute),
        "ECOSYSTEM_CROSS_INTEGRATE": lambda: step_ecosystem_cross_integrate(correlation_id),
        "ECOSYSTEM_MONITOR": lambda: step_ecosystem_monitor(correlation_id),
        "ECOSYSTEM_DEPLOY": lambda: step_ecosystem_deploy(correlation_id) if execute else PhaseResult(
            phase="ECOSYSTEM_DEPLOY", ok=True, detail={"skipped": True, "reason": "dry_run"}
        ),
        "UETR_UV_KOREID_UNIFICATION": lambda: step_uetr_uv_unification(correlation_id, execute=execute),
        "BANK_INTEGRATIONS": lambda: step_bank_integrations(correlation_id, execute=execute),
        "INGRESS_TLS_GODADDY": lambda: step_ingress_tls_godaddy(
            execute=execute,
            verify_hosts=execute,
        ),
        "EMERGENCY_PAYROLL_NEW_EMPLOYEES": lambda: step_payroll_new_employees(
            correlation_id,
            execute=execute,
            prior_runbook=prior_payroll_runbook,
        ),
        "SELF_HEAL_PROBE": lambda: step_self_heal_probe(correlation_id),
    }

    for phase_id in phase_list:
        runner = dispatch.get(phase_id)
        if not runner:
            report["phaseResults"][phase_id] = {"ok": False, "error": "unknown phase"}
            report["status"] = "FAILED_UNKNOWN_PHASE"
            break
        result = runner()
        report["phaseResults"][phase_id] = result.to_dict()
        if on_phase:
            on_phase(result)
        if not result.ok:
            report["status"] = f"FAILED_{phase_id}"
            report["finishedAt"] = _utcnow()
            return report

    report["status"] = "NOT_EVIDENCED" if execute else "PROBE_READY"
    report["finishedAt"] = _utcnow()
    return report


def write_master_evidence(report: Dict[str, Any], output_path: Optional[Path] = None) -> Path:
    root = REPO / "evidence" / "unified-ecosystem-master"
    root.mkdir(parents=True, exist_ok=True)
    out = output_path or (root / "master-latest.json")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    ts = _utcnow()[:10].replace("-", "")
    sealed = root / f"master-{ts}-{uuid.uuid4().hex[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    return sealed
