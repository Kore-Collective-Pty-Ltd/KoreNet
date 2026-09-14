"""Snapshot-bound, image-only convergence through the signed runbook executor."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import rb_korebank_payroll_release_rollout_001 as payroll
import yaml

FLEET_ID = "RB-KRN-SPLIT-BRAIN-CONVERGE-001"
UMA_ID = "RB-UMA-SPLIT-BRAIN-CONVERGE-001"
SPEC = (
    Path(__file__).resolve().parents[1]
    / "config/runbooks/rb-krn-split-brain-converge-001.yaml"
)
RunbookError = payroll.RunbookError


def sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def allowed_targets() -> dict[tuple[str, str], str]:
    document = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    result = {("korenet", "uma"): "uma"}
    for target in document["targets"]:
        repository = target["repo"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*)*", repository):
            raise RunbookError("invalid allowlist repository")
        for entry in target["deploys"]:
            match = re.fullmatch(r"([a-z0-9-]+)/([a-z0-9-]+)\([0-9]+\)", entry)
            if not match:
                raise RunbookError("invalid allowlist deployment")
            key = (match[1], match[2])
            if key in result and result[key] != repository:
                raise RunbookError("conflicting allowlist deployment")
            result[key] = repository
    return result


def validate(parameters: object, runbook_id: str) -> list[dict]:
    if runbook_id not in (FLEET_ID, UMA_ID):
        raise RunbookError("unsupported convergence runbook")
    if not isinstance(parameters, dict) or set(parameters) - {
        "targets",
        "sourceCommit",
        "execute",
        "executionIntentObject",
    }:
        raise RunbookError("unsupported parameters")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be boolean")
    if not re.fullmatch(r"[a-f0-9]{40}", str(parameters.get("sourceCommit", ""))):
        raise RunbookError("sourceCommit must be immutable")
    intent = parameters.get("executionIntentObject")
    if intent != {
        "runbookId": runbook_id,
        "requestedAction": "CONVERGE_APPROVED_DEPLOYMENT_IMAGES",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }:
        raise RunbookError("exact convergence execution intent required")
    targets = parameters.get("targets")
    if not isinstance(targets, list) or not 1 <= len(targets) <= 10:
        raise RunbookError("select between one and ten targets per invocation")
    allowlist = allowed_targets()
    seen = set()
    for item in targets:
        if not isinstance(item, dict) or set(item) != {
            "namespace",
            "deployment",
            "container",
            "image",
            "recoveryImage",
            "expectedSnapshot",
            "imageEvidenceSha256",
            "recoveryEvidenceSha256",
        }:
            raise RunbookError("exact target fields required")
        for field in ("namespace", "deployment", "container"):
            if not isinstance(item[field], str) or not re.fullmatch(
                r"[a-z0-9][a-z0-9-]*", item[field]
            ):
                raise RunbookError("invalid target identity")
        key = (item["namespace"], item["deployment"])
        if (
            key in seen
            or key not in allowlist
            or (runbook_id == UMA_ID and key != ("korenet", "uma"))
        ):
            raise RunbookError("duplicate or unauthorized target")
        if runbook_id == UMA_ID and item["container"] != "uma":
            raise RunbookError("UMA entry point requires the uma container")
        seen.add(key)
        repository = "korenetsacr.azurecr.io/" + allowlist[key]
        for field in ("image", "recoveryImage"):
            if not payroll.approved_image((repository,), item[field]):
                raise RunbookError("approved immutable repository digest required")
        for field in ("imageEvidenceSha256", "recoveryEvidenceSha256"):
            if not isinstance(item[field], str) or not re.fullmatch(
                r"[a-f0-9]{64}", item[field]
            ):
                raise RunbookError("image review evidence reference required")
        snapshot = item["expectedSnapshot"]
        if not isinstance(snapshot, dict) or set(snapshot) != {
            "deploymentUid",
            "specSha256",
            "podsSha256",
        }:
            raise RunbookError("exact expectedSnapshot fields required")
        if (
            not isinstance(snapshot["deploymentUid"], str)
            or not snapshot["deploymentUid"]
        ):
            raise RunbookError("deployment UID required")
        for field in ("specSha256", "podsSha256"):
            if not isinstance(snapshot[field], str) or not re.fullmatch(
                r"[a-f0-9]{64}", snapshot[field]
            ):
                raise RunbookError("snapshot hash required")
    return targets


def target_for(item: dict) -> payroll.Target:
    repository = item["image"].split("@", 1)[0]
    return payroll.Target(
        item["namespace"] + "/" + item["deployment"],
        item["namespace"],
        item["deployment"],
        item["container"],
        (repository,),
        (repository,),
        "",
    )


def snapshot(runner, item: dict, *, require_readiness: bool = True) -> tuple[dict, dict]:
    target = target_for(item)
    document = payroll.deployment(runner, target)
    desired = payroll.require_fully_ready(document, target)
    metadata = document.get("metadata", {})
    if not metadata.get("uid") or not metadata.get("resourceVersion"):
        raise RunbookError("deployment identity metadata missing")
    containers = document["spec"]["template"]["spec"]["containers"]
    selected = [
        container for container in containers if container["name"] == item["container"]
    ]
    if len(selected) != 1 or (require_readiness and not selected[0].get("readinessProbe")):
        raise RunbookError("unique target container with readiness probe required")
    if document["spec"].get("paused"):
        raise RunbookError("paused deployment cannot converge")
    if document["spec"]["selector"].get("matchExpressions"):
        raise RunbookError("expression selectors are not supported")
    replica_sets = payroll.kubectl_json(
        runner, ["-n", target.namespace, "get", "replicasets", "-o", "json"]
    )
    owned = {
        entry["metadata"]["uid"]
        for entry in replica_sets["items"]
        if not entry["metadata"].get("deletionTimestamp")
        and any(
            owner.get("controller") is True
            and owner.get("kind") == "Deployment"
            and owner.get("uid") == metadata["uid"]
            for owner in entry["metadata"].get("ownerReferences", [])
        )
    }
    pods = payroll.kubectl_json(
        runner,
        [
            "-n",
            target.namespace,
            "get",
            "pods",
            "-l",
            payroll.selector(document),
            "-o",
            "json",
        ],
    )["items"]
    if len(pods) != desired:
        raise RunbookError("pod count does not match desired replicas")
    records = []
    seen = set()
    for pod in pods:
        info, status = pod["metadata"], pod["status"]
        uid = info.get("uid")
        controllers = [
            owner
            for owner in info.get("ownerReferences", [])
            if owner.get("controller") is True
        ]
        if (
            not uid
            or uid in seen
            or info.get("deletionTimestamp")
            or len(controllers) != 1
        ):
            raise RunbookError("invalid pod identity")
        seen.add(uid)
        owner = controllers[0]
        if owner.get("kind") != "ReplicaSet" or owner.get("uid") not in owned:
            raise RunbookError("pod does not belong to deployment")
        if status.get("phase") != "Running" or not any(
            condition.get("type") == "Ready" and condition.get("status") == "True"
            for condition in status.get("conditions", [])
        ):
            raise RunbookError("pod not ready")
        matching = [
            entry
            for entry in status.get("containerStatuses", [])
            if entry.get("name") == target.container
        ]
        if len(matching) != 1 or matching[0].get("ready") is not True:
            raise RunbookError("target container not ready")
        image = str(matching[0].get("imageID", "")).removeprefix("docker-pullable://")
        if not payroll.approved_image(target.target_repositories, image):
            raise RunbookError("current pod image is not an attested repository digest")
        records.append({"uid": uid, "replicaSetUid": owner["uid"], "imageID": image})
    return document, {
        "deploymentUid": metadata["uid"],
        "specSha256": sha256(document["spec"]),
        "podsSha256": sha256(sorted(records, key=lambda entry: entry["uid"])),
    }


def patch_image(runner, item: dict, document: dict, image: str, dry_run: bool) -> dict:
    expected = deepcopy(document["spec"])
    index = next(
        index
        for index, container in enumerate(expected["template"]["spec"]["containers"])
        if container["name"] == item["container"]
    )
    expected["template"]["spec"]["containers"][index]["image"] = image
    patch = [
        {"op": "test", "path": "/metadata/uid", "value": document["metadata"]["uid"]},
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": document["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": "/spec", "value": document["spec"]},
        {
            "op": "replace",
            "path": f"/spec/template/spec/containers/{index}/image",
            "value": image,
        },
    ]
    args = [
        "-n",
        item["namespace"],
        "patch",
        "deployment",
        item["deployment"],
        "--type=json",
        "-p",
        json.dumps(patch),
        "-o",
        "json",
    ]
    if dry_run:
        args.append("--dry-run=server")
    result = payroll.kubectl_json(runner, args)
    if (
        result.get("spec") != expected
        or result.get("metadata", {}).get("uid") != document["metadata"]["uid"]
    ):
        raise RunbookError("patch response changed unexpected deployment fields")
    return expected


def verify(runner, item: dict, image: str, uid: str, spec: dict) -> None:
    target = target_for(item)
    payroll.require(
        runner(
            [
                "-n",
                target.namespace,
                "rollout",
                "status",
                f"deployment/{target.deployment}",
                "--timeout=180s",
            ]
        ),
        "convergence rollout",
    )
    document, _ = snapshot(runner, item)
    if document["metadata"]["uid"] != uid or document["spec"] != spec:
        raise RunbookError("deployment changed during convergence")
    if not payroll.ready_pod_attests(runner, target, image):
        raise RunbookError("complete owned pod set does not attest selected digest")


def converge(parameters: dict, runbook_id: str, runner) -> dict:
    targets = validate(parameters, runbook_id)
    captured = []
    for item in targets:
        document, observed = snapshot(runner, item)
        if observed != item["expectedSnapshot"]:
            raise RunbookError("approved snapshot no longer matches")
        patch_image(runner, item, document, item["image"], True)
        patch_image(runner, item, document, item["recoveryImage"], True)
        captured.append((item, document))
    if not parameters.get("execute", False):
        return {"mode": "DRY_RUN", "targets": [item["deployment"] for item in targets]}
    attempted = []
    try:
        for item, original in captured:
            current, observed = snapshot(runner, item)
            if observed != item["expectedSnapshot"]:
                raise RunbookError("approved snapshot changed before mutation")
            desired = deepcopy(current["spec"])
            for container in desired["template"]["spec"]["containers"]:
                if container["name"] == item["container"]:
                    container["image"] = item["image"]
            attempted.append((item, original, desired))
            patch_image(runner, item, current, item["image"], False)
            verify(runner, item, item["image"], original["metadata"]["uid"], desired)
    except Exception as failure:
        errors = []
        for item, original, desired in reversed(attempted):
            try:
                current = payroll.deployment(runner, target_for(item))
                if current["metadata"]["uid"] != original["metadata"]["uid"] or current[
                    "spec"
                ] not in (original["spec"], desired):
                    raise RunbookError("recovery refused concurrent deployment change")
                if current["spec"] == original["spec"]:
                    continue
                restored = patch_image(
                    runner, item, current, item["recoveryImage"], False
                )
                verify(
                    runner,
                    item,
                    item["recoveryImage"],
                    original["metadata"]["uid"],
                    restored,
                )
            except Exception as recovery_error:
                errors.append(
                    f"{item['namespace']}/{item['deployment']}: {recovery_error}"
                )
        raise RunbookError(
            f"convergence failed: {failure}; recovery errors: {errors}"
        ) from failure
    return {"mode": "EXECUTE", "targets": [item["deployment"] for item in targets]}


def runner(args: list[str]) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    namespace_file = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if environment.get("KUBERNETES_SERVICE_HOST") or namespace_file.exists():
        if (
            not environment.get("KUBERNETES_SERVICE_HOST")
            or not namespace_file.exists()
            or namespace_file.read_text().strip() != "korenet-copilot"
        ):
            raise RunbookError("invalid executor in-cluster identity context")
        environment.pop("KUBECONFIG", None)
        connection = ["--kubeconfig=/dev/null"]
    else:
        connection = ["--context=akskoreneet"]
    try:
        result = subprocess.run(
            ["kubectl", *connection, *args],
            env=environment,
            capture_output=True,
            text=True,
            timeout=210 if "rollout" in args else 30,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        raise RunbookError(
            f"Kubernetes request transport failure: {type(error).__name__}"
        ) from None
    if result.returncode != 0:
        return subprocess.CompletedProcess(
            args,
            result.returncode,
            stdout="",
            stderr=f"Kubernetes request failed (exit {result.returncode})",
        )
    return result


def emit(runbook_id: str, correlation: str, status: str, reason: str, **extra) -> None:
    print(
        json.dumps(
            {
                "eventType": "deployment.split-brain.convergence",
                "source": "runbook-executor",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": runbook_id,
                "correlationId": correlation,
                "causationId": correlation,
                "severity": "HIGH" if status == "FAILED" else "LOW",
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            }
        ),
        flush=True,
    )


def main() -> int:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        if (
            not correlation
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
        ):
            raise RunbookError("correlation and exact confirmation required")
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        result = converge(parameters, runbook_id, runner)
        emit(
            runbook_id, correlation, "COMPLETED", "Image convergence verified", **result
        )
        return 0
    except Exception as error:
        emit(runbook_id, correlation, "FAILED", f"{type(error).__name__}: {error}")
        return 10


if __name__ == "__main__":
    sys.exit(main())
