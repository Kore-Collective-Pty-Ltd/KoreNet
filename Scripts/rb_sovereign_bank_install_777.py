#!/usr/bin/env python3
"""Evidence-gated Sovereign Bank Connectivity Factory install/reconcile runbook.

Modes (``installMode``):
  - ``validate``              : read-only discovery of all 12 action steps.
  - ``reconcile``             : discover each step, reuse healthy components,
                                run the rest in dependency order and stop at the
                                first failure or step still awaiting input
                                (e.g. the CA-signed certificate). Resumable.
  - ``reconcile-and-go-live`` : reconcile, then the go-live sequence (certify,
                                and switch production routes only if certified).
                                Requires the full production gate set backed by
                                verified external evidence.

``steps`` may restrict the run to a subset of the action runbooks; order is
always the dependency order. Evidence, rollback reference and the exact
confirmation phrase are required before any discovery or mutation. The
executor-side gates (PNR preflight, signed approval envelope) are enforced
upstream before dispatch. No money movement, payment, settlement or ledger
surface.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rb_sovereign_bank_action_777 as actions  # noqa: E402

RUNBOOK_ID = "RB-SOVEREIGN-BANK-INSTALL-777"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
INSTALL_MODES = {"validate", "reconcile", "reconcile-and-go-live"}
PRODUCTION_GATES = actions.PRODUCTION_GATES


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_parameters() -> dict[str, Any]:
    parameters: dict[str, Any] = {}
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parameters = parsed
        except json.JSONDecodeError:
            return {"_parameterError": "KORENET_RUNBOOK_PARAMETERS is not valid JSON"}
    elif len(sys.argv) > 1:
        try:
            parsed = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                parameters = parsed
        except (OSError, json.JSONDecodeError):
            return {"_parameterFileError": True}
    for env_key, param_key in (
        ("KORENET_RUNBOOK_ID", "runbookId"),
        ("KORENET_CORRELATION_ID", "correlationId"),
        ("KORENET_CONFIRMATION_PHRASE", "confirmationPhrase"),
    ):
        env_value = os.environ.get(env_key)
        if env_value and not parameters.get(param_key):
            parameters[param_key] = env_value
    return parameters


def gate_value(gates: dict[str, Any], name: str) -> bool:
    value = gates.get(name)
    return value is True or str(value).strip().lower() in {"true", "pass", "verified"}


def field_present(value: Any) -> bool:
    return actions.field_present(value)


def verified_gate_coverage(evidence_refs: list[Any]) -> set[str]:
    return actions.verified_gate_coverage(evidence_refs)


def resolve_steps(parameters: dict[str, Any]) -> tuple[tuple[str, ...], list[str]]:
    requested = parameters.get("steps")
    if not requested:
        return actions.INSTALL_SEQUENCE, []
    if isinstance(requested, str):
        requested = [requested]
    unknown = [str(step) for step in requested if step not in actions.INSTALL_SEQUENCE]
    selected = tuple(step for step in actions.INSTALL_SEQUENCE if step in requested)
    return selected, [f"Unknown install step: {step}" for step in unknown]


def main() -> int:
    parameters = load_parameters()
    correlation_id = str(parameters.get("correlationId") or "unknown")
    confirmation = str(parameters.get("confirmationPhrase") or "")
    gates = parameters.get("gates")
    evidence_refs = parameters.get("evidenceReferences")

    if not isinstance(gates, dict):
        gates = {}
    if not isinstance(evidence_refs, list):
        evidence_refs = []

    install_mode = str(parameters.get("installMode") or "validate")
    blockers: list[str] = []

    if install_mode not in INSTALL_MODES:
        blockers.append(f"Unsupported deployment mode: {install_mode}")
    steps, step_blockers = resolve_steps(parameters)
    blockers.extend(step_blockers)

    # Install/reconcile is a mutation proposal: it requires authenticated
    # external evidence before it may be handed to the authorized executor.
    # Full production-gate coverage is only demanded when the mode arms the
    # go-live transition.
    if not evidence_refs:
        blockers.append("Authenticated evidenceReferences are required")
    covered = verified_gate_coverage(evidence_refs)
    if not covered:
        blockers.append("At least one verified external evidence reference is required")
    if install_mode == "reconcile-and-go-live":
        for gate in PRODUCTION_GATES:
            if gate not in covered:
                blockers.append(f"Missing verified external evidence for gate: {gate}")
        for gate in PRODUCTION_GATES:
            if not gate_value(gates, gate):
                blockers.append(f"Missing or unverified production gate: {gate}")
        for field in ("bankProfile", "bankEnvironment"):
            if not field_present(parameters.get(field)):
                blockers.append(f"{field} is required for reconcile-and-go-live")

    if parameters.get("requireRollback") is not False and not field_present(
        parameters.get("rollbackReference")
    ):
        blockers.append("A registered rollback reference is required before mutation")

    if confirmation != CONFIRMATION:
        blockers.append("Exact confirmation phrase is required")

    result: dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "installMode": install_mode,
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "blockers": blockers,
        "evidenceReferences": evidence_refs,
    }
    if blockers:
        result.update({"decision": "HOLD", "executionPerformed": False})
        print(json.dumps(result, sort_keys=True))
        return 0

    work_dir = actions.output_dir(parameters, correlation_id)
    result["outputDir"] = str(work_dir)
    reconciliation = actions.reconcile(
        parameters, work_dir, steps=steps, mutate=install_mode != "validate"
    )
    result["reconciliation"] = reconciliation
    result["decision"] = reconciliation["outcome"]
    result["executionPerformed"] = reconciliation["executionPerformed"]
    if (
        install_mode == "reconcile-and-go-live"
        and reconciliation["outcome"] == "EXECUTED"
    ):
        go_live = actions.go_live_execute(parameters, work_dir)
        result["goLive"] = go_live
        result["decision"] = go_live.get("decision") or "FAILED"
        result["executionPerformed"] = bool(
            result["executionPerformed"] or go_live.get("executionPerformed")
        )
    print(json.dumps(result, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
