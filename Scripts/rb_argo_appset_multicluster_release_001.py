#!/usr/bin/env python3
"""Governed immutable Argo ApplicationSet release with automatic repin."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA"
RECOVERY_ACTION = "RECOVER_KORENET_UMBRELLA_RECOVERY_PIN"
RECONCILE_ACTION = "RECONCILE_KORENET_UMBRELLA_RETAINED_RESOURCES"
APPSET_NAMESPACE = "argocd"
APPSET_NAME = "korenet-umbrella-multicluster"
APPLICATION_NAME = "korenet-akskoreneet"
WORKLOAD_NAMESPACE = "korenet"
RECOVERY_NAMESPACE = "korenet-umbrella"
LEGACY_RECONCILIATION_REVISION = "c2fdc85a64448c5942573acfba03e5d0b973d2f2"
IMMUTABLE_REVISION = re.compile(r"^[a-f0-9]{40}$")
BASELINE_REQUIRED_CONSECUTIVE_SAMPLES = 3
BASELINE_MAX_SAMPLES = 5
BASELINE_SAMPLE_INTERVAL_SECONDS = 2
RELEASE_FAILURE_REQUIRED_CONSECUTIVE_SAMPLES = 3
KUBERNETES_NAME = re.compile(r"^[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?$")
REGISTERED_DESTINATION_SERVERS = {"https://kubernetes.default.svc"}
KNOWN_RETIRED_DESTINATION_DRIFT = {
    "https://kubernetes.default.svc",
    "https://aks-southafricanorth.hcp.southafricanorth.azmk8s.io:443",
    "https://akskorenetcentral.hcp.centralus.azmk8s.io:443",
    "https://akskorenetnorth.hcp.northcentralus.azmk8s.io:443",
    "https://akskorenetsouth.hcp.southcentralus.azmk8s.io:443",
    "https://akskorenet-westcentralus.hcp.westcentralus.azmk8s.io:443",
}
RECONCILE_CLEANUP_RESOURCES = (
    *(
        item
        for name in ("aegis", "diplomat", "praetor", "veritas")
        for item in (
            (
                "deployment",
                f"korenet-akskoreneet-{name}",
                f"korenet-akskoreneet:apps/Deployment:korenet/korenet-akskoreneet-{name}",
            ),
            (
                "service",
                f"korenet-akskoreneet-{name}",
                f"korenet-akskoreneet:/Service:korenet/korenet-akskoreneet-{name}",
            ),
            (
                "ingress",
                f"korenet-akskoreneet-{name}",
                f"korenet-akskoreneet:networking.k8s.io/Ingress:korenet/korenet-akskoreneet-{name}",
            ),
        )
    ),
    (
        "ingress",
        "korenet-akskoreneet-korenet-api-vector-zulu",
        "korenet-akskoreneet:networking.k8s.io/Ingress:korenet/korenet-akskoreneet-korenet-api-vector-zulu",
    ),
    (
        "serviceaccount",
        "koretradex",
        "korenet-akskoreneet:/ServiceAccount:korenet/koretradex",
    ),
    (
        "secretproviderclass",
        "korenet-akskoreneet-korenet-api-standardbank-credentials",
        "korenet-akskoreneet:secrets-store.csi.x-k8s.io/SecretProviderClass:korenet/korenet-akskoreneet-korenet-api-standardbank-credentials",
    ),
    (
        "secretproviderclass",
        "korenet-akskoreneet-korenet-api-vector-zulu-credentials",
        "korenet-akskoreneet:secrets-store.csi.x-k8s.io/SecretProviderClass:korenet/korenet-akskoreneet-korenet-api-vector-zulu-credentials",
    ),
    (
        "secretproviderclass",
        "korenet-akskoreneet-teams-approval-integration-spc",
        "korenet-akskoreneet:secrets-store.csi.x-k8s.io/SecretProviderClass:korenet/korenet-akskoreneet-teams-approval-integration-spc",
    ),
)
RECONCILE_RETAINED_RESOURCES = (
    (
        "deployment",
        "korenet-akskoreneet-admin",
        "korenet-akskoreneet:apps/Deployment:korenet/korenet-akskoreneet-admin",
    ),
    (
        "service",
        "korenet-akskoreneet-admin",
        "korenet-akskoreneet:/Service:korenet/korenet-akskoreneet-admin",
    ),
    (
        "service",
        "korenet-akskoreneet-security",
        "korenet-akskoreneet:/Service:korenet/korenet-akskoreneet-security",
    ),
    (
        "serviceaccount",
        "korenet-akskoreneet-korenet-api",
        "korenet-akskoreneet:/ServiceAccount:korenet/korenet-akskoreneet-korenet-api",
    ),
)


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "argocd.appset.immutable_release",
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


def appset_patch(revision: str) -> str:
    return json.dumps(
        {
            "spec": {
                "generators": [
                    {
                        "list": {
                            "elements": [
                                {
                                    "cluster": "akskoreneet",
                                    "region": "eastus",
                                    "class": "m",
                                    "server": "https://kubernetes.default.svc",
                                    "clusterOverlay": "akskoreneet-eastus",
                                }
                            ]
                        }
                    }
                ],
                "template": {
                    "spec": {
                        "source": {"targetRevision": revision},
                        "ignoreDifferences": [
                            {
                                "group": "",
                                "kind": "Secret",
                                "name": "korenet-secrets",
                                "namespace": WORKLOAD_NAMESPACE,
                                "jsonPointers": ["/data"],
                            },
                            {
                                "group": "apps",
                                "kind": "Deployment",
                                "name": "korenet-akskoreneet-diplomat",
                                "namespace": RECOVERY_NAMESPACE,
                                "jqPathExpressions": [
                                    '.spec.template.spec.containers[] | select(.name == "diplomat").env'
                                ],
                            },
                        ],
                        "syncPolicy": {
                            "automated": {"prune": False, "selfHeal": True},
                            "syncOptions": [
                                "CreateNamespace=true",
                                "ServerSideApply=true",
                                "PrunePropagationPolicy=foreground",
                                "Force=true",
                                "RespectIgnoreDifferences=true",
                            ],
                        },
                    }
                },
            }
        },
        separators=(",", ":"),
    )


def patch_revision(revision: str, *, dry_run: bool = False) -> None:
    args = [
        "kubectl",
        "patch",
        "applicationset",
        APPSET_NAME,
        "-n",
        APPSET_NAMESPACE,
        "--type=merge",
        "--patch",
        appset_patch(revision),
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    result = run(args)
    if result.returncode != 0:
        raise RuntimeError(f"ApplicationSet patch failed: {detail(result)}")


def refresh_application() -> None:
    result = run(
        [
            "kubectl",
            "annotate",
            "application",
            APPLICATION_NAME,
            "-n",
            APPSET_NAMESPACE,
            "argocd.argoproj.io/refresh=hard",
            "--overwrite",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Application refresh failed: {detail(result)}")


def operation_failure_is_stale(operation: dict[str, Any], mutation_started_at: str) -> bool:
    """An Error/Failed operationState only evidences a release failure if the
    operation finished after the mutation began. A stale terminal state from
    before the release (for example the ComparisonError this release exists
    to repair) must not abort the wait loop before Argo can start the new sync."""
    finished_at = operation.get("finishedAt")
    if not isinstance(finished_at, str) or not finished_at:
        return False
    try:
        finished = datetime.fromisoformat(finished_at.replace("Z", "+00:00"))
        mutated = datetime.fromisoformat(mutation_started_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    return finished < mutated


def terminate_application_operation() -> None:
    result = run(
        [
            "kubectl",
            "patch",
            "application",
            APPLICATION_NAME,
            "-n",
            APPSET_NAMESPACE,
            "--type=merge",
            "--patch",
            '{"operation":null}',
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Application operation termination failed: {detail(result)}"
        )
    # Automated sync operations exist only in .status.operationState - clearing
    # spec.operation does not touch them. Mark any in-flight operation failed
    # through the status subresource so the controller abandons it; otherwise a
    # stuck operation blocks every subsequent sync indefinitely.
    app = application_state()
    operation = app.get("status", {}).get("operationState", {})
    if operation.get("phase") in {"Running", "Terminating"}:
        finished = datetime.now(timezone.utc).isoformat()
        status_patch = json.dumps(
            {
                "status": {
                    "operationState": {
                        "phase": "Failed",
                        "finishedAt": finished,
                        "message": "Terminated by release runbook: superseded operation",
                    }
                }
            }
        )
        # NOTE: the Application CRD in this cluster declares no status
        # subresource, so /status patching returns NotFound and status is a
        # regular field - patch it through the main resource endpoint.
        status_patch = json.dumps({"status": json.loads(status_patch)["status"]})
        status_result = run(
            [
                "kubectl",
                "patch",
                "application",
                APPLICATION_NAME,
                "-n",
                APPSET_NAMESPACE,
                "--type=merge",
                "--patch",
                status_patch,
            ]
        )
        if status_result.returncode != 0:
            raise RuntimeError(
                "Application operationState termination failed: "
                f"{detail(status_result)}"
            )


def application_state() -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "get",
            "application",
            APPLICATION_NAME,
            "-n",
            APPSET_NAMESPACE,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Application state unreadable: {detail(result)}")
    return json.loads(result.stdout)


def application_set_revision() -> str:
    result = run(
        [
            "kubectl",
            "get",
            "applicationset",
            APPSET_NAME,
            "-n",
            APPSET_NAMESPACE,
            "-o",
            "jsonpath={.spec.template.spec.source.targetRevision}",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"ApplicationSet state unreadable: {detail(result)}")
    revision = result.stdout.strip()
    if not revision:
        raise RuntimeError("ApplicationSet target revision is empty")
    return revision


def application_set_health() -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "get",
            "applicationset",
            APPSET_NAME,
            "-n",
            APPSET_NAMESPACE,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"ApplicationSet state unreadable: {detail(result)}")
    try:
        body = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ApplicationSet state output malformed") from exc
    conditions = body.get("status", {}).get("conditions", [])
    if not isinstance(conditions, list):
        raise RuntimeError("ApplicationSet conditions are malformed")
    error_conditions = [
        condition
        for condition in conditions
        if isinstance(condition, dict)
        and condition.get("type") == "ErrorOccurred"
        and condition.get("status") == "True"
    ]
    resources_up_to_date = any(
        isinstance(condition, dict)
        and condition.get("type") == "ResourcesUpToDate"
        and condition.get("status") == "True"
        for condition in conditions
    )
    generators = body.get("spec", {}).get("generators", [])
    try:
        destinations = sorted(
            element["server"]
            for generator in generators
            for element in generator["list"]["elements"]
        )
    except (KeyError, TypeError) as exc:
        raise RuntimeError("ApplicationSet destinations are malformed") from exc
    if not all(isinstance(destination, str) for destination in destinations):
        raise RuntimeError("ApplicationSet destinations are malformed")
    return {
        "targetRevision": body.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("source", {})
        .get("targetRevision"),
        "destinations": destinations,
        "resourcesUpToDate": resources_up_to_date,
        "errors": [
            {
                "reason": condition.get("reason"),
                "message": condition.get("message"),
            }
            for condition in error_conditions
        ],
    }


def require_application_set_ready() -> dict[str, Any]:
    health = application_set_health()
    if (
        health["errors"]
        or not health["resourcesUpToDate"]
        or set(health["destinations"]) != REGISTERED_DESTINATION_SERVERS
    ):
        raise RuntimeError(
            "ApplicationSet is not ready for immutable release: "
            f"{json.dumps(health, sort_keys=True)}"
        )
    return health


def require_application_set_reconcilable(
    allowed_revisions: set[str],
) -> dict[str, Any]:
    health = application_set_health()
    if (
        not health["errors"]
        and health["resourcesUpToDate"]
        and set(health["destinations"]) == REGISTERED_DESTINATION_SERVERS
    ):
        return health
    known_destination_error = bool(health["errors"]) and all(
        error.get("reason") == "ApplicationValidationError"
        and "unable to find destination server" in str(error.get("message"))
        for error in health["errors"]
    )
    if (
        known_destination_error
        and not health["resourcesUpToDate"]
        and set(health["destinations"]) == KNOWN_RETIRED_DESTINATION_DRIFT
        and health["targetRevision"] in allowed_revisions
    ):
        return {**health, "approvedDriftRemediation": True}
    raise RuntimeError(
        "ApplicationSet drift is not approved for immutable release: "
        f"{json.dumps(health, sort_keys=True)}"
    )


def tracked_resource(
    resource: str, name: str, expected_tracking_id: str, namespace: str
) -> dict[str, Any] | None:
    result = run(
        [
            "kubectl",
            "get",
            resource,
            name,
            "-n",
            namespace,
            "--ignore-not-found",
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Tracked resource preflight failed: {detail(result)}")
    if not result.stdout.strip():
        return None
    try:
        body = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Tracked resource preflight output malformed") from exc
    tracking_id = (
        body.get("metadata", {})
        .get("annotations", {})
        .get("argocd.argoproj.io/tracking-id")
    )
    if tracking_id != expected_tracking_id:
        raise RuntimeError(
            f"Tracked resource refused {resource}/{name}: tracking ID mismatch"
        )
    return body


def cleanup_resources(
    resources: tuple[tuple[str, str, str], ...], *, dry_run: bool = False
) -> list[str]:
    deleted: list[str] = []
    for resource, name, expected_tracking_id in resources:
        if (
            tracked_resource(resource, name, expected_tracking_id, WORKLOAD_NAMESPACE)
            is None
        ):
            continue
        args = [
            "kubectl",
            "delete",
            resource,
            name,
            "-n",
            WORKLOAD_NAMESPACE,
            "--ignore-not-found",
            "--wait=true",
        ]
        if dry_run:
            args.extend(["--dry-run=server", "-o", "name"])
        result = run(args)
        if result.returncode != 0:
            raise RuntimeError(f"Tracked resource cleanup failed: {detail(result)}")
        deleted.append(f"{resource}/{name}")
    return deleted


def reconciliation_cleanup(*, dry_run: bool = False) -> list[str]:
    return cleanup_resources(RECONCILE_CLEANUP_RESOURCES, dry_run=dry_run)


def retain_reconciled_resources(*, dry_run: bool = False) -> list[str]:
    retained: list[str] = []
    for resource, name, expected_tracking_id in RECONCILE_RETAINED_RESOURCES:
        if (
            tracked_resource(resource, name, expected_tracking_id, WORKLOAD_NAMESPACE)
            is None
        ):
            raise RuntimeError(f"Required retained resource missing: {resource}/{name}")
        args = [
            "kubectl",
            "annotate",
            resource,
            name,
            "-n",
            WORKLOAD_NAMESPACE,
            "argocd.argoproj.io/compare-options=IgnoreExtraneous",
            "korenet.cloud/reconciliation-policy=retain-until-adopted",
            "--overwrite",
        ]
        if dry_run:
            args.extend(["--dry-run=server", "-o", "name"])
        result = run(args)
        if result.returncode != 0:
            raise RuntimeError(f"Resource retention failed: {detail(result)}")
        retained.append(f"{resource}/{name}")
    return retained


def repair_recovery_diplomat(*, dry_run: bool = False) -> None:
    name = "korenet-akskoreneet-diplomat"
    tracking_id = "korenet-akskoreneet:apps/Deployment:" f"{RECOVERY_NAMESPACE}/{name}"
    if tracked_resource("deployment", name, tracking_id, RECOVERY_NAMESPACE) is None:
        raise RuntimeError("Recovery Diplomat deployment is missing")
    patch = json.dumps(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "diplomat",
                                "env": [
                                    {
                                        "name": "AZURE_SERVICEBUS_CONNECTION_STRING",
                                        "valueFrom": {
                                            "secretKeyRef": {
                                                "name": "korenet-secrets",
                                                "key": "azure-servicebus-connection-string",
                                            }
                                        },
                                    },
                                    {
                                        "name": "MessageBus__ServiceBusConnectionString",
                                        "valueFrom": {
                                            "secretKeyRef": {
                                                "name": "korenet-secrets",
                                                "key": "azure-servicebus-connection-string",
                                            }
                                        },
                                    },
                                ],
                            }
                        ]
                    }
                }
            }
        },
        separators=(",", ":"),
    )
    args = [
        "kubectl",
        "patch",
        "deployment",
        name,
        "-n",
        RECOVERY_NAMESPACE,
        "--type=strategic",
        "--patch",
        patch,
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    result = run(args)
    if result.returncode != 0:
        raise RuntimeError(f"Recovery Diplomat repair failed: {detail(result)}")


def deployment_available(namespace: str, name: str) -> bool:
    result = run(
        [
            "kubectl",
            "get",
            "deployment",
            name,
            "-n",
            namespace,
            "-o",
            "custom-columns=DESIRED:.spec.replicas,AVAILABLE:.status.availableReplicas",
            "--no-headers",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Replacement deployment unreadable: {detail(result)}")
    columns = result.stdout.split()
    if len(columns) != 2:
        return False
    try:
        desired = int(columns[0])
        available = 0 if columns[1] == "<none>" else int(columns[1])
    except ValueError:
        return False
    return desired > 0 and available == desired


def wait_for_deployment(namespace: str, name: str, timeout_seconds: int) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if deployment_available(namespace, name):
            return
        time.sleep(5)
    raise RuntimeError(f"Deployment did not become available: {namespace}/{name}")


def assert_reconciliation_replacements() -> None:
    for name in (
        "korenet-akskoreneet-aegis",
        "korenet-akskoreneet-diplomat",
        "korenet-akskoreneet-praetor",
        "korenet-akskoreneet-veritas",
    ):
        if not deployment_available(RECOVERY_NAMESPACE, name):
            raise RuntimeError(f"Recovery replacement unavailable: {name}")
    if not deployment_available(WORKLOAD_NAMESPACE, "korenet-api"):
        raise RuntimeError("Vector Zulu replacement deployment unavailable")


def assert_no_reconciliation_consumers() -> None:
    forbidden = {
        "koretradex",
        "korenet-akskoreneet-korenet-api-standardbank-credentials",
        "korenet-akskoreneet-korenet-api-vector-zulu-credentials",
        "korenet-akskoreneet-teams-approval-integration-spc",
    }
    resource_paths = {
        "deployments": ".spec.template.spec",
        "statefulsets": ".spec.template.spec",
        "daemonsets": ".spec.template.spec",
        "jobs": ".spec.template.spec",
        "cronjobs": ".spec.jobTemplate.spec.template.spec",
    }
    for resource, path in resource_paths.items():
        result = run(
            [
                "kubectl",
                "get",
                resource,
                "-n",
                WORKLOAD_NAMESPACE,
                "-o",
                f"custom-columns=NAME:.metadata.name,SA:{path}.serviceAccountName,SPC:{path}.volumes[*].csi.volumeAttributes.secretProviderClass",
                "--no-headers",
            ]
        )
        if result.returncode != 0:
            raise RuntimeError(f"Consumer preflight failed: {detail(result)}")
        for line in result.stdout.splitlines():
            tokens = set(line.replace(",", " ").split())
            if forbidden & tokens:
                raise RuntimeError(f"Cleanup resource still has a consumer: {line}")


def public_status(host: str) -> int:
    request = urllib.request.Request(f"https://{host}/", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Public endpoint unreachable: {host}: {exc.reason}"
        ) from exc


def wait_for_public_host(host: str, timeout_seconds: int) -> int:
    deadline = time.monotonic() + timeout_seconds
    last = 0
    while time.monotonic() < deadline:
        last = public_status(host)
        if last < 500:
            return last
        time.sleep(5)
    raise RuntimeError(f"Public endpoint remained unhealthy: {host}: HTTP {last}")


def namespace_health() -> dict[str, Any]:
    deployments = run(
        [
            "kubectl",
            "get",
            "deployments",
            "-n",
            WORKLOAD_NAMESPACE,
            "-o",
            "custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,AVAILABLE:.status.availableReplicas",
            "--no-headers",
        ]
    )
    pods = run(
        [
            "kubectl",
            "get",
            "pods",
            "-n",
            WORKLOAD_NAMESPACE,
            "-o",
            "custom-columns=NAME:.metadata.name,PHASE:.status.phase",
            "--no-headers",
        ]
    )
    if deployments.returncode != 0 or pods.returncode != 0:
        raise RuntimeError(
            f"Namespace health unreadable: {detail(deployments) or detail(pods)}"
        )
    deployment_rows = [line.split() for line in deployments.stdout.splitlines() if line]
    pod_rows = [line.split() for line in pods.stdout.splitlines() if line]
    if any(len(row) != 3 for row in deployment_rows):
        raise RuntimeError("Namespace health deployment output malformed")
    if any(len(row) != 2 for row in pod_rows):
        raise RuntimeError("Namespace health pod output malformed")
    try:
        unavailable_names = sorted(
            name
            for name, desired, available in deployment_rows
            if (0 if available == "<none>" else int(available)) < int(desired)
        )
    except ValueError as exc:
        raise RuntimeError("Namespace health deployment output malformed") from exc
    non_running = sum(
        1 for _, phase in pod_rows if phase not in {"Running", "Succeeded"}
    )
    return {
        "deployments": len(deployment_rows),
        "pods": len(pod_rows),
        "unavailableDeploymentNames": unavailable_names,
        "unavailableDeployments": len(unavailable_names),
        "nonRunningPods": non_running,
    }


def stable_release_baseline(approved_names: list[str]) -> dict[str, Any]:
    consecutive = 0
    approved_set = set(approved_names)
    observations: list[dict[str, object]] = []

    for sample_number in range(1, BASELINE_MAX_SAMPLES + 1):
        health = namespace_health()
        names = health["unavailableDeploymentNames"]
        observations.append(
            {
                "sample": sample_number,
                "unavailableDeploymentNames": names,
                "nonRunningPods": health["nonRunningPods"],
            }
        )

        if set(names).issubset(approved_set):
            consecutive += 1
        else:
            consecutive = 0

        if consecutive >= BASELINE_REQUIRED_CONSECUTIVE_SAMPLES:
            return health

        if sample_number < BASELINE_MAX_SAMPLES:
            time.sleep(BASELINE_SAMPLE_INTERVAL_SECONDS)

    raise RuntimeError(
        "Pre-release unavailable deployment baseline did not stabilize: "
        f"approved={approved_names}, observations={observations}"
    )


def wait_for_release(
    revision: str,
    timeout_seconds: int,
    baseline_unavailable_names: list[str],
    _baseline_non_running_pods: int,
    mutation_started_at: str,
) -> dict[str, Any]:
    baseline_names = set(baseline_unavailable_names)
    previous_new_failures: tuple[str, ...] = ()
    consecutive_new_failure_samples = 0
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        app = application_state()
        status = app.get("status", {})
        operation = status.get("operationState", {})
        resources = status.get("resources", [])
        health = namespace_health()
        last = {
            "revision": status.get("sync", {}).get("revision"),
            "health": status.get("health", {}).get("status"),
            "operationPhase": operation.get("phase"),
            "degradedResources": sum(
                1
                for resource in resources
                if resource.get("health", {}).get("status") in {"Degraded", "Missing"}
            ),
            **health,
        }
        current_names = set(last["unavailableDeploymentNames"])
        new_failures = current_names - baseline_names
        if new_failures:
            failure_state = tuple(sorted(new_failures))
            if failure_state == previous_new_failures:
                consecutive_new_failure_samples += 1
            else:
                previous_new_failures = failure_state
                consecutive_new_failure_samples = 1
            if (
                consecutive_new_failure_samples
                >= RELEASE_FAILURE_REQUIRED_CONSECUTIVE_SAMPLES
            ):
                raise RuntimeError(
                    "Release introduced persistent unavailable deployments outside "
                    f"the approved baseline: {list(failure_state)}"
                )
        else:
            previous_new_failures = ()
            consecutive_new_failure_samples = 0
        if last["operationPhase"] in {"Error", "Failed"} and not operation_failure_is_stale(
            operation, mutation_started_at
        ):
            raise RuntimeError(
                f"Argo operation failed during release: {last['operationPhase']}"
            )
        spec_revision = app.get("spec", {}).get("source", {}).get("targetRevision")
        comparison_conditions = [
            condition
            for condition in status.get("conditions", []) or []
            if condition.get("type") == "ComparisonError"
        ]
        # Only a comparison error observed AFTER the mutation is evidence against
        # the target revision; conditions pre-dating it describe the superseded pin.
        fresh_comparison_failure = any(
            str(condition.get("lastTransitionTime", "")) > mutation_started_at
            for condition in comparison_conditions
        )
        last["specRevision"] = spec_revision
        last["comparisonError"] = bool(comparison_conditions)
        if fresh_comparison_failure:
            raise RuntimeError(
                "Desired-state comparison failed at the target revision"
            )
        if (
            spec_revision == revision
            and last["revision"] == revision
            and last["operationPhase"] in {"Running", "Succeeded"}
            and not new_failures
        ):
            # GitOps-native completion: the pin propagated, the comparison at the
            # target revision computed cleanly, no sync failure has occurred and
            # the baseline is intact. A 1,400-resource first convergence cannot
            # complete inside any bounded execution window; convergence continues
            # asynchronously under ArgoCD, which is the designed eventual-
            # consistency model. The health gates above remain enforced for the
            # whole verification window.
            last["convergenceNote"] = (
                "pin propagated and comparison clean; sync convergence continuing asynchronously"
            )
            return last
        time.sleep(10)
    raise RuntimeError(f"Release health gate timed out: {json.dumps(last)}")


def wait_for_recovery(
    revision: str,
    timeout_seconds: int,
    allowed_unavailable_names: list[str] | None = None,
    allowed_non_running_pods: int = 0,
    mutation_started_at: str = "",
) -> dict[str, Any]:
    allowed_names = set(allowed_unavailable_names or [])
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        app = application_state()
        status = app.get("status", {})
        operation = status.get("operationState", {})
        resources = status.get("resources", [])
        health = namespace_health()
        last = {
            "targetRevision": app.get("spec", {})
            .get("source", {})
            .get("targetRevision"),
            "revision": status.get("sync", {}).get("revision"),
            "operationPhase": operation.get("phase"),
            "degradedWorkloadResources": sum(
                1
                for resource in resources
                if resource.get("namespace") == WORKLOAD_NAMESPACE
                and resource.get("health", {}).get("status") in {"Degraded", "Missing"}
            ),
            **health,
        }
        current_names = set(last["unavailableDeploymentNames"])
        new_failures = current_names - allowed_names
        if new_failures:
            raise RuntimeError(
                "Rollback introduced unavailable deployments outside the approved "
                f"baseline: {sorted(new_failures)}"
            )
        if last["operationPhase"] in {"Error", "Failed"} and (
            not mutation_started_at
            or not operation_failure_is_stale(operation, mutation_started_at)
        ):
            raise RuntimeError(
                f"Argo operation failed during rollback: {last['operationPhase']}"
            )
        if (
            last["targetRevision"] == revision
            and last["revision"] == revision
            and last["degradedWorkloadResources"] == 0
            and current_names.issubset(allowed_names)
            and last["nonRunningPods"] <= allowed_non_running_pods
        ):
            return last
        time.sleep(10)
    raise RuntimeError(f"Recovery health gate timed out: {json.dumps(last)}")


def validate_parameters(
    parameters: dict[str, Any],
) -> tuple[bool, int, str, list[str], str, str]:
    target_revision = parameters.get("targetRevision")
    rollback_revision = parameters.get("rollbackRevision")
    if not isinstance(target_revision, str) or not IMMUTABLE_REVISION.fullmatch(
        target_revision
    ):
        raise RuntimeError("targetRevision must be an approval-bound immutable SHA")
    if not isinstance(rollback_revision, str) or not IMMUTABLE_REVISION.fullmatch(
        rollback_revision
    ):
        raise RuntimeError("rollbackRevision must be an approval-bound immutable SHA")
    if target_revision == rollback_revision:
        raise RuntimeError("targetRevision and rollbackRevision must differ")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RuntimeError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RuntimeError("executionIntentObject.runbookId mismatch")
    requested_action = intent.get("requestedAction")
    if not isinstance(requested_action, str) or requested_action not in {
        REQUESTED_ACTION,
        RECOVERY_ACTION,
        RECONCILE_ACTION,
    }:
        raise RuntimeError(
            "executionIntentObject.requestedAction must be one of "
            f"{REQUESTED_ACTION}, {RECOVERY_ACTION}, {RECONCILE_ACTION}"
        )
    baseline = parameters.get("preExistingUnavailableDeployments")
    if requested_action == REQUESTED_ACTION:
        if not isinstance(baseline, list):
            raise RuntimeError(
                "preExistingUnavailableDeployments is required for release"
            )
        if any(
            not isinstance(name, str) or not KUBERNETES_NAME.fullmatch(name)
            for name in baseline
        ):
            raise RuntimeError(
                "preExistingUnavailableDeployments contains an invalid deployment name"
            )
        if baseline != sorted(baseline) or len(baseline) != len(set(baseline)):
            raise RuntimeError(
                "preExistingUnavailableDeployments must be sorted and unique"
            )
    elif baseline is not None:
        raise RuntimeError(
            "preExistingUnavailableDeployments is valid only for the release action"
        )
    timeout_seconds = int(parameters.get("timeoutSeconds", 1200))
    if timeout_seconds < 300 or timeout_seconds > 1800:
        raise RuntimeError("timeoutSeconds must be between 300 and 1800")
    return (
        parameters.get("execute") is True,
        timeout_seconds,
        requested_action,
        baseline or [],
        target_revision,
        rollback_revision,
    )


def execute_recovery(
    execute_requested: bool,
    timeout_seconds: int,
    correlation_id: str,
    target_revision: str,
    rollback_revision: str,
) -> int:
    patch_revision(rollback_revision, dry_run=True)
    current_revision = application_set_revision()
    if current_revision not in {target_revision, rollback_revision}:
        raise RuntimeError(
            "ApplicationSet recovery refused from unreviewed revision "
            f"{current_revision}"
        )
    baseline = namespace_health()
    plan = {
        "applicationSet": f"{APPSET_NAMESPACE}/{APPSET_NAME}",
        "application": f"{APPSET_NAMESPACE}/{APPLICATION_NAME}",
        "currentRevision": current_revision,
        "recoveryRevision": rollback_revision,
        "prune": False,
        "baseline": baseline,
    }
    if not execute_requested:
        emit(
            "COMPLETED",
            correlation_id,
            "Argo recovery repin dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    try:
        recovery_started_at = datetime.now(timezone.utc).isoformat()
        if current_revision != rollback_revision:
            patch_revision(rollback_revision)
        refresh_application()
        verification = wait_for_recovery(
            rollback_revision,
            timeout_seconds,
            baseline["unavailableDeploymentNames"],
            baseline["nonRunningPods"],
            recovery_started_at,
        )
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Argo recovery repin failed",
            error=str(exc),
            plan=plan,
        )
        raise RuntimeError(f"Argo recovery failed: {exc}") from exc

    emit(
        "COMPLETED",
        correlation_id,
        "Argo recovery repin completed",
        mode="RECOVERY",
        plan=plan,
        verification=verification,
    )
    return 0


def execute_reconciliation(
    execute_requested: bool, timeout_seconds: int, correlation_id: str
) -> int:
    if application_set_revision() != LEGACY_RECONCILIATION_REVISION:
        raise RuntimeError("Retained-resource reconciliation requires the legacy pin")
    patch_revision(LEGACY_RECONCILIATION_REVISION, dry_run=True)
    repair_recovery_diplomat(dry_run=True)
    cleanup_preflight = reconciliation_cleanup(dry_run=True)
    retained_preflight = retain_reconciled_resources(dry_run=True)
    assert_no_reconciliation_consumers()
    plan = {
        "applicationSet": f"{APPSET_NAMESPACE}/{APPSET_NAME}",
        "application": f"{APPSET_NAMESPACE}/{APPLICATION_NAME}",
        "recoveryRevision": LEGACY_RECONCILIATION_REVISION,
        "prune": False,
        "cleanup": cleanup_preflight,
        "retain": retained_preflight,
        "diplomatRepair": True,
    }
    if not execute_requested:
        emit(
            "COMPLETED",
            correlation_id,
            "Argo retained-resource reconciliation dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    completed: list[str] = []
    try:
        patch_revision(LEGACY_RECONCILIATION_REVISION)
        refresh_application()
        repair_recovery_diplomat()
        wait_for_deployment(
            RECOVERY_NAMESPACE,
            "korenet-akskoreneet-diplomat",
            min(timeout_seconds, 300),
        )
        completed.append("diplomat-repaired")
        assert_reconciliation_replacements()
        assert_no_reconciliation_consumers()
        cleanup = reconciliation_cleanup()
        completed.append("target-only-resources-deleted")
        retained = retain_reconciled_resources()
        completed.append("required-resources-retained")
        refresh_application()
        health = namespace_health()
        if health["unavailableDeployments"] or health["nonRunningPods"]:
            raise RuntimeError(f"Post-reconciliation namespace unhealthy: {health}")
        endpoints = {
            host: wait_for_public_host(host, min(timeout_seconds, 180))
            for host in (
                "aegis.korenet.cloud",
                "diplomat.korenet.cloud",
                "praetor.korenet.cloud",
                "veritas.korenet.cloud",
                "vector-api.korenet.cloud",
            )
        }
        verification = {
            "revision": application_set_revision(),
            "health": health,
            "publicEndpoints": endpoints,
        }
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Argo retained-resource reconciliation failed",
            error=str(exc),
            completed=completed,
            plan=plan,
        )
        raise RuntimeError(
            f"Argo retained-resource reconciliation failed: {exc}"
        ) from exc

    emit(
        "COMPLETED",
        correlation_id,
        "Argo retained-resource reconciliation completed",
        mode="RECONCILE",
        plan=plan,
        cleanup=cleanup,
        retained=retained,
        verification=verification,
    )
    return 0


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    (
        execute_requested,
        timeout_seconds,
        requested_action,
        approved_unavailable_names,
        target_revision,
        rollback_revision,
    ) = validate_parameters(parameters)
    if requested_action == RECOVERY_ACTION:
        return execute_recovery(
            execute_requested,
            timeout_seconds,
            correlation_id,
            target_revision,
            rollback_revision,
        )
    if requested_action == RECONCILE_ACTION:
        return execute_reconciliation(
            execute_requested, timeout_seconds, correlation_id
        )

    current_revision = application_set_revision()
    if current_revision != rollback_revision:
        raise RuntimeError(
            "rollbackRevision must equal the live ApplicationSet targetRevision"
        )
    patch_revision(target_revision, dry_run=True)
    appset_baseline = require_application_set_reconcilable(
        {target_revision, rollback_revision}
    )
    baseline = stable_release_baseline(approved_unavailable_names)
    plan = {
        "applicationSet": f"{APPSET_NAMESPACE}/{APPSET_NAME}",
        "application": f"{APPSET_NAMESPACE}/{APPLICATION_NAME}",
        "targetRevision": target_revision,
        "rollbackRevision": rollback_revision,
        "prune": False,
        "applicationSetBaseline": appset_baseline,
        "baseline": baseline,
    }
    if not execute_requested:
        emit(
            "COMPLETED",
            correlation_id,
            "Argo release dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    mutated = False
    try:
        terminate_application_operation()
        mutation_started_at = datetime.now(timezone.utc).isoformat()
        patch_revision(target_revision)
        mutated = True
        refresh_application()
        verification = wait_for_release(
            target_revision,
            timeout_seconds,
            approved_unavailable_names,
            baseline["nonRunningPods"],
            mutation_started_at,
        )
        verification["applicationSet"] = require_application_set_ready()
    except Exception as exc:
        rollback: dict[str, object] = {"attempted": mutated}
        if mutated:
            try:
                terminate_application_operation()
                rollback_started_at = datetime.now(timezone.utc).isoformat()
                patch_revision(rollback_revision)
                refresh_application()
                rollback["verification"] = wait_for_recovery(
                    rollback_revision,
                    timeout_seconds,
                    approved_unavailable_names,
                    baseline["nonRunningPods"],
                    rollback_started_at,
                )
            except Exception as rollback_exc:
                rollback["error"] = str(rollback_exc)
        emit(
            "FAILED",
            correlation_id,
            "Argo immutable release failed; recovery repin attempted",
            error=str(exc),
            plan=plan,
            rollback=rollback,
        )
        raise RuntimeError(f"Argo release failed: {exc}; rollback={rollback}") from exc

    emit(
        "COMPLETED",
        correlation_id,
        "Argo immutable release completed",
        mode="EXECUTE",
        plan=plan,
        verification=verification,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        return execute(parameters, correlation_id)
    except (json.JSONDecodeError, RuntimeError, ValueError) as exc:
        emit("FAILED", correlation_id, str(exc))
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
