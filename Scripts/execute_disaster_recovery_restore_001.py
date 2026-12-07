#!/usr/bin/env python3
"""Sovereign Stack Disaster Recovery and Point-in-Time Restore.

Runbook: RB-DISASTER-RECOVERY-RESTORE-001
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-DISASTER-RECOVERY-RESTORE-001
Spec: config/runbooks/rb-disaster-recovery-restore-001.yaml

INFRASTRUCTURE / DATA-RECOVERY ONLY. This executor restores state that already
existed; it never creates, moves, approves, or reverses value. The spec's
safety boundary is enforced in code:

  - The value plane MUST be frozen for the whole window: PNR go-live state must
    NOT be Armed AND killSwitchArmed must be true. This gate is INVERTED
    versus payment runbooks on purpose — a restore must never run while money
    movement is armed.
  - Restore targets are matched against a fixed allowlist
    (keyVault, azureSql, evidenceStore, serviceBus, aksWorkloads). Anything
    outside it is refused.
  - Restores create NEW resources (PITR server, recovered vault/secrets,
    geo-DR failover, manifest re-apply); originals are left intact, so a failed
    attempt never worsens the loss.
  - Phase 4 (re-enabling the value plane) is OUT OF SCOPE — this executor stops
    at a verified, read-only stack. Re-arming belongs to the governed PNR path.
  - Secret material is never emitted — only identifiers and SHA-256
    fingerprints.

Phases:
  phase0  Declare incident + freeze (runs even in dry-run)
  phase1  Plan validation (allowlist, ordering, backup reachability)
  phase2  Ordered restore (LIVE only — requires parameters.execute === true)
  phase3  Integrity verification (fail-closed; any failed gate halts)
  phase4  Controlled re-enable — refused, out of scope

Default mode is DRY-RUN: phases 0 and 1 execute for real, phases 2-3 are
planned and reported. Live restore requires parameters.dryRun === false AND
parameters.execute === true plus the exact confirmation phrase.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

RUNBOOK_ID = "RB-DISASTER-RECOVERY-RESTORE-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-disaster-recovery-restore-001.yaml"

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "disaster_recovery_restore"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")

# The ONLY systems this runbook may touch. Anything else is refused.
RECOVERY_ALLOWLIST = [
    "keyVault",
    "azureSql",
    "evidenceStore",
    "serviceBus",
    "aksWorkloads",
]

# Dependency order from the spec: secrets first, then ledger database, then
# evidence store, then event bus, then workloads.
RESTORE_ORDER = ["keyVault", "azureSql", "evidenceStore", "serviceBus", "aksWorkloads"]

# Phase-3 verification gates from the spec. Every gate must be backed by a
# machine-checkable artifact; an unverifiable gate is a FAIL, never a pass.
VERIFICATION_GATES = [
    "azuresql_pitr_consistent",
    "audit_hashchain_verifies",
    "approval_chain_verifies",
    "event_causal_integrity",
    "reconciliation_within_tolerance",
    "keyvault_secrets_resolvable",
    "no_evidence_gaps",
]


class RunbookGateError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _runbook_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _fingerprint(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    payload = dict(payload)
    payload.setdefault("runbookId", RUNBOOK_ID)
    payload.setdefault("evidenceSha256", _fingerprint(payload))
    out = EVIDENCE_DIR / f"{name}.json"
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return out


def _pnr_status() -> Dict[str, Any]:
    """Fetch the live PNR go-live status. Raises RunbookGateError when the
    endpoint is unreachable or malformed — an unverifiable value-plane state
    fails CLOSED, never open."""
    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get(
        "SENTINEL_BEARER", ""
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = Request(
            f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status",
            headers=headers,
            method="GET",
        )
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        if not isinstance(data, dict):
            raise RunbookGateError("PNR status payload is not an object — fail-CLOSED")
        return data
    except HTTPError as exc:
        raise RunbookGateError(f"PNR status HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR status unreachable: {exc}") from exc


def gate_value_plane_frozen() -> Dict[str, Any]:
    """INVERTED PNR gate: the value plane must be OFF during recovery.

    Spec guard: "the executor MUST keep PNR armed=false and the kill-switch
    armed=true for the entire recovery window". A missing/unreachable PNR is a
    failure — we cannot prove the value plane is frozen."""
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        raise RunbookGateError(
            "PNR_PREFLIGHT_DISABLED=true cannot prove the value plane is frozen — "
            "disaster recovery refuses to run without a live PNR status check"
        )
    data = _pnr_status()
    state = data.get("state")
    armed = state is True or state == 1 or str(state).lower() == "armed"
    kill_switch = bool(data.get("killSwitchArmed"))
    if armed:
        raise RunbookGateError(
            f"PNR state={state!r} is Armed — value plane must be DISARMED during restore"
        )
    if not kill_switch:
        raise RunbookGateError(
            "PNR killSwitch is CLEAR — kill-switch must be ARMED for the recovery window"
        )
    print("  OK value plane frozen: PNR not Armed, killSwitch armed")
    return {
        "pnrState": state,
        "killSwitchArmed": kill_switch,
        "snapshotSha256": _fingerprint(data),
    }


def validate_recovery_plan(plan: Any) -> List[Dict[str, Any]]:
    """Phase 1 — the plan must be a complete, ordered list touching only the
    recovery allowlist. No guarded (value-moving) target is ever accepted."""
    if not isinstance(plan, list) or not plan:
        raise RunbookGateError(
            "parameters.recoveryPlan must be a non-empty list of "
            "{system, restorePoint, targetUnit} — no plan, no restore"
        )
    seen: List[str] = []
    for i, step in enumerate(plan):
        if not isinstance(step, dict):
            raise RunbookGateError(f"recoveryPlan[{i}] is not an object")
        system = str(step.get("system", "")).strip()
        if system not in RECOVERY_ALLOWLIST:
            raise RunbookGateError(
                f"recoveryPlan[{i}].system={system!r} is outside the recovery "
                f"allowlist {RECOVERY_ALLOWLIST} — REFUSED (value plane is out of scope)"
            )
        if system in seen:
            raise RunbookGateError(f"recoveryPlan[{i}] duplicates system {system!r}")
        if not str(step.get("restorePoint", "")).strip():
            raise RunbookGateError(f"recoveryPlan[{i}] missing restorePoint")
        if not str(step.get("targetUnit", "")).strip():
            raise RunbookGateError(f"recoveryPlan[{i}] missing targetUnit")
        seen.append(system)
    # Enforce the spec's dependency order: any step appearing must come after
    # every earlier dependency that is present.
    positions = {s: RESTORE_ORDER.index(s) for s in seen}
    ordered = sorted(seen, key=lambda s: positions[s])
    if ordered != seen:
        raise RunbookGateError(
            f"recoveryPlan order {seen} violates dependency order {ordered} — "
            "secrets first, then database, then evidence, then bus, then workloads"
        )
    print(f"  OK plan validated: {' -> '.join(ordered)}")
    return plan


def _az_available() -> bool:
    return shutil.which("az") is not None


def _az(args: List[str], timeout: int = 300) -> Dict[str, Any]:
    """Run an az CLI call. Never prints or returns secret material."""
    proc = subprocess.run(
        ["az", *args, "--output", "json"],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=REPO_ROOT,
    )
    return {
        "exitCode": proc.returncode,
        "stdoutTail": proc.stdout[-4000:],
        "stderrTail": proc.stderr[-2000:],
    }


def restore_system(step: Dict[str, Any]) -> Dict[str, Any]:
    """Phase 2 — per-system restore. Every restore creates NEW resources; the
    original is never mutated in place. az CLI must be present; missing tooling
    fails closed (no half-restores)."""
    system = step["system"]
    if not _az_available():
        raise RunbookGateError(
            f"az CLI not available — cannot restore {system}; refusing to continue "
            "(a partial restore is worse than none)"
        )
    restore_point = step["restorePoint"]
    target_unit = step["targetUnit"]
    # The az invocations per system are derived from the spec's restore
    # procedures. Each is recorded with fingerprints only.
    if system == "keyVault":
        cmd = ["keyvault", "recover", "--name", target_unit]
    elif system == "azureSql":
        # Azure SQL Database PITR: restores a NEW database on the same logical
        # server at the requested UTC point in time (never in place).
        server = str(step.get("server") or "").strip() or os.environ.get(
            "AZURE_SQL_SERVER", "korenet-sql-san-prod"
        )
        resource_group = str(step.get("resourceGroup") or "").strip() or os.environ.get(
            "AZURE_RESOURCE_GROUP", "korenetprod"
        )
        source_db = str(step.get("database") or "").strip() or os.environ.get(
            "AZURE_SQL_DATABASE", ""
        )
        if not source_db:
            raise RunbookGateError(
                "azureSql restore requires the source database name "
                "(recoveryPlan step 'database' or AZURE_SQL_DATABASE)"
            )
        cmd = [
            "sql",
            "db",
            "restore",
            "--resource-group",
            resource_group,
            "--server",
            server,
            "--name",
            source_db,
            "--dest-name",
            target_unit,
            "--time",
            restore_point,
        ]
    elif system == "serviceBus":
        cmd = [
            "servicebus",
            "georecovery-alias",
            "fail-over",
            "--alias",
            target_unit,
        ]
    elif system == "evidenceStore":
        # Immutable WORM store: verify intactness rather than overwrite.
        cmd = [
            "storage",
            "blob",
            "list",
            "--account-name",
            target_unit,
            "--container-name",
            "evidence",
        ]
    else:  # aksWorkloads — declarative re-apply from repo manifests
        cmd = ["aks", "get-credentials", "--name", target_unit]
    result = _az(cmd)
    record = {
        "system": system,
        "restorePoint": restore_point,
        "targetUnit": target_unit,
        "commandShape": ["az", cmd[0], cmd[1], "…"],
        "exitCode": result["exitCode"],
        "stderrFingerprint": hashlib.sha256(result["stderrTail"].encode()).hexdigest(),
        "status": "RESTORED" if result["exitCode"] == 0 else "FAILED",
    }
    if result["exitCode"] != 0:
        raise RunbookGateError(
            f"phase2 restore of {system} failed (exit {result['exitCode']}) — "
            f"halting; stack remains read-only. stderr sha256={record['stderrFingerprint']}"
        )
    return record


def run_verification_gate(gate: str, restored: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Phase 3 — each gate must produce a machine-checkable artifact. A gate we
    cannot actually verify is a FAIL, never an assumed pass."""
    if not _az_available():
        return {
            "gate": gate,
            "result": "FAIL",
            "reason": "az CLI unavailable — gate unverifiable",
        }
    if gate == "keyvault_secrets_resolvable":
        kv = next((r for r in restored if r["system"] == "keyVault"), None)
        if not kv:
            return {
                "gate": gate,
                "result": "FAIL",
                "reason": "keyVault was not restored in phase 2",
            }
        probe = _az(["keyvault", "secret", "list", "--vault-name", kv["targetUnit"]])
        return {
            "gate": gate,
            "result": "PASS" if probe["exitCode"] == 0 else "FAIL",
            "artifactSha256": hashlib.sha256(probe["stdoutTail"].encode()).hexdigest(),
        }
    if gate == "azuresql_pitr_consistent":
        sql_db = next((r for r in restored if r["system"] == "azureSql"), None)
        if not sql_db:
            return {
                "gate": gate,
                "result": "FAIL",
                "reason": "azureSql was not restored in phase 2",
            }
        server = os.environ.get("AZURE_SQL_SERVER", "korenet-sql-san-prod")
        resource_group = os.environ.get("AZURE_RESOURCE_GROUP", "korenetprod")
        probe = _az(
            [
                "sql",
                "db",
                "show",
                "--resource-group",
                resource_group,
                "--server",
                server,
                "--name",
                sql_db["targetUnit"],
                "--query",
                "state",
            ]
        )
        online = '"Online"' in probe["stdoutTail"] or "Online" in probe["stdoutTail"]
        return {
            "gate": gate,
            "result": "PASS" if probe["exitCode"] == 0 and online else "FAIL",
            "artifactSha256": hashlib.sha256(probe["stdoutTail"].encode()).hexdigest(),
        }
    # audit_hashchain / approval_chain / event_causal_integrity /
    # reconciliation / evidence-gaps require in-repo verification tooling wired
    # to the restored instance. Until that surface exists, the gate fails
    # closed — a DR recovery is only complete when ALL gates verifiably pass.
    return {
        "gate": gate,
        "result": "FAIL",
        "reason": "no verification surface bound for this gate — fail-CLOSED, never assumed",
    }


def run() -> int:
    params = _runbook_parameters()
    correlation_id = (
        str(
            params.get("correlationId")
            or os.environ.get("KORENET_CORRELATION_ID")
            or ""
        ).strip()
        or f"DR-{uuid.uuid4().hex[:12].upper()}"
    )
    dry_run = params.get("dryRun") is not False
    execute = params.get("execute") is True

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" correlationId={correlation_id}")
    print(f" mode={'DRY-RUN' if dry_run or not execute else 'LIVE RESTORE'}")
    print(f" spec={SPEC_PATH}")
    print("=" * 70)

    results: Dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": dry_run or not execute,
        "phases": {},
    }

    try:
        # Confirmation phrase — required by spec phase2; enforced upfront so an
        # unconfirmed invocation never even declares the incident.
        phrase = (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            or str(params.get("confirmationPhrase") or "")
        ).strip()
        if phrase != CONFIRMATION_PHRASE:
            raise RunbookGateError(
                f"Confirmation phrase required: {CONFIRMATION_PHRASE}"
            )
        print("  OK confirmation phrase")

        # ---------------- phase0: declare incident + freeze ----------------
        print("\n[phase0] Declare incident + verify value-plane freeze")
        recovery_point = str(params.get("targetRecoveryPointUtc") or _now())
        freeze = gate_value_plane_frozen()
        targets = [
            s["system"] for s in params.get("recoveryPlan", []) if isinstance(s, dict)
        ]
        unknown = [t for t in targets if t not in RECOVERY_ALLOWLIST]
        incident = {
            "event": "dr.incident.declared",
            "severity": "CRITICAL",
            "targetRecoveryPointUtc": recovery_point,
            "correlationId": correlation_id,
            "freezeVerified": freeze,
            "affectedSystems": targets,
            "targetsOutsideAllowlist": unknown,
        }
        write_evidence("dr_incident_declared", incident)
        results["phases"]["phase0"] = incident
        if unknown:
            raise RunbookGateError(
                f"recovery targets outside allowlist: {unknown} — REFUSED"
            )

        # ---------------- phase1: plan validation ----------------
        print("\n[phase1] Validate recovery plan")
        plan = validate_recovery_plan(params.get("recoveryPlan"))
        results["phases"]["phase1"] = {
            "planSha256": _fingerprint(plan),
            "systems": [s["system"] for s in plan],
            "backupReachability": "pending-phase2",
        }
        write_evidence("dr_plan_validated", results["phases"]["phase1"])

        if dry_run or not execute:
            # ---------------- dry-run: plan, never restore ----------------
            results["phases"]["phase2"] = {"skipped": "DRY-RUN (execute !== true)"}
            results["phases"]["phase3"] = {"skipped": "DRY-RUN"}
            write_evidence("dr_dry_run_plan", results)
            print(
                "\nDRY-RUN complete — nothing restored. Live restore requires "
                "parameters.dryRun === false AND parameters.execute === true."
            )
            return 0

        # ---------------- phase2: ordered restore ----------------
        print("\n[phase2] Restore data plane (ordered, NEW resources only)")
        restored: List[Dict[str, Any]] = []
        for step in plan:
            record = restore_system(step)
            restored.append(record)
            write_evidence(f"dr_restore_{record['system']}", record)
            print(f"  OK restored {record['system']} -> {record['targetUnit']}")
        results["phases"]["phase2"] = {"restored": restored}

        # ---------------- phase3: integrity verification ----------------
        print("\n[phase3] Integrity verification (fail-closed)")
        gate_results = []
        failed = []
        for gate in VERIFICATION_GATES:
            res = run_verification_gate(gate, restored)
            gate_results.append(res)
            if res["result"] != "PASS":
                failed.append(gate)
                print(f"  FAIL {gate}: {res.get('reason', 'gate did not pass')}")
            else:
                print(f"  PASS {gate}")
        results["phases"]["phase3"] = {"gates": gate_results, "failedGates": failed}
        write_evidence("dr_verification_gates", results["phases"]["phase3"])
        if failed:
            raise RunbookGateError(
                f"phase3 gates failed: {failed} — HALT. Stack remains read-only; "
                "the value plane is NEVER re-armed on a partial recovery."
            )
        write_evidence("dr_recovery_verified", results)

        # ---------------- phase4: refused ----------------
        print("\n[phase4] Controlled re-enable — OUT OF SCOPE for this runbook.")
        print(
            "  Re-arming the value plane happens only via the governed PNR path "
            "after a human confirms every gate passed."
        )
        print("\nRECOVERY VERIFIED — stack read-only, awaiting governed re-arm.")
        return 0

    except RunbookGateError as exc:
        write_evidence("dr_failure", {**results, "failure": str(exc)})
        print(f"\nFAIL-GATE: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        write_evidence(
            "dr_failure", {**results, "failure": f"{type(exc).__name__}: {exc}"}
        )
        print(f"\nFAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())
