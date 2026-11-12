#!/usr/bin/env python3
"""Move the VIP universal portal exclusively to korenet.cloud with M365 login."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rb_portal_aad_callbacks_001 as graph

RUNBOOK_ID = "RB-KORENET-CLOUD-M365-SIGNIN-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ISOLATE_VIP_PORTAL_ON_KORENET_CLOUD_M365"
APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
CALLBACK_URI = "https://api.korenet.cloud/api/Auth/callback/m365"
VIP_NAMESPACE = "default"
VIP_INGRESS = "korenet-vip-cloud"
VIP_DEPLOYMENT = "korenet-vip-portal"
VIP_CONTAINER = "vip-portal"
TENANT_NAMESPACE = "korenet"
TENANT_INGRESS = "korenet-portal"
CANONICAL_HOST = "korenet.cloud"
FORBIDDEN_HOSTS = {"www.korenet.cloud", "vip.korenet.cloud"}
MANIFEST = Path("deploy/k8s/korenet-vip-cloud-ingress.yaml")
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/vip-portal-frontend@sha256:[a-f0-9]{64}$"
)


class RunbookError(RuntimeError):
    """Fail-closed VIP rollout error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "vip.portal.m365.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "korenet-cloud-m365-signin-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is invalid") from error
    if not isinstance(parameters, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be an object")
    return parameters


def validate_parameters(parameters: dict[str, Any], manifest_bytes: bytes) -> None:
    image = parameters.get("vipImage")
    if not isinstance(image, str) or not IMAGE_PATTERN.fullmatch(image):
        raise RunbookError(
            "vipImage must be an immutable vip-portal-frontend ACR digest"
        )
    expected_hash = hashlib.sha256(manifest_bytes).hexdigest()
    if parameters.get("ingressManifestSha256") != expected_hash:
        raise RunbookError("ingressManifestSha256 does not match the reviewed manifest")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    if intent.get("verificationOnly") is not False:
        raise RunbookError("executionIntentObject.verificationOnly must be false")


def validate_manifest(manifest_bytes: bytes) -> None:
    manifest = yaml.safe_load(manifest_bytes)
    rules = manifest.get("spec", {}).get("rules", [])
    tls = manifest.get("spec", {}).get("tls", [])
    hosts = [rule.get("host") for rule in rules]
    tls_hosts = [host for entry in tls for host in entry.get("hosts", [])]
    backend = rules[0]["http"]["paths"][0]["backend"]["service"] if rules else {}
    if manifest.get("metadata", {}).get("namespace") != VIP_NAMESPACE:
        raise RunbookError("VIP ingress namespace must be default")
    if hosts != [CANONICAL_HOST] or tls_hosts != [CANONICAL_HOST]:
        raise RunbookError("VIP ingress must claim only korenet.cloud")
    if backend != {"name": "korenet-vip-portal", "port": {"number": 80}}:
        raise RunbookError("VIP ingress backend is outside the fixed allow-list")


def kubectl(
    args: list[str], *, stdin: str | None = None, timeout: int = 180
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        input=stdin,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def kube_json(args: list[str]) -> dict[str, Any]:
    result = kubectl(args, timeout=60)
    if result.returncode != 0:
        raise RunbookError(f"kubectl {' '.join(args)} failed: {result.stderr[-1000:]}")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("kubectl returned malformed JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("kubectl JSON result must be an object")
    return value


def current_image() -> str:
    deployment = kube_json(
        ["-n", VIP_NAMESPACE, "get", "deployment", VIP_DEPLOYMENT, "-o", "json"]
    )
    for container in deployment["spec"]["template"]["spec"]["containers"]:
        if container.get("name") == VIP_CONTAINER:
            return str(container.get("image", ""))
    raise RunbookError("VIP container is missing from the deployment")


def replace_resource(snapshot: dict[str, Any]) -> None:
    restored = copy.deepcopy(snapshot)
    metadata = restored.setdefault("metadata", {})
    namespace = metadata.get("namespace")
    name = metadata.get("name")
    kind = str(restored.get("kind", "")).lower()
    current = kube_json(["-n", namespace, "get", kind, name, "-o", "json"])
    metadata["resourceVersion"] = current["metadata"]["resourceVersion"]
    for field in ("creationTimestamp", "generation", "managedFields", "uid"):
        metadata.pop(field, None)
    restored.pop("status", None)
    result = kubectl(
        ["-n", namespace, "replace", "-f", "-"], stdin=json.dumps(restored)
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Failed to restore {namespace}/{kind}/{name}: {result.stderr[-1000:]}"
        )


def tenant_ingress_without_vip_hosts(snapshot: dict[str, Any]) -> dict[str, Any]:
    desired = copy.deepcopy(snapshot)
    removed = {CANONICAL_HOST, *FORBIDDEN_HOSTS}
    desired["spec"]["rules"] = [
        rule
        for rule in desired["spec"].get("rules", [])
        if rule.get("host") not in removed
    ]
    for tls in desired["spec"].get("tls", []):
        tls["hosts"] = [host for host in tls.get("hosts", []) if host not in removed]
    return desired


def set_image(image: str) -> None:
    result = kubectl(
        [
            "-n",
            VIP_NAMESPACE,
            "set",
            "image",
            f"deployment/{VIP_DEPLOYMENT}",
            f"{VIP_CONTAINER}={image}",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(f"VIP image update failed: {result.stderr[-1000:]}")
    rollout = kubectl(
        [
            "-n",
            VIP_NAMESPACE,
            "rollout",
            "status",
            f"deployment/{VIP_DEPLOYMENT}",
            "--timeout=300s",
        ],
        timeout=330,
    )
    if rollout.returncode != 0:
        raise RunbookError(f"VIP rollout failed: {rollout.stderr[-1000:]}")


def verify_ingress_ownership() -> None:
    ingresses = kube_json(["get", "ingress", "-A", "-o", "json"])
    claims: dict[str, list[str]] = {
        host: [] for host in {CANONICAL_HOST, *FORBIDDEN_HOSTS}
    }
    for item in ingresses.get("items", []):
        owner = f"{item['metadata']['namespace']}/{item['metadata']['name']}"
        for rule in item.get("spec", {}).get("rules", []):
            host = rule.get("host")
            if host in claims:
                claims[host].append(owner)
    if claims[CANONICAL_HOST] != [f"{VIP_NAMESPACE}/{VIP_INGRESS}"]:
        raise RunbookError(
            f"korenet.cloud ownership is not exclusive: {claims[CANONICAL_HOST]}"
        )
    for host in FORBIDDEN_HOSTS:
        if claims[host]:
            raise RunbookError(
                f"Forbidden VIP host remains exposed: {host} -> {claims[host]}"
            )


def no_redirect_opener() -> urllib.request.OpenerDirector:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
            return None

    return urllib.request.build_opener(NoRedirect)


def http_get(url: str) -> tuple[int, str, str]:
    request = urllib.request.Request(
        url, headers={"User-Agent": "KoreNet-VIP-Rollout/1.0"}
    )
    try:
        with no_redirect_opener().open(request, timeout=20) as response:
            return (
                response.status,
                response.read().decode("utf-8", errors="replace"),
                response.headers.get("Location", ""),
            )
    except urllib.error.HTTPError as error:
        return (
            error.code,
            error.read().decode("utf-8", errors="replace"),
            error.headers.get("Location", ""),
        )


def verify_public_contract() -> None:
    for _ in range(12):
        status, html, _ = http_get("https://korenet.cloud/login")
        if status == 200 and "KoreNet VIP Portal" in html:
            script_match = re.search(r'src="([^"]*main\.[^"]+\.js)"', html)
            if script_match:
                js_status, bundle, _ = http_get(
                    f"https://korenet.cloud{script_match.group(1)}"
                )
                if (
                    js_status == 200
                    and "Sign in with Microsoft 365 Business" in bundle
                    and "Quick Login" not in bundle
                ):
                    break
        time.sleep(5)
    else:
        raise RunbookError("VIP M365-only frontend verification failed")

    query = urllib.parse.urlencode({"returnUrl": "https://korenet.cloud/orchestrator"})
    status, _, location = http_get(
        f"https://api.korenet.cloud/api/Auth/login/m365?{query}"
    )
    if status != 302 or not location.startswith("https://login.microsoftonline.com/"):
        raise RunbookError("M365 authorization first leg did not redirect to Microsoft")
    parsed = urllib.parse.urlparse(location)
    redirect_uri = urllib.parse.parse_qs(parsed.query).get("redirect_uri", [""])[0]
    if redirect_uri != CALLBACK_URI:
        raise RunbookError(
            "M365 authorization redirect_uri does not match the approved callback"
        )


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID mismatch")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    manifest_bytes = MANIFEST.read_bytes()
    validate_parameters(parameters, manifest_bytes)
    validate_manifest(manifest_bytes)
    tenant_before = kube_json(
        ["-n", TENANT_NAMESPACE, "get", "ingress", TENANT_INGRESS, "-o", "json"]
    )
    vip_before = kube_json(
        ["-n", VIP_NAMESPACE, "get", "ingress", VIP_INGRESS, "-o", "json"]
    )
    old_image = current_image()
    token = graph.graph_token()
    application = graph.get_application(token)
    old_web = copy.deepcopy(application["web"])
    old_redirects = graph.redirects(application)
    missing_callback = CALLBACK_URI not in old_redirects

    dry_run = parameters.get("execute") is not True
    server_dry_run = kubectl(["apply", "--dry-run=server", "-f", str(MANIFEST)])
    if server_dry_run.returncode != 0:
        raise RunbookError(
            f"VIP ingress server dry-run failed: {server_dry_run.stderr[-1000:]}"
        )
    if dry_run:
        emit(
            "LOW",
            "VIP apex M365 rollout dry-run completed",
            mode="DRY_RUN",
            currentImage=old_image,
            callbackMissing=missing_callback,
        )
        return 0

    graph_changed = False
    image_changed = False
    ingress_changed = False
    try:
        if missing_callback:
            desired_web = copy.deepcopy(old_web)
            desired_web["redirectUris"] = [*old_redirects, CALLBACK_URI]
            graph.patch_web(application["id"], desired_web, token)
            graph_changed = True

        image_changed = True
        set_image(parameters["vipImage"])

        apply_result = kubectl(["apply", "-f", str(MANIFEST)])
        if apply_result.returncode != 0:
            raise RunbookError(
                f"VIP ingress apply failed: {apply_result.stderr[-1000:]}"
            )
        ingress_changed = True
        replace_resource(tenant_ingress_without_vip_hosts(tenant_before))

        verify_ingress_ownership()
        verify_public_contract()
        updated = graph.get_application(token)
        if CALLBACK_URI not in graph.redirects(updated):
            raise RunbookError("Entra callback verification failed")
    except Exception as error:
        rollback_errors: list[str] = []
        if ingress_changed:
            for snapshot in (tenant_before, vip_before):
                try:
                    replace_resource(snapshot)
                except Exception as rollback_error:  # noqa: BLE001
                    rollback_errors.append(str(rollback_error))
        if image_changed:
            try:
                set_image(old_image)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        if graph_changed:
            try:
                graph.patch_web(application["id"], old_web, token)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        raise RunbookError(
            f"VIP apex M365 rollout failed and rollback was attempted: {error}; rollbackErrors={rollback_errors}"
        ) from error

    emit(
        "HIGH",
        "VIP universal portal is M365-only on korenet.cloud",
        mode="EXECUTE",
        image=parameters["vipImage"],
        canonicalHost=CANONICAL_HOST,
        removedHosts=sorted(FORBIDDEN_HOSTS),
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "VIP apex M365 rollout refused", error=str(error))
        raise SystemExit(2) from error
