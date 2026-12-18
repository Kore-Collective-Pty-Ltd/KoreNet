"""Parallel ecosystem apply - 40 workers x N rounds across all registry + fleet targets."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.services.fleet_health_probe import (
    _load_inventory,
    probe_internal_path,
    probe_service,
    probe_summary,
)
from korenet_infrastructure.services.regulatory_ecosystem_service import (
    certifications_snapshot,
    depository_snapshot,
    probe_control_planes,
    registrations_snapshot,
    regulatory_reporting_snapshot,
    topology_hydration_snapshot,
    validate_regulatory,
    validations_snapshot,
)
from korenet_infrastructure.services.life_ecosystem_service import (
    life_ladder_dashboard,
    validate_life_ladder,
    life_rung_snapshot,
    life_ladder_snapshot,
)
from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
    _api_base,
    _load_registry,
    _probe_domain,
    apply_omega777_envelope,
    cross_integrate,
    deploy,
    enhance,
    monitor,
    validate,
)
from korenet_infrastructure.services.vault_ecosystem_orchestrator import (
    cross_integrate as vault_cross_integrate,
    validate_ecosystem as vault_validate,
    vault_inventory,
)

logger = logging.getLogger("KoreNet.EcosystemParallelApply")

DEFAULT_PARALLEL = 40
DEFAULT_REPEAT = 5

_PHASE_RUNNERS: Dict[str, Callable[..., Dict[str, Any]]] = {}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _register_phase_runners() -> None:
    if _PHASE_RUNNERS:
        return
    _PHASE_RUNNERS.update(
        {
            "ENHANCE": lambda cid: enhance(correlation_id=cid),
            "VALIDATE": lambda cid: validate(correlation_id=cid, fail_closed=False),
            "REGULATORY_VALIDATE": lambda cid: validate_regulatory(
                correlation_id=cid, fail_closed=False
            ),
            "LIFE_GATE": lambda cid: validate_life_ladder(correlation_id=cid, fail_closed=False),
            "LIFE_LADDER": lambda cid: life_ladder_snapshot(correlation_id=cid, seal_evidence=False),
            "TOPOLOGY_HYDRATION_STATUS": lambda cid: {
                "topology": topology_hydration_snapshot(),
                "controlPlanes": probe_control_planes(),
            },
            "CROSS_INTEGRATE": lambda cid: cross_integrate(correlation_id=cid),
            "ORCHESTRATE": lambda cid: vault_cross_integrate(correlation_id=cid),
            "MONITOR": lambda cid: monitor(correlation_id=cid),
            "DEPLOY": lambda cid: deploy(correlation_id=cid),
        }
    )


def _build_apply_tasks(*, correlation_id: str) -> List[Dict[str, Any]]:
    """Flatten every apply target from fleet inventory + sovereign registry."""
    reg = _load_registry()
    base = _api_base()
    tasks: List[Dict[str, Any]] = []
    seq = 0

    for svc in _load_inventory():
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "fleet_probe",
                "target": svc.get("key"),
                "domain": svc.get("domain"),
                "correlationId": correlation_id,
                "payload": svc,
            }
        )

    for domain, cfg in (reg.get("domains") or {}).items():
        for path in cfg.get("internalPaths") or []:
            seq += 1
            tasks.append(
                {
                    "taskId": f"T{seq:04d}",
                    "kind": "internal_probe",
                    "target": path,
                    "domain": domain,
                    "correlationId": correlation_id,
                    "payload": {"path": path, "base": base},
                }
            )
        for host in cfg.get("externalHosts") or []:
            seq += 1
            tasks.append(
                {
                    "taskId": f"T{seq:04d}",
                    "kind": "external_probe",
                    "target": host,
                    "domain": domain,
                    "correlationId": correlation_id,
                    "payload": {"host": host},
                }
            )
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "domain_validate",
                "target": domain,
                "domain": domain,
                "correlationId": correlation_id,
            }
        )

    for snap_kind, fn in (
        ("certifications", certifications_snapshot),
        ("registrations", registrations_snapshot),
        ("depository", depository_snapshot),
        ("regulatory_reporting", regulatory_reporting_snapshot),
    ):
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "regulatory_snapshot",
                "target": snap_kind,
                "domain": "regulatory",
                "correlationId": correlation_id,
                "payload": {"fn": fn},
            }
        )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "validations_aggregate",
            "target": "validations",
            "domain": "validations",
            "correlationId": correlation_id,
        }
    )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "topology_hydration",
            "target": "topology",
            "domain": "topology",
            "correlationId": correlation_id,
        }
    )

    for plane in probe_control_planes():
        plane_id = plane.get("id") or plane.get("plane")
        if not plane_id:
            continue
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "control_plane",
                "target": plane_id,
                "domain": "topology",
                "correlationId": correlation_id,
                "payload": plane,
            }
        )

    for target in reg.get("crossIntegrationTargets") or []:
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "cross_integration_target",
                "target": target,
                "domain": "sovereign",
                "correlationId": correlation_id,
            }
        )

    _register_phase_runners()
    for phase in reg.get("orchestrationPhases") or []:
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "orchestration_phase",
                "target": phase,
                "domain": "orchestration",
                "correlationId": correlation_id,
            }
        )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "vault_inventory",
            "target": "vault_inventory",
            "domain": "vaults",
            "correlationId": correlation_id,
        }
    )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "vault_validate",
            "target": "vault_ecosystem",
            "domain": "vaults",
            "correlationId": correlation_id,
        }
    )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "life_ladder_full",
            "target": "life_ladder",
            "domain": "life",
            "correlationId": correlation_id,
        }
    )

    for rung in ("L", "I", "F", "E"):
        seq += 1
        tasks.append(
            {
                "taskId": f"T{seq:04d}",
                "kind": "life_rung",
                "target": rung,
                "domain": "life",
                "correlationId": correlation_id,
            }
        )

    seq += 1
    tasks.append(
        {
            "taskId": f"T{seq:04d}",
            "kind": "life_gate",
            "target": "cutover_gate",
            "domain": "life",
            "correlationId": correlation_id,
        }
    )

    return tasks


def _execute_task(task: Dict[str, Any], *, round_num: int) -> Dict[str, Any]:
    """Run a single apply task; return structured result."""
    started = time.perf_counter()
    kind = task.get("kind")
    target = task.get("target")
    cid = task.get("correlationId")
    success = False
    detail: Dict[str, Any] = {}

    try:
        if kind == "fleet_probe":
            detail = probe_service(task.get("payload") or {})
            success = bool(detail.get("healthy"))
        elif kind == "internal_probe":
            payload = task.get("payload") or {}
            detail = probe_internal_path(payload.get("base", _api_base()), payload.get("path", "/"))
            success = bool(detail.get("healthy"))
        elif kind == "external_probe":
            host = (task.get("payload") or {}).get("host", "")
            detail = probe_service({"key": host, "host": host, "domain": task.get("domain")})
            success = bool(detail.get("healthy"))
        elif kind == "domain_validate":
            detail = _probe_domain(str(target))
            summary = detail.get("summary") or {}
            success = summary.get("total", 0) == 0 or summary.get("live", 0) > 0
        elif kind == "regulatory_snapshot":
            fn = (task.get("payload") or {}).get("fn")
            detail = fn() if callable(fn) else {}
            success = bool(detail.get("available"))
        elif kind == "validations_aggregate":
            detail = validations_snapshot(correlation_id=cid)
            success = bool(detail.get("valid"))
        elif kind == "topology_hydration":
            detail = topology_hydration_snapshot()
            success = bool(detail.get("available"))
        elif kind == "control_plane":
            detail = task.get("payload") or {}
            success = bool(detail.get("healthy"))
        elif kind == "cross_integration_target":
            detail = {"target": target, "declared": True}
            success = True
        elif kind == "orchestration_phase":
            runner = _PHASE_RUNNERS.get(str(target))
            if runner:
                detail = runner(cid)
                success = bool(
                    detail.get("success", detail.get("valid", True))
                    if isinstance(detail, dict)
                    else True
                )
            else:
                detail = {"phase": target, "skipped": True}
                success = True
        elif kind == "vault_inventory":
            detail = vault_inventory()
            success = int(detail.get("total") or 0) >= 13
        elif kind == "vault_validate":
            detail = vault_validate(correlation_id=cid, fail_closed=False)
            success = bool(detail.get("valid"))
        elif kind == "life_ladder_full":
            detail = life_ladder_snapshot(correlation_id=cid, seal_evidence=False)
            success = bool(detail.get("available")) and bool(detail.get("allGreen"))
        elif kind == "life_rung":
            detail = life_rung_snapshot(str(target), correlation_id=cid)
            rung = detail.get("rung") or {}
            success = bool(detail.get("available")) and rung.get("status") == "GREEN"
        elif kind == "life_gate":
            detail = validate_life_ladder(correlation_id=cid, fail_closed=False)
            success = bool(detail.get("armedForCutover"))
        else:
            detail = {"error": f"unknown_kind:{kind}"}
            success = False
    except Exception as exc:
        logger.debug("Task %s failed: %s", task.get("taskId"), exc)
        detail = {"error": str(exc)}
        success = False

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return {
        "taskId": task.get("taskId"),
        "kind": kind,
        "target": target,
        "domain": task.get("domain"),
        "round": round_num,
        "success": success,
        "elapsedMs": elapsed_ms,
        "detail": _summarize_detail(detail),
    }


def _summarize_detail(detail: Any) -> Dict[str, Any]:
    """Keep worker payloads bounded for API responses."""
    if not isinstance(detail, dict):
        return {"value": str(detail)[:200]}
    out: Dict[str, Any] = {}
    for key in (
        "service",
        "url",
        "statusCode",
        "healthy",
        "available",
        "valid",
        "success",
        "operation",
        "total",
        "error",
        "target",
        "phase",
        "skipped",
    ):
        if key in detail:
            out[key] = detail[key]
    if "summary" in detail and isinstance(detail["summary"], dict):
        out["summary"] = detail["summary"]
    return out


def apply_parallel_ecosystem(
    *,
    correlation_id: Optional[str] = None,
    parallel: int = DEFAULT_PARALLEL,
    repeat: int = DEFAULT_REPEAT,
) -> Dict[str, Any]:
    """
    Apply sovereign ecosystem operations across all targets.

    Uses ``parallel`` concurrent workers (default 40) and repeats the full
    sweep ``repeat`` times (default 5).
    """
    cid = correlation_id or str(uuid.uuid4())
    parallel = max(1, min(int(parallel), 128))
    repeat = max(1, min(int(repeat), 20))
    started = time.perf_counter()

    tasks = _build_apply_tasks(correlation_id=cid)
    rounds: List[Dict[str, Any]] = []
    all_results: List[Dict[str, Any]] = []

    for round_num in range(1, repeat + 1):
        round_started = time.perf_counter()
        round_results: List[Dict[str, Any]] = []

        with ThreadPoolExecutor(max_workers=parallel) as pool:
            futures = {
                pool.submit(_execute_task, task, round_num=round_num): task
                for task in tasks
            }
            for fut in as_completed(futures):
                task = futures[fut]
                try:
                    round_results.append(fut.result())
                except Exception as exc:
                    round_results.append(
                        {
                            "taskId": task.get("taskId"),
                            "kind": task.get("kind"),
                            "target": task.get("target"),
                            "round": round_num,
                            "success": False,
                            "error": str(exc),
                        }
                    )

        round_results.sort(key=lambda r: (r.get("round", 0), r.get("taskId", "")))
        passed = sum(1 for r in round_results if r.get("success"))
        round_summary = {
            "round": round_num,
            "tasksTotal": len(round_results),
            "tasksPassed": passed,
            "tasksFailed": len(round_results) - passed,
            "passRate": round(passed / len(round_results), 4) if round_results else 0.0,
            "elapsedMs": int((time.perf_counter() - round_started) * 1000),
            "probeSummary": probe_summary(
                [
                    {
                        "healthy": r.get("success"),
                        "service": r.get("target"),
                    }
                    for r in round_results
                ]
            ),
        }
        rounds.append(round_summary)
        all_results.extend(round_results)

    total_passed = sum(1 for r in all_results if r.get("success"))
    total_tasks = len(all_results)
    reg = _load_registry()

    result = {
        "success": total_passed == total_tasks,
        "operation": "APPLY_PARALLEL",
        "correlationId": cid,
        "applyId": f"APA-{uuid.uuid4().hex[:12].upper()}",
        "parallel": parallel,
        "repeat": repeat,
        "tasksPerRound": len(tasks),
        "totalTasksExecuted": total_tasks,
        "totalPassed": total_passed,
        "totalFailed": total_tasks - total_passed,
        "passRate": round(total_passed / total_tasks, 4) if total_tasks else 0.0,
        "rounds": rounds,
        "domainsCovered": list((reg.get("domains") or {}).keys()),
        "orchestrationPhases": reg.get("orchestrationPhases") or [],
        "resultsSample": all_results[:80],
        "resultsTruncated": len(all_results) > 80,
        "appliedAt": _utc_now(),
        "elapsedMs": int((time.perf_counter() - started) * 1000),
    }
    return apply_omega777_envelope(result, operation="APPLY_PARALLEL")
