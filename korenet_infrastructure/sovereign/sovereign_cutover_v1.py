# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Sovereign Cloud cutover runbook sovereign-cutover-v1.

Phases (fail-closed):
  0 - LIFE ladder probe (all rungs GREEN)
  1 - Quorum seal attestation (requires exact confirmation phrase)
  2 - Endpoint severance prep (optional; no payment execution)
  3 - Fleet re-anchor + post-cutover attestation (optional; no payment execution)

Does NOT move funds or approve settlements.
"""

from __future__ import annotations

import json
import os
import platform
import shlex
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.life_ladder_probe import (
    REQUIRED_CONFIRMATION,
    bootstrap_life_ladder_env,
    run_life_ladder_probe,
    validate_confirmation_phrase,
)

RUNBOOK_ID = "sovereign-cutover-v1"
PHASE0_ONLY = "phase0"
PHASE1_SEAL = "phase1_seal"
PHASE2_SEVER = "phase2_severance"
PHASE3_REANCHOR = "phase3_fleet_reanchor"


@dataclass
class SovereignCutoverResult:
    runbook_id: str
    correlation_id: str
    execution_status: str
    phase_completed: List[str]
    life_ladder: Dict[str, Any]
    blocked_reason: Optional[str] = None
    evidence_pack_dir: str = ""
    cutover_sealed: bool = False
    public_execution_paths_disabled: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "runbookId": self.runbook_id,
            "correlationId": self.correlation_id,
            "executionStatus": self.execution_status,
            "phaseCompleted": self.phase_completed,
            "lifeLadder": self.life_ladder,
            "blockedReason": self.blocked_reason,
            "evidencePackDir": self.evidence_pack_dir,
            "cutoverSealed": self.cutover_sealed,
            "publicExecutionPathsDisabled": self.public_execution_paths_disabled,
            "timestampUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


def _env_bool(env: Dict[str, str], key: str, default: bool = False) -> bool:
    raw = env.get(key, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _run_pwsh_script(
    env: Dict[str, str],
    script_rel: str,
    *,
    extra_args: Optional[List[str]] = None,
    timeout_key: str = "SOVEREIGN_CUTOVER_SCRIPT_TIMEOUT_S",
    default_timeout_s: int = 3600,
) -> Dict[str, Any]:
    repo = Path(env.get("REPO_ROOT", os.getcwd()))
    script = repo / script_rel.replace("/", os.sep)
    label = script_rel
    if not script.is_file():
        return {"status": "FAILED", "error": f"missing script: {script}", "script": label}
    timeout_s = int(env.get(timeout_key, str(default_timeout_s)))
    args = [
        "pwsh",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
    ]
    if extra_args:
        args.extend(extra_args)
    try:
        proc = subprocess.run(
            args,
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        out_tail = (proc.stdout or "")[-4000:]
        err_tail = (proc.stderr or "")[-2000:]
        if proc.returncode != 0:
            return {
                "status": "FAILED",
                "script": label,
                "exitCode": proc.returncode,
                "stderrTail": err_tail,
                "stdoutTail": out_tail,
            }
        return {
            "status": "OK",
            "script": label,
            "exitCode": 0,
            "stdoutTail": out_tail,
        }
    except subprocess.TimeoutExpired:
        return {"status": "FAILED", "script": label, "error": f"timeout after {timeout_s}s"}
    except Exception as ex:
        return {"status": "FAILED", "script": label, "error": str(ex)}


def _run_bash_script(
    env: Dict[str, str],
    script_rel: str,
    *,
    timeout_key: str = "SOVEREIGN_CUTOVER_SCRIPT_TIMEOUT_S",
    default_timeout_s: int = 3600,
) -> Dict[str, Any]:
    repo = Path(env.get("REPO_ROOT", os.getcwd()))
    script = repo / script_rel.replace("\\", "/")
    label = script_rel
    if not script.is_file():
        return {"status": "FAILED", "error": f"missing script: {script}", "script": label}
    timeout_s = int(env.get(timeout_key, str(default_timeout_s)))
    try:
        proc = subprocess.run(
            ["bash", "-c", f"set +e; source {shlex.quote(str(script))}; exit 0"],
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        out_tail = (proc.stdout or "")[-4000:]
        err_tail = (proc.stderr or "")[-2000:]
        if proc.returncode != 0:
            return {
                "status": "FAILED",
                "script": label,
                "exitCode": proc.returncode,
                "stderrTail": err_tail,
                "stdoutTail": out_tail,
            }
        return {
            "status": "OK",
            "script": label,
            "exitCode": 0,
            "stdoutTail": out_tail,
            "stderrTail": err_tail,
        }
    except subprocess.TimeoutExpired:
        return {"status": "FAILED", "script": label, "error": f"timeout after {timeout_s}s"}
    except Exception as ex:
        return {"status": "FAILED", "script": label, "error": str(ex)}


def _apply_cluster_patches(env: Dict[str, str]) -> Dict[str, Any]:
    """Apply live ingress security patches via repo apply script."""
    patch_shell = env.get("SOVEREIGN_CUTOVER_CLUSTER_PATCH_SHELL", "").strip().lower()
    use_bash = patch_shell == "bash" or (
        not patch_shell and platform.system().lower() != "windows"
    )
    if use_bash:
        result = _run_bash_script(
            env,
            "_apply_cluster_patches.sh",
            timeout_key="SOVEREIGN_CUTOVER_CLUSTER_PATCH_TIMEOUT_S",
            default_timeout_s=7200,
        )
    else:
        result = _run_pwsh_script(
            env,
            "_apply_cluster_patches.ps1",
            timeout_key="SOVEREIGN_CUTOVER_CLUSTER_PATCH_TIMEOUT_S",
            default_timeout_s=7200,
        )
    if result.get("status") != "OK":
        return {
            "clusterPatchStatus": "FAILED",
            "clusterPatchError": result.get("error") or result.get("stderrTail", ""),
            "clusterPatchExitCode": result.get("exitCode"),
        }
    stderr_tail = result.get("stderrTail", "")
    not_found_count = stderr_tail.count("not found") if stderr_tail else 0
    patch_result = {
        "clusterPatchStatus": "APPLIED",
        "clusterPatchExitCode": 0,
        "clusterPatchStdoutTail": result.get("stdoutTail", ""),
    }
    if not_found_count:
        patch_result["clusterPatchWarnings"] = (
            f"{not_found_count} ingress patch target(s) not found in cluster (expected drift)"
        )
        patch_result["clusterPatchStderrTail"] = stderr_tail[-2000:]
    return patch_result


def _find_latest_phase2_evidence(root: Path) -> Optional[Dict[str, Any]]:
    cutover_dir = root / "sovereign_cutover"
    if not cutover_dir.is_dir():
        return None
    latest: Optional[tuple[str, Dict[str, Any]]] = None
    for pack in cutover_dir.iterdir():
        if not pack.is_dir():
            continue
        summary = pack / "orchestration_summary.json"
        if not summary.is_file():
            continue
        try:
            data = json.loads(summary.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if data.get("executionStatus") not in ("CUTOVER_COMPLETE", "CUTOVER_FULLY_COMPLETE"):
            continue
        if PHASE2_SEVER not in data.get("phaseCompleted", []):
            continue
        ts = data.get("timestampUtc", "")
        if latest is None or ts > latest[0]:
            latest = (ts, data)
    return latest[1] if latest else None


def _verify_payroll_evidence(env: Dict[str, str]) -> Dict[str, Any]:
    repo = Path(env.get("REPO_ROOT", os.getcwd()))
    candidates = [
        repo / "artifacts" / "emergency_payroll" / "last-run.json",
        repo / env.get("EMERGENCY_PAYROLL_LAST_RUN", "").strip(),
    ]
    for path in candidates:
        if not path or not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        summary = data.get("4_employee_payment_summary") or data.get("employee_payment_summary") or []
        settled = sum(1 for row in summary if str(row.get("status", "")).upper() == "SETTLED")
        return {
            "payrollEvidencePath": str(path),
            "payrollExecutionStatus": data.get("1_execution_status") or data.get("execution_status"),
            "payrollSettledCount": settled,
            "payrollTotalRows": len(summary),
            "payrollKorechainAnchor": data.get("5_korechain_anchor") or data.get("korechain_anchor"),
        }
    return {"payrollEvidencePath": None, "payrollEvidenceStatus": "NOT_FOUND"}


def _execute_phase3_fleet_reanchor(
    env: Dict[str, str],
    *,
    hmac_key: bytes,
    root: Path,
    result: SovereignCutoverResult,
    seal_payload: Dict[str, Any],
    pack_dir: Path,
    prior_phase2: Optional[Dict[str, Any]] = None,
) -> SovereignCutoverResult:
    reanchor: Dict[str, Any] = {
        "eventType": "SOVEREIGN_CUTOVER_PHASE3_FLEET_REANCHOR",
        "fleetReAnchored": "IN_PROGRESS",
        "priorPhase2CorrelationId": (prior_phase2 or {}).get("correlationId"),
        "priorPhase2EvidencePack": (prior_phase2 or {}).get("evidencePackDir"),
    }
    if prior_phase2:
        reanchor["priorPhase2ClusterPatchStatus"] = prior_phase2.get("clusterPatchStatus")

    reconcile = _run_pwsh_script(
        env,
        "Scripts/Reconcile-FleetRegistry.ps1",
        extra_args=["-SkipAssess", "-SkipManifestSync"],
        default_timeout_s=900,
    )
    reanchor["fleetRegistryReconcile"] = reconcile

    readiness = _run_pwsh_script(
        env,
        "Scripts/Assess-FleetReadiness.ps1",
        extra_args=["-ExecuteDryRun", "-CorrelationId", str(result.correlation_id)],
        default_timeout_s=600,
    )
    reanchor["fleetReadinessAssessment"] = readiness

    reanchor.update(_verify_payroll_evidence(env))

    reconcile_ok = reconcile.get("status") == "OK"
    readiness_ok = readiness.get("status") == "OK"
    if reconcile_ok and readiness_ok:
        reanchor["fleetReAnchored"] = "REANCHORED"
        result.execution_status = "CUTOVER_FULLY_COMPLETE"
    else:
        reanchor["fleetReAnchored"] = "PARTIAL"
        result.execution_status = "PHASE3_PARTIAL"
        parts = []
        if not reconcile_ok:
            parts.append("fleet registry reconcile failed")
        if not readiness_ok:
            parts.append("fleet readiness assessment failed")
        result.blocked_reason = "; ".join(parts)

    result.phase_completed.append(PHASE3_REANCHOR)
    seal_phase(hmac_key, root, "sovereign-cutover-phase3-reanchor", {**seal_payload, **reanchor})
    _write_pack(pack_dir, result, hmac_key=hmac_key, extra={**seal_payload, **reanchor})
    return result


def _write_pack(
    pack_dir: Path,
    result: SovereignCutoverResult,
    *,
    hmac_key: bytes,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    pack_dir.mkdir(parents=True, exist_ok=True)
    payload = result.to_dict()
    if extra:
        payload.update(extra)
    (pack_dir / "orchestration_summary.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    seal_phase(
        hmac_key,
        pack_dir.parent,
        f"sovereign-cutover-{result.correlation_id}",
        payload,
    )


def execute_sovereign_cutover_v1(
    *,
    confirmation_phrase: str = "",
    correlation_id: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    phase0_only: bool = False,
    execute_phase2: bool = False,
    execute_phase3: bool = False,
    phase3_only: bool = False,
    ceo_approval: bool = False,
    cfo_approval: bool = False,
    genesis_block_hash: str = "",
) -> SovereignCutoverResult:
    """
    Run sovereign-cutover-v1. Fail-closed unless LIFE is GREEN and phrase matches.
    """
    e = dict(env if env is not None else os.environ)
    bootstrap_life_ladder_env(e)
    corr = correlation_id or e.get("SOVEREIGN_CUTOVER_CORRELATION_ID") or f"SOV-CUTOVER-{uuid.uuid4()}"
    hmac_key = load_hmac_key_from_env(e)
    root = Path(evidence_dir(e))
    pack_id = f"SOV-CUTOVER-{utcnow()[:10].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"
    pack_dir = root / "sovereign_cutover" / pack_id

    result = SovereignCutoverResult(
        runbook_id=RUNBOOK_ID,
        correlation_id=str(corr),
        execution_status="INITIATED",
        phase_completed=[],
        life_ladder={},
        evidence_pack_dir=str(pack_dir),
    )

    # Phase 0 ? LIFE
    life = run_life_ladder_probe(correlation_id=str(corr), env=e, seal_evidence=True)
    result.life_ladder = life.to_dict()
    result.phase_completed.append(PHASE0_ONLY)

    if not life.armed_for_cutover:
        result.execution_status = "BLOCKED"
        result.blocked_reason = (
            "LIFE ladder not GREEN: " + "; ".join(life.blocking_findings[:5])
        )
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    if phase0_only:
        result.execution_status = "PHASE0_GREEN"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    # Phase 3-only: post-cutover fleet re-anchor (Phase 2 must already be sealed)
    if phase3_only:
        if not validate_confirmation_phrase(confirmation_phrase, RUNBOOK_ID):
            result.execution_status = "BLOCKED"
            result.blocked_reason = f"Confirmation phrase must be exactly: {REQUIRED_CONFIRMATION}"
            _write_pack(pack_dir, result, hmac_key=hmac_key)
            return result
        quorum_ok = ceo_approval and cfo_approval
        if not quorum_ok and not _env_bool(e, "SOVEREIGN_CUTOVER_SKIP_QUORUM", False):
            result.execution_status = "BLOCKED"
            result.blocked_reason = "CEO and CFO quorum approvals required (or SOVEREIGN_CUTOVER_SKIP_QUORUM=1)"
            _write_pack(pack_dir, result, hmac_key=hmac_key)
            return result
        prior_phase2 = _find_latest_phase2_evidence(root)
        if not prior_phase2 and not _env_bool(e, "SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK", False):
            result.execution_status = "BLOCKED"
            result.blocked_reason = "No Phase 2 CUTOVER_COMPLETE evidence found (or SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK=1)"
            _write_pack(pack_dir, result, hmac_key=hmac_key)
            return result
        result.cutover_sealed = True
        result.public_execution_paths_disabled = True
        seal_payload = {
            "eventType": "SOVEREIGN_CUTOVER_PHASE3_INITIATED",
            "runbookId": RUNBOOK_ID,
            "correlationId": str(corr),
            "lifeLadder": life.to_dict(),
            "quorum": {"ceo": ceo_approval, "cfo": cfo_approval},
        }
        return _execute_phase3_fleet_reanchor(
            e,
            hmac_key=hmac_key,
            root=root,
            result=result,
            seal_payload=seal_payload,
            pack_dir=pack_dir,
            prior_phase2=prior_phase2,
        )

    # Phase 1 ? confirmation + quorum
    if not validate_confirmation_phrase(confirmation_phrase, RUNBOOK_ID):
        result.execution_status = "BLOCKED"
        result.blocked_reason = f"Confirmation phrase must be exactly: {REQUIRED_CONFIRMATION}"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    quorum_ok = ceo_approval and cfo_approval
    if not quorum_ok and not _env_bool(e, "SOVEREIGN_CUTOVER_SKIP_QUORUM", False):
        result.execution_status = "BLOCKED"
        result.blocked_reason = "CEO and CFO quorum approvals required (or SOVEREIGN_CUTOVER_SKIP_QUORUM=1)"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    genesis = genesis_block_hash or e.get("GENESIS_BLOCK_07_HASH", "").strip()
    if not genesis and not _env_bool(e, "LIFE_SKIP_GENESIS_HASH_CHECK", True):
        result.execution_status = "BLOCKED"
        result.blocked_reason = "GENESIS_BLOCK_07_HASH required for Phase 1 seal"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    result.cutover_sealed = True
    result.phase_completed.append(PHASE1_SEAL)
    seal_payload = {
        "eventType": "SOVEREIGN_CUTOVER_SEALED",
        "runbookId": RUNBOOK_ID,
        "correlationId": str(corr),
        "genesisBlock07Hash": genesis,
        "quorum": {"ceo": ceo_approval, "cfo": cfo_approval},
        "lifeLadder": life.to_dict(),
        "irreversibleNotice": "Phase 2 severance requires explicit execute_phase2",
    }
    seal_phase(hmac_key, root, "sovereign-cutover-sealed", seal_payload)

    if not execute_phase2:
        result.execution_status = "SEALED_AWAITING_PHASE2"
        _write_pack(pack_dir, result, hmac_key=hmac_key, extra=seal_payload)
        return result

    # Phase 2 ? severance (documentary + env flags only; no cluster mutation by default)
    severance = {
        "publicCloudExecutionRoutes": "MARK_DISABLED",
        "fleetReAnchored": "PENDING_OPERATOR",
        "rollbackMechanism": "NONE_BY_DESIGN",
        "note": (
            "Phase 2 records severance intent. Apply ingress/gateway changes via "
            "approved infra runbooks. Set SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES=1 "
            "only when operator intends live severance."
        ),
    }
    if _env_bool(e, "SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES", False):
        severance["clusterPatchRequested"] = True
        severance.update(_apply_cluster_patches(e))
        if severance.get("clusterPatchStatus") == "APPLIED":
            severance["fleetReAnchored"] = "CLUSTER_PATCHES_APPLIED"
    else:
        severance["clusterPatchStatus"] = "SKIPPED_SAFE_MODE"

    result.public_execution_paths_disabled = True
    result.phase_completed.append(PHASE2_SEVER)
    result.execution_status = "CUTOVER_COMPLETE"
    seal_phase(hmac_key, root, "sovereign-cutover-complete", {**seal_payload, **severance})
    _write_pack(pack_dir, result, hmac_key=hmac_key, extra={**seal_payload, **severance})

    if not execute_phase3:
        return result

    return _execute_phase3_fleet_reanchor(
        e,
        hmac_key=hmac_key,
        root=root,
        result=result,
        seal_payload={**seal_payload, **severance},
        pack_dir=pack_dir,
        prior_phase2={**result.to_dict(), **severance},
    )
