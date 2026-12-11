# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""End-to-end production orchestration under Benjii Prime quorum (LIFE = KoreNet)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

from korenet_infrastructure.sovereign.fleet_production_quorum import (
    build_fleet_quorum_envelope,
    load_fleet_quorum_config,
    validate_fleet_quorum_coverage,
    write_quorum_evidence,
)
from korenet_infrastructure.sovereign.life_ladder_probe import run_life_ladder_probe

REPO = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO / "config" / "fleet" / "e2e-production-orchestration.yaml"
ORCHESTRATOR_ID = "e2e-production-orchestrator-v1"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_e2e_config(path: Optional[Path] = None) -> Dict[str, Any]:
    cfg_path = path or DEFAULT_CONFIG
    if yaml is None or not cfg_path.is_file():
        return {}
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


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


def _run_script(
    script: Path,
    correlation_id: str,
    extra: Optional[List[str]] = None,
    *,
    timeout_s: int = 7200,
) -> PhaseResult:
    if not script.is_file():
        return PhaseResult(
            phase=script.stem,
            ok=False,
            exit_code=127,
            error=f"missing script: {script}",
        )
    cmd = [sys.executable, str(script), "--correlation-id", correlation_id]
    if extra:
        cmd.extend(extra)
    env = {**os.environ, "CORRELATION_ID": correlation_id}
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_s,
    )
    detail: Dict[str, Any] = {"stdoutTail": (proc.stdout or "")[-2000:]}
    if proc.stderr:
        detail["stderrTail"] = (proc.stderr or "")[-1500:]
    try:
        detail["output"] = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        pass
    return PhaseResult(
        phase=script.stem,
        ok=proc.returncode == 0,
        exit_code=proc.returncode,
        detail=detail,
        error="" if proc.returncode == 0 else f"exit {proc.returncode}",
    )


def step_pnr_preflight(correlation_id: str) -> PhaseResult:
    sys.path.insert(0, str(REPO / "Scripts"))
    try:
        from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

        result = check_pnr_preflight()
    except ImportError as exc:
        return PhaseResult(phase="PNR_PREFLIGHT", ok=False, error=str(exc))
    allowed = bool(result.get("allowed"))
    return PhaseResult(
        phase="PNR_PREFLIGHT",
        ok=allowed,
        exit_code=0 if allowed else 2,
        detail=result,
        error="" if allowed else str(result.get("reason") or "pnr blocked"),
    )


def step_life_ladder_gate(correlation_id: str) -> PhaseResult:
    life = run_life_ladder_probe(correlation_id=correlation_id, seal_evidence=True)
    allow_amber = (os.getenv("LIFE_ALLOW_AMBER") or "").lower() == "true"
    ok = life.armed_for_cutover or (allow_amber and not life.all_green)
    return PhaseResult(
        phase="LIFE_LADDER_GATE",
        ok=ok,
        exit_code=0 if ok else 2,
        detail={
            "armedForCutover": life.armed_for_cutover,
            "allGreen": life.all_green,
            "blockingFindings": life.blocking_findings[:10],
        },
        error="" if ok else "; ".join(life.blocking_findings[:5]),
    )


def step_benjii_prime_quorum(correlation_id: str) -> PhaseResult:
    cfg = load_fleet_quorum_config()
    ok, errors, summary = validate_fleet_quorum_coverage(cfg)
    envelope = build_fleet_quorum_envelope(
        correlation_id=correlation_id,
        orchestrator_id=ORCHESTRATOR_ID,
        active_phase="E2E_PRODUCTION",
        config=cfg,
    )
    evidence_path = write_quorum_evidence(envelope)
    return PhaseResult(
        phase="BENJII_PRIME_QUORUM",
        ok=ok,
        exit_code=0 if ok else 1,
        detail={"summary": summary, "evidencePath": str(evidence_path), "errors": errors[:10]},
        error="; ".join(errors[:5]) if not ok else "",
    )


def run_e2e_production_orchestrator(
    *,
    correlation_id: str,
    execute: bool = False,
    include_payroll_live: bool = False,
    config_path: Optional[Path] = None,
) -> Dict[str, Any]:
    cfg = load_e2e_config(config_path)
    defaults = cfg.get("defaults") or {}
    prior_payroll = str(defaults.get("priorPayrollRunbook") or "EPR-RB-20260607211128-BCB3D24B")

    report: Dict[str, Any] = {
        "orchestratorId": ORCHESTRATOR_ID,
        "correlationId": correlation_id,
        "mode": "production_live" if execute else "dry_run_probe",
        "lifeEqualsKoreNet": True,
        "commandTriad": cfg.get("commandTriad") or {},
        "startedAt": _utcnow(),
        "phaseResults": {},
    }

    remaining_flags = [
        "--include-fleet-manifest-sync",
        "--include-master-vault-sync",
        "--include-bank-integrations",
        "--include-uetr-uv-unification",
        "--include-unified-ecosystem-master",
        "--include-ingress-tls-godaddy",
    ]

    dispatch: Dict[str, Callable[[], PhaseResult]] = {
        "PNR_PREFLIGHT": lambda: step_pnr_preflight(correlation_id),
        "LIFE_LADDER_GATE": lambda: step_life_ladder_gate(correlation_id),
        "BENJII_PRIME_QUORUM": lambda: step_benjii_prime_quorum(correlation_id),
        "UNIFIED_ECOSYSTEM_MASTER": lambda: _run_script(
            REPO / "Scripts/execute_unified_ecosystem_master_orchestrator_v1.py",
            correlation_id,
            ["--execute"] if execute else [],
        ),
        "REMAINING_PRODUCTION_RUNBOOKS": lambda: _run_script(
            REPO / "Scripts/execute_remaining_production_runbooks_v1.py",
            correlation_id,
            (["--execute"] if execute else []) + remaining_flags,
            timeout_s=14400,
        ),
        "PROBE_NEW_PAYROLL_EMPLOYEES": lambda: _run_script(
            REPO / "Scripts/probe_emergency_payroll_new_employees_v1.py",
            correlation_id,
            ["--prior-runbook", prior_payroll],
        ),
        "NEW_EMPLOYEE_DOCUMENT_PACKS": lambda: _run_script(
            REPO / "Scripts/execute_new_employee_payroll_document_packs_v1.py",
            correlation_id,
            [],
        ),
        "EMERGENCY_PAYROLL_NEW_EMPLOYEES": lambda: _run_script(
            REPO / "Scripts/execute_emergency_payroll_sovereign_orchestration.py",
            correlation_id,
            (
                [
                    "--execute",
                    "--rerun-new",
                    "--prior-runbook",
                    prior_payroll,
                    "--ceo-approval",
                    "--cfo-approval",
                ]
                if execute and include_payroll_live
                else [
                    "--readiness-only",
                    "--rerun-new",
                    "--prior-runbook",
                    prior_payroll,
                ]
            ),
            timeout_s=14400,
        ),
        "UETR_UV_POST_PAYROLL": lambda: _run_script(
            REPO / "Scripts/execute_uetr_uv_koreid_unification_v1.py",
            correlation_id,
            ["--execute"] if execute else ["--skip-sync-rails"],
        ),
        "INGRESS_TLS_GODADDY": lambda: _run_script(
            REPO / "Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py",
            correlation_id,
            (
                ["--fix-manifests", "--apply-cluster", "--verify-hosts"]
                if execute
                else ["--fix-manifests", "--skip-verify"]
            ),
        ),
    }

    phase_ids = [str(p.get("id")) for p in (cfg.get("phases") or []) if isinstance(p, dict)]
    if not phase_ids:
        phase_ids = list(dispatch.keys())

    report["phasesPlanned"] = phase_ids
    for phase_id in phase_ids:
        runner = dispatch.get(phase_id)
        if not runner:
            report["phaseResults"][phase_id] = {"ok": False, "error": "unknown phase"}
            report["status"] = f"FAILED_{phase_id}"
            break
        if phase_id == "EMERGENCY_PAYROLL_NEW_EMPLOYEES":
            phase_cfg = next(
                (p for p in (cfg.get("phases") or []) if p.get("id") == phase_id),
                {},
            )
            if not phase_cfg.get("required") and not include_payroll_live and execute:
                report["phaseResults"][phase_id] = {
                    "ok": True,
                    "skipped": True,
                    "reason": "include_payroll_live not set",
                }
                continue
        result = runner()
        report["phaseResults"][phase_id] = result.to_dict()
        required = True
        for p in cfg.get("phases") or []:
            if isinstance(p, dict) and p.get("id") == phase_id:
                required = bool(p.get("required", True))
                break
        if not result.ok and required:
            report["status"] = f"FAILED_{phase_id}"
            report["finishedAt"] = _utcnow()
            return report

    report["status"] = "NOT_EVIDENCED" if execute else "PROBE_READY"
    report["finishedAt"] = _utcnow()
    return report


def write_e2e_evidence(report: Dict[str, Any]) -> Path:
    root = REPO / "evidence" / "e2e-production-orchestration"
    root.mkdir(parents=True, exist_ok=True)
    out = root / "orchestration-latest.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return out
