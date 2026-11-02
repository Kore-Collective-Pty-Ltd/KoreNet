#!/usr/bin/env python3
"""
RB-PNR-GOLIVE-ROUTE-REPAIR-20260612
====================================

Narrow bootstrap runbook for repairing the public PNR GO-LIVE preflight route.

Scope:
- Mutates only default/service/koreops-pnr-xref and
    default/ingress/pnr-korenet-cloud.
- Routes only the exact public GO-LIVE status path to KoreOps.PNR.Module
    through a namespace-safe ExternalName alias; unrelated paths are preserved.
- Preserves the live zero-trust ingress guard annotations.
- Does NOT arm PNR GO-LIVE, disable PNR preflight, modify payments, modify
  settlement state, or touch ledger data.

The runbook executor enforces exact confirmation and immutable audit events
before invoking this script. This script repeats the confirmation check as a
belt-and-braces guard because it performs production Kubernetes mutations.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-PNR-GOLIVE-ROUTE-REPAIR-20260612"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
SERVICE_NAME = "koreops-pnr-xref"
INGRESS_NAME = "pnr-korenet-cloud"
PNR_HOST = "pnr.korenet.cloud"
PNR_NAMESPACE = "korenet"
PNR_SERVICE_NAME = "koreops-pnr"
PNR_EXTERNAL_NAME = "koreops-pnr.korenet.svc.cluster.local"
API_PORT = 8080
TLS_SECRET = "wildcardcloudcert-fullchain"
INTERNAL_STATUS_URL = (
    f"http://{PNR_SERVICE_NAME}.{PNR_NAMESPACE}.svc.cluster.local:{API_PORT}"
    "/api/v1/pnr/go-live/status"
)
PUBLIC_STATUS_URL = f"https://{PNR_HOST}/api/v1/pnr/go-live/status"
STATUS_PATH = "/api/v1/pnr/go-live/status"
ZERO_TRUST_AUTH_URL = (
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000/api/v1/health"
)


def status_route_patch(ingress: dict[str, Any]) -> list[dict[str, Any]]:
    metadata = ingress.get("metadata", {})
    if (
        metadata.get("name") != INGRESS_NAME
        or metadata.get("namespace") != NAMESPACE
        or not metadata.get("uid")
        or not metadata.get("resourceVersion")
        or metadata.get("deletionTimestamp")
    ):
        raise ValueError("PNR ingress identity is missing or invalid")
    annotations = metadata.get("annotations", {})
    if annotations.get(
        "nginx.ingress.kubernetes.io/auth-url"
    ) != ZERO_TRUST_AUTH_URL or annotations.get("argocd.argoproj.io/tracking-id"):
        raise ValueError("PNR ingress authentication or ownership requires review")
    rules = deepcopy(ingress.get("spec", {}).get("rules", []))
    matches = [rule for rule in rules if rule.get("host") == PNR_HOST]
    if len(matches) != 1:
        raise ValueError("PNR ingress host must resolve uniquely")
    paths = matches[0].get("http", {}).get("paths")
    if not isinstance(paths, list):
        raise ValueError("PNR ingress paths are missing")
    existing = [item for item in paths if item.get("path") == STATUS_PATH]
    if len(existing) > 1:
        raise ValueError("PNR status route is ambiguous")
    target = {
        "path": STATUS_PATH,
        "pathType": "Exact",
        "backend": {"service": {"name": SERVICE_NAME, "port": {"number": API_PORT}}},
    }
    if existing:
        paths[paths.index(existing[0])] = target
    else:
        paths.insert(0, target)
    return [
        {"op": "test", "path": "/metadata/uid", "value": metadata["uid"]},
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": metadata["resourceVersion"],
        },
        {"op": "test", "path": "/metadata/annotations", "value": annotations},
        {"op": "test", "path": "/spec", "value": ingress["spec"]},
        {"op": "replace", "path": "/spec/rules", "value": rules},
    ]


def emit(severity: str, message: str, **data: Any) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "pnr-golive-route-repair-runbook",
        "severity": severity,
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", "unknown"),
        "runbookId": RUNBOOK_ID,
        "message": message,
        **data,
    }
    print(json.dumps(record, sort_keys=True), flush=True)


def fail(message: str, exit_code: int = 1, **data: Any) -> None:
    emit("CRITICAL", message, **data)
    raise SystemExit(exit_code)


def load_parameters() -> dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail("KORENET_RUNBOOK_PARAMETERS is not valid JSON", 2, error=str(exc))
    if not isinstance(parsed, dict):
        fail("KORENET_RUNBOOK_PARAMETERS must be a JSON object", 2)
    return parsed


def require_confirmation(params: dict[str, Any]) -> None:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    if runbook_id != RUNBOOK_ID:
        fail("Runbook ID mismatch", 2, observedRunbookId=runbook_id)
    if phrase != EXPECTED_CONFIRMATION:
        fail("Confirmation phrase mismatch", 2)

    intent = params.get("executionIntentObject") or params.get(
        "execution_intent_object"
    )
    if not isinstance(intent, dict):
        fail("Missing required executionIntentObject", 2)
    if intent.get("runbookId") not in (None, RUNBOOK_ID):
        fail(
            "executionIntentObject.runbookId mismatch",
            2,
            observed=intent.get("runbookId"),
        )


def pnr_manifest() -> str:
    labels = {
        "app.kubernetes.io/name": SERVICE_NAME,
        "app.kubernetes.io/part-of": "korenet",
    }
    bridge_annotations = {
        "korenet.cloud/external-name-source": f"{PNR_NAMESPACE}/{PNR_SERVICE_NAME}",
        "korenet.cloud/route-repair-runbook": RUNBOOK_ID,
    }
    service = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": SERVICE_NAME,
            "namespace": NAMESPACE,
            "labels": labels,
            "annotations": bridge_annotations,
        },
        "spec": {
            "type": "ExternalName",
            "externalName": PNR_EXTERNAL_NAME,
            "ports": [
                {
                    "name": "http",
                    "protocol": "TCP",
                    "port": API_PORT,
                    "targetPort": API_PORT,
                }
            ],
        },
    }
    ingress = {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": INGRESS_NAME,
            "namespace": NAMESPACE,
            "labels": {
                "app.kubernetes.io/name": INGRESS_NAME,
                "app.kubernetes.io/part-of": "korenet",
            },
            "annotations": {
                "korenet.cloud/zero-trust": "enabled",
                "nginx.ingress.kubernetes.io/auth-response-headers": "X-Correlation-Id,X-Zero-Trust-RequestId,X-LICK-Validated",
                "nginx.ingress.kubernetes.io/auth-snippet": 'proxy_set_header X-Zero-Trust-Probe "sovereign-gate";\nproxy_set_header X-Original-URI $request_uri;',
                "nginx.ingress.kubernetes.io/auth-url": ZERO_TRUST_AUTH_URL,
                "nginx.ingress.kubernetes.io/backend-protocol": "HTTP",
                "nginx.ingress.kubernetes.io/enable-modsecurity": "true",
                "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
                "nginx.ingress.kubernetes.io/limit-connections": "20",
                "nginx.ingress.kubernetes.io/limit-rps": "50",
                "nginx.ingress.kubernetes.io/service-upstream": "true",
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
                "nginx.ingress.kubernetes.io/upstream-vhost": PNR_EXTERNAL_NAME,
            },
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [PNR_HOST], "secretName": TLS_SECRET}],
            "rules": [
                {
                    "host": PNR_HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": SERVICE_NAME,
                                        "port": {"number": API_PORT},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
        },
    }
    return "\n---\n".join(
        json.dumps(resource, sort_keys=True) for resource in (service, ingress)
    )


def run_kubectl(
    args: list[str], *, stdin: str | None = None, timeout: int = 120
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["kubectl", "--request-timeout=30s", *args],
        input=stdin,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    emit(
        "LOW" if proc.returncode == 0 else "HIGH",
        "kubectl command completed",
        args=args,
        returnCode=proc.returncode,
        stdoutBytes=len(proc.stdout.encode()),
        stderrBytes=len(proc.stderr.encode()),
    )
    return proc


def get_json(args: list[str]) -> dict[str, Any]:
    proc = run_kubectl(args, timeout=60)
    if proc.returncode != 0:
        fail(
            "kubectl get failed",
            proc.returncode or 1,
            args=args,
            stderrTail=proc.stderr[-2000:],
        )
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        fail("kubectl returned non-JSON output", 1, args=args, error=str(exc))
    if not isinstance(parsed, dict):
        fail("kubectl JSON output was not an object", 1, args=args)
    return parsed


class RejectPnrRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url, code, "PNR redirects are not permitted", headers, fp
        )


def pnr_status(url: str) -> dict[str, Any]:
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "").strip()
    if not token:
        fail(
            "PNR_PREFLIGHT_TOKEN is required to verify the protected PNR status route",
            2,
        )
    headers = {"Authorization": f"Bearer {token}"}
    if url == PUBLIC_STATUS_URL:
        ingress_bearer = os.environ.get("PNR_INGRESS_BEARER", "").strip()
        if not ingress_bearer:
            fail("PNR_INGRESS_BEARER is required for the protected public ingress", 2)
        headers = {"Authorization": f"Bearer {ingress_bearer}", "X-API-Key": token}
    request = urllib.request.Request(
        url,
        method="GET",
        headers=headers,
    )
    try:
        with urllib.request.build_opener(RejectPnrRedirect()).open(
            request, timeout=20
        ) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        fail(
            "PNR status verification returned an HTTP error",
            1,
            url=url,
            httpStatus=error.code,
        )
    except Exception as error:
        fail("PNR status verification failed", 1, url=url, error=str(error))
    try:
        status = json.loads(body)
    except json.JSONDecodeError as error:
        fail(
            "PNR status verification returned malformed JSON",
            1,
            url=url,
            error=str(error),
        )
    state = status.get("state", status.get("State"))
    kill_switch = status.get("killSwitchArmed", status.get("KillSwitchArmed"))
    if state is None or not isinstance(kill_switch, bool):
        fail("PNR status response is missing gate fields", 1, url=url)
    return {"state": state, "killSwitchArmed": kill_switch}


def apply_route_manifest(
    manifest: str, *, dry_run: bool
) -> subprocess.CompletedProcess[str]:
    service = json.loads(manifest.split("\n---\n")[0])
    baseline = get_json(["-n", NAMESPACE, "get", "ingress", INGRESS_NAME, "-o", "json"])
    patch = status_route_patch(baseline)
    existing = run_kubectl(
        [
            "-n",
            NAMESPACE,
            "get",
            "svc",
            SERVICE_NAME,
            "--ignore-not-found=true",
            "-o",
            "json",
        ]
    )
    if existing.returncode != 0:
        return existing
    if existing.stdout.strip():
        observed = json.loads(existing.stdout)
        if any(
            observed.get("spec", {}).get(key) != value
            for key, value in service["spec"].items()
        ):
            fail(
                "Existing PNR bridge conflicts with the reviewed target; no deletion permitted",
                2,
            )
    else:
        validation = run_kubectl(
            ["create", "--dry-run=server", "-f", "-"], stdin=json.dumps(service)
        )
        if validation.returncode != 0:
            return validation
    patch_args = [
        "-n",
        NAMESPACE,
        "patch",
        "ingress",
        INGRESS_NAME,
        "--type=json",
        "--patch-file=/dev/stdin",
        "-o",
        "json",
    ]
    validation = run_kubectl([*patch_args, "--dry-run=server"], stdin=json.dumps(patch))
    if validation.returncode != 0:
        return validation
    candidate = json.loads(validation.stdout)
    expected_spec = deepcopy(baseline["spec"])
    expected_spec["rules"] = patch[-1]["value"]
    if (
        candidate.get("spec") != expected_spec
        or candidate.get("metadata", {}).get("annotations")
        != baseline["metadata"]["annotations"]
    ):
        fail("Ingress admission changed the reviewed PNR status route", 2)
    if dry_run:
        return validation
    status = pnr_status(INTERNAL_STATUS_URL)
    if status["state"] not in ("Armed", 1) or status["killSwitchArmed"] is not False:
        fail("Canonical PNR gate is closed; route repair refused", 2)
    if not existing.stdout.strip():
        created = run_kubectl(["create", "-f", "-"], stdin=json.dumps(service))
        if created.returncode != 0:
            return created
        status = pnr_status(INTERNAL_STATUS_URL)
        if (
            status["state"] not in ("Armed", 1)
            or status["killSwitchArmed"] is not False
        ):
            fail(
                "Canonical PNR gate closed after bridge creation; ingress left unchanged",
                2,
            )
    result = run_kubectl(patch_args, stdin=json.dumps(patch))
    if result.returncode == 0:
        updated = json.loads(result.stdout)
        if (
            updated.get("spec") != expected_spec
            or updated.get("metadata", {}).get("annotations")
            != baseline["metadata"]["annotations"]
        ):
            fail(
                "PNR status route result differs from the reviewed patch; reconcile before retry",
                1,
            )
    return result


def verify_route() -> dict[str, Any]:
    service = get_json(["-n", NAMESPACE, "get", "svc", SERVICE_NAME, "-o", "json"])
    ingress = get_json(["-n", NAMESPACE, "get", "ingress", INGRESS_NAME, "-o", "json"])

    service_spec = service.get("spec", {})
    ingress_spec = ingress.get("spec", {})
    service_ports = service_spec.get("ports") or []
    rules = ingress_spec.get("rules") or []
    matching_rules = [rule for rule in rules if rule.get("host") == PNR_HOST]
    if len(matching_rules) != 1:
        fail("PNR host is ambiguous after repair", 1)
    paths = matching_rules[0].get("http", {}).get("paths", [])
    matching_paths = [
        item
        for item in paths
        if item.get("path") == STATUS_PATH and item.get("pathType") == "Exact"
    ]
    if len(matching_paths) != 1:
        fail("Exact PNR status path is missing or ambiguous", 1)
    backend_service = matching_paths[0].get("backend", {}).get("service", {})

    observed = {
        "serviceType": service_spec.get("type"),
        "serviceExternalName": service_spec.get("externalName"),
        "servicePort": (service_ports[0] if service_ports else {}).get("port"),
        "serviceTargetPort": (service_ports[0] if service_ports else {}).get(
            "targetPort"
        ),
        "ingressHost": matching_rules[0].get("host"),
        "ingressBackendService": backend_service.get("name"),
        "ingressBackendPort": (backend_service.get("port") or {}).get("number"),
        "tlsSecret": ((ingress_spec.get("tls") or [{}])[0]).get("secretName"),
        "authUrl": (ingress.get("metadata", {}).get("annotations") or {}).get(
            "nginx.ingress.kubernetes.io/auth-url"
        ),
    }

    expected = {
        "serviceType": "ExternalName",
        "serviceExternalName": PNR_EXTERNAL_NAME,
        "servicePort": API_PORT,
        "serviceTargetPort": API_PORT,
        "ingressHost": PNR_HOST,
        "ingressBackendService": SERVICE_NAME,
        "ingressBackendPort": API_PORT,
        "tlsSecret": TLS_SECRET,
        "authUrl": ZERO_TRUST_AUTH_URL,
    }

    mismatches = {
        key: {"expected": value, "observed": observed.get(key)}
        for key, value in expected.items()
        if observed.get(key) != value
    }
    if mismatches:
        fail(
            "PNR route verification failed", 1, mismatches=mismatches, observed=observed
        )

    internal_status = pnr_status(INTERNAL_STATUS_URL)
    public_status = pnr_status(PUBLIC_STATUS_URL)
    if public_status != internal_status:
        fail(
            "Public PNR status does not match the authoritative internal status",
            1,
            internalStatus=internal_status,
            publicStatus=public_status,
        )
    observed["pnrStatus"] = public_status
    emit("LOW", "PNR route verification succeeded", observed=observed)
    return observed


def main() -> int:
    params = load_parameters()
    require_confirmation(params)
    if not os.environ.get("PNR_INGRESS_BEARER", "").strip():
        fail("Public ingress authentication must be provisioned before route repair", 2)

    dry_run = params.get("dryRun") is True or params.get("dry_run") is True
    internal_status = pnr_status(INTERNAL_STATUS_URL)
    manifest = pnr_manifest()

    emit(
        "HIGH",
        "Starting PNR GO-LIVE route repair",
        dryRun=dry_run,
        scope=[
            f"{NAMESPACE}/service/{SERVICE_NAME}",
            f"{NAMESPACE}/ingress/{INGRESS_NAME}",
        ],
        target=f"{PNR_EXTERNAL_NAME}:{API_PORT}",
        authoritativeStatus=internal_status,
    )

    proc = apply_route_manifest(manifest, dry_run=dry_run)
    if proc.returncode != 0:
        fail(
            "PNR route manifest apply failed",
            proc.returncode or 1,
            stderrTail=proc.stderr[-3000:],
        )

    observed = verify_route() if not dry_run else {"dryRun": True}
    emit("HIGH", "PNR GO-LIVE route repair completed", observed=observed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
