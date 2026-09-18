"""Exact-target crypto browser rollout through the governed executor."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

RUNBOOK_ID = "RB-CRYPTO-BROWSER-ROLLOUT-001"
IMAGE = "korenetsacr.azurecr.io/dex-dashboard@sha256:428eeecac2db1b475c9287527f4519d6e4a6295ad572a2b6aa164660cb13e317"
APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
NAMESPACE = "default"
PREFIX = "nginx.ingress.kubernetes.io/"
MACHINE_AUTH = "http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"
SESSION_AUTH = "http://dex-dashboard.default.svc.cluster.local:80/auth/ingress"
HOSTS = {
    "cryptohost.korenet.cloud": ("korenet-cryptohost", "korenet-cryptohost"),
    "cryptohostservice.korenet.cloud": ("cryptohostservice", "cryptohostservice"),
    "crypto.korenet.cloud": ("crypto", "dex-dashboard"),
}


class RolloutError(RuntimeError):
    pass


def identity(resource: dict[str, Any]) -> tuple[str, str, str]:
    metadata = resource["metadata"]
    return resource["kind"], metadata.get("namespace", NAMESPACE), metadata["name"]


def state(resource: dict[str, Any]) -> dict[str, Any]:
    metadata = resource["metadata"]
    return {
        "identity": identity(resource),
        "uid": metadata.get("uid"),
        "annotations": metadata.get("annotations", {}),
        "labels": metadata.get("labels", {}),
        "spec": resource["spec"],
    }


def snapshot_hash(resources: list[dict[str, Any]]) -> str:
    ordered = [state(resource) for resource in sorted(resources, key=identity)]
    return hashlib.sha256(
        json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def validate_parameters(parameters: dict[str, Any]) -> None:
    allowed = {
        "image", "expectedSnapshotSha256", "rollbackOnFailure", "rollbackImage",
        "executionIntentObject", "execute",
    }
    if set(parameters) - allowed:
        raise RolloutError("Unknown rollout parameters")
    if parameters.get("image") != IMAGE:
        raise RolloutError("image must match the tested immutable DEX candidate")
    if not isinstance(parameters.get("rollbackImage"), str) or not re.fullmatch(
        r"korenetsacr\.azurecr\.io/dex-dashboard@sha256:[a-f0-9]{64}", parameters["rollbackImage"]
    ):
        raise RolloutError("rollbackImage must be an immutable DEX digest")
    digest = parameters.get("expectedSnapshotSha256")
    if not isinstance(digest, str) or len(digest) != 64 or any(
        character not in "0123456789abcdef" for character in digest
    ):
        raise RolloutError("A reviewed expectedSnapshotSha256 is required")
    if parameters.get("rollbackOnFailure") is not True:
        raise RolloutError("rollbackOnFailure must be true")
    if type(parameters.get("execute", False)) is not bool:
        raise RolloutError("execute must be boolean")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID or (
        intent.get("requestedAction") != "RESTORE_THREE_HOST_CRYPTO_BROWSER_LOGIN"
    ):
        raise RolloutError("Exact crypto browser execution intent is required")


def ingress_changes(root: dict[str, Any], host: str) -> list[dict[str, Any]]:
    name, backend = HOSTS[host]
    if identity(root) != ("Ingress", NAMESPACE, name):
        raise RolloutError("Unexpected root ingress identity")
    spec = root["spec"]
    rules = spec.get("rules", [])
    if spec.get("ingressClassName") != "nginx" or len(rules) != 1 or rules[0].get("host") != host:
        raise RolloutError(f"Unexpected ingress host or class: {name}")
    paths = rules[0].get("http", {}).get("paths", [])
    expected_backend = {"service": {"name": backend, "port": {"number": 80}}}
    if len(paths) != 1 or paths[0].get("path") != "/" or paths[0].get("backend") != expected_backend:
        raise RolloutError(f"Unexpected ingress root backend or paths: {name}")
    if spec.get("tls") != [{"hosts": [host], "secretName": "wildcardcloudcert-fullchain"}]:
        raise RolloutError(f"Unexpected ingress TLS binding: {name}")
    annotations = root["metadata"].get("annotations", {})
    if annotations.get(PREFIX + "auth-url") not in (MACHINE_AUTH, SESSION_AUTH):
        raise RolloutError(f"Unreviewed auth validator on {name}")
    result = []
    for surface in ("browser", "auth", "api"):
        desired = deepcopy(root)
        metadata = desired["metadata"]
        if surface != "browser":
            metadata.pop("uid", None)
            metadata.pop("resourceVersion", None)
            metadata["name"] = f"{name}-m365-{surface}"
        metadata["annotations"] = deepcopy(annotations)
        updated = metadata["annotations"]
        updated.pop("kubectl.kubernetes.io/last-applied-configuration", None)
        for key in list(updated):
            if key.startswith(PREFIX + "auth-"):
                updated.pop(key)
        updated.update({
            PREFIX + "use-regex": "true",
            PREFIX + "ssl-redirect": "true",
            PREFIX + "force-ssl-redirect": "true",
            PREFIX + "enable-modsecurity": "true",
            PREFIX + "affinity": "cookie",
            PREFIX + "affinity-mode": "persistent",
            PREFIX + "session-cookie-name": "KORENET_AUTH_AFFINITY" if surface == "auth" else "KORENET_AFFINITY",
            PREFIX + "session-cookie-path": "/auth" if surface == "auth" else "/",
            PREFIX + "session-cookie-secure": "true",
            PREFIX + "session-cookie-samesite": "Lax",
        })
        if surface == "auth":
            updated[PREFIX + "enable-global-auth"] = "false"
        else:
            machine = surface == "api" and host != "crypto.korenet.cloud"
            updated[PREFIX + "auth-url"] = MACHINE_AUTH if machine else SESSION_AUTH
            if machine:
                for key in ("auth-response-headers", "auth-snippet"):
                    if PREFIX + key in annotations:
                        updated[PREFIX + key] = annotations[PREFIX + key]
            if surface == "browser":
                updated[PREFIX + "auth-signin"] = "https://$host/auth/login?next=$escaped_request_uri"
        path = "/" if surface == "browser" else f"/{surface}(/|$)"
        desired["spec"]["rules"][0]["http"]["paths"] = [{
            "path": path,
            "pathType": "ImplementationSpecific",
            "backend": {"service": {
                "name": "dex-dashboard" if surface == "auth" else backend,
                "port": {"number": 80},
            }},
        }]
        desired.pop("status", None)
        desired["metadata"] = {key: metadata[key] for key in (
            "name", "namespace", "uid", "resourceVersion", "annotations", "labels"
        ) if key in metadata}
        result.append(desired)
    return result


def build_plan(resources: list[dict[str, Any]]) -> list[tuple[dict[str, Any] | None, dict[str, Any]]]:
    indexed = {identity(resource): resource for resource in resources}
    deployment = indexed.get(("Deployment", NAMESPACE, "dex-dashboard"))
    service = indexed.get(("Service", NAMESPACE, "dex-dashboard"))
    if not deployment or not service:
        raise RolloutError("DEX deployment and service are required")
    ports = service["spec"].get("ports", [])
    if len(ports) != 1 or ports[0].get("port") != 80 or ports[0].get("targetPort") != 8080:
        raise RolloutError("DEX Service must expose 80 to 8080")
    if service["spec"].get("selector") != {"app": "dex-dashboard"}:
        raise RolloutError("Unexpected DEX service selector")
    permitted = {("Ingress", NAMESPACE, name + suffix) for name, _ in HOSTS.values()
                 for suffix in ("", "-m365-auth", "-m365-api")}
    for resource in resources:
        if resource["kind"] != "Ingress":
            continue
        if any(rule.get("host") in HOSTS for rule in resource["spec"].get("rules", [])):
            if identity(resource) not in permitted:
                raise RolloutError("Competing ingress owner: " + "/".join(identity(resource)))
    desired_deployment = deepcopy(deployment)
    containers = desired_deployment["spec"]["template"]["spec"]["containers"]
    matching = [container for container in containers if container["name"] == "dex-dashboard"]
    if len(matching) != 1:
        raise RolloutError("Exact DEX container is missing")
    container = matching[0]
    references = {entry["name"]: entry.get("valueFrom", {}).get("secretKeyRef", {})
                  for entry in container.get("env", [])}
    for name in ("AZURE_CLIENT_SECRET", "AZURE_TENANT_ID", "AUTH_SESSION_SECRET"):
        if references.get(name, {}).get("name") != "korenet-portal-auth" or references[name].get("key") != name:
            raise RolloutError(f"Missing stable portal auth reference: {name}")
    container["image"] = IMAGE
    container["env"] = [entry for entry in container.get("env", []) if entry["name"] != "M365_CLIENT_ID"]
    container["env"].append({"name": "M365_CLIENT_ID", "value": APP_ID})
    for name in ("readinessProbe", "livenessProbe"):
        if name not in container:
            container[name] = {"httpGet": {"path": "/health", "port": 8080}, "initialDelaySeconds": 10, "periodSeconds": 10}
    plan = [(deployment, desired_deployment)]
    for host, (name, _) in HOSTS.items():
        root = indexed.get(("Ingress", NAMESPACE, name))
        if not root:
            raise RolloutError(f"Missing existing root ingress: {name}")
        variants = ingress_changes(root, host)
        for desired in (variants[1], variants[2], variants[0]):
            before = indexed.get(identity(desired))
            if before and identity(desired) != identity(root):
                if before["spec"] != desired["spec"] or before["metadata"].get("annotations", {}) != desired["metadata"].get("annotations", {}):
                    raise RolloutError("Existing auth/API ingress does not match the reviewed plan")
                continue
            plan.append((before, desired))
    return plan


def kubectl(arguments: list[str], body: Any = None) -> str:
    result = subprocess.run(
        ["kubectl", "--request-timeout=30s", *arguments],
        input=None if body is None else json.dumps(body),
        capture_output=True, text=True, timeout=180, check=False,
    )
    if result.returncode:
        raise RolloutError(f"Kubernetes {arguments[0]} failed with exit {result.returncode}")
    return result.stdout


def read_resource(kind: str, name: str) -> dict[str, Any] | None:
    raw = kubectl(["get", kind, name, "-n", NAMESPACE, "--ignore-not-found", "-o", "json"])
    return json.loads(raw) if raw.strip() else None


def collect_snapshot() -> list[dict[str, Any]]:
    resources = []
    for kind in ("Deployment", "Service"):
        resource = read_resource(kind, "dex-dashboard")
        if not resource:
            raise RolloutError(f"Missing DEX {kind}")
        resources.append(resource)
    ingresses = json.loads(kubectl(["get", "ingress", "-A", "-o", "json"]))
    for ingress in ingresses["items"]:
        rules = ingress.get("spec", {}).get("rules", [])
        if any(rule.get("host") in HOSTS or rule.get("host") == "*.korenet.cloud" for rule in rules):
            resources.append(ingress)
    return resources


def same_configuration(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return all(state(left)[key] == state(right)[key] for key in ("identity", "annotations", "labels", "spec"))


def replace_document(current: dict[str, Any], desired: dict[str, Any]) -> dict[str, Any]:
    replacement = deepcopy(desired)
    replacement.pop("status", None)
    replacement["metadata"] = {
        "name": current["metadata"]["name"], "namespace": NAMESPACE,
        "uid": current["metadata"]["uid"],
        "resourceVersion": current["metadata"]["resourceVersion"],
        "annotations": desired["metadata"].get("annotations", {}),
        "labels": desired["metadata"].get("labels", {}),
    }
    return replacement


def write_change(before: dict[str, Any] | None, desired: dict[str, Any], *, dry_run: bool) -> dict[str, Any]:
    kind, _, name = identity(desired)
    current = read_resource(kind, name)
    if before is None:
        if current:
            raise RolloutError(f"Unexpected new resource already exists: {kind}/{name}")
        document = deepcopy(desired)
        document["metadata"].pop("uid", None)
        document["metadata"].pop("resourceVersion", None)
        operation = "create"
    else:
        if not current or state(current) != state(before):
            raise RolloutError(f"Configuration changed since review: {kind}/{name}")
        document = replace_document(current, desired)
        operation = "replace"
    arguments = [operation, "-f", "-", "-o", "json"]
    if dry_run:
        arguments.append("--dry-run=server")
    return json.loads(kubectl(arguments, document))


def restore_change(before: dict[str, Any] | None, written: dict[str, Any]) -> None:
    kind, _, name = identity(written)
    current = read_resource(kind, name)
    if not current:
        if before is None:
            return
        raise RolloutError(f"Rollback resource disappeared: {kind}/{name}")
    if before and state(current) == state(before):
        return
    if current["metadata"].get("uid") != written["metadata"].get("uid") or not same_configuration(current, written):
        raise RolloutError(f"Rollback refuses concurrent change: {kind}/{name}")
    if before is None:
        if kind != "Ingress" or not name.endswith(("-m365-auth", "-m365-api")):
            raise RolloutError("Rollback deletion target is not a newly created crypto ingress")
        options = {
            "apiVersion": "v1", "kind": "DeleteOptions",
            "preconditions": {"uid": current["metadata"]["uid"], "resourceVersion": current["metadata"]["resourceVersion"]},
        }
        kubectl(["delete", "--raw", f"/apis/networking.k8s.io/v1/namespaces/default/ingresses/{name}", "-f", "-"], options)
    else:
        kubectl(["replace", "-f", "-", "-o", "json"], replace_document(current, before))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def probe(url: str, correlation_id: str) -> tuple[int, str, str]:
    request = urllib.request.Request(url, headers={
        "X-Correlation-Id": correlation_id, "Accept": "text/html",
        "X-SSL-Client-Verify": "SUCCESS", "X-SSL-Client-DN": "CN=invalid-probe",
    })
    try:
        response = urllib.request.build_opener(NoRedirect).open(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.code, response.headers.get("Location", ""), response.headers.get("Cache-Control", "")


def verify_http(correlation_id: str, *, public: bool) -> None:
    bases = [f"https://{host}" for host in HOSTS] if public else ["http://dex-dashboard.default.svc.cluster.local:80"]
    for base in bases:
        status, location, cache = probe(base + "/auth/ingress", correlation_id)
        if status != 401 or location or "no-store" not in cache:
            raise RolloutError("Session adapter must reject forged/anonymous requests without caching or redirect")
        if probe(base + "/auth/login", correlation_id)[0] != 200:
            raise RolloutError("Login page is unavailable")
        if not public:
            continue
        status, location, _ = probe(base + "/", correlation_id)
        if status not in (302, 303) or not location.startswith(base + "/auth/login?"):
            raise RolloutError("Browser root does not redirect to same-host login")
        for path in ("/api/unauthed", "/API/unauthed"):
            status, location, _ = probe(base + path, correlation_id)
            if status not in (401, 403) or location:
                raise RolloutError("Anonymous API must reject without a browser redirect")
        status, location, _ = probe(base + "/auth/login/m365", correlation_id)
        parsed = urllib.parse.urlparse(location)
        query = urllib.parse.parse_qs(parsed.query)
        if status != 302 or parsed.scheme != "https" or parsed.hostname != "login.microsoftonline.com":
            raise RolloutError("M365 sign-in initiation did not reach Microsoft authorization")
        if query.get("client_id") != [APP_ID] or query.get("redirect_uri") != [base + "/auth/callback"]:
            raise RolloutError("M365 sign-in client or callback differs from reviewed target")


def verify_callbacks() -> None:
    import rb_portal_aad_callbacks_001 as callbacks

    application = callbacks.get_application(callbacks.graph_token())
    registered = callbacks.redirects(application)
    if any(f"https://{host}/auth/callback" not in registered for host in HOSTS):
        raise RolloutError("Required Entra callbacks are not registered; no rollout attempted")


def attest_rollback(deployment: dict[str, Any], rollback_image: str) -> None:
    pods = json.loads(kubectl(["get", "pods", "-n", NAMESPACE, "-l", "app=dex-dashboard", "-o", "json"]))
    baseline = next(container["image"] for container in deployment["spec"]["template"]["spec"]["containers"] if container["name"] == "dex-dashboard")
    digests = set()
    for pod in pods["items"]:
        if pod["metadata"].get("deletionTimestamp"):
            continue
        containers = pod.get("spec", {}).get("containers", [])
        if not any(container.get("name") == "dex-dashboard" and container.get("image") == baseline for container in containers):
            continue
        for status in pod.get("status", {}).get("containerStatuses", []):
            if status.get("name") == "dex-dashboard" and status.get("ready") is True:
                image_id = status.get("imageID", "").removeprefix("docker-pullable://")
                if not re.fullmatch(r"korenetsacr\.azurecr\.io/dex-dashboard@sha256:[a-f0-9]{64}", image_id):
                    raise RolloutError("Ready DEX container does not expose a verifiable repository digest")
                digests.add(image_id)
    if digests != {rollback_image}:
        raise RolloutError("rollbackImage is not the unique ready DEX container digest")


def emit(status: str, correlation_id: str, **details: Any) -> None:
    print(json.dumps({
        "eventType": "crypto.browser.rollout", "source": RUNBOOK_ID,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id, "causationId": correlation_id,
        "severity": "HIGH" if status == "FAILED" else "LOW", "status": status,
        "liveM365SessionVerified": False, **details,
    }))


def execute_plan(plan: list[tuple[dict[str, Any] | None, dict[str, Any]]], correlation_id: str, rollback_image: str) -> None:
    directory = os.environ.get("RUNBOOK_EVIDENCE_DIR", "")
    if not directory or not Path(directory).is_absolute() or not Path(directory).is_dir():
        raise RolloutError("RUNBOOK_EVIDENCE_DIR must identify provisioned durable evidence storage")
    journal = Path(directory) / f"{RUNBOOK_ID}-{correlation_id}.jsonl"
    completed = []
    uncertain_write = False
    with journal.open("x", encoding="utf-8") as evidence:
        os.chmod(journal, 0o600)

        def record(value: dict[str, Any]) -> None:
            evidence.write(json.dumps(value) + "\n")
            evidence.flush()
            os.fsync(evidence.fileno())

        record({"event": "PREPARED", "plan": plan, "rollbackImage": rollback_image})
        try:
            for before, desired in plan:
                record({"event": "WRITE_INTENT", "identity": identity(desired)})
                uncertain_write = True
                written = write_change(before, desired, dry_run=False)
                completed.append((before, written))
                uncertain_write = False
                record({"event": "WRITTEN", "resource": written})
                if desired["kind"] == "Deployment":
                    kubectl(["rollout", "status", "deployment/dex-dashboard", "-n", NAMESPACE, "--timeout=120s"])
                    verify_http(correlation_id, public=False)
            verify_http(correlation_id, public=True)
            record({"event": "VERIFIED_PUBLIC_BOOTSTRAP", "liveM365SessionVerified": False})
        except Exception:
            failed = ["Uncertain Kubernetes write; reconcile journal before retry"] if uncertain_write else []
            for before, written in reversed(completed):
                if failed and written["kind"] == "Deployment":
                    failed.append("DEX retained because an ingress could not be restored")
                    continue
                try:
                    restore = deepcopy(before)
                    if restore and written["kind"] == "Deployment":
                        for container in restore["spec"]["template"]["spec"]["containers"]:
                            if container["name"] == "dex-dashboard":
                                container["image"] = rollback_image
                    restore_change(restore, written)
                    record({"event": "RESTORED", "identity": identity(written)})
                except Exception as error:
                    failed.append(type(error).__name__ + ":" + "/".join(identity(written)))
            record({"event": "FAILED", "rollbackErrors": failed})
            if failed:
                raise RolloutError("Rollback incomplete; durable journal requires operator recovery")
            raise


def main() -> int:
    correlation_id = str(UUID(os.environ.get("KORENET_CORRELATION_ID", "")))
    if sys.argv[1:] == ["--inspect"]:
        resources = collect_snapshot()
        plan = build_plan(resources)
        emit("INSPECTED", correlation_id, expectedSnapshotSha256=snapshot_hash(resources),
             image=IMAGE, targets=[identity(desired) for _, desired in plan], executed=False)
        return 0
    if sys.argv[1:]:
        raise RolloutError("Unknown command arguments")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID or os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}":
        raise RolloutError("Only the confirmed runbook executor may invoke this handler")
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    validate_parameters(parameters)
    resources = collect_snapshot()
    if snapshot_hash(resources) != parameters["expectedSnapshotSha256"]:
        raise RolloutError("Reviewed snapshot is stale; no rollout attempted")
    plan = build_plan(resources)
    verify_callbacks()
    attest_rollback(plan[0][0], parameters["rollbackImage"])
    for before, desired in plan:
        write_change(before, desired, dry_run=True)
    if parameters.get("execute") is not True:
        emit("DRY_RUN", correlation_id, executed=False)
        return 0
    if snapshot_hash(collect_snapshot()) != parameters["expectedSnapshotSha256"]:
        raise RolloutError("Snapshot changed during preflight; no rollout attempted")
    attest_rollback(plan[0][0], parameters["rollbackImage"])
    execute_plan(plan, correlation_id, parameters["rollbackImage"])
    emit("COMPLETED", correlation_id, executed=True, image=IMAGE)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        emit("FAILED", os.environ.get("KORENET_CORRELATION_ID", "unknown"), errorType=type(error).__name__, message=str(error))
        raise SystemExit(1)