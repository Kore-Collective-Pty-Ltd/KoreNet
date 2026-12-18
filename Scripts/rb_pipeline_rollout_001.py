#!/usr/bin/env python3
"""RB-PIPELINE-ROLLOUT-001: governed korepipeline + koresettle rollout."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-PIPELINE-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
KOREPIPELINE_IMAGE = "korenetsacr.azurecr.io/korepipeline:20260725"
KORESETTLE_IMAGE = "korenetsacr.azurecr.io/koresettle:20260725"
EXPECTED_KORESETTLE_PREVIOUS_IMAGE = "korenetsacr.azurecr.io/koresettle:20260722"
WORKLOAD_MANIFEST = Path("services/korepipeline/k8s.yaml")
INGRESS_MANIFEST = Path("services/korepipeline/ingress.yaml")
SPEC = Path("config/runbooks/RB-PIPELINE-ROLLOUT-001.yaml")
EXPECTED_HASHES = {
    WORKLOAD_MANIFEST: "39dee3e5b6b12f8e9240925037a503d5f505dc6051d4866f99c5fff5794c0789",
    INGRESS_MANIFEST: "6062d483fc883e36c231c02fbb7b1edcca84b732f647f647a63d4f22fe6363fa",
    SPEC: "86f82ea23ad863cfca511eaf0e292c7debb52e060a50279faf32c134b9d16443",
}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "kore.pipeline.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 360) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_artifacts(repo_root: Path) -> str | None:
    for relative, expected in EXPECTED_HASHES.items():
        path = repo_root / relative
        if not path.is_file():
            return f"Reviewed artifact missing: {relative}"
        if sha256(path) != expected:
            return f"Reviewed artifact SHA-256 mismatch: {relative}"
    return None


def parse_parameters() -> tuple[dict[str, Any], str | None]:
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        return {}, f"Invalid parameters JSON: {exc}"
    if not isinstance(params, dict):
        return {}, "Parameters must be a JSON object"
    allowed = {"execute", "executionFlag", "executionIntentObject"}
    extras = sorted(set(params) - allowed)
    if extras:
        return {}, f"Unsupported parameters: {', '.join(extras)}"
    if params.get("execute") not in (None, False, True):
        return {}, "execute must be a boolean"
    intent = params.get("executionIntentObject")
    if params.get("execute") is True:
        if params.get("executionFlag") is not True:
            return {}, "executionFlag=true is required for live execution"
        if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
            return {}, "executionIntentObject.runbookId mismatch"
        if intent.get("requestedAction") != "ROLLOUT_KORE_FINANCIAL_PIPELINE_20260725":
            return {}, "executionIntentObject.requestedAction mismatch"
    return params, None


def get_deployment(name: str) -> subprocess.CompletedProcess[str]:
    return run(["kubectl", "get", "deployment", name, "-n", NAMESPACE, "-o", "json"])


def deployment_ready(name: str, expected_image: str) -> dict[str, Any]:
    result = get_deployment(name)
    if result.returncode != 0:
        raise RuntimeError(
            f"deployment/{name} unavailable: {(result.stderr or result.stdout)[-1000:]}"
        )
    deployment = json.loads(result.stdout)
    desired = deployment["spec"]["replicas"]
    status = deployment.get("status", {})
    containers = deployment["spec"]["template"]["spec"]["containers"]
    images = {container["name"]: container["image"] for container in containers}
    if expected_image not in images.values():
        raise RuntimeError(f"deployment/{name} image mismatch: {images}")
    if any(
        status.get(field, 0) != desired
        for field in ("updatedReplicas", "readyReplicas", "availableReplicas")
    ):
        raise RuntimeError(
            f"deployment/{name} is not fully ready: desired={desired}, status={status}"
        )
    return {"desired": desired, "images": images}


def service_ready(name: str) -> str:
    url = f"http://{name}.{NAMESPACE}.svc.cluster.local/readyz"
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            payload = response.read().decode("utf-8")
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        return payload.strip()[:1000]
    except Exception as exc:
        raise RuntimeError(f"service/{name} /readyz failed: {exc}") from exc


def rollback(previous_koresettle_image: str) -> list[str]:
    outcomes: list[str] = []
    restore = run(
        [
            "kubectl",
            "set",
            "image",
            "deployment/koresettle",
            f"koresettle={previous_koresettle_image}",
            "-n",
            NAMESPACE,
        ]
    )
    outcomes.append(f"restore koresettle image: {restore.returncode}")
    if restore.returncode == 0:
        status = run(
            [
                "kubectl",
                "rollout",
                "status",
                "deployment/koresettle",
                "-n",
                NAMESPACE,
                "--timeout=180s",
            ],
            timeout=240,
        )
        outcomes.append(f"restore koresettle rollout: {status.returncode}")
    for resource in (
        "ingress/korepipeline",
        "service/korepipeline",
        "deployment/korepipeline",
    ):
        deleted = run(
            ["kubectl", "delete", resource, "-n", NAMESPACE, "--ignore-not-found=true"]
        )
        outcomes.append(f"delete {resource}: {deleted.returncode}")
    return outcomes


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    params, parameter_error = parse_parameters()
    if parameter_error:
        emit("REJECTED", correlation_id, parameter_error)
        return 4

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd())).resolve()
    artifact_error = validate_artifacts(repo_root)
    if artifact_error:
        emit("REJECTED", correlation_id, artifact_error)
        return 5

    koresettle_result = get_deployment("koresettle")
    if koresettle_result.returncode != 0:
        emit("REJECTED", correlation_id, "koresettle deployment is unavailable")
        return 6
    koresettle = json.loads(koresettle_result.stdout)
    container = koresettle["spec"]["template"]["spec"]["containers"][0]
    if container.get("name") != "koresettle":
        emit("REJECTED", correlation_id, "koresettle container contract mismatch")
        return 6
    previous_image = container.get("image", "")

    korepipeline_result = get_deployment("korepipeline")
    if korepipeline_result.returncode == 0:
        try:
            current_pipeline = json.loads(korepipeline_result.stdout)
            current_images = {
                item["image"]
                for item in current_pipeline["spec"]["template"]["spec"]["containers"]
            }
            if (
                KOREPIPELINE_IMAGE in current_images
                and previous_image == KORESETTLE_IMAGE
            ):
                readiness = {
                    "korepipeline": deployment_ready(
                        "korepipeline", KOREPIPELINE_IMAGE
                    ),
                    "koresettle": deployment_ready("koresettle", KORESETTLE_IMAGE),
                    "korepipelineReadyz": service_ready("korepipeline"),
                    "koresettleReadyz": service_ready("koresettle"),
                }
                emit(
                    "COMPLETED",
                    correlation_id,
                    "Pipeline rollout already converged",
                    idempotent=True,
                    readiness=readiness,
                )
                return 0
        except Exception as exc:
            emit(
                "REJECTED",
                correlation_id,
                "Existing korepipeline is not the approved target",
                error=str(exc),
            )
            return 7
        emit(
            "REJECTED",
            correlation_id,
            "Existing korepipeline conflicts with first-deploy contract",
        )
        return 7
    if previous_image != EXPECTED_KORESETTLE_PREVIOUS_IMAGE:
        emit(
            "REJECTED",
            correlation_id,
            "koresettle compare-and-swap precondition failed",
            currentImage=previous_image,
        )
        return 8

    workload = (
        (repo_root / WORKLOAD_MANIFEST)
        .read_text(encoding="utf-8")
        .replace("korenetsacr.azurecr.io/korepipeline:latest", KOREPIPELINE_IMAGE)
    )
    with tempfile.TemporaryDirectory(prefix="pipeline-rollout-") as tmp:
        rendered = Path(tmp) / "k8s.yaml"
        rendered.write_text(workload, encoding="utf-8")
        for manifest in (rendered, repo_root / INGRESS_MANIFEST):
            dry_run = run(
                [
                    "kubectl",
                    "apply",
                    "--dry-run=server",
                    "-n",
                    NAMESPACE,
                    "-f",
                    str(manifest),
                    "-o",
                    "name",
                ]
            )
            if dry_run.returncode != 0:
                emit(
                    "REJECTED",
                    correlation_id,
                    "Server-side dry-run failed",
                    manifest=str(manifest),
                    stderr=dry_run.stderr[-2000:],
                )
                return 9

        plan = {
            "namespace": NAMESPACE,
            "korepipelineImage": KOREPIPELINE_IMAGE,
            "koresettleImage": KORESETTLE_IMAGE,
            "previousKoresettleImage": previous_image,
            "artifactHashes": {
                str(path): digest for path, digest in EXPECTED_HASHES.items()
            },
        }
        if params.get("execute") is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "Pipeline rollout shadow validation completed",
                mode="SHADOW",
                plan=plan,
            )
            return 0

        try:
            for manifest in (rendered, repo_root / INGRESS_MANIFEST):
                applied = run(
                    ["kubectl", "apply", "-n", NAMESPACE, "-f", str(manifest)]
                )
                if applied.returncode != 0:
                    raise RuntimeError(
                        f"apply failed: {(applied.stderr or applied.stdout)[-2000:]}"
                    )
            pipeline_rollout = run(
                [
                    "kubectl",
                    "rollout",
                    "status",
                    "deployment/korepipeline",
                    "-n",
                    NAMESPACE,
                    "--timeout=180s",
                ],
                timeout=240,
            )
            if pipeline_rollout.returncode != 0:
                raise RuntimeError(
                    f"korepipeline rollout failed: {(pipeline_rollout.stderr or pipeline_rollout.stdout)[-2000:]}"
                )
            set_image = run(
                [
                    "kubectl",
                    "set",
                    "image",
                    "deployment/koresettle",
                    f"koresettle={KORESETTLE_IMAGE}",
                    "-n",
                    NAMESPACE,
                ]
            )
            if set_image.returncode != 0:
                raise RuntimeError(
                    f"koresettle image update failed: {(set_image.stderr or set_image.stdout)[-2000:]}"
                )
            settle_rollout = run(
                [
                    "kubectl",
                    "rollout",
                    "status",
                    "deployment/koresettle",
                    "-n",
                    NAMESPACE,
                    "--timeout=180s",
                ],
                timeout=240,
            )
            if settle_rollout.returncode != 0:
                raise RuntimeError(
                    f"koresettle rollout failed: {(settle_rollout.stderr or settle_rollout.stdout)[-2000:]}"
                )
            readiness = {
                "korepipeline": deployment_ready("korepipeline", KOREPIPELINE_IMAGE),
                "koresettle": deployment_ready("koresettle", KORESETTLE_IMAGE),
                "korepipelineReadyz": service_ready("korepipeline"),
                "koresettleReadyz": service_ready("koresettle"),
            }
        except Exception as exc:
            outcomes = rollback(previous_image)
            emit(
                "FAILED",
                correlation_id,
                "Pipeline rollout failed; rollback attempted",
                error=str(exc),
                rollback=outcomes,
            )
            return 10

    emit(
        "COMPLETED",
        correlation_id,
        "Pipeline rollout completed",
        mode="EXECUTE",
        plan=plan,
        readiness=readiness,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
