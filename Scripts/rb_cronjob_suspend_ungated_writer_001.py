#!/usr/bin/env python3
"""RB-CRONJOB-SUSPEND-UNGATED-WRITER-001: suspend pinned ungated-writer CronJobs.

Suspends the live lick-autofix CronJobs, which requeue settlements every 15
minutes with no runbook gate. Targets are pinned here and must still match the
reviewed workload fingerprint; execution requires a human SCALE-* instruction.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_instruction_gate import (  # noqa: E402
    ScaleInstructionError,
    assert_target_allowed,
    load_instruction,
)

RUNBOOK_ID = "RB-CRONJOB-SUSPEND-UNGATED-WRITER-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "SUSPEND_UNGATED_WRITER_CRONJOBS"

PINNED_TARGETS: tuple[tuple[str, str], ...] = (
    ("korenet", "lick-autofix"),
    ("korenet", "korenet-akskoreneet-lick-autofix"),
)
FINGERPRINT_IMAGE_REPOSITORY = "korenetsacr.azurecr.io/lick-autofix"
FINGERPRINT_COMMAND = ["/bin/bash", "/scripts/run_all.sh"]
FINGERPRINT_COMPONENT = "auto-recovery"
ARGO_TRACKING_ANNOTATION = "argocd.argoproj.io/tracking-id"
MAX_SETTLE_SECONDS = 300
DEFAULT_SETTLE_SECONDS = 30
ROLLBACK = (
    "kubectl -n korenet patch cronjob <name> --type merge "
    '-p \'{"spec":{"suspend":false}}\''
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "cronjob.ungated-writer.suspend",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "requestedAction": REQUESTED_ACTION,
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


def is_suspended(namespace: str, name: str) -> bool:
    return bool((get_cronjob(namespace, name) or {}).get("spec", {}).get("suspend"))


def image_repository(image: str) -> str:
    """Strip the digest and tag: registry/repo[:tag][@sha256:...] -> registry/repo."""
    without_digest = image.split("@", 1)[0]
    head, _, last = without_digest.rpartition("/")
    name = last.split(":", 1)[0]
    return f"{head}/{name}" if head else name


def fingerprint_mismatch(cronjob: dict) -> str | None:
    """Return why the live object no longer matches the reviewed workload."""
    labels = cronjob.get("metadata", {}).get("labels") or {}
    if labels.get("component") != FINGERPRINT_COMPONENT:
        return f"label component={labels.get('component')!r}"
    containers = (
        cronjob.get("spec", {})
        .get("jobTemplate", {})
        .get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers")
        or []
    )
    if len(containers) != 1:
        return f"expected 1 container, found {len(containers)}"
    repository = image_repository(str(containers[0].get("image") or ""))
    if repository != FINGERPRINT_IMAGE_REPOSITORY:
        return f"image repository {repository!r}"
    if containers[0].get("command") != FINGERPRINT_COMMAND:
        return f"command {containers[0].get('command')!r}"
    return None


def resolve_targets(requested: object) -> list[tuple[str, str]] | str:
    if requested is None:
        return list(PINNED_TARGETS)
    if not isinstance(requested, list) or not requested:
        return "cronJobs must be a non-empty list of 'namespace/name' when provided"
    resolved: list[tuple[str, str]] = []
    for item in requested:
        if not isinstance(item, str) or item.count("/") != 1:
            return f"cronJobs entry {item!r} must be 'namespace/name'"
        namespace, name = item.split("/", 1)
        if (namespace, name) not in PINNED_TARGETS:
            return f"{item} is not a pinned target of {RUNBOOK_ID}"
        if (namespace, name) not in resolved:
            resolved.append((namespace, name))
    return resolved


def parse_settle(value: object) -> int | str:
    if value is None:
        return DEFAULT_SETTLE_SECONDS
    if isinstance(value, bool) or not isinstance(value, int):
        return "settleSeconds must be an integer"
    if not 0 <= value <= MAX_SETTLE_SECONDS:
        return f"settleSeconds must be between 0 and {MAX_SETTLE_SECONDS}"
    return value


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
    if not isinstance(params, dict):
        emit("FAILED", correlation_id, "Parameters must be a JSON object")
        return 4

    targets = resolve_targets(params.get("cronJobs"))
    if isinstance(targets, str):
        emit("REJECTED", correlation_id, targets)
        return 6
    settle = parse_settle(params.get("settleSeconds"))
    if isinstance(settle, str):
        emit("REJECTED", correlation_id, settle)
        return 6
    execute = params.get("execute") is True

    instruction = None
    if execute:
        try:
            instruction = load_instruction(params.get("instructionId"))
            if instruction["action"] != "suspend":
                raise ScaleInstructionError(
                    f"instruction {instruction['instructionId']} action "
                    f"{instruction['action']!r} does not authorise 'suspend'"
                )
            for namespace, name in targets:
                assert_target_allowed(
                    instruction, kind="cronjob", namespace=namespace, name=name
                )
        except ScaleInstructionError as exc:
            emit(
                "REJECTED", correlation_id, f"scale-control instruction refused: {exc}"
            )
            return 5

    # Preflight every target before mutating anything: no partial runs on drift.
    plan: list[dict[str, object]] = []
    for namespace, name in targets:
        cronjob = get_cronjob(namespace, name)
        if cronjob is None:
            emit("REJECTED", correlation_id, f"CronJob {namespace}/{name} not found")
            return 7
        mismatch = fingerprint_mismatch(cronjob)
        if mismatch:
            emit(
                "REJECTED",
                correlation_id,
                f"{namespace}/{name} no longer matches the reviewed lick-autofix "
                f"workload ({mismatch}); re-review before suspending",
            )
            return 8
        status = cronjob.get("status") or {}
        annotations = cronjob.get("metadata", {}).get("annotations") or {}
        plan.append(
            {
                "cronJob": f"{namespace}/{name}",
                "schedule": cronjob.get("spec", {}).get("schedule"),
                "currentlySuspended": bool(cronjob.get("spec", {}).get("suspend")),
                "lastScheduleTime": status.get("lastScheduleTime"),
                # Suspend does not stop running Jobs; they are reported, never deleted.
                "activeJobs": len(status.get("active") or []),
                "argoTracked": ARGO_TRACKING_ANNOTATION in annotations,
            }
        )

    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Suspend dry-run completed; no changes made",
            mode="DRY_RUN",
            plan=plan,
            rollback=ROLLBACK,
        )
        return 0

    suspended: list[str] = []
    for item in plan:
        namespace, name = str(item["cronJob"]).split("/", 1)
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
                rollback=ROLLBACK,
            )
            return 9
        suspended.append(f"{namespace}/{name}")

    every = [str(i["cronJob"]) for i in plan]
    unverified = [t for t in every if not is_suspended(*t.split("/", 1))]
    if unverified:
        emit(
            "FAILED",
            correlation_id,
            "Post-patch verification failed",
            unverified=unverified,
            suspendedSoFar=suspended,
            rollback=ROLLBACK,
        )
        return 10

    if settle:
        time.sleep(settle)
    reverted = [t for t in every if not is_suspended(*t.split("/", 1))]
    if reverted:
        emit(
            "FAILED",
            correlation_id,
            f"Suspend reverted within {settle}s (Argo self-heal or Helm upgrade); "
            "fix the source of truth before re-running",
            reverted=reverted,
            suspendedSoFar=suspended,
            rollback=ROLLBACK,
        )
        return 11

    emit(
        "COMPLETED",
        correlation_id,
        f"Suspended {len(suspended)} ungated-writer CronJob(s); verified after {settle}s",
        mode="EXECUTE",
        instructionId=instruction["instructionId"],
        suspended=suspended,
        alreadySuspended=[str(i["cronJob"]) for i in plan if i["currentlySuspended"]],
        activeJobsNotStopped={
            str(i["cronJob"]): i["activeJobs"] for i in plan if i["activeJobs"]
        },
        plan=plan,
        rollback=ROLLBACK,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
