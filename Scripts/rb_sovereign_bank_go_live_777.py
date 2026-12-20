#!/usr/bin/env python3
"""Evidence-gated Sovereign Bank Connectivity Factory go-live runbook.

This handler deliberately has no bank, DNS, certificate, Kubernetes, APIM,
payment, settlement, or ledger mutation surface. It validates authenticated
evidence references and returns HOLD until all production gates are present.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RUNBOOK_ID = "RB-SOVEREIGN-BANK-GO-LIVE-777"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
GATES = (
    "sovereignPlane",
    "organizationOV",
    "bankPKI",
    "apim",
    "outboundMtls",
    "inboundMtls",
    "usettle",
    "iso20022",
    "uatCertification",
    "bankApproval",
    "externalCreditEvidence",
    "reconciliation",
)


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
    if confirmation != CONFIRMATION:
        blockers.append("Exact confirmation phrase is required")

    result = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "decision": "HOLD" if blockers else "READY_FOR_AUTHORIZED_EXECUTION",
        "executionPerformed": False,
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "blockers": blockers,
        "gates": {gate: gate_value(gates, gate) for gate in GATES},
        "evidenceReferences": evidence_refs,
    }
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
