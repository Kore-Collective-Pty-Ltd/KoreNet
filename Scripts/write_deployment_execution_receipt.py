#!/usr/bin/env python3
"""Write a structured OMEGA 7.7.7 deployment execution receipt.

The receipt is pipeline-generated execution evidence. The raw kubectl workload JSON remains
supplementary evidence; this file records the execution context, immutable image digest when
available, timing, and pipeline/run identifiers in a machine-readable shape.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DIGEST_RE = re.compile(r"sha256:[a-f0-9]{64}")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def extract_digest(value: str | None) -> str | None:
    if not value:
        return None
    match = DIGEST_RE.search(value)
    return match.group(0) if match else None


def split_image(image: str) -> dict[str, str | None]:
    digest = extract_digest(image)
    without_digest = image.split("@sha256:", 1)[0]
    if ":" in without_digest.rsplit("/", 1)[-1]:
        repository, tag = without_digest.rsplit(":", 1)
    else:
        repository, tag = without_digest, None
    registry = repository.split("/", 1)[0] if "/" in repository else None
    repo_path = repository.split("/", 1)[1] if "/" in repository else repository
    return {
        "registry": registry,
        "repository": repository,
        "repositoryPath": repo_path,
        "tag": tag,
        "digest": digest,
    }


def canonical_kind(kind: str) -> str:
    aliases = {
        "deploy": "deployment",
        "deployment": "deployment",
        "deployments": "deployment",
        "sts": "statefulset",
        "statefulset": "statefulset",
        "statefulsets": "statefulset",
    }
    return aliases.get(kind.lower(), kind.lower())


def env_first(*names: str) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


def resolve_acr_digest(image: str, timeout: int = 20) -> tuple[str | None, str | None]:
    parts = split_image(image)
    if parts["digest"]:
        return parts["digest"], None
    if not parts["registry"] or not parts["repositoryPath"]:
        return None, "image is not registry-qualified"
    tag = parts["tag"] or "latest"
    registry = str(parts["registry"]).split(".", 1)[0]
    image_ref = f"{parts['repositoryPath']}:{tag}"
    cmd = [
        "az",
        "acr",
        "repository",
        "show",
        "--name",
        registry,
        "--image",
        image_ref,
        "--query",
        "digest",
        "-o",
        "tsv",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if proc.returncode != 0:
        return None, proc.stderr.strip() or proc.stdout.strip() or f"az exited {proc.returncode}"
    digest = proc.stdout.strip()
    if not DIGEST_RE.fullmatch(digest):
        return None, f"unexpected ACR digest response for {image_ref}: {digest!r}"
    return digest, None


def workload_containers(workload: dict[str, Any], resolve_acr: bool) -> list[dict[str, Any]]:
    containers = (
        ((workload.get("spec") or {}).get("template") or {}).get("spec") or {}
    ).get("containers") or []
    rows = []
    for container in containers:
        image = container.get("image") or ""
        digest = extract_digest(image)
        resolution_error = None
        if not digest and resolve_acr and image:
            digest, resolution_error = resolve_acr_digest(image)
        rows.append(
            {
                "name": container.get("name"),
                "image": image,
                "imageDigest": digest,
                "digestResolutionError": resolution_error,
            }
        )
    return rows


def primary_container(rows: list[dict[str, Any]], deployment_name: str) -> dict[str, Any]:
    if not rows:
        return {}
    exact = next((row for row in rows if row.get("name") == deployment_name), None)
    if exact:
        return exact
    non_sidecar = next(
        (row for row in rows if "sidecar" not in str(row.get("name") or "").lower()),
        None,
    )
    return non_sidecar or rows[0]


def pipeline_context() -> dict[str, Any]:
    return {
        "buildId": env_first("BUILD_BUILDID"),
        "buildNumber": env_first("BUILD_BUILDNUMBER"),
        "commitSha": env_first("BUILD_SOURCEVERSION"),
        "definitionId": env_first("SYSTEM_DEFINITIONID"),
        "collectionUri": env_first("SYSTEM_COLLECTIONURI"),
        "teamProjectId": env_first("SYSTEM_TEAMPROJECTID"),
        "planId": env_first("SYSTEM_PLANID"),
        "stageName": env_first("SYSTEM_STAGENAME"),
        "stageAttempt": env_first("SYSTEM_STAGEATTEMPT"),
        "jobId": env_first("SYSTEM_JOBID"),
        "jobName": env_first("SYSTEM_JOBNAME"),
        "jobAttempt": env_first("SYSTEM_JOBATTEMPT"),
        "environmentName": env_first("ENVIRONMENT_NAME"),
        "environmentResourceId": env_first("ENVIRONMENT_RESOURCEID"),
        "environmentResourceName": env_first("ENVIRONMENT_RESOURCENAME"),
    }


def build_receipt(args: argparse.Namespace) -> dict[str, Any]:
    executed_at = utcnow()
    snapshot_bytes = args.workload_json.read_bytes()
    workload = json.loads(snapshot_bytes.decode("utf-8"))
    kind = canonical_kind(args.kind)
    containers = workload_containers(workload, not args.no_resolve_acr)
    primary = primary_container(containers, args.name)
    pipeline = pipeline_context()
    image = primary.get("image")
    digest = primary.get("imageDigest") or extract_digest(image)
    deployment_ref = f"{args.namespace}/{kind}/{args.name}"
    execution_id = (
        f"{pipeline.get('buildId') or 'unknown-build'}:"
        f"{pipeline.get('stageName') or args.site or 'unknown-stage'}:{deployment_ref}"
    )
    return {
        "schemaVersion": "omega777.deployment-execution/v1",
        "receiptType": "DEPLOYMENT_EXECUTION",
        "receiptId": str(uuid.uuid4()),
        "site": (args.site or "UNKNOWN").upper(),
        "serviceName": args.service_name or args.name,
        "deploymentName": args.name,
        "namespace": args.namespace,
        "kind": kind,
        "workloadRef": deployment_ref,
        "correlationId": args.correlation_id,
        "buildId": pipeline.get("buildId"),
        "commitSha": pipeline.get("commitSha"),
        "image": image,
        "imageDigest": digest,
        "deployedImageDigest": digest,
        "containers": containers,
        "deploymentExecutedAtUtc": executed_at,
        "deploymentTimestampUtc": executed_at,
        "rolloutStatus": args.rollout_status,
        "status": args.rollout_status,
        "productionMutation": not args.readback_only,
        "deploymentExecutionId": execution_id,
        "pipelineRunId": pipeline.get("buildId"),
        "stageName": pipeline.get("stageName"),
        "stageAttempt": pipeline.get("stageAttempt"),
        "jobName": pipeline.get("jobName"),
        "jobId": pipeline.get("jobId"),
        "approvalStageName": "ProductionDeployApproval",
        "approvalRunId": pipeline.get("buildId"),
        "approval": {
            "approvalStageName": "ProductionDeployApproval",
            "approvalRunId": pipeline.get("buildId"),
            "pipelineRunId": pipeline.get("buildId"),
            "executionStageName": pipeline.get("stageName"),
            "executionStageAttempt": pipeline.get("stageAttempt"),
            "executionJobName": pipeline.get("jobName"),
            "executionJobId": pipeline.get("jobId"),
        },
        "pipeline": pipeline,
        "evidence": {
            "workloadSnapshotPath": str(args.workload_json).replace("\\", "/"),
            "workloadSnapshotSha256": hashlib.sha256(snapshot_bytes).hexdigest(),
            "supplementaryEvidence": "raw kubectl workload JSON captured immediately after rollout/readback",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workload-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--kind", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--service-name")
    parser.add_argument("--rollout-status", default="ROLLOUT_COMPLETE")
    parser.add_argument("--readback-only", action="store_true")
    parser.add_argument("--no-resolve-acr", action="store_true")
    args = parser.parse_args(argv)

    receipt = build_receipt(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
