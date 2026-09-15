"""Exact-target image and process-readiness rollout behind the runbook executor."""

import json
import os
from copy import deepcopy

import rb_split_brain_converge_001 as core

RUNBOOK_ID = "RB-KOREBRIDGE-IMAGE-READINESS-001"
TARGETS = {
    ("korenet-bridges", "bitcoin-bsc-bridge"),
    ("korenet-bridges", "ethereum-bsc-bridge"),
    ("korenet-bridges", "ethereum-polygon-bridge"),
    ("koresafe-wallets", "wise-ovex-vale-bridge"),
}
PROBE = {
    "httpGet": {"path": "/health/ready", "port": 8080, "scheme": "HTTP"},
    "initialDelaySeconds": 10,
    "periodSeconds": 10,
    "timeoutSeconds": 5,
    "successThreshold": 1,
    "failureThreshold": 3,
}


def validate(parameters):
    if not isinstance(parameters, dict) or parameters.get("executionIntentObject") != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "DEPLOY_KOREBRIDGE_IMAGE_AND_READINESS",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }:
        raise core.RunbookError("exact bridge deployment intent required")
    translated = deepcopy(parameters)
    translated["executionIntentObject"] = {
        "runbookId": core.FLEET_ID,
        "requestedAction": "CONVERGE_APPROVED_DEPLOYMENT_IMAGES",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }
    items = core.validate(translated, core.FLEET_ID)
    if len(items) != 1:
        raise core.RunbookError("exactly one bridge per invocation required")
    item = items[0]
    if (item["namespace"], item["deployment"]) not in TARGETS or item[
        "container"
    ] != "bridge":
        raise core.RunbookError("unauthorized bridge target")
    return item


def baseline(runner, item):
    document, observed = core.snapshot(runner, item, require_readiness=False)
    annotations = document["metadata"].get("annotations") or {}
    labels = document["metadata"].get("labels") or {}
    if annotations.get("argocd.argoproj.io/tracking-id") or labels.get(
        "argocd.argoproj.io/instance"
    ):
        raise core.RunbookError("Argo-managed bridge requires its owning release path")
    strategy = document["spec"].get("strategy", {})
    rolling = strategy.get("rollingUpdate", {})
    replicas = document["spec"]["replicas"]
    unavailable = rolling.get("maxUnavailable", "25%")
    if isinstance(unavailable, str) and unavailable.endswith("%"):
        unavailable = replicas * int(unavailable[:-1]) // 100
    surge = rolling.get("maxSurge", "25%")
    if isinstance(surge, str) and surge.endswith("%"):
        surge = (replicas * int(surge[:-1]) + 99) // 100
    if (
        strategy.get("type", "RollingUpdate") != "RollingUpdate"
        or unavailable != 0
        or not isinstance(surge, int)
        or surge < 1
    ):
        raise core.RunbookError("existing surge-first strategy required")
    return document, observed


def desired_spec(document, item, image):
    spec = deepcopy(document["spec"])
    container = next(
        entry
        for entry in spec["template"]["spec"]["containers"]
        if entry["name"] == item["container"]
    )
    container["image"] = image
    container["readinessProbe"] = deepcopy(PROBE)
    return spec


def patch(runner, item, document, image, dry_run):
    expected = desired_spec(document, item, image)
    containers = document["spec"]["template"]["spec"]["containers"]
    index = next(
        index for index, entry in enumerate(containers) if entry["name"] == "bridge"
    )
    operations = [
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
        {
            "op": "add",
            "path": f"/spec/template/spec/containers/{index}/readinessProbe",
            "value": PROBE,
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
        json.dumps(operations),
        "-o",
        "json",
    ]
    if dry_run:
        args.append("--dry-run=server")
    result = core.payroll.kubectl_json(runner, args)
    if (
        result.get("spec") != expected
        or result.get("metadata", {}).get("uid") != document["metadata"]["uid"]
    ):
        raise core.RunbookError("unexpected patch response")
    return expected


def deploy(parameters, runner):
    item = validate(parameters)
    original, observed = baseline(runner, item)
    if observed != item["expectedSnapshot"]:
        raise core.RunbookError("approved snapshot no longer matches")
    proposed = patch(runner, item, original, item["image"], True)
    patch(runner, item, original, item["recoveryImage"], True)
    if not parameters.get("execute", False):
        return {"mode": "DRY_RUN", "target": item["deployment"]}
    current, observed = baseline(runner, item)
    if observed != item["expectedSnapshot"]:
        raise core.RunbookError("snapshot changed before mutation")
    try:
        patch(runner, item, current, item["image"], False)
        core.verify(runner, item, item["image"], original["metadata"]["uid"], proposed)
    except Exception as failure:
        try:
            current = core.payroll.deployment(runner, core.target_for(item))
            if current["metadata"]["uid"] != original["metadata"]["uid"] or current[
                "spec"
            ] not in (original["spec"], proposed):
                raise core.RunbookError("recovery refused concurrent deployment change")
            if current["spec"] != original["spec"]:
                recovered = patch(runner, item, current, item["recoveryImage"], False)
                core.verify(
                    runner,
                    item,
                    item["recoveryImage"],
                    original["metadata"]["uid"],
                    recovered,
                )
        except Exception as recovery_error:
            raise core.RunbookError(
                f"bridge deployment failed; recovery failed: {type(recovery_error).__name__}"
            ) from failure
        raise core.RunbookError(
            "bridge deployment failed; original retained or reviewed recovery verified"
        ) from failure
    return {
        "mode": "EXECUTE",
        "target": item["deployment"],
        "readinessEvidence": "process HTTP only; no bridge transaction submitted",
    }


def main():
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        if (
            not correlation
            or os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise core.RunbookError("executor identity and exact confirmation required")
        result = deploy(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")), core.runner
        )
        core.emit(
            RUNBOOK_ID,
            correlation,
            "COMPLETED",
            "Bridge image/readiness step verified",
            **result,
        )
        return 0
    except Exception as error:
        core.emit(RUNBOOK_ID, correlation, "FAILED", f"{type(error).__name__}: {error}")
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
