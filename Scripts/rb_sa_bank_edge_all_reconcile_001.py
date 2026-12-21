#!/usr/bin/env python3
"""Governed adapter for the twenty-one South African bank edge stacks."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-SA-BANK-EDGE-ALL-RECONCILE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MODULE_PATH = Path(__file__).with_name("deploy_sa_bank_edge_stacks.py")
SPEC = importlib.util.spec_from_file_location("sa_bank_edge_stacks", MODULE_PATH)
STACKS = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(STACKS)


def emit(status: str, correlation_id: str, **payload: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.sa_stacks.runbook",
                "timestampUtc": STACKS.utc_now(),
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "status": status,
                "movesMoney": False,
                "bankInstructionSent": False,
                **payload,
            },
            indent=2,
        )
    )


def reject(correlation_id: str, reason: str) -> int:
    emit("REJECTED", correlation_id, reason=reason)
    return 2


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_intent(intent: Any) -> dict[str, Any] | None:
    if not isinstance(intent, dict):
        return None
    required = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "RECONCILE_SA_BANK_EDGE_STACKS",
        "verificationOnly": False,
        "movesMoney": False,
        "submitsBankInstructions": False,
    }
    if any(intent.get(key) != value for key, value in required.items()):
        return None
    execute = intent.get("executeMode")
    if execute not in (False, True):
        return None
    return {"execute": execute}


def validate_bindings(bindings: Any) -> dict[str, dict[str, str]] | None:
    if not isinstance(bindings, dict) or set(bindings) != set(STACKS.BANKS):
        return None
    result: dict[str, dict[str, str]] = {}
    for slug, namespace in STACKS.BANKS.items():
        binding = bindings.get(slug)
        if not isinstance(binding, dict):
            return None
        if binding.get("namespace") != namespace:
            return None
        values_path = str(STACKS.config_path(slug))
        if binding.get("valuesSha256") != digest(STACKS.config_path(slug)):
            return None
        declared_path = str(binding.get("valuesPath", "")).replace("\\", "/")
        expected_suffix = f"Infrastructure/edge-nodes/configs/{slug}.yaml"
        resolved_suffix = values_path.replace("\\", "/")
        if not (
            declared_path == resolved_suffix
            or declared_path.endswith("/" + expected_suffix)
            or declared_path == expected_suffix
        ):
            return None
        result[slug] = {"namespace": namespace, "valuesPath": values_path}
    return result


def main() -> int:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return reject("", "Runbook ID mismatch")
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return reject(correlation_id, "Confirmation phrase mismatch")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        intent = validate_intent(params.get("executionIntentObject"))
        bindings = validate_bindings(params.get("bindings"))
        if intent is None or bindings is None:
            return reject(correlation_id, "Invalid execution intent or bank bindings")
        context = params.get("context", STACKS.DEFAULT_CONTEXT)
        if context != STACKS.DEFAULT_CONTEXT:
            return reject(correlation_id, "Unexpected Kubernetes context")
        if params.get("publishExternal") not in (False, None) or params.get(
            "publishDns"
        ) not in (False, None):
            return reject(correlation_id, "Public DNS publication is not in scope")
        if intent["execute"] is not True and params.get("execute") is True:
            return reject(correlation_id, "Conflicting execution flags")
        execute = intent["execute"] and params.get("execute") is True
    except (json.JSONDecodeError, OSError) as exc:
        return reject(correlation_id, f"Invalid runbook parameters: {exc}")

    slugs = list(STACKS.BANKS)
    try:
        STACKS.ensure_kubeconfig(context)
        plan, temporary = STACKS.prepare_plan(
            context, slugs, include_secret_preflight=True
        )
        with temporary:
            if not execute:
                evidence = STACKS.write_evidence(
                    "runbook-plan", {"context": context, "banks": plan}, correlation_id
                )
                emit(
                    "PREPARED",
                    correlation_id,
                    execute=False,
                    evidence=str(evidence),
                    bankCount=len(slugs),
                )
                return 0
            results = {}
            for slug in slugs:
                values = STACKS.read_yaml_file(STACKS.config_path(slug))
                prior = STACKS.helm_release_state(
                    context, STACKS.BANKS[slug], required=False
                )
                try:
                    STACKS.helm_upgrade(
                        context,
                        slug,
                        STACKS.config_path(slug),
                        take_ownership=prior.get("storageDriver") != "configmap",
                    )
                    verification = STACKS.verify_bank(context, slug, values)
                    results[slug] = {
                        "status": "VERIFIED",
                        "priorRevision": prior.get("revision"),
                        "priorStorageDriver": prior.get("storageDriver"),
                        **verification,
                    }
                except Exception as exc:
                    current = {}
                    try:
                        current = STACKS.helm_release_state(context, STACKS.BANKS[slug])
                    except Exception as release_error:
                        current = {"releaseReadError": str(release_error)}
                    evidence = STACKS.write_evidence(
                        "runbook-execute-failed",
                        {
                            "context": context,
                            "banks": results,
                            "failure": {
                                "bank": slug,
                                "namespace": STACKS.BANKS[slug],
                                "error": str(exc),
                                "releaseAfterFailure": current,
                                "completedBanks": sorted(results),
                            },
                        },
                        correlation_id,
                    )
                    emit(
                        "TECHNICALLY BLOCKED",
                        correlation_id,
                        evidence=str(evidence),
                        completedBanks=sorted(results),
                        failure={"bank": slug, "error": str(exc)},
                    )
                    return 10
            evidence = STACKS.write_evidence(
                "runbook-execute",
                {"context": context, "banks": results},
                correlation_id,
            )
            emit(
                "VERIFIED",
                correlation_id,
                execute=True,
                evidence=str(evidence),
                bankCount=len(results),
            )
            return 0
    except Exception as exc:
        emit("TECHNICALLY BLOCKED", correlation_id, error=str(exc))
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
