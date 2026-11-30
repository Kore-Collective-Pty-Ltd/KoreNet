#!/usr/bin/env python3
"""Evidence-gated Sovereign Bank Connectivity Factory install/reconcile runbook.

This handler deliberately has no bank, DNS, certificate, Kubernetes, APIM,
payment, settlement, or ledger mutation surface. It validates the requested
deployment mode, authenticated evidence references and returns HOLD until the
evidence and the exact confirmation phrase are present. ``reconcile-and-go-live``
additionally requires the full production gate set — matching the go-live
runbook — because it arms the production transition.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RUNBOOK_ID = "RB-SOVEREIGN-BANK-INSTALL-777"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
INSTALL_MODES = {"validate", "reconcile", "reconcile-and-go-live"}
PRODUCTION_GATES = (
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


def field_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def verified_gate_coverage(evidence_refs: list[Any]) -> set[str]:
    covered: set[str] = set()
    for reference in evidence_refs:
        if not isinstance(reference, dict):
            continue
        sha256 = str(reference.get("sha256") or "").strip().lower()
        if (
            str(reference.get("evidenceId") or "").strip()
            and len(sha256) == 64
            and str(reference.get("issuer") or "").strip()
            and str(reference.get("status") or "").strip().lower() == "verified"
            and str(reference.get("gate") or "") in PRODUCTION_GATES
        ):
            covered.add(str(reference["gate"]))
    return covered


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

    result = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "installMode": install_mode,
        "decision": "HOLD" if blockers else "READY_FOR_AUTHORIZED_EXECUTION",
        "executionPerformed": False,
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "blockers": blockers,
        "evidenceReferences": evidence_refs,
    }
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
