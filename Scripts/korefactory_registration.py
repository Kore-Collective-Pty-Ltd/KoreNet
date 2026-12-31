#!/usr/bin/env python3
"""Prepare a review-only OmegaPrime registration delta from pinned sources.

No requests are sent. An operator export is not an authenticated receipt.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import korefactory_nexus as nexus

PROGRAM_NAME = "KoreFactory Nexus Omega111"
PROGRAM_DESCRIPTION = (
    "Consolidate the KoreNet factory estate without duplicate runtime systems."
)


def prepare(report: dict, snapshot: dict, requester: str, owner: str) -> dict:
    """Return candidate operations, or reject the entire inconsistent snapshot."""
    require = nexus.require
    require(
        nexus.nonblank(requester) and nexus.nonblank(owner),
        "explicit requester and owner required",
    )
    require(
        report.get("kind") == "FACTORY_RECONCILIATION_REVIEW_ONLY"
        and report.get("campaignId") == nexus.CAMPAIGN
        and report.get("schemaVersion") == "1.0.0"
        and report.get("publicationAuthorized") is False
        and report.get("runtimeStatus") == "UNVERIFIED"
        and report.get("registrySnapshotStatus") == "NOT_PROVIDED"
        and report.get("registryConflicts") == [],
        "fresh source-only reconciliation required",
    )
    require(
        report.get("reportSha256")
        == nexus.digest({k: v for k, v in report.items() if k != "reportSha256"}),
        "reconciliation digest mismatch",
    )
    rows = nexus.unique(report.get("missionReviewOrder"), "missionId")
    require(
        set(rows) == {f"{nexus.CAMPAIGN}-M{i:02}" for i in range(1, 11)},
        "unexpected mission set",
    )
    require(
        isinstance(snapshot, dict)
        and set(snapshot) == {"program", "missions", "programMissionIds"},
        "explicit program, mission observations and program membership required",
    )
    observations = snapshot["missions"]
    require(
        isinstance(observations, dict) and set(observations) == set(rows),
        "an explicit record or null is required for every stable mission ID",
    )
    program = {
        "programId": nexus.CAMPAIGN,
        "programName": PROGRAM_NAME,
        "description": PROGRAM_DESCRIPTION,
        "accountableOwner": owner,
        "actor": requester,
    }
    existing_program = snapshot["program"]
    present = {mid for mid, record in observations.items() if record is not None}
    membership = snapshot["programMissionIds"]
    require(
        isinstance(membership, list)
        and all(isinstance(mid, str) for mid in membership)
        and len(membership) == len(set(membership))
        and set(membership) == present,
        "program membership conflicts with exact mission observations",
    )
    operations = []
    if existing_program is None:
        require(not present, "missions observed without their program")
        operations.append({"operation": "PROPOSE_PROGRAM_CREATE", "body": program})
    else:
        require(
            isinstance(existing_program, dict)
            and all(
                existing_program.get(k) == v
                for k, v in program.items()
                if k != "actor"
            )
            and existing_program.get("status") == "ACTIVE",
            "existing program differs; no upsert proposed",
        )
    seen = set()
    dependency_operations = []
    retained = []
    for mid, row in rows.items():
        proposal = row.get("proposedRegistration")
        deps = row.get("dependencies")
        require(
            isinstance(proposal, dict)
            and set(proposal)
            == {
                "missionId",
                "programId",
                "missionType",
                "missionName",
                "requestedBy",
                "accountableOwner",
                "description",
                "currentState",
                "desiredState",
                "acceptanceCriteria",
            }
            and proposal["missionId"] == mid
            and proposal["programId"] == nexus.CAMPAIGN
            and proposal["requestedBy"] == requester
            and proposal["accountableOwner"] == owner
            and row.get("submissionAuthorized") is False
            and row.get("registryObservation") == "NOT_CHECKED",
            f"invalid proposal: {mid}",
        )
        require(
            isinstance(deps, list)
            and all(isinstance(dep, str) and dep in seen for dep in deps)
            and len(deps) == len(set(deps)),
            f"invalid dependency order: {mid}",
        )
        seen.add(mid)
        old = observations[mid]
        old_deps = []
        if old is None:
            operations.append({"operation": "PROPOSE_MISSION_CREATE", "body": proposal})
        else:
            require(
                isinstance(old, dict)
                and all(
                    old.get(k) == proposal[k]
                    for k in (
                        "missionId",
                        "programId",
                        "missionType",
                        "missionName",
                        "accountableOwner",
                        "description",
                        "acceptanceCriteria",
                    )
                )
                and old.get("parentMissionId") is None
                and nexus.nonblank(old.get("executionStatus")),
                f"existing mission identity or acceptance conflict: {mid}",
            )
            old_deps = old.get("dependencies")
            require(
                isinstance(old_deps, list)
                and all(isinstance(dep, str) and dep in deps for dep in old_deps)
                and len(old_deps) == len(set(old_deps))
                and set(old_deps) <= present,
                f"existing dependency conflict: {mid}",
            )
            require(
                set(old_deps) == set(deps)
                or old["executionStatus"] == "PROPOSED",
                f"missing dependencies on a non-proposed mission: {mid}",
            )
            retained.append(mid)
        for dep in sorted(set(deps) - set(old_deps)):
            dependency_operations.append(
                {
                    "operation": "PROPOSE_DEPENDENCY_CREATE",
                    "missionId": mid,
                    "body": {"dependsOnMissionId": dep},
                }
            )
    operations.extend(dependency_operations)
    bundle = {
        "kind": "FACTORY_REGISTRATION_REVIEW_ONLY",
        "schemaVersion": "1.0.0",
        "campaignId": nexus.CAMPAIGN,
        "sourceCommit": report["sourceCommit"],
        "reconciliationSha256": report["reportSha256"],
        "snapshotSha256": nexus.digest(snapshot),
        "snapshotTrust": "OPERATOR_EXPORT_UNVERIFIED",
        "retainedMissionIds": retained,
        "candidateOperations": operations,
        "submissionAuthorized": False,
        "requiredBeforeSubmission": [
            "Independent authenticated registry readback of exact IDs and dependencies",
            "Reconcile and approve the program owner and requester identity",
            "Governed authorization and concurrency-safe create-only checks",
            "Fresh signed execution approval where required by the gateway",
        ],
    }
    bundle["bundleSha256"] = nexus.digest(bundle)
    return bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--commit", required=True)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--requested-by", required=True)
    parser.add_argument("--accountable-owner", required=True)
    args = parser.parse_args(argv)
    try:
        git = nexus.GitSnapshot(args.repo, args.commit)
        plan = git.json(nexus.PLAN)
        nexus.require(
            plan.get("objective") == PROGRAM_DESCRIPTION, "program objective drift"
        )
        report = nexus.reconcile(
            plan,
            git.json(nexus.FAMILIES),
            git.blob,
            git.commit,
            args.requested_by,
            args.accountable_owner,
        )
        bundle = prepare(
            report,
            nexus.parse_json(args.snapshot.read_bytes()),
            args.requested_by,
            args.accountable_owner,
        )
        print(json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=True))
        return 0
    except (nexus.InvalidInventory, OSError, ValueError, TypeError) as exc:
        print(f"Factory registration review rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
