#!/usr/bin/env python3
"""RB-CRONJOB-SUSPEND-DUPLICATE-001: suspend duplicate CronJobs in a shadow namespace."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_instruction_gate import (  # noqa: E402
    ScaleInstructionError,
    assert_target_allowed,
    load_instruction,
)

RUNBOOK_ID = "RB-CRONJOB-SUSPEND-DUPLICATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

# Namespaces that own production traffic. Never suspend anything here.
PROTECTED_NAMESPACES = frozenset({"default", "korenet", "kube-system", "argocd"})
# The only namespace this runbook may mutate.
ALLOWED_NAMESPACE = "korenetprod"
# Namespaces searched for a same-named counterpart proving the target is a duplicate.
COUNTERPART_NAMESPACES = ("default", "korenet")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "cronjob.duplicate.suspend",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=120
    )


def get_cronjob(namespace: str, name: str) -> dict | None:
    result = run(["-n", namespace, "get", "cronjob", name, "-o", "json"])
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4

    namespace = params.get("namespace")
    names = params.get("cronJobs")
    execute = params.get("execute") is True
    # Owner directive (SCRIPTS remediation): suspension is a scale-down-class
    # operation and has no implicit authority. The execute path requires an
    # authenticated human instruction artifact at
    # config/scale-control/instructions/<instructionId>.json whose action is
    # "suspend" and whose targets cover every CronJob in the request.
    instruction = None
    if execute:
        try:
            instruction = load_instruction(params.get("instructionId"))
        except ScaleInstructionError as exc:
            emit("REJECTED", correlation_id, f"scale-control instruction refused: {exc}")
            return 5
        if instruction["action"] != "suspend":
            emit(
                "REJECTED",
                correlation_id,
                f"instruction {instruction['instructionId']} action "
                f"{instruction['action']!r} does not authorise 'suspend'",
            )
            return 5

    if namespace in PROTECTED_NAMESPACES or namespace != ALLOWED_NAMESPACE:
        emit(
            "REJECTED",
            correlation_id,
            f"namespace must be '{ALLOWED_NAMESPACE}'; production namespaces are never suspended",
            requested=namespace,
        )
        return 5
    if (
        not isinstance(names, list)
        or not names
        or not all(isinstance(n, str) and n for n in names)
    ):
        emit("REJECTED", correlation_id, "cronJobs must be a non-empty list of names")
        return 6

    # Preflight every target before mutating anything.
    plan: list[dict[str, object]] = []
    for name in names:
        target = get_cronjob(namespace, name)
        if target is None:
            emit("REJECTED", correlation_id, f"CronJob {namespace}/{name} not found")
            return 7

        counterparts = {ns: get_cronjob(ns, name) for ns in COUNTERPART_NAMESPACES}
        found = {ns: cj for ns, cj in counterparts.items() if cj is not None}
        if not found:
            emit(
                "REJECTED",
                correlation_id,
                f"{namespace}/{name} has no counterpart in {list(COUNTERPART_NAMESPACES)}; "
                "suspending it would stop the only scheduled instance",
            )
            return 8

        already = bool(target["spec"].get("suspend"))
        if execute:
            try:
                assert_target_allowed(
                    instruction, kind="cronjob", namespace=namespace, name=name
                )
            except ScaleInstructionError as exc:
                emit("REJECTED", correlation_id, f"scale-control instruction refused: {exc}")
                return 8
        plan.append(
            {
                "cronJob": f"{namespace}/{name}",
                "schedule": target["spec"].get("schedule"),
                "currentlySuspended": already,
                "counterparts": {
                    ns: {
                        "suspended": bool(cj["spec"].get("suspend")),
                        "schedule": cj["spec"].get("schedule"),
                    }
                    for ns, cj in found.items()
                },
            }
        )

    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Suspend dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    suspended: list[str] = []
    for item in plan:
        name = str(item["cronJob"]).split("/", 1)[1]
        if item["currentlySuspended"]:
            continue
        result = run(
            [
                "-n",
                namespace,
                "patch",
                "cronjob",
                name,
                "--type",
                "merge",
                "-p",
                '{"spec":{"suspend":true}}',
            ]
        )
        if result.returncode != 0:
            emit(
                "FAILED",
                correlation_id,
                f"Failed to suspend {namespace}/{name}",
                stderr=result.stderr[-2000:],
                suspendedSoFar=suspended,
                rollback=f"kubectl -n {namespace} patch cronjob <name> --type merge "
                '-p \'{"spec":{"suspend":false}}\'',
            )
            return 9
        suspended.append(name)

    # Verify the observed state matches intent.
    unverified = [
        n
        for n in suspended
        if not bool((get_cronjob(namespace, n) or {}).get("spec", {}).get("suspend"))
    ]
    if unverified:
        emit(
            "FAILED",
            correlation_id,
            "Post-patch verification failed",
            unverified=unverified,
        )
        return 10

    emit(
        "COMPLETED",
        correlation_id,
        f"Suspended {len(suspended)} duplicate CronJob(s) in {namespace}",
        mode="EXECUTE",
        instructionId=instruction["instructionId"],
        suspended=suspended,
        alreadySuspended=[str(i["cronJob"]) for i in plan if i["currentlySuspended"]],
        plan=plan,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
