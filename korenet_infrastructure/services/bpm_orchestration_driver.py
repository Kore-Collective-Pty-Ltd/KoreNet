# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Drive BPM workflow instances through real sovereign orchestration phases."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.api.business_suite.bpm_seed import ensure_sovereign_bpm_definitions
from korenet_infrastructure.api.business_suite.bpm_router import _INSTANCES
from korenet_infrastructure.api.business_suite.core import utc_now

logger = logging.getLogger("KoreNet.BpmOrchestrationDriver")

PhaseExecutor = Callable[[str], Dict[str, Any]]


def _phase_executors() -> Dict[str, PhaseExecutor]:
    from korenet_infrastructure.services.ecosystem_parallel_apply import apply_parallel_ecosystem
    from korenet_infrastructure.services.life_ecosystem_service import (
        life_ladder_snapshot,
        validate_life_ladder,
    )
    from korenet_infrastructure.services.regulatory_ecosystem_service import (
        probe_control_planes,
        topology_hydration_snapshot,
        validate_regulatory,
    )
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        cross_integrate,
        deploy,
        enhance,
        monitor,
        validate,
    )
    from korenet_infrastructure.services.vault_ecosystem_orchestrator import orchestrate as vault_orchestrate

    return {
        "ENHANCE": lambda cid: enhance(correlation_id=cid),
        "VALIDATE": lambda cid: validate(correlation_id=cid, fail_closed=True),
        "REGULATORY_VALIDATE": lambda cid: validate_regulatory(correlation_id=cid, fail_closed=True),
        "LIFE_GATE": lambda cid: validate_life_ladder(correlation_id=cid, fail_closed=True),
        "LIFE_LADDER": lambda cid: life_ladder_snapshot(correlation_id=cid, seal_evidence=False),
        "TOPOLOGY_HYDRATION_STATUS": lambda cid: {
            "success": True,
            "correlationId": cid,
            "topology": topology_hydration_snapshot(),
            "controlPlanes": probe_control_planes(),
        },
        "CROSS_INTEGRATE": lambda cid: cross_integrate(correlation_id=cid, skip_bpm=True),
        "ORCHESTRATE": lambda cid: vault_orchestrate(correlation_id=cid),
        "MONITOR": lambda cid: monitor(correlation_id=cid),
        "DEPLOY": lambda cid: deploy(correlation_id=cid),
        "APPLY_PARALLEL": lambda cid: apply_parallel_ecosystem(correlation_id=cid),
    }


def _transition_instance(
    instance_id: str,
    *,
    to_state: str,
    actor: str,
    note: str,
) -> Dict[str, Any]:
    from korenet_infrastructure.api.business_suite.bpm_router import _DEFS

    instance = _INSTANCES.get(instance_id)
    if instance.get("status") == "completed":
        return instance

    defn = _DEFS.get(instance["definition_id"])
    current = instance["current_state"]
    allowed = {(t["from_state"], t["to_state"]) for t in defn.get("transitions", [])}
    if (current, to_state) not in allowed:
        logger.warning(
            "BPM transition skipped illegal move instance=%s %s -> %s",
            instance_id,
            current,
            to_state,
        )
        return instance

    now = utc_now()
    _INSTANCES.emit(
        "WORKFLOW_INSTANCE_TRANSITIONED",
        instance_id,
        {
            "from_state": current,
            "to_state": to_state,
            "actor": actor,
            "note": note,
            "at": now,
        },
        alert=True,
    )
    if to_state in defn.get("terminal_states", []):
        _INSTANCES.emit(
            "NOT_EVIDENCED",
            instance_id,
            {"final_state": to_state, "at": now},
            alert=True,
        )
    return _INSTANCES.get(instance_id)


def drive_bpm_orchestration(
    *,
    instance_id: Optional[str],
    phases: List[str],
    correlation_id: str,
    actor: str = "sovereign-ecosystem-orchestrator",
) -> Dict[str, Any]:
    """Execute real orchestration phases and advance the BPM instance in lockstep."""
    executors = _phase_executors()
    phase_results: Dict[str, Any] = {}
    transitions: List[Dict[str, Any]] = []
    failures: List[str] = []

    for phase in phases:
        normalized = phase.strip().upper()
        executor = executors.get(normalized)
        if executor is None:
            failures.append(f"unknown_phase:{normalized}")
            continue
        try:
            phase_results[normalized] = executor(correlation_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("Orchestration phase failed phase=%s correlationId=%s", normalized, correlation_id, exc_info=True)
            phase_results[normalized] = {"success": False, "error": str(exc)}
            failures.append(normalized)

        if instance_id:
            moved = _transition_instance(
                instance_id,
                to_state=normalized,
                actor=actor,
                note=f"live phase executed correlationId={correlation_id}",
            )
            transitions.append({
                "phase": normalized,
                "currentState": moved.get("current_state"),
                "status": moved.get("status"),
            })

    if instance_id:
        _transition_instance(
            instance_id,
            to_state="COMPLETE",
            actor=actor,
            note="orchestration cycle complete",
        )

    all_ok = all(
        r.get("success", r.get("valid", True))
        for r in phase_results.values()
        if isinstance(r, dict)
    ) and not failures

    return {
        "orchestrationMode": "LIVE",
        "correlationId": correlation_id,
        "bpmInstanceId": instance_id,
        "phasesExecuted": list(phase_results.keys()),
        "phaseResults": phase_results,
        "transitions": transitions,
        "success": all_ok,
        "failures": failures,
        "drivenAt": utc_now(),
    }


def start_live_orchestration_workflow(
    *,
    ecosystem_id: str,
    correlation_id: str,
    phases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Seed BPM definitions, start workflow + instance, and drive real phases."""
    from korenet_infrastructure.services.ecosystem_bpm_bridge import start_orchestration_workflow

    seed = ensure_sovereign_bpm_definitions()
    phase_list = phases or [
        "ENHANCE",
        "VALIDATE",
        "REGULATORY_VALIDATE",
        "LIFE_GATE",
        "LIFE_LADDER",
        "TOPOLOGY_HYDRATION_STATUS",
        "CROSS_INTEGRATE",
        "ORCHESTRATE",
        "MONITOR",
        "DEPLOY",
    ]
    workflow = start_orchestration_workflow(
        ecosystem_id=ecosystem_id,
        correlation_id=correlation_id,
        phases=phase_list,
    )
    driven = drive_bpm_orchestration(
        instance_id=workflow.get("bpmInstanceId"),
        phases=phase_list,
        correlation_id=correlation_id,
    )
    return {
        **workflow,
        "seed": seed,
        "drive": driven,
        "orchestrationMode": "LIVE",
        "success": driven.get("success", False),
    }
