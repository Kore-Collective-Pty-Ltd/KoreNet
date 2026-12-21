#!/usr/bin/env python3
"""Evidence-gated Sovereign Bank Connectivity Factory go-live runbook.

Execution order once every precondition holds:
  1. PRODUCTION-CERTIFY — live probes + gate report.
  2. Only if certification verified every gate and every probe was reachable:
     APIM-ROUTES — configure the bank's production API operations, then link
     the API to ``apimProductId`` (when supplied) so subscribers can call it.

Each of the 12 production gates must be claimed AND backed by a verified
external evidence reference; anything less returns HOLD with no mutation. The
executor-side gates (exact phrase, PNR preflight, signed approval envelope)
are enforced upstream before dispatch. This runbook moves no money and has no
payment, settlement or ledger surface.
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

RUNBOOK_ID = "RB-SOVEREIGN-BANK-GO-LIVE-777"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
GATES = actions.PRODUCTION_GATES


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

    missing_gates = [gate for gate in GATES if not gate_value(gates, gate)]
    missing_profile = not str(parameters.get("bankProfile") or "").strip()
    missing_environment = str(parameters.get("bankEnvironment") or "").lower() not in {
        "uat",
        "production",
    }

    blockers = [f"Missing or unverified gate: {gate}" for gate in missing_gates]
    if missing_profile:
        blockers.append("bankProfile is required")
    if missing_environment:
        blockers.append("bankEnvironment must be uat or production")
    if not evidence_refs:
        blockers.append("Authenticated evidenceReferences are required")
    covered = actions.verified_gate_coverage(evidence_refs)
    for gate in GATES:
        if gate not in covered:
            blockers.append(f"Missing verified external evidence for gate: {gate}")
    if not actions.field_present(parameters.get("azureApimResourceId")):
        blockers.append(
            "azureApimResourceId is required for the production route switch"
        )
    if not actions.field_present(
        parameters.get("operations") or parameters.get("apiOperations")
    ):
        blockers.append("operations are required for the production route switch")
    if confirmation != CONFIRMATION:
        blockers.append("Exact confirmation phrase is required")

    result: dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "blockers": blockers,
        "gates": {gate: gate_value(gates, gate) for gate in GATES},
        "evidenceReferences": evidence_refs,
    }
    if blockers:
        result.update({"decision": "HOLD", "executionPerformed": False})
    else:
        work_dir = actions.output_dir(parameters, correlation_id)
        result["outputDir"] = str(work_dir)
        result.update(actions.go_live_execute(parameters, work_dir))
    print(json.dumps(result, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
