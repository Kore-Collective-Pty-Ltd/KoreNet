"""Execute bounded GitOps preparation phases only through the runbook executor."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import UUID

RUNBOOK_ID = "RB-KORETRADEX-GITOPS-PREPARE-001"
ACTION = "PREPARE_KORETRADEX_GITOPS_RETIREMENT"
_spec = importlib.util.spec_from_file_location(
    "koretradex_gitops_planner",
    Path(__file__).with_name("prepare_koretradex_gitops.py"),
)
planner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(planner)
Runner = Callable[[list[str], str | None], str]


def run(arguments: list[str], payload: str | None = None) -> str:
    return subprocess.run(
        ["kubectl", "--context", "akskoreneet", "--request-timeout=30s", *arguments],
        input=payload,
        capture_output=True,
        text=True,
        check=True,
        timeout=45,
    ).stdout


def sync_directory(path: Path) -> None:
    if hasattr(os, "O_DIRECTORY"):
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def write_evidence(path: Path, document: dict[str, Any], mode: str) -> None:
    flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if mode == "x" else os.O_APPEND)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(json.dumps(document, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())
    sync_directory(path.parent)


def perform(
    parameters: dict[str, Any],
    correlation_id: str,
    runner: Runner = run,
    evidence_root: Path | None = None,
) -> dict[str, Any]:
    UUID(correlation_id)
    allowed = {
        "action",
        "execute",
        "operationId",
        "snapshot",
        "snapshotSha256",
        "executionIntentObject",
    }
    planner.require(
        isinstance(parameters, dict) and set(parameters) <= allowed,
        "Unsupported parameters",
    )
    action = parameters.get("action")
    planner.require(
        action in {"PAUSE", "OVERRIDE", "VERIFY", "ROLLBACK_OVERRIDE"},
        "Unsupported phase",
    )
    execute = parameters.get("execute", False)
    planner.require(type(execute) is bool, "execute must be boolean")
    operation_id = str(UUID(parameters["operationId"]))
    intent = parameters.get("executionIntentObject")
    planner.require(
        intent
        == {
            "runbookId": RUNBOOK_ID,
            "requestedAction": ACTION,
            "movesMoney": False,
            "financialExecution": False,
        },
        "Execution intent mismatch",
    )
    snapshot = parameters["snapshot"]
    plan = planner.prepare_plan(snapshot)
    planner.require(
        plan["snapshotSha256"] == parameters.get("snapshotSha256"),
        "Snapshot hash mismatch",
    )
    baseline_owner = snapshot["applicationSet"]
    baseline_app = snapshot["application"]
    original_owner = baseline_owner["spec"]
    original_app = baseline_app["spec"]
    paused_owner = plan["phaseOnePausePatch"][-1]["value"]
    paused_app = plan["pauseVerification"]["expectedApplicationSpec"]
    desired_owner = plan["phaseTwoDesiredStatePatch"][-1]["value"]
    desired_app = plan["desiredStateVerification"]["expectedApplicationSpec"]

    def read(kind: str, expected: dict[str, Any]) -> dict[str, Any]:
        name = expected["metadata"]["name"]
        resource = json.loads(
            runner(["-n", "argocd", "get", kind, name, "-o", "json"], None)
        )
        for key in ("uid", "name", "namespace"):
            planner.require(
                resource["metadata"].get(key) == expected["metadata"][key],
                "Resource identity changed",
            )
        planner.require(
            resource["metadata"].get("ownerReferences", [])
            == expected["metadata"].get("ownerReferences", []),
            "Resource ownership changed",
        )
        return resource

    def pair() -> tuple[dict[str, Any], dict[str, Any]]:
        owner = read("applicationset", baseline_owner)
        app = read("application", baseline_app)
        planner.require(
            not app.get("operation")
            and app.get("status", {}).get("operationState", {}).get("phase")
            not in {"Running", "Terminating"},
            "Active application operation",
        )
        return owner, app

    def patch(owner: dict[str, Any], desired: dict[str, Any], dry_run: bool) -> None:
        operations = planner.spec_patch(
            owner["metadata"]["uid"], owner["spec"], desired
        )
        operations.insert(
            1,
            {
                "op": "test",
                "path": "/metadata/resourceVersion",
                "value": owner["metadata"]["resourceVersion"],
            },
        )
        arguments = [
            "-n",
            "argocd",
            "patch",
            "applicationset",
            planner.APPLICATION_SET,
            "--type=json",
            "--patch-file=/dev/stdin",
            "-o",
            "name",
        ]
        if dry_run:
            arguments.append("--dry-run=server")
        runner(arguments, json.dumps(operations))

    def result(phase: str, changed: bool) -> dict[str, Any]:
        return {
            "phase": phase,
            "action": action,
            "operationId": operation_id,
            "snapshotSha256": plan["snapshotSha256"],
            "changesApplied": changed,
            "revision": plan["expectedRevision"],
            "mode": "EXECUTE" if execute else "DRY_RUN",
            "ingressDeleted": False,
            "fullSyncRequested": False,
            "automaticResume": False,
        }

    root = evidence_root
    lock = None
    state = None
    mutation_attempted = False
    if execute and action != "VERIFY":
        planner.require(
            root is not None and root.is_absolute() and root.is_dir(),
            "Configured durable evidence directory required",
        )
        lock = root / "koretradex-gitops.lock"
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
    try:
        if execute and action != "VERIFY":
            sync_directory(root)
            state = root / "koretradex-gitops-baseline.json"
            record = {
                "operationId": operation_id,
                "snapshotSha256": plan["snapshotSha256"],
                "snapshot": snapshot,
            }
            if state.exists():
                planner.require(
                    json.loads(state.read_text(encoding="utf-8")) == record,
                    "Another operation owns the recovery evidence",
                )
            else:
                planner.require(
                    action == "PAUSE", "Pause evidence is required before another phase"
                )
                write_evidence(state, record, "x")

        owner, app = pair()
        if action == "VERIFY":
            planner.require(
                owner["spec"] == desired_owner and app["spec"] == desired_app,
                "Prepared desired state has not converged",
            )
            return result("PREPARED_AUTOMATION_PAUSED", False)
        if action == "PAUSE":
            planner.require(
                owner["spec"] in (original_owner, paused_owner),
                "Concurrent ApplicationSet change",
            )
            planner.require(
                app["spec"] in (original_app, paused_app),
                "Concurrent Application change",
            )
            desired = paused_owner
            expected_app = paused_app
            pending_app = original_app
        elif action == "OVERRIDE":
            planner.require(
                owner["spec"] in (paused_owner, desired_owner),
                "Pause phase is incomplete or owner changed",
            )
            planner.require(
                app["spec"] in (paused_app, desired_app),
                "Generated Application must be paused first",
            )
            desired = desired_owner
            expected_app = desired_app
            pending_app = paused_app
        else:
            planner.require(
                owner["spec"] in (desired_owner, paused_owner),
                "Concurrent ApplicationSet change",
            )
            planner.require(
                app["spec"] in (desired_app, paused_app),
                "Concurrent Application change",
            )
            desired = paused_owner
            expected_app = paused_app
            pending_app = desired_app

        changed = owner["spec"] != desired
        if changed:
            patch(owner, desired, True)
        if not execute:
            return result("DRY_RUN_VALIDATED", False)
        journal = root / "koretradex-gitops-events.jsonl"
        if changed:
            latest_owner, latest_app = pair()
            planner.require(
                latest_owner["spec"] == owner["spec"]
                and latest_app["spec"] == app["spec"],
                "State changed after dry run",
            )
            write_evidence(
                journal,
                {
                    "correlationId": correlation_id,
                    "action": action,
                    "state": "WRITE_INTENT",
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                },
                "a",
            )
            mutation_attempted = True
            patch(latest_owner, desired, False)
        verified_owner, verified_app = pair()
        planner.require(
            verified_owner["spec"] == desired,
            "ApplicationSet patch verification failed",
        )
        planner.require(
            verified_app["spec"] in (expected_app, pending_app),
            "Unexpected generated Application state",
        )
        converged = verified_app["spec"] == expected_app
        phase = (
            (
                "PREPARED_AUTOMATION_PAUSED"
                if action == "OVERRIDE"
                else "AUTOMATION_PAUSED"
            )
            if converged
            else "WAITING_FOR_APPLICATIONSET"
        )
        outcome = result(phase, changed)
        write_evidence(
            journal,
            {
                "correlationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                **outcome,
            },
            "a",
        )
        mutation_attempted = False
        return outcome
    finally:
        if lock is not None and not mutation_attempted:
            lock.unlink(missing_ok=True)
            sync_directory(root)


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        planner.require(
            os.getenv("KORENET_RUNBOOK_ID") == RUNBOOK_ID, "Runbook ID mismatch"
        )
        planner.require(
            os.getenv("KORENET_CONFIRMATION_PHRASE")
            == f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
            "Confirmation phrase mismatch",
        )
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        directory = os.getenv("KORENET_GITOPS_EVIDENCE_DIR")
        outcome = perform(
            parameters,
            correlation_id,
            evidence_root=Path(directory) if directory else None,
        )
        status, severity, code = "COMPLETED", "LOW", 0
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        subprocess.SubprocessError,
    ) as error:
        outcome = {
            "errorType": type(error).__name__,
            "recovery": "Inspect persisted evidence and live state; never retry an ambiguous write blindly",
        }
        status, severity, code = "FAILED", "HIGH", 1
    print(
        json.dumps(
            {
                "eventType": "koretradex.gitops.preparation",
                "source": RUNBOOK_ID,
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": severity,
                "status": status,
                **outcome,
            }
        ),
        flush=True,
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
