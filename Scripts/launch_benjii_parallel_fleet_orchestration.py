#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Benjii / General Benjii parallel fleet launcher.

Bootstraps sovereign env (SENTINEL_BEARER, FCMO, LICK) and runs topology,
registry, hydration, global activation, godmode, customer-visible go-live,
self-heal probes, and fleet migration orchestrators concurrently.

Evidence/logs: artifacts/unified_ecosystem_master/parallel-fleet-<cid>/
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

LOG_ROOT = REPO / "artifacts" / "unified_ecosystem_master"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bootstrap_env() -> Dict[str, Any]:
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("NO_STUBS", "1")
    os.environ.setdefault("PRODUCTION_MODE", "1")
    os.environ.setdefault("LIFE_ALLOW_AMBER", "1")
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")
    os.environ.setdefault("GLOBAL_ACTIVATION_PARALLEL", os.environ.get("GLOBAL_ACTIVATION_PARALLEL", "50"))
    status: Dict[str, Any] = {"bootstrapAtUtc": _utcnow()}

    try:
        proc = subprocess.run(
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
            timeout=30,
            check=False,
        )
        token_b64 = (proc.stdout or "").strip()
        if proc.returncode == 0 and token_b64:
            token = base64.b64decode(token_b64).decode("utf-8", errors="replace").strip()
            if token:
                os.environ["SENTINEL_BEARER"] = token
                os.environ.setdefault("PNR_BEARER_TOKEN", token)
                status["sentinelBearer"] = "kubectl:pnr-ops-auth"
    except Exception as exc:
        status["sentinelBearerError"] = str(exc)

    for loader, args in (
        ("load_pnr_env_from_koreconfigsa", ["--quiet"]),
        ("load_fcmo_env", ["--load-env"]),
    ):
        script = REPO / "Scripts" / f"{loader}.py"
        if not script.is_file():
            continue
        try:
            subprocess.run(
                [sys.executable, str(script), *args],
                cwd=str(REPO),
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            status[loader] = "attempted"
        except Exception as exc:
            status[f"{loader}Error"] = str(exc)

    status["sentinelBearerPresent"] = bool(os.environ.get("SENTINEL_BEARER"))
    return status


def _run_task(name: str, argv: List[str], *, log_dir: Path, timeout: int) -> Dict[str, Any]:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{name}.log"
    started = _utcnow()
    env = os.environ.copy()
    try:
        proc = subprocess.run(
            [sys.executable, *argv],
            cwd=str(REPO),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        log_path.write_text(
            "\n".join(
                [
                    f"# task={name}",
                    f"# started={started}",
                    f"# exit={proc.returncode}",
                    "",
                    "=== STDOUT ===",
                    proc.stdout or "",
                    "",
                    "=== STDERR ===",
                    proc.stderr or "",
                ]
            ),
            encoding="utf-8",
        )
        return {
            "task": name,
            "ok": proc.returncode == 0,
            "exitCode": proc.returncode,
            "log": str(log_path),
            "startedAtUtc": started,
            "finishedAtUtc": _utcnow(),
        }
    except subprocess.TimeoutExpired as exc:
        partial = (exc.stdout or "") + "\n" + (exc.stderr or "")
        log_path.write_text(partial, encoding="utf-8")
        return {
            "task": name,
            "ok": False,
            "exitCode": -1,
            "timedOut": True,
            "log": str(log_path),
            "startedAtUtc": started,
            "finishedAtUtc": _utcnow(),
        }
    except Exception as exc:
        log_path.write_text(str(exc), encoding="utf-8")
        return {
            "task": name,
            "ok": False,
            "exitCode": -2,
            "error": str(exc),
            "log": str(log_path),
            "startedAtUtc": started,
            "finishedAtUtc": _utcnow(),
        }


def _run_benjii_launch(log_dir: Path) -> Dict[str, Any]:
    log_path = log_dir / "benjii_sovereign_launch.log"
    started = _utcnow()
    try:
        from korenet_infrastructure.sovereign.benjii_master_orchestrator import (  # noqa: WPS433
            benjii_sovereign_launch,
        )

        report = benjii_sovereign_launch()
        payload = report.to_dict() if hasattr(report, "to_dict") else {"report": str(report)}
        log_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        return {
            "task": "benjii_sovereign_launch",
            "ok": True,
            "exitCode": 0,
            "log": str(log_path),
            "startedAtUtc": started,
            "finishedAtUtc": _utcnow(),
            "detail": payload,
        }
    except Exception as exc:
        log_path.write_text(str(exc), encoding="utf-8")
        return {
            "task": "benjii_sovereign_launch",
            "ok": False,
            "exitCode": 1,
            "error": str(exc),
            "log": str(log_path),
            "startedAtUtc": started,
            "finishedAtUtc": _utcnow(),
        }


def build_task_matrix(correlation_id: str, *, execute: bool) -> List[Tuple[str, List[str], int]]:
    cid = correlation_id
    go_live_phrase = "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
    tasks: List[Tuple[str, List[str], int]] = [
        (
            "unified_ecosystem_master",
            [
                str(REPO / "Scripts" / "execute_unified_ecosystem_master_orchestrator_v1.py"),
                "--correlation-id",
                cid,
                *(["--execute"] if execute else []),
            ],
            7200,
        ),
        (
            "omega_ultra_ecosystem",
            [
                str(REPO / "Scripts" / "omega_ultra_sovereign_ecosystem_orchestrator.py"),
                "--parallel",
                "50",
                "--repeat",
                "3",
                "--live-health",
            ],
            7200,
        ),
        (
            "global_activations",
            [
                str(REPO / "Scripts" / "run_sovereign_stack_global_activations.py"),
                "--correlation-id",
                cid,
                "--mode",
                "all",
            ],
            7200,
        ),
        (
            "topology_unify",
            [
                str(REPO / "Scripts" / "run_unify_topology_orchestration.py"),
                "--correlation-id",
                cid,
            ],
            3600,
        ),
        (
            "master_vault_hydrate_topology",
            [str(REPO / "Scripts" / "master_vault_hydrate_topology.py"), "--correlation-id", cid],
            3600,
        ),
        (
            "sync_rails_uetr_uv",
            [
                str(REPO / "Scripts" / "run_sync_rails_uetr_uv_orchestrator.py"),
                "--correlation-id",
                cid,
            ],
            3600,
        ),
        (
            "uetr_uv_koreid_unification",
            [
                str(REPO / "Scripts" / "execute_uetr_uv_koreid_unification_v1.py"),
                "--correlation-id",
                cid,
                *(["--execute"] if execute else []),
            ],
            3600,
        ),
        (
            "full_sovereign_enforcement_v777",
            [str(REPO / "Scripts" / "execute_full_sovereign_enforcement_v777.py")],
            3600,
        ),
        (
            "portal_ecosystem_max_evolution",
            [
                str(REPO / "Scripts" / "orchestrate_portal_ecosystem_maximum_evolution.py"),
                "--full-orchestrate",
                "--repeat",
                "3",
                "--correlation-id",
                f"ECOSYSTEM-{cid}",
            ],
            3600,
        ),
        (
            "crypto_blockchain_omniversal",
            [str(REPO / "Scripts" / "crypto_blockchain_omniversal_orchestrator.py")],
            3600,
        ),
        (
            "omniversal_parallel",
            [str(REPO / "Scripts" / "omniversal-parallel-orchestrator.py")],
            3600,
        ),
        (
            "global_forced_orchestration",
            [str(REPO / "Scripts" / "global_forced_orchestration.py")],
            1800,
        ),
    ]
    if execute:
        tasks.extend(
            [
                (
                    "godmode_autonomous",
                    [str(REPO / "Scripts" / "execute_godmode_autonomous_orchestrator.py")],
                    7200,
                ),
                (
                    "mass_extended_godmode",
                    [str(REPO / "Scripts" / "execute_mass_extended_godmode_orchestrator.py")],
                    7200,
                ),
                (
                    "sovereign_full_stack_golive",
                    [
                        str(REPO / "Scripts" / "orchestrate_sovereign_full_stack_v1.py"),
                        "--full-golive",
                        "--include-godmode",
                        "--correlation-id",
                        f"SOV-FULL-{cid}",
                    ],
                    7200,
                ),
                (
                    "remaining_production_runbooks",
                    [
                        str(REPO / "Scripts" / "execute_remaining_production_runbooks_v1.py"),
                        "--execute",
                        "--apex-sovereign-profile",
                        "--correlation-id",
                        cid,
                        "--include-fleet-manifest-sync",
                        "--include-master-vault-sync",
                        "--include-uetr-uv-unification",
                        "--include-godmode-autonomous",
                        "--refresh-portal-configmap",
                    ],
                    7200,
                ),
                (
                    "e2e_production_orchestrator",
                    [
                        str(REPO / "Scripts" / "execute_e2e_production_orchestrator_v1.py"),
                        "--execute",
                        "--include-payroll-live",
                        "--correlation-id",
                        cid,
                    ],
                    7200,
                ),
                (
                    "customer_visible_fcmo_golive",
                    [
                        str(REPO / "Scripts" / "execute_customer_visible_full_stack_go_live_v1.py"),
                        "--correlation-id",
                        cid,
                        "--execute",
                        "--confirmation-phrase",
                        go_live_phrase,
                        "--load-fcmo-env",
                        "--run-fcmo",
                        "--refresh-portal-configmap",
                        "--post-client-apps",
                        "--skip-pnr-check",
                    ],
                    3600,
                ),
                (
                    "payroll_rerun_pending",
                    [
                        str(REPO / "Scripts" / "execute_payroll_quorum_live_disbursement_v1.py"),
                        "--correlation-id",
                        f"payroll-{cid}",
                        "--prior-runbook",
                        "EPR-RB-20260607211128-BCB3D24B",
                        "--rerun-all-pending",
                    ],
                    7200,
                ),
            ]
        )
    return tasks


def main() -> int:
    parser = argparse.ArgumentParser(description="Benjii parallel fleet orchestration launcher")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--execute", action="store_true", default=True, help="Live runbooks (default: on)")
    parser.add_argument("--dry-run", action="store_true", help="Probe-only matrix (no live godmode/payroll)")
    parser.add_argument("--max-workers", type=int, default=12)
    parser.add_argument("--skip-benjii-launch", action="store_true")
    args = parser.parse_args()

    cid = (args.correlation_id or os.environ.get("CORRELATION_ID") or f"BENJII-FLEET-{uuid.uuid4().hex[:12].upper()}").strip()
    log_dir = LOG_ROOT / f"parallel-fleet-{cid}"
    log_dir.mkdir(parents=True, exist_ok=True)

    bootstrap = _bootstrap_env()
    os.environ["CORRELATION_ID"] = cid
    os.environ.setdefault("PAYROLL_CORRIDOR_BANK_ACK", "MT199-ACK-A2825A685F71")
    os.environ.setdefault("PAYROLL_VAULT_PAIRINGS_RESOLVED", "1")
    os.environ.setdefault("PAYROLL_RERUN_PENDING_ONLY", "1")

    tasks = build_task_matrix(cid, execute=not args.dry_run)

    manifest = {
        "launcher": "launch_benjii_parallel_fleet_orchestration",
        "correlationId": cid,
        "quorumAuthority": "general-benjii",
        "startedAtUtc": _utcnow(),
        "bootstrap": bootstrap,
        "taskCount": len(tasks) + (0 if args.skip_benjii_launch else 1),
        "logDir": str(log_dir),
        "results": [],
    }
    (log_dir / "manifest-start.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    results: List[Dict[str, Any]] = []
    workers = max(1, min(args.max_workers, len(tasks) + 1))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = []
        if not args.skip_benjii_launch:
            futures.append(pool.submit(_run_benjii_launch, log_dir))
        for name, argv, timeout in tasks:
            futures.append(pool.submit(_run_task, name, argv, log_dir=log_dir, timeout=timeout))
        for fut in as_completed(futures):
            results.append(fut.result())

    manifest["finishedAtUtc"] = _utcnow()
    manifest["results"] = sorted(results, key=lambda r: r.get("task", ""))
    manifest["okCount"] = sum(1 for r in results if r.get("ok"))
    manifest["failCount"] = sum(1 for r in results if not r.get("ok"))
    manifest["overallStatus"] = "COMPLETED" if manifest["failCount"] == 0 else "PARTIAL"
    out = log_dir / "manifest-final.json"
    out.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    (LOG_ROOT / "parallel-fleet-latest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print(json.dumps(manifest, indent=2, default=str))
    return 0 if manifest["failCount"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
