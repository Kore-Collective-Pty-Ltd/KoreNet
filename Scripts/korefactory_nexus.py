#!/usr/bin/env python3
"""Read-only KoreFactory Nexus reconciliation against an immutable Git commit.

Reuses the Omega 100-family catalogue and OmegaPrime mission contract.
The report is a review artifact, not a registration/dispatch request;
this module has no network, database, approval, or execution capability.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Callable

CAMPAIGN = "KOREFACTORY-NEXUS-OMEGA111-001"
PLAN = "docs/campaigns/" + CAMPAIGN + ".json"
FAMILIES = "docs/omega-gap-matrix/02_COMPLETE_FAMILY_REGISTER.json"
ENGINE = (
    "services/omegaprime/models.py",
    "services/omegaprime/registry.py",
    "services/omegaprime/kernel.py",
    "services/omegaprime/store.py",
    "services/omegaprime/worker.py",
    "services/omegaprime/app.py",
    "db/azure-sql/110_omegaprime_mission_registry.sql",
)
# Taxonomy crosswalk only. A family ID or evidence document is not a
# deployment, owner assignment, certification, or executable capability.
CANDIDATES = {
    "Universal": ("F18", "F100"),
    "MCP": ("F89", "F90"),
    "Gateway": ("F06", "F75", "F90"),
    "Identity": ("F04", "F11", "F69", "F71"),
    "Settlement": ("F64", "F65"),
    "Payment": ("F10", "F60"),
    "Evidence": ("F58", "F76", "F95"),
    "Integration": ("F59", "F89", "F90"),
    "Deployment": ("F77", "F89"),
    "Incident": ("F20", "F76", "F77"),
    "Agent": ("F19", "F79"),
    "ISO 20022": ("F61",),
    "Vault": ("F05",),
    "Ledger": ("F53", "F54", "F55"),
    "Compliance": ("F13", "F99"),
    "Signing": ("F72", "F73", "F96"),
    "Application": ("F89", "F90"),
    "Plugin": ("F89", "F90"),
    "Workflow": ("F93",),
    "Runbook": ("F18", "F93"),
    "Campaign": ("F93", "F100"),
    "Testing": ("F14", "F89"),
    "Certification": ("F14", "F58"),
    "Card": ("F10", "F60"),
    "Treasury": ("F38",),
    "Sovereign": ("F01", "F84"),
    "Product": ("F89", "F100"),
    "Intelligence": ("F07", "F19"),
    "Data": ("F91", "F92"),
    "Simulation": ("F19", "F98"),
    "Commercial": ("F45", "F46", "F88"),
    "Design": ("F89",),
}
PRIORITIES = {"P0": 12, "P1": 13, "P2": 7}
SHA = re.compile(r"[0-9a-f]{40}")
MISSION = re.compile(re.escape(CAMPAIGN) + r"-M(?:0[1-9]|10)")


class InvalidInventory(ValueError):
    """Input cannot be safely reconciled."""


def require(condition: bool, error: str) -> None:
    if not condition:
        raise InvalidInventory(error)


def nonblank(value: object, limit: int = 256) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def safe_path(value: object) -> bool:
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    return (
        not PurePosixPath(value).is_absolute()
        and all(part not in ("", ".", "..") for part in value.split("/"))
        and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
    )


def unique(rows: list, field: str) -> dict:
    require(isinstance(rows, list), f"{field} records must be a list")
    result = {}
    for row in rows:
        require(isinstance(row, dict), "record must be an object")
        key = row.get(field)
        require(nonblank(key), f"invalid {field}")
        require(key not in result, f"duplicate {field}: {key}")
        result[key] = row
    return result


def parse_json(raw: bytes) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise InvalidInventory(f"invalid JSON constant: {value}")

    result = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)
    require(isinstance(result, dict), "input must be a JSON object")
    return result


def digest(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(
            obj,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


class GitSnapshot:
    """Read only regular tracked Git blobs; never trust the working tree."""

    def __init__(self, repo: Path, commit: str | None = None):
        self.repo = repo
        require(
            commit is None or bool(SHA.fullmatch(commit)), "commit must be a full SHA"
        )
        self.commit = (
            self.git("rev-parse", "--verify", (commit or "HEAD") + "^{commit}")
            .decode()
            .strip()
        )
        require(bool(SHA.fullmatch(self.commit)), "invalid resolved commit")

    def git(self, *args: str) -> bytes:
        try:
            return subprocess.run(
                ["git", "-C", str(self.repo), *args],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            ).stdout
        except subprocess.CalledProcessError as exc:
            raise InvalidInventory(f"Git read failed: {args[0]}") from exc

    def blob(self, path: str) -> str:
        require(safe_path(path), "unsafe source path")
        raw = self.git(
            "--literal-pathspecs",
            "ls-tree",
            "-z",
            "--full-tree",
            self.commit,
            "--",
            path,
        )
        entries = raw.rstrip(b"\0").split(b"\0")
        require(
            len(entries) == 1 and b"\t" in entries[0], f"missing/ambiguous blob: {path}"
        )
        header, actual = entries[0].split(b"\t", 1)
        mode, kind, sha = header.decode().split()
        require(
            actual.decode() == path and mode in ("100644", "100755") and kind == "blob",
            f"not a regular tracked file: {path}",
        )
        require(bool(SHA.fullmatch(sha)), f"invalid blob SHA: {path}")
        return sha

    def json(self, path: str) -> dict:
        return parse_json(self.git("cat-file", "blob", self.blob(path)))


def ordered_missions(rows: dict) -> list[str]:
    require(
        set(rows) == {f"{CAMPAIGN}-M{i:02}" for i in range(1, 11)},
        "unexpected mission ID set",
    )
    done: list[str] = []
    visiting: set[str] = set()

    def visit(key: str):
        if key in done:
            return
        require(key not in visiting, f"mission dependency cycle: {key}")
        visiting.add(key)
        row = rows[key]
        require(
            nonblank(row.get("title"))
            and nonblank(row.get("acceptanceEvidence"), 4096),
            f"invalid mission text: {key}",
        )
        require(
            row.get("status") == "PLANNED"
            and row.get("workerBinding") is None
            and row.get("receipts") == [],
            f"not a planning-only mission: {key}",
        )
        deps = row.get("dependencies")
        require(
            isinstance(deps, list)
            and all(isinstance(d, str) and d in rows for d in deps),
            f"unknown dependency: {key}",
        )
        require(len(deps) == len(set(deps)), f"duplicate dependency: {key}")
        for dep in sorted(deps):
            visit(dep)
        visiting.remove(key)
        done.append(key)

    for key in sorted(rows):
        visit(key)
    return done


def reconcile(
    plan: dict,
    family_register: dict,
    blob: Callable[[str], str],
    commit: str,
    requested_by: str,
    owner: str,
    observed: dict | None = None,
) -> dict:
    """Compile immutable source evidence and optional operator-exported states.

    The optional snapshot is NOT authenticated here; missing records never
    imply permission to register. No approvals, assignments or work items
    are generated. The existing registry owns all lifecycle transitions.
    """
    require(bool(SHA.fullmatch(commit)), "invalid source commit")
    require(
        nonblank(requested_by) and nonblank(owner),
        "explicit requester and accountable owner required",
    )
    require(
        plan.get("kind") == "PREPARED_CAMPAIGN_PLAN_NOT_RUNTIME_API_PAYLOAD"
        and plan.get("campaignId") == CAMPAIGN
        and plan.get("version") == "1.0.0"
        and plan.get("status") == "PLANNED"
        and plan.get("runtimeBinding") is None,
        "unexpected campaign schema or runtime binding",
    )
    evidence = unique(plan.get("sourceEvidence"), "id")
    require(len(evidence) == 8, "unexpected source evidence count")
    require(
        isinstance(plan.get("reuseReferences"), list)
        and len(plan["reuseReferences"]) == 4,
        "unexpected reuse reference count",
    )
    verified = []
    paths = set()
    for row in [*evidence.values(), *plan["reuseReferences"]]:
        require(isinstance(row, dict), "invalid source reference")
        path, expected = row.get("path"), row.get("blobSha")
        require(
            safe_path(path) and path not in paths,
            f"invalid/duplicate evidence path: {path}",
        )
        require(
            isinstance(expected, str) and bool(SHA.fullmatch(expected)),
            f"invalid pinned blob: {path}",
        )
        require(
            row.get("runtimeStatus") == "UNVERIFIED",
            f"unexpected runtime assertion: {path}",
        )
        actual = blob(path)
        require(
            actual == expected,
            f"source drift: {path}; review and repin before continuing",
        )
        paths.add(path)
        verified.append(
            {
                "path": path,
                "blobSha": actual,
                "status": "SOURCE_PIN_MATCH",
                "runtimeStatus": "UNVERIFIED",
            }
        )
    families = unique(family_register.get("families"), "familyId")
    require(
        set(families) == {f"F{i:02}" for i in range(1, 101)},
        "expected the existing 100-family catalogue",
    )
    require(
        all(nonblank(f.get("familyName")) for f in families.values()),
        "invalid family name",
    )
    require(family_register.get("familyCount") == 100, "incorrect family count")
    targets = unique(plan.get("targets"), "name")
    require(set(targets) == set(CANDIDATES), "unexpected capability set")
    require(
        all(
            sum(t.get("priority") == priority for t in targets.values()) == count
            for priority, count in PRIORITIES.items()
        ),
        "unexpected priority counts",
    )
    capabilities = []
    for name, target in targets.items():
        ids = target.get("candidateEvidenceIds")
        require(
            isinstance(ids, list)
            and all(isinstance(i, str) and i in evidence for i in ids),
            f"unknown evidence reference: {name}",
        )
        require(len(ids) == len(set(ids)), f"duplicate evidence reference: {name}")
        require(
            target.get("status") == "RECONCILIATION_REQUIRED",
            f"unexpected capability status: {name}",
        )
        capabilities.append(
            {
                "name": name,
                "priority": target["priority"],
                "status": "RECONCILIATION_REQUIRED",
                "candidateFamilies": [
                    {"familyId": i, "familyName": families[i]["familyName"]}
                    for i in CANDIDATES[name]
                ],
                "candidateEvidenceIds": ids,
                "runtimeStatus": "UNVERIFIED",
                "ownerStatus": "UNVERIFIED",
            }
        )
    engine = [{"path": path, "blobSha": blob(path)} for path in ENGINE]
    require(
        all(SHA.fullmatch(item["blobSha"]) for item in engine),
        "invalid engine evidence",
    )
    catalogue_sha = blob(FAMILIES)
    manifest_sha = blob(PLAN)
    require(
        bool(SHA.fullmatch(catalogue_sha)) and bool(SHA.fullmatch(manifest_sha)),
        "invalid catalogue or manifest blob",
    )
    missions = unique(plan.get("missions"), "missionId")
    order = ordered_missions(missions)
    existing = (
        unique(observed.get("missions"), "missionId") if observed is not None else {}
    )
    conflicts = []
    proposals = []
    for key in order:
        row = missions[key]
        old = existing.get(key)
        present = "NOT_CHECKED" if observed is None else "NOT_OBSERVED"
        if old is not None:
            present = "OBSERVED_UNVERIFIED"
            if (
                old.get("programId") != CAMPAIGN
                or old.get("missionName") != row["title"]
            ):
                present = "CONFLICT"
                conflicts.append(key)
        proposal = {
            "missionId": key,
            "programId": CAMPAIGN,
            "missionType": (
                "discovery" if key.endswith(("M01", "M02")) else "engineering"
            ),
            "missionName": row["title"],
            "requestedBy": requested_by,
            "accountableOwner": owner,
            "description": row["acceptanceEvidence"],
            "currentState": "PLANNED; runtime not verified",
            "desiredState": "Independently verified acceptance evidence",
            "acceptanceCriteria": {"evidence": row["acceptanceEvidence"]},
        }
        proposals.append(
            {
                "missionId": key,
                "dependencies": sorted(row["dependencies"]),
                "registryObservation": present,
                "observedExecutionStatus": (
                    old.get("executionStatus") if old is not None else None
                ),
                "proposedRegistration": proposal if old is None else None,
                "submissionAuthorized": False,
            }
        )
    report = {
        "kind": "FACTORY_RECONCILIATION_REVIEW_ONLY",
        "schemaVersion": "1.0.0",
        "campaignId": CAMPAIGN,
        "sourceCommit": commit,
        "manifestBlobSha": manifest_sha,
        "familyCatalogueBlobSha": catalogue_sha,
        "sourceEvidence": verified,
        "existingOmegaPrimeSource": engine,
        "capabilities": capabilities,
        "missionReviewOrder": proposals,
        "registrySnapshotStatus": (
            "OPERATOR_EXPORT_UNVERIFIED" if observed is not None else "NOT_PROVIDED"
        ),
        "registryConflicts": conflicts,
        "runtimeStatus": "UNVERIFIED",
        "publicationAuthorized": False,
        "nextAction": "Resolve conflicts and reconcile authenticated existing registry before requesting any governed registration.",
    }
    report["reportSha256"] = digest(report)
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--commit", help="immutable full Git SHA; defaults to resolved HEAD")
    p.add_argument("--requested-by", required=True)
    p.add_argument("--accountable-owner", required=True)
    p.add_argument(
        "--registry-snapshot",
        type=Path,
        help="optional unverified export of existing mission list (not a live query)",
    )
    args = p.parse_args(argv)
    try:
        git = GitSnapshot(args.repo, args.commit)
        observed = (
            parse_json(args.registry_snapshot.read_bytes())
            if args.registry_snapshot
            else None
        )
        report = reconcile(
            git.json(PLAN),
            git.json(FAMILIES),
            git.blob,
            git.commit,
            args.requested_by,
            args.accountable_owner,
            observed,
        )
        print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True))
        return 2 if report["registryConflicts"] else 0
    except (InvalidInventory, OSError, ValueError, TypeError) as exc:
        print(f"Factory reconciliation rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
