"""Fixed-target, SQL Server-only KoreOne Chip schema and image rollout."""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import koreone_chip_sql_server as sql

RUNBOOK_ID = "RB-KOREONE-CHIP-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
DEPLOYMENT = "koreone-chip"
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/koreone-chip"
    r"(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?@sha256:[0-9a-f]{64}$"
)


class RolloutError(RuntimeError):
    pass


def validate(parameters: dict, root: Path) -> list[str]:
    required = {"image", "rollbackImage", "migrationSha256", "executionIntentObject"}
    optional = {
        "execute",
        "schemaOnly",
        "allowEmptyStore",
        "proposedStrategy",
        "proposedHealthTimeoutSeconds",
    }
    if (
        not isinstance(parameters, dict)
        or required - parameters.keys()
        or parameters.keys() - required - optional
    ):
        raise RolloutError(
            "Missing or unsupported fixed-target chip rollout parameters"
        )
    for name in ("image", "rollbackImage"):
        if not isinstance(parameters[name], str) or not IMAGE_PATTERN.fullmatch(
            parameters[name]
        ):
            raise RolloutError(
                "Chip image and rollback must be immutable digests in the exact chip repository"
            )
    for name in ("execute", "schemaOnly", "allowEmptyStore"):
        if type(parameters.get(name, False)) is not bool:
            raise RolloutError(f"{name} must be a boolean")
    intent = parameters["executionIntentObject"]
    if not isinstance(intent, dict) or (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "DEPLOY_KOREONE_CHIP_SQL_ONLY"
        or intent.get("verificationOnly") is not False
    ):
        raise RolloutError("Fixed-target chip deployment intent mismatch")
    if (
        parameters.get("allowEmptyStore") is True
        and intent.get("allowEmptyStore") is not True
    ):
        raise RolloutError(
            "An empty SQL store requires explicit signed intent; existing history must not disappear implicitly"
        )
    timeout = parameters.get("proposedHealthTimeoutSeconds", 300)
    if type(timeout) is not int or not 30 <= timeout <= 900:
        raise RolloutError(
            "Chip rollout timeout must be 30-900 seconds so the executor retains a rollback budget"
        )
    return sql.approved_scripts(root, parameters["migrationSha256"])


def command(args: list[str], *, timeout: int = 60) -> str:
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=timeout, check=False
    )
    if result.returncode:
        raise RolloutError(
            "The controlled Kubernetes operation failed; reconcile its observed state before retry"
        )
    return result.stdout


def resource(kind: str, name: str) -> dict:
    return json.loads(
        command(["kubectl", "-n", NAMESPACE, "get", kind, name, "-o", "json"])
    )


def image_of(deployment: dict) -> tuple[int, str]:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    matches = [
        (index, item["image"])
        for index, item in enumerate(containers)
        if item["name"] == DEPLOYMENT
    ]
    if len(matches) != 1:
        raise RolloutError(
            "The fixed chip deployment container is missing or ambiguous"
        )
    return matches[0]


def owned_ready_pods(deployment: dict, image: str) -> int:
    deployment_uid = deployment.get("metadata", {}).get("uid")
    if not isinstance(deployment_uid, str) or not deployment_uid:
        raise RolloutError("The fixed deployment has no verifiable ownership identity")
    replica_sets = json.loads(
        command(
            [
                "kubectl",
                "-n",
                NAMESPACE,
                "get",
                "replicasets",
                "-l",
                "app=koreone-chip",
                "-o",
                "json",
            ]
        )
    )
    owners = {
        item["metadata"]["uid"]
        for item in replica_sets.get("items", [])
        if not item.get("metadata", {}).get("deletionTimestamp")
        and isinstance(item.get("metadata", {}).get("uid"), str)
        and any(
            owner.get("kind") == "Deployment"
            and owner.get("controller") is True
            and owner.get("uid") == deployment_uid
            for owner in item.get("metadata", {}).get("ownerReferences", [])
        )
    }
    pods = json.loads(
        command(
            [
                "kubectl",
                "-n",
                NAMESPACE,
                "get",
                "pods",
                "-l",
                "app=koreone-chip",
                "-o",
                "json",
            ]
        )
    )
    count = 0
    digest = image.split("@", 1)[1]
    for pod in pods.get("items", []):
        if pod.get("metadata", {}).get("deletionTimestamp") or not any(
            owner.get("kind") == "ReplicaSet"
            and owner.get("controller") is True
            and owner.get("uid") in owners
            for owner in pod.get("metadata", {}).get("ownerReferences", [])
        ):
            continue
        ready = any(
            item.get("type") == "Ready" and item.get("status") == "True"
            for item in pod.get("status", {}).get("conditions", [])
        )
        spec_matches = any(
            item.get("name") == DEPLOYMENT and item.get("image") == image
            for item in pod.get("spec", {}).get("containers", [])
        )
        attested = any(
            item.get("name") == DEPLOYMENT
            and item.get("ready") is True
            and str(item.get("imageID", ""))
            .removeprefix("docker-pullable://")
            .removeprefix("containerd://")
            in (image, digest)
            for item in pod.get("status", {}).get("containerStatuses", [])
        )
        if ready and spec_matches and attested:
            count += 1
    return count


def attest_rollback(deployment: dict, rollback: str) -> None:
    if image_of(deployment)[1] != rollback:
        raise RolloutError(
            "The current chip image differs from the approved rollback baseline"
        )
    if owned_ready_pods(deployment, rollback) < 1:
        raise RolloutError(
            "The rollback digest is not attested by an owned, non-terminating Ready chip pod"
        )


def replace_image(before: str, after: str) -> None:
    current = resource("deployment", DEPLOYMENT)
    index, observed = image_of(current)
    if observed != before:
        raise RolloutError(
            "The chip deployment changed independently; image update refused"
        )
    base = f"/spec/template/spec/containers/{index}"
    patch = [
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": current["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": base + "/name", "value": DEPLOYMENT},
        {"op": "test", "path": base + "/image", "value": before},
        {"op": "replace", "path": base + "/image", "value": after},
    ]
    command(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "patch",
            "deployment",
            DEPLOYMENT,
            "--type=json",
            "--patch",
            json.dumps(patch),
        ]
    )


def wait_for_image(image: str, timeout: int) -> None:
    command(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            f"--timeout={timeout}s",
        ],
        timeout=timeout + 15,
    )
    current = resource("deployment", DEPLOYMENT)
    desired = current["spec"].get("replicas", 1)
    status = current.get("status", {})
    if (
        type(desired) is not int
        or desired <= 0
        or image_of(current)[1] != image
        or status.get("observedGeneration", -1) < current["metadata"]["generation"]
        or any(
            status.get(key, 0) != desired
            for key in ("updatedReplicas", "readyReplicas", "availableReplicas")
        )
    ):
        raise RolloutError(
            "The fixed-target chip rollout did not meet the complete replica health gate"
        )
    if owned_ready_pods(current, image) != desired:
        raise RolloutError(
            "Deployment counters are not corroborated by owned Ready pods at the target digest"
        )


def emit(status: str, correlation_id: str, **details: object) -> dict:
    report = {
        "eventType": "korenet.chip.sql-only.deployment",
        "source": RUNBOOK_ID,
        "runbookId": RUNBOOK_ID,
        "status": status,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "severity": "HIGH" if status == "FAIL" else "LOW",
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "movesMoney": False,
        **details,
    }
    print(json.dumps(report))
    return report


def run(
    parameters: dict,
    root: Path,
    correlation_id: str,
    *,
    connect: Callable = sql.connect,
) -> tuple[int, dict]:
    connection = credential = None
    image_attempted = False
    sql_attempted = False
    try:
        scripts = validate(parameters, root)
        current = resource("deployment", DEPLOYMENT)
        attest_rollback(current, parameters["rollbackImage"])
        connection, credential = connect()
        execute = parameters.get("execute") is True
        sql_attempted = execute
        schema = sql.prepare(connection, scripts, execute=execute)
        if not execute:
            return 0, emit(
                "PASS",
                correlation_id,
                mode="READ_ONLY_PREFLIGHT",
                applied=False,
                schema=schema,
                image=parameters["image"],
            )
        if parameters.get("schemaOnly") is True:
            return 0, emit(
                "PASS",
                correlation_id,
                mode="SQL_SCHEMA_ONLY",
                schema=schema,
                deploymentApplied=False,
            )
        count = sql.event_count(connection)
        if count == 0 and parameters.get("allowEmptyStore") is not True:
            raise RolloutError(
                "SQL chip history is empty; import or explicitly approve a new empty store before image cutover"
            )
        image_attempted = True
        replace_image(parameters["rollbackImage"], parameters["image"])
        wait_for_image(
            parameters["image"], parameters.get("proposedHealthTimeoutSeconds", 300)
        )
        return 0, emit(
            "PASS",
            correlation_id,
            mode="DEPLOYED",
            image=parameters["image"],
            schema=schema,
            existingSqlEvents=count,
            downstreamApplication="NOT_VERIFIED",
        )
    except Exception as error:
        rollback_error = None
        if image_attempted:
            try:
                observed = image_of(resource("deployment", DEPLOYMENT))[1]
                if observed == parameters["image"]:
                    replace_image(parameters["image"], parameters["rollbackImage"])
                    wait_for_image(parameters["rollbackImage"], 300)
                elif observed != parameters["rollbackImage"]:
                    raise RolloutError(
                        "An independent image change prevents automatic rollback"
                    )
            except Exception as failure:
                rollback_error = type(failure).__name__
        return 2, emit(
            "FAIL",
            correlation_id,
            errorType=type(error).__name__,
            reason=(
                str(error)
                if isinstance(error, (RolloutError, sql.SqlPreparationError))
                else "Controlled deployment failed; review correlated executor evidence"
            ),
            rollbackError=rollback_error,
            sqlMutationAttempted=sql_attempted,
            sqlRollbackPolicy="RETAIN_ADDITIVE_SCHEMA",
            automaticRetryAllowed=False,
        )
    finally:
        try:
            if connection is not None:
                connection.close()
        finally:
            if credential is not None:
                credential.close()


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "missing")
    if (
        os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID
        or os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION
    ):
        emit("FAIL", correlation_id, errorCode="EXECUTOR_HANDOFF_REJECTED")
        return 2
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit("FAIL", correlation_id, errorCode="INVALID_PARAMETERS_JSON")
        return 2
    return run(
        parameters,
        Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1])),
        correlation_id,
    )[0]


if __name__ == "__main__":
    raise SystemExit(main())
