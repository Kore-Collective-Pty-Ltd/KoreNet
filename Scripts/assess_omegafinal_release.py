#!/usr/bin/env python3
"""Assess local fleet evidence for human release review; never execute a release."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GLOBAL_CHECKS = (
    "cluster-discovery",
    "deployment-verification",
    "publication-verification",
    "search-catalog",
    "search-index-health",
    "search-result-validation",
    "platform-replacement",
    "rollback-status",
)
TARGET_CHECKS = (
    "registry-provenance",
    "tests",
    "sbom",
    "signature-verification",
    "release-selection",
    "rollback-validation",
    "runbook-coverage",
    "health",
    "authenticated-workflow",
    "tenant-isolation",
    "monitoring",
    "eventbus-delivery",
    "teams-delivery",
    "transport-fanout",
    "mesh-integration",
    "runtime-convergence",
)
IMAGE = re.compile(r"[^\s@]+@sha256:[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
FAILURES = {
    "ImagePullBackOff",
    "ErrImagePull",
    "CrashLoopBackOff",
    "CreateContainerConfigError",
    "CreateContainerError",
}


class EvidenceError(ValueError):
    pass


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def read_json(
    root: Path, relative: str, expected_hash: str | None = None
) -> dict[str, Any]:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise EvidenceError("Evidence path escapes its root")
    raw = path.read_bytes()
    if expected_hash is not None and hashlib.sha256(raw).hexdigest() != expected_hash:
        raise EvidenceError("Evidence file hash mismatch")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise EvidenceError("Expected a JSON object")
    return value


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise EvidenceError("Timestamp has no timezone")
    return parsed


def fresh(value: str, now: datetime, max_age: int) -> bool:
    age = (now - timestamp(value)).total_seconds()
    return 0 <= age <= max_age


def valid_uuid(value: Any) -> bool:
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def matches(selector: dict[str, Any] | None, labels: dict[str, str]) -> bool:
    if not selector or not (
        selector.get("matchLabels") or selector.get("matchExpressions")
    ):
        return False
    if any(
        labels.get(key) != value
        for key, value in selector.get("matchLabels", {}).items()
    ):
        return False
    for expression in selector.get("matchExpressions", []):
        key, operator = expression["key"], expression["operator"]
        values = expression.get("values", [])
        if operator == "In":
            accepted = key in labels and labels[key] in values
        elif operator == "NotIn":
            accepted = key not in labels or labels[key] not in values
        elif operator == "Exists":
            accepted = key in labels
        elif operator == "DoesNotExist":
            accepted = key not in labels
        else:
            return False
        if not accepted:
            return False
    return True


def assess(
    root: Path,
    plan: dict[str, Any] | None = None,
    *,
    now: datetime | None = None,
    max_age: int = 3600,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or not 1 <= max_age <= 86400:
        raise ValueError("Timezone-aware time and max_age between 1 and 86400 required")
    plan = plan or {}
    findings: list[dict[str, str]] = []

    def block(code: str, subject: str, source: str) -> None:
        findings.append({"code": code, "subject": subject, "source": source})

    summary = read_json(root, "summary.json")
    correlation = summary.get("correlationId")
    inventory_hash = digest(summary)
    if not valid_uuid(correlation):
        block("INVENTORY_LINEAGE_INVALID", "fleet", "summary.json")
    contexts = summary.get("contexts", [])
    batches = summary.get("passes", [])
    if (
        summary.get("schema") != "korenet.omegafinal-fleet-inventory/v1"
        or summary.get("readOnly") is not True
    ):
        block("INVENTORY_SCHEMA_INVALID", "fleet", "summary.json")
    if not contexts or len(contexts) != len(set(contexts)):
        block("CONTEXT_SET_INVALID", "fleet", "summary.json")
    if [batch.get("pass") for batch in batches] != [1, 2, 3, 4, 5]:
        block("FIVE_PASSES_REQUIRED", "fleet", "summary.json")
    verified = 0
    final_snapshots = []
    for batch in batches:
        rows = batch.get("clusters", [])
        names = [row.get("context") for row in rows]
        if sorted(names) != sorted(contexts):
            block("PASS_COVERAGE_MISMATCH", str(batch.get("pass")), "summary.json")
        for row in rows:
            context = row["context"]
            if row.get("status") != "OBSERVED":
                block(
                    "CONTEXT_UNOBSERVED",
                    context,
                    f"summary.json:pass-{batch.get('pass')}",
                )
                continue
            source = row.get("file", "")
            try:
                snapshot = read_json(root, source)
                claimed = snapshot.pop("payloadSha256")
                if (
                    digest(snapshot) != claimed
                    or claimed != row["payloadSha256"]
                    or snapshot["source"]["context"] != context
                ):
                    raise EvidenceError("Snapshot integrity mismatch")
                for section, count in (
                    ("workloads", "workloads"),
                    ("pods", "pods"),
                    ("cloudNodes", "cloudNodes"),
                ):
                    if (
                        len(snapshot[section]) != row["counts"][count]
                        or len(snapshot[section]) != snapshot["counts"][count]
                    ):
                        raise EvidenceError("Snapshot counts mismatch")
                if not fresh(snapshot["capturedAtUtc"], now, max_age):
                    block("SNAPSHOT_STALE_OR_FUTURE", context, source)
                verified += 1
                if batch.get("pass") == 5:
                    final_snapshots.append((context, source, snapshot))
            except (OSError, ValueError, KeyError, TypeError):
                block("SNAPSHOT_INVALID", context, source)

    targets = []
    runtime_by_target = {}
    preserved = []
    runtime_ids: dict[str, set[str]] = defaultdict(set)
    references: dict[str, set[str]] = defaultdict(set)
    for context, source, snapshot in final_snapshots:
        nodes = {node["name"]: node for node in snapshot["cloudNodes"]}
        for node in snapshot["cloudNodes"]:
            if node.get("ready") is not True:
                block("NODE_NOT_READY", f"{context}/{node['name']}", source)
        for workload in snapshot["workloads"]:
            identity = f"{context}/{workload['namespace']}/{workload['kind']}/{workload['name']}"
            if (
                workload.get("desiredReplicas") == 0
                or workload.get("suspended") is True
                or workload["kind"] == "Job"
            ):
                preserved.append(
                    {
                        "target": identity,
                        "reason": (
                            "JOB_NOT_RESTARTED"
                            if workload["kind"] == "Job"
                            else "STOPPED_OR_SUSPENDED"
                        ),
                    }
                )
                continue
            if workload["kind"] in ("Deployment", "DaemonSet", "StatefulSet"):
                desired = workload.get("desiredReplicas")
                if desired is None or workload.get("readyReplicas") != desired:
                    block("REPLICAS_NOT_READY", identity, source)
                if workload.get("generation") is None or workload.get(
                    "observedGeneration"
                ) != workload.get("generation"):
                    block("GENERATION_NOT_OBSERVED", identity, source)
                if (
                    workload.get("updatedReplicas") is None
                    or workload["updatedReplicas"] != desired
                ):
                    block("ROLLOUT_NOT_CONVERGED", identity, source)
                if workload["kind"] == "StatefulSet" and (
                    not workload.get("currentRevision")
                    or workload["currentRevision"] != workload.get("updateRevision")
                ):
                    block("STATEFULSET_REVISION_MISMATCH", identity, source)
            if any(
                condition.get("reason") == "ProgressDeadlineExceeded"
                for condition in workload.get("conditions", [])
            ):
                block("PROGRESS_DEADLINE_EXCEEDED", identity, source)
            containers = workload.get("containers", [])
            if not containers:
                block("CONTAINERS_MISSING", identity, source)
            for container in containers:
                name = container.get("name")
                image = container.get("image")
                if not name or not image:
                    block("CONTAINER_IDENTITY_INVALID", identity, source)
                    continue
                target_id = f"{identity}/{container['role']}/{name}"
                targets.append(
                    {
                        "targetId": target_id,
                        "currentImage": image,
                        "gitOpsTrackingId": workload.get("gitOpsTrackingId"),
                        "source": source,
                    }
                )
                runtime_by_target[target_id] = []
                if workload["kind"] != "CronJob":
                    selector = workload.get("selector")
                    if not selector:
                        block("WORKLOAD_SELECTOR_MISSING", identity, source)
                    for pod in snapshot["pods"]:
                        if (
                            pod["namespace"] != workload["namespace"]
                            or pod.get("phase") in ("Succeeded", "Failed")
                            or pod.get("deleting")
                        ):
                            continue
                        if not matches(selector, pod.get("labels", {})):
                            continue
                        observed = next(
                            (
                                entry
                                for entry in pod.get("containers", [])
                                if entry["name"] == name
                                and entry["role"] == container["role"]
                            ),
                            None,
                        )
                        node = nodes.get(pod.get("node"), {})
                        runtime_by_target[target_id].append(
                            {
                                "pod": pod["name"],
                                "imageId": (
                                    observed.get("imageId") if observed else None
                                ),
                                "platform": f"{node.get('operatingSystem', 'unknown')}/{node.get('architecture', 'unknown')}",
                            }
                        )
                        if not observed or (
                            container["role"] == "application"
                            and (
                                observed.get("ready") is not True
                                or observed.get("state") != "running"
                            )
                        ):
                            block(
                                "TARGET_CONTAINER_NOT_READY",
                                f"{target_id}:{pod['name']}",
                                source,
                            )
                    if not runtime_by_target[target_id]:
                        block("TARGET_RUNNING_PODS_MISSING", target_id, source)
                repository = image.split("@", 1)[0]
                if repository.rfind(":") > repository.rfind("/"):
                    repository = repository.rsplit(":", 1)[0]
                references[repository].add(image)
        for pod in snapshot["pods"]:
            if pod.get("deleting") or pod.get("phase") in ("Succeeded", "Failed"):
                continue
            identity = f"{context}/{pod['namespace']}/{pod['name']}"
            for container in pod.get("containers", []):
                if container.get("reason") in FAILURES:
                    block(
                        container["reason"], f"{identity}/{container['name']}", source
                    )
                if container.get("state") == "running":
                    if not container.get("imageId"):
                        block("RUNTIME_DIGEST_MISSING", identity, source)
                    else:
                        runtime_ids[container["declaredImage"]].add(
                            container["imageId"]
                        )

    if plan.get("schema") != "korenet.omegafinal-release-plan/v1":
        block("RELEASE_PLAN_REQUIRED", "fleet", "release-plan")
    if not valid_uuid(plan.get("tenantId")) or plan.get("correlationId") != correlation:
        block("PLAN_LINEAGE_INVALID", "fleet", "release-plan")
    if plan.get("inventorySha256") != inventory_hash:
        block("PLAN_INVENTORY_BINDING_INVALID", "fleet", "release-plan")
    if sorted(plan.get("expectedContexts", [])) != sorted(contexts):
        block("PLAN_CONTEXT_COVERAGE_MISMATCH", "fleet", "release-plan")

    def evidence(
        check: str, subject: str, reference: Any, bindings: dict[str, Any]
    ) -> dict[str, Any] | None:
        try:
            if not isinstance(reference, dict) or not re.fullmatch(
                r"[a-f0-9]{64}", reference.get("sha256", "")
            ):
                raise EvidenceError("Missing evidence reference")
            record = read_json(root, reference["path"], reference["sha256"])
            if (
                any(
                    record.get(key) != value
                    for key, value in {
                        "check": check,
                        "subject": subject,
                        "status": "PASS",
                        "tenantId": plan.get("tenantId"),
                        "correlationId": correlation,
                    }.items()
                )
                or not record.get("receiptId")
                or not fresh(record["observedAtUtc"], now, max_age)
            ):
                raise EvidenceError("Evidence state, lineage or freshness mismatch")
            if any(
                record.get("bindings", {}).get(key) != value
                for key, value in bindings.items()
            ):
                raise EvidenceError("Evidence target binding mismatch")
            return record
        except (OSError, ValueError, KeyError, TypeError):
            block(
                "EVIDENCE_MISSING_OR_INVALID",
                f"{subject}:{check}",
                (
                    str(reference.get("path", "release-plan"))
                    if isinstance(reference, dict)
                    else "release-plan"
                ),
            )
            return None

    for check in GLOBAL_CHECKS:
        evidence(
            check,
            "fleet",
            plan.get("evidence", {}).get(check),
            {"expectedContexts": sorted(contexts), "inventorySha256": inventory_hash},
        )
    planned = plan.get("targets", [])
    planned_ids = [target.get("targetId") for target in planned]
    actual_ids = [target["targetId"] for target in targets]
    if not actual_ids:
        block("EMPTY_RELEASE_SCOPE", "fleet", "summary.json")
    if len(planned_ids) != len(set(planned_ids)) or len(actual_ids) != len(
        set(actual_ids)
    ):
        block("DUPLICATE_TARGET", "fleet", "release-plan")
    if set(planned_ids) != set(actual_ids):
        block("TARGET_COVERAGE_MISMATCH", "fleet", "release-plan")
    approved_versions: dict[tuple[str, str], set[str]] = defaultdict(set)
    actual = {target["targetId"]: target for target in targets}
    for target in planned:
        target_id = target["targetId"]
        if target_id not in actual_ids:
            block("TARGET_NOT_ACTIVE", target_id, "release-plan")
        elif actual[target_id]["currentImage"] != target.get("targetImage"):
            block("IMAGE_PROMOTION_REQUIRED", target_id, actual[target_id]["source"])
        if not IMAGE.fullmatch(target.get("targetImage", "")) or not IMAGE.fullmatch(
            target.get("rollbackImage", "")
        ):
            block("IMMUTABLE_IMAGES_REQUIRED", target_id, "release-plan")
        if (
            not COMMIT.fullmatch(target.get("sourceCommit", ""))
            or not target.get("releaseLine")
            or not target.get("owner")
        ):
            block("RELEASE_PROVENANCE_REQUIRED", target_id, "release-plan")
        if not re.fullmatch(
            r"RB-[A-Z0-9-]+", target.get("runbookId", "")
        ) or not re.fullmatch(r"[a-f0-9]{64}", target.get("parametersSha256", "")):
            block("EXACT_RUNBOOK_BINDING_REQUIRED", target_id, "release-plan")
        if not isinstance(target.get("parameters"), dict) or digest(
            target["parameters"]
        ) != target.get("parametersSha256"):
            block("RUNBOOK_PARAMETERS_HASH_MISMATCH", target_id, "release-plan")
        bindings = {
            key: target.get(key)
            for key in (
                "targetImage",
                "rollbackImage",
                "sourceCommit",
                "runbookId",
                "parametersSha256",
                "releaseLine",
                "owner",
            )
        }
        platforms = target.get("platformDigests", {})
        bindings["platformDigests"] = platforms
        bindings["inventorySha256"] = inventory_hash
        for runtime in runtime_by_target.get(target_id, []):
            expected = platforms.get(runtime["platform"])
            observed_digest = (runtime["imageId"] or "").rsplit("@", 1)[-1]
            if (
                not isinstance(expected, str)
                or not re.fullmatch(r"sha256:[a-f0-9]{64}", expected)
                or observed_digest != expected
            ):
                block(
                    "RUNTIME_PLATFORM_DIGEST_MISMATCH",
                    f"{target_id}:{runtime['pod']}",
                    actual[target_id]["source"],
                )
        for check in TARGET_CHECKS:
            evidence(check, target_id, target.get("evidence", {}).get(check), bindings)
        approved_versions[
            (
                target.get("targetImage", "").split("@", 1)[0],
                target.get("releaseLine", ""),
            )
        ].add(target.get("targetImage", ""))
    for (repository, release_line), versions in approved_versions.items():
        if len(versions) > 1:
            block(
                "RELEASE_LINE_DIGEST_CONFLICT",
                f"{repository}:{release_line}",
                "release-plan",
            )
    return {
        "schema": "korenet.omegafinal-release-assessment/v1",
        "mode": "OMEGA_FULL",
        "correlationId": correlation,
        "causationId": correlation,
        "timestampUtc": now.isoformat(),
        "eventType": "fleet.release.assessed",
        "source": "omegafinal-release-assessment",
        "status": "BLOCKED" if findings else "EVIDENCE_COMPLETE_FOR_HUMAN_REVIEW",
        "executionAuthorized": False,
        "deploymentPerformed": False,
        "inventorySha256": inventory_hash,
        "authorityChecks": "NOT_PERFORMED: executor verifies approvals, signatures, PNR and kill-switch at execution time",
        "evidenceTrust": "Local files are supplied claims; matching hashes establish integrity, not issuer authenticity",
        "verifiedSnapshots": verified,
        "findings": findings,
        "targets": targets,
        "preserved": preserved,
        "runtimeByTarget": runtime_by_target,
        "requiredGlobalChecks": list(GLOBAL_CHECKS),
        "requiredTargetChecks": list(TARGET_CHECKS),
        "multipleActiveReferences": {
            key: sorted(values)
            for key, values in sorted(references.items())
            if len(values) > 1
        },
        "multipleRuntimeIds": {
            key: sorted(values)
            for key, values in sorted(runtime_ids.items())
            if len(values) > 1
        },
        "runtimeCaveat": "Different image IDs can reflect architecture; runtime-convergence evidence must bind platform manifests to approved image indexes",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--plan", help="JSON plan relative to the inventory directory")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-age-seconds", type=int, default=3600)
    args = parser.parse_args()
    try:
        plan = read_json(args.inventory, args.plan) if args.plan else None
        report = assess(args.inventory, plan, max_age=args.max_age_seconds)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        correlation = str(uuid.uuid4())
        report = {
            "status": "BLOCKED",
            "correlationId": correlation,
            "causationId": correlation,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "severity": "ERROR",
            "source": "omegafinal-release-assessment",
            "eventType": "fleet.release.input_invalid",
            "executionAuthorized": False,
            "deploymentPerformed": False,
            "verifiedSnapshots": 0,
            "findings": [
                {"code": "INPUT_INVALID", "subject": "fleet", "source": "input"}
            ],
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "status",
                    "correlationId",
                    "executionAuthorized",
                    "verifiedSnapshots",
                )
            }
        )
    )
    return 2 if report["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
