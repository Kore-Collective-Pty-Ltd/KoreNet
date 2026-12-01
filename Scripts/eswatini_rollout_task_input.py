#!/usr/bin/env python3
"""Expand Eswatini USETTL task inputs without bank, cloud or network access.

This is a deterministic task *proposal*, not dispatch, registration or activation.
It never writes files or invokes banking operations.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DEFAULT_INPUT = Path("config/onboarding/eswatini-task-input.v1.json")
REQUIRED_PHASES = (
    "IDENTITY", "PAIRING", "NODES", "DG_OBSERVERS", "MESH_FABRIC",
    "USETTL", "KUSDV2", "MQSGA", "ACCEPTANCE",
)


def validate_manifest(manifest: dict) -> None:
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    if manifest.get("country") != "SZ" or manifest.get("schemaVersion") != "1.0.0":
        raise ValueError("Unsupported Eswatini task schema or jurisdiction")
    if manifest.get("posture") != "OFFLINE_TASK_INPUT_ONLY":
        raise ValueError("Only offline task input may be processed")
    if manifest.get("productionActivationAuthorized") is not False:
        raise ValueError("Production activation must be explicitly disabled")
    if manifest.get("taskExecutionAuthorized") is not False:
        raise ValueError("Execution must be explicitly disabled")
    if manifest.get("tasksAreNotSubmitted") is not True:
        raise ValueError("Task inputs must not claim to have been submitted")

    institutions = manifest.get("institutionInventory")
    phases = manifest.get("taskPhases")
    if not isinstance(institutions, list) or not institutions:
        raise ValueError("institutionInventory must be a non-empty list")
    if not isinstance(phases, list):
        raise ValueError("taskPhases must be a list")
    if tuple(phase.get("id") for phase in phases if isinstance(phase, dict)) != REQUIRED_PHASES:
        raise ValueError("All rollout phases must be present in order")

    seen = set()
    for entry in institutions:
        if not isinstance(entry, dict):
            raise ValueError("Invalid institution entry")
        key = entry.get("id")
        if not isinstance(key, str) or not key.startswith("SZ-") or key in seen:
            raise ValueError("Institution IDs must be unique and SZ-scoped")
        seen.add(key)
        if not isinstance(entry.get("name"), str) or not entry["name"].strip():
            raise ValueError("Institution name missing")
        if entry.get("scope") not in (
            "OBSERVER_AND_REGULATORY_PILOT_ONLY",
            "SHADOW_ONBOARDING_ONLY",
            "DISCOVERY_ONLY",
        ):
            raise ValueError("Unsafe institution scope")

    for phase in phases:
        if not isinstance(phase, dict):
            raise ValueError("Invalid phase")
        required = phase.get("requiredEvidence")
        if not isinstance(required, list) or not required or not all(
            isinstance(x, str) and x for x in required
        ):
            raise ValueError("Every phase requires evidence names")
        if not isinstance(phase.get("ownerRole"), str):
            raise ValueError("Every phase requires an accountable owner role")


def expand_tasks(manifest: dict, institution: str | None = None) -> dict:
    validate_manifest(manifest)
    institutions = manifest["institutionInventory"]
    if institution is not None:
        institutions = [item for item in institutions if item["id"] == institution]
        if not institutions:
            raise ValueError("Unknown institutionId")

    tasks = []
    for inst in institutions:
        previous = None
        for phase in manifest["taskPhases"]:
            task_id = f'SZ-{inst["id"][3:]}-{phase["id"]}'
            tasks.append({
                "taskId": task_id,
                "country": "SZ",
                "institutionId": inst["id"],
                "institutionName": inst["name"],
                "bankRole": inst["role"],
                "rolloutScope": inst["scope"],
                "bankProfile": inst.get("profile"),
                "sourceRunbook": inst.get("runbook"),
                "phase": phase["id"],
                "ownerRole": phase["ownerRole"],
                "status": "BLOCKED_EVIDENCE_REQUIRED",
                "taskSubmissionStatus": "NOT_SUBMITTED",
                "dependencies": [previous] if previous else [],
                "requiredEvidence": phase["requiredEvidence"],
                "evidenceReferences": [],
                "acceptanceCriteria": phase["acceptance"],
                "authorizedToExecute": False,
                "mayMoveMoney": False,
                "mayIssueFiat": False,
            })
            previous = task_id

    return {
        "documentId": manifest["documentId"],
        "country": "SZ",
        "generatedTaskCount": len(tasks),
        "status": "TASK_INPUT_ONLY",
        "tasksSubmitted": False,
        "productionActivated": False,
        "tasks": tasks,
    }


def route_inputs(manifest: dict, institution: str | None = None) -> dict:
    """Create safely blocked inputs for the existing USETTL preflight evaluator."""
    validate_manifest(manifest)
    allowed = [x for x in manifest["institutionInventory"]
               if institution is None or x["id"] == institution]
    if not allowed:
        raise ValueError("Unknown institutionId")
    routes = []
    for inst in allowed:
        if inst["role"] == "MONETARY_AUTHORITY":
            continue  # Regulatory observer is not an authorized settlement member.
        for runbook_id in manifest["settlementRouteRunbooks"]:
            routes.append({
                "institutionId": inst["id"],
                "runbookId": runbook_id,
                "input": {"institutionId": inst["id"], "evidence": {}},
                "status": "BLOCKED_EVIDENCE_REQUIRED",
                "bankAcceptance": "NOT_VERIFIED",
                "executionAuthorized": False,
            })
    return {"documentId": manifest["documentId"], "routes": routes,
            "note": "Candidate preflight inputs; no bank routes are activated"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--emit", choices=("summary", "tasks", "route-inputs"),
                        default="summary")
    parser.add_argument("--institution", help="Exact SZ-scoped institution ID")
    args = parser.parse_args()
    try:
        manifest = json.loads(args.input.read_text(encoding="utf-8"))
        task_pack = expand_tasks(manifest, args.institution)
        if args.emit == "tasks":
            output = task_pack
        elif args.emit == "route-inputs":
            output = route_inputs(manifest, args.institution)
        else:
            output = {
                "documentId": task_pack["documentId"],
                "institutionCount": len({
                    task["institutionId"] for task in task_pack["tasks"]
                }),
                "tasksBlocked": task_pack["generatedTaskCount"],
                "tasksSubmitted": False,
                "productionActivated": False,
                "evidenceReceivedViaThisScript": False,
                "runbooks": manifest["settlementRouteRunbooks"],
            }
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
