"""Fixed-target Investec diagnostic rollout; approved executor invocation only."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from rb_gadget_portal_rollout_001 import (
    RunbookError,
    command,
    fingerprint,
    patch_resource,
    ready,
    unmanaged,
)

RUNBOOK_ID = "RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001"
ENABLE_FLAG = "RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT"
NAMESPACE = "default"
DEPLOYMENT = CONTAINER = SERVICE_ACCOUNT = "investec-pb"
DEPLOYMENT_UID = "ce4cacb0-7567-4e3f-9eaa-db8816d456c6"
CANDIDATE_IMAGE = (
    "korenetsacr.azurecr.io/investec-pb@sha256:"
    "2d27d5f3cd23c5ddd11733f7df556c6b8860f0d33d49c54927185a536369a02b"
)
PARENT_IMAGE = (
    "korenetsacr.azurecr.io/investec-pb:77.7.7@sha256:"
    "0fd908631db033c04ac05912f7bee01d03ba7132c6bc6f5d74f73d660517dd87"
)
EVIDENCE = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "releases"
    / "investec-pb-diagnostic.v1.json"
)
ORIGIN = "http://investec-pb.default.svc.cluster.local"
INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "ROLLOUT_INVESTEC_PB_DIAGNOSTICS_AND_READ_PROBE",
    "movesMoney": False,
    "financialExecution": False,
    "setsCustomerVisible": False,
}
PROVIDER_CODES = frozenset(
    {
        "invalid_client",
        "unauthorized_client",
        "access_denied",
        "invalid_request",
        "invalid_scope",
        "unsupported_grant_type",
        "invalid_grant",
        "invalid_api_key",
        "temporarily_unavailable",
        "server_error",
    }
)


def validate(parameters: dict) -> None:
    required = {
        "image",
        "expectedCurrentImage",
        "expectedDeploymentUid",
        "expectedGeneration",
        "expectedSpecSha256",
        "verificationReceiptSha256",
        "executionIntentObject",
    }
    if (
        not isinstance(parameters, dict)
        or not required <= parameters.keys()
        or parameters.keys() - (required | {"execute"})
    ):
        raise RunbookError("Exact fixed-target diagnostics parameter contract required")
    if (
        parameters["image"] != CANDIDATE_IMAGE
        or parameters["expectedCurrentImage"] != PARENT_IMAGE
        or parameters["expectedDeploymentUid"] != DEPLOYMENT_UID
    ):
        raise RunbookError(
            "Only the reviewed Investec target and image pair are allowed"
        )
    if (
        type(parameters["expectedGeneration"]) is not int
        or parameters["expectedGeneration"] < 1
    ):
        raise RunbookError("Positive expected generation required")
    for key in ("expectedSpecSha256", "verificationReceiptSha256"):
        if not isinstance(parameters[key], str) or not re.fullmatch(
            r"[a-f0-9]{64}", parameters[key]
        ):
            raise RunbookError("Full baseline and verification hashes required")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be boolean")
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or set(intent) != set(INTENT)
        or any(
            type(intent[key]) is not type(value) or intent[key] != value
            for key, value in INTENT.items()
        )
    ):
        raise RunbookError("Exact diagnostic-only execution intent required")
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    if (
        fingerprint(evidence) != parameters["verificationReceiptSha256"]
        or evidence.get("image") != CANDIDATE_IMAGE
        or evidence.get("rollbackImage") != PARENT_IMAGE
        or evidence.get("target")
        != {
            "namespace": NAMESPACE,
            "deployment": DEPLOYMENT,
            "container": CONTAINER,
            "uid": DEPLOYMENT_UID,
        }
        or evidence.get("imageSmokeTest") != "PASS"
        or evidence.get("bankCalls") != "MOCK_ONLY"
        or evidence.get("financialExecution") is not False
    ):
        raise RunbookError("Packaged diagnostic image verification evidence mismatch")


def deployment() -> dict:
    value = json.loads(
        command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json")
    )
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("metadata"), dict)
        or not isinstance(value.get("spec"), dict)
    ):
        raise RunbookError("Invalid Investec deployment document")
    metadata = value.get("metadata", {})
    if (
        metadata.get("uid") != DEPLOYMENT_UID
        or metadata.get("name") != DEPLOYMENT
        or metadata.get("namespace") != NAMESPACE
        or not metadata.get("resourceVersion")
        or type(metadata.get("generation")) is not int
    ):
        raise RunbookError("Fixed Investec deployment identity changed")
    unmanaged(value)
    spec = value["spec"]
    template = spec.get("template")
    pod = template.get("spec") if isinstance(template, dict) else None
    containers = pod.get("containers") if isinstance(pod, dict) else None
    if (
        spec.get("replicas") != 2
        or spec.get("paused", False)
        or not isinstance(pod, dict)
        or pod.get("serviceAccountName") != SERVICE_ACCOUNT
        or not isinstance(containers, list)
        or len(containers) != 1
        or not isinstance(containers[0], dict)
        or containers[0].get("name") != CONTAINER
    ):
        raise RunbookError("Investec layout, identity or replica baseline changed")
    return value


def image_spec(spec: dict, image: str) -> dict:
    result = copy.deepcopy(spec)
    result["template"]["spec"]["containers"][0]["image"] = image
    return result


def verify_owned_pods(value: dict, image: str) -> None:
    selector = value["spec"]["selector"]
    labels = selector.get("matchLabels", {})
    if not labels or selector.get("matchExpressions"):
        raise RunbookError("Exact label selector required for ownership verification")
    query = ",".join(f"{key}={item}" for key, item in sorted(labels.items()))
    resources = json.loads(
        command(
            "get",
            "replicasets,pods",
            "-n",
            NAMESPACE,
            "-l",
            query,
            "-o",
            "json",
        )
    )["items"]
    sets = {
        item["metadata"]["uid"]
        for item in resources
        if item["kind"] == "ReplicaSet"
        and any(
            owner.get("uid") == DEPLOYMENT_UID and owner.get("controller") is True
            for owner in item["metadata"].get("ownerReferences", [])
        )
    }
    pods = [
        item
        for item in resources
        if item["kind"] == "Pod"
        and any(
            owner.get("uid") in sets and owner.get("controller") is True
            for owner in item["metadata"].get("ownerReferences", [])
        )
    ]
    if len(pods) != 2:
        raise RunbookError("Exactly two deployment-owned pods required")
    for pod in pods:
        containers = pod["spec"].get("containers", [])
        status = pod.get("status", {})
        observed = status.get("containerStatuses", [])
        if (
            pod["metadata"].get("deletionTimestamp")
            or pod["spec"].get("serviceAccountName") != SERVICE_ACCOUNT
            or len(containers) != 1
            or containers[0].get("name") != CONTAINER
            or containers[0].get("image") != image
            or status.get("phase") != "Running"
            or not any(
                c.get("type") == "Ready" and c.get("status") == "True"
                for c in status.get("conditions", [])
            )
            or len(observed) != 1
            or observed[0].get("name") != CONTAINER
            or observed[0].get("ready") is not True
            or not observed[0].get("imageID", "").endswith("@" + image.split("@", 1)[1])
        ):
            raise RunbookError(
                "Owned pod identity, readiness or runtime digest mismatch"
            )


def verify_rollout(spec: dict, generation: int, image: str) -> None:
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=300s",
    )
    current = deployment()
    if current["spec"] != spec or current["metadata"]["generation"] != generation:
        raise RunbookError("Concurrent deployment spec or generation change")
    ready(current)
    verify_owned_pods(current, image)
    final = deployment()
    if final["spec"] != spec or final["metadata"]["generation"] != generation:
        raise RunbookError("Deployment changed during pod verification")
    ready(final)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def read_json(path: str, correlation_id: str) -> tuple[int, dict]:
    request = urllib.request.Request(
        ORIGIN + path,
        method="GET",
        headers={"Accept": "application/json", "X-Correlation-ID": correlation_id},
    )
    try:
        response = urllib.request.build_opener(NoRedirect()).open(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.status if response.status is not None else response.code
        payload = response.read(65537)
    if len(payload) > 65536:
        raise RunbookError("Investec probe response exceeded the bounded JSON limit")
    try:
        body = json.loads(payload)
    except ValueError:
        raise RunbookError(
            "Investec probe did not return valid JSON; raw body withheld"
        ) from None
    if not isinstance(body, dict):
        raise RunbookError("Investec probe JSON object required")
    return status, body


def probe(correlation_id: str) -> dict:
    status, health = read_json("/health", correlation_id)
    if (
        status != 200
        or health.get("service") != "investec-pb"
        or health.get("status") != "ok"
    ):
        raise RunbookError("Investec service liveness failed")
    status, readiness = read_json("/readyz", correlation_id)
    if (
        status != 200
        or readiness.get("credentialsPresent") is not True
        or readiness.get("bankAccessChecked") is not False
    ):
        raise RunbookError("Investec diagnostic readiness contract failed")
    status, body = read_json("/api/v1/accounts", correlation_id)
    detail = body.get("detail")
    observed_correlation = body.get("correlationId")
    if observed_correlation is None and isinstance(detail, dict):
        observed_correlation = detail.get("correlationId")
    if observed_correlation != correlation_id:
        raise RunbookError("Investec probe correlation mismatch")
    if status == 200:
        data = body.get("data")
        data = data.get("data") if isinstance(data, dict) else None
        accounts = data.get("accounts") if isinstance(data, dict) else None
        if not isinstance(accounts, list) or any(
            not isinstance(item, dict)
            or not isinstance(item.get("accountId"), str)
            or not item["accountId"].strip()
            for item in accounts
        ):
            raise RunbookError(
                "Investec account read did not return a bank account collection"
            )
        return {
            "bankAccessValidated": True,
            "accountCount": len(accounts),
            "httpStatus": status,
        }
    diagnostics = detail.get("diagnostics") if isinstance(detail, dict) else None
    if (
        status not in (502, 503)
        or not isinstance(diagnostics, dict)
        or diagnostics.get("stage") not in ("oauth-token", "read-resource")
        or diagnostics.get("providerResponseFormat")
        not in ("json", "non-json", "invalid-json")
    ):
        raise RunbookError("Investec rejection did not include the diagnostic contract")
    code = diagnostics.get("providerCode")
    reference = diagnostics.get("providerRequestId")
    if code is not None and (not isinstance(code, str) or code not in PROVIDER_CODES):
        raise RunbookError("Unrecognized provider code withheld")
    if reference is not None:
        if not isinstance(reference, str):
            raise RunbookError("Invalid provider request reference withheld")
        uuid.UUID(reference)
    return {
        "bankAccessValidated": False,
        "httpStatus": status,
        "stage": diagnostics["stage"],
        "providerCode": code,
        "providerRequestId": reference,
        "providerResponseFormat": diagnostics["providerResponseFormat"],
    }


def rollout(parameters: dict, correlation_id: str) -> dict:
    validate(parameters)
    original = deployment()
    ready(original)
    generation = parameters["expectedGeneration"]
    if (
        original["metadata"]["generation"] != generation
        or original["spec"]["template"]["spec"]["containers"][0]["image"]
        != PARENT_IMAGE
        or fingerprint(original["spec"]) != parameters["expectedSpecSha256"]
    ):
        raise RunbookError("Signed Investec deployment baseline changed")
    verify_owned_pods(original, PARENT_IMAGE)
    if not parameters.get("execute", False):
        return {
            "status": "DRY_RUN_VALIDATED",
            "executed": False,
            "bankProbePerformed": False,
        }
    proposed = copy.deepcopy(original)
    proposed["spec"] = image_spec(original["spec"], CANDIDATE_IMAGE)
    try:
        patch_resource("deployment", DEPLOYMENT, original, proposed)
        verify_rollout(proposed["spec"], generation + 1, CANDIDATE_IMAGE)
        diagnostic = probe(correlation_id)
        verify_rollout(proposed["spec"], generation + 1, CANDIDATE_IMAGE)
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as failure:
        try:
            current = deployment()
            if (
                current["metadata"]["generation"] == generation
                and current["spec"] == original["spec"]
            ):
                verify_rollout(original["spec"], generation, PARENT_IMAGE)
                recovery = "BASELINE_UNCHANGED"
            else:
                if (
                    current["metadata"]["generation"] != generation + 1
                    or current["spec"] != proposed["spec"]
                ):
                    raise RunbookError(
                        "Concurrent changes prevent automatic Investec rollback"
                    )
                patch_resource("deployment", DEPLOYMENT, current, original)
                verify_rollout(original["spec"], generation + 2, PARENT_IMAGE)
                recovery = "ROLLED_BACK"
        except (
            RunbookError,
            ValueError,
            OSError,
            subprocess.SubprocessError,
        ) as rollback:
            raise RunbookError(
                "Investec rollback unverified; state reconciliation required"
            ) from rollback
        raise RunbookError(
            f"Investec rollout failed; recovery={recovery}; raw failure withheld"
        ) from failure
    return {
        "status": "ROLLED_OUT_DIAGNOSTICS_COLLECTED",
        "executed": True,
        "bankProbePerformed": True,
        "financialExecution": False,
        "diagnostic": diagnostic,
    }


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
        if (
            os.environ.get(ENABLE_FLAG) != "true"
            or os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise RunbookError(
                "Enabled approved executor and exact confirmation required"
            )
        result = rollout(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")),
            correlation_id,
        )
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as error:
        result = {
            "status": "FAILED",
            "errorType": type(error).__name__,
            "reason": (
                str(error)
                if isinstance(error, RunbookError)
                else "Investec rollout failed; raw failure withheld"
            ),
            "requiresStateReconciliation": True,
        }
    print(
        json.dumps(
            {
                **result,
                "eventType": "investec.pb.diagnostic.rollout",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": RUNBOOK_ID,
                "topic": "korenet-infrastructure-errors",
                "severity": "HIGH" if result["status"] == "FAILED" else "LOW",
            }
        ),
        flush=True,
    )
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
