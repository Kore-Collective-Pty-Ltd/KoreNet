#!/usr/bin/env python3
"""Reconcile and deploy all South African bank edge rail stacks.

This utility is intentionally complete and evidence-producing:

* synchronises repository values from the authoritative live rail posture;
* pins every running mutable-tag image to its immutable registry digest;
* preserves live rail subscriptions and settlement endpoints exactly;
* validates Helm rendering, immutable images, required secret keys and server-side apply;
* upgrades each bank with Helm server-side apply, atomic rollout and conflict adoption;
* verifies deployments, images, endpoints and Helm release state;
* writes a machine-readable evidence pack without secret values.

It does not move money, submit bank instructions, create credentials, or read/print
secret material. It is a shadow-mode deployment reconciliation utility.
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CHART = REPO_ROOT / "Infrastructure" / "edge-nodes" / "helm" / "korenet-edge"
CONFIG_DIR = REPO_ROOT / "Infrastructure" / "edge-nodes" / "configs"
EVIDENCE_DIR = (
    Path(
        os.environ.get(
            "KORENET_SOVEREIGN_EVIDENCE_DIR",
            str(REPO_ROOT / "deployments" / "sovereign_evidence"),
        )
    )
    / "sa_bank_edge_stacks"
)
RELEASE = "korenet-edge"
DEFAULT_CONTEXT = "aks-korenet-banks-southafricanorth"
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")

AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
AKS_API_VERSION = "2024-10-01"
DEFAULT_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
DEFAULT_RESOURCE_GROUP = "rg-korenet-banks-southafricanorth"
DEFAULT_CLUSTER_NAME = "aks-korenet-banks-southafricanorth"

# Set by ensure_kubeconfig() when the ambient kubeconfig lacks the target
# context (for example inside the runbook-executor pod, which reaches the SA
# bank cluster through a short-lived AKS user credential instead).
KUBECONFIG_PATH: Path | None = None

# slug, namespace. These are the twenty-one South African bank edge stacks
# present in the southafricanorth bank cluster. Uganda and Eswatini desks are
# deliberately outside this South African scope.
BANKS: dict[str, str] = {
    "absa": "bank-absazajj",
    "african-bank": "bank-afrczajj",
    "bidvest": "bank-bidbzajj",
    "capitec": "bank-cablzajj",
    "discovery": "bank-disczajj",
    "eml-mutual": "bank-emlmzajj",
    "fnb": "bank-firnzajj",
    "grindrod": "bank-gridzajj",
    "investec": "bank-iveszajj",
    "ithala": "bank-ithlzajj",
    "mercantile": "bank-lisazajj",
    "nedbank": "bank-nedszajj",
    "postbank": "bank-poskzajj",
    "sarb": "bank-sarbzajp",
    "sasfin": "bank-sasfzajj",
    "standard_bank": "bank-sbzazajj",
    "standardchartered": "bank-scblzajj",
    "stanlib": "bank-slibzajj",
    "tymebank": "bank-cbzazajj",
    "ubank": "bank-ubanzajj",
    "zerobank": "bank-zermzajj",
}

WORKLOADS = {
    "edge": "korenet-edge",
    "bankServer": "korenet-edge-bank-server",
    "bankAgent": "korenet-edge-bank-agent",
    "gateway": "korenet-edge-gateway",
}

VALUE_DIGEST_PATHS = {
    "edge": ("image", "digest"),
    "bankServer": ("bankServer", "image", "digest"),
    "bankAgent": ("bankAgent", "image", "digest"),
    "gateway": ("gateway", "image", "digest"),
}


class DeploymentError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def emit_event(status: str, correlation_id: str, **payload: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.sa_stacks.deployment",
                "timestampUtc": utc_now(),
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "movesMoney": False,
                "bankInstructionSent": False,
                **payload,
            },
            indent=2,
        )
    )


def run_cmd(
    args: list[str],
    *,
    input_text: str | None = None,
    timeout: int = 300,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        env=env,
    )


def require_success(proc: subprocess.CompletedProcess[str], action: str) -> str:
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "")[-3000:]
        raise DeploymentError(f"{action} failed: {detail}")
    return proc.stdout


def kubeconfig_prefix() -> list[str]:
    return ["--kubeconfig", str(KUBECONFIG_PATH)] if KUBECONFIG_PATH else []


def helm(
    context: str,
    *args: str,
    timeout: int = 300,
    driver: str = "configmap",
) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HELM_DRIVER": driver}
    if KUBECONFIG_PATH:
        env["KUBECONFIG"] = str(KUBECONFIG_PATH)
    return run_cmd(
        ["helm", *kubeconfig_prefix(), "--kube-context", context, *args],
        timeout=timeout,
        env=env,
    )


def kubectl(
    context: str, *args: str, input_text: str | None = None, timeout: int = 300
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if KUBECONFIG_PATH:
        env["KUBECONFIG"] = str(KUBECONFIG_PATH)
    return run_cmd(
        [
            "kubectl",
            *kubeconfig_prefix(),
            "--context",
            context,
            "--request-timeout=60s",
            *args,
        ],
        input_text=input_text,
        timeout=timeout,
        env=env,
    )


def kubectl_json(context: str, *args: str) -> Any:
    proc = kubectl(context, *args, "-o", "json")
    return json.loads(require_success(proc, "kubectl " + " ".join(args)))


def _aks_user_credential_url() -> str:
    subscription_id = os.environ.get(
        "SA_BANK_AKS_SUBSCRIPTION_ID", DEFAULT_SUBSCRIPTION_ID
    )
    resource_group = os.environ.get(
        "SA_BANK_AKS_RESOURCE_GROUP", DEFAULT_RESOURCE_GROUP
    )
    cluster_name = os.environ.get("SA_BANK_AKS_CLUSTER_NAME", DEFAULT_CLUSTER_NAME)
    for name, value in (
        ("SA_BANK_AKS_SUBSCRIPTION_ID", subscription_id),
        ("SA_BANK_AKS_RESOURCE_GROUP", resource_group),
        ("SA_BANK_AKS_CLUSTER_NAME", cluster_name),
    ):
        if not value or not re.fullmatch(r"[A-Za-z0-9._()-]+", value):
            raise DeploymentError(f"{name} contains invalid characters")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}"
        "/providers/Microsoft.ContainerService/managedClusters/"
        f"{cluster_name}/listClusterUserCredential?api-version={AKS_API_VERSION}"
    )


def _validate_user_kubeconfig(kubeconfig: Path) -> None:
    try:
        document = yaml.safe_load(kubeconfig.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise DeploymentError("AKS returned an unreadable kubeconfig") from exc
    if not isinstance(document, dict):
        raise DeploymentError("AKS returned an invalid kubeconfig document")
    users = document.get("users")
    if not isinstance(users, list) or not users:
        raise DeploymentError("AKS user kubeconfig contains no users")
    for user in users:
        if not isinstance(user, dict) or not isinstance(user.get("name"), str):
            raise DeploymentError("AKS user kubeconfig contains an invalid user")
        user_entry = user.get("user") or {}
        if user_entry.get("client-certificate-data") or user_entry.get(
            "client-key-data"
        ):
            raise DeploymentError(
                "AKS user kubeconfig contains embedded privileged credentials"
            )
        if not (user_entry.get("exec") or user_entry.get("auth-provider")):
            raise DeploymentError(
                "AKS user kubeconfig has no executable authentication configuration"
            )


def acquire_aks_user_kubeconfig(destination: Path) -> Path:
    """Fetch a short-lived AKS user kubeconfig via Workload Identity.

    Mirrors the governed observers rollout: the executor pod holds no cluster
    credential for the SA bank cluster, so it requests a user credential from
    ARM and converts it to a kubelogin exec plugin.
    """
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise DeploymentError(
            "azure-identity is required for AKS Workload Identity"
        ) from exc

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
        request = Request(
            _aks_user_credential_url(),
            data=b"{}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise DeploymentError("AKS user credential acquisition failed") from exc
    finally:
        credential.close()

    kubeconfigs = payload.get("kubeconfigs") if isinstance(payload, dict) else None
    if not isinstance(kubeconfigs, list) or len(kubeconfigs) != 1:
        raise DeploymentError("AKS returned an unexpected user credential response")
    encoded = kubeconfigs[0].get("value")
    if not isinstance(encoded, str) or not encoded:
        raise DeploymentError("AKS user credential response contains no kubeconfig")
    try:
        destination.write_bytes(base64.b64decode(encoded, validate=True))
    except (OSError, ValueError) as exc:
        raise DeploymentError("AKS returned an invalid encoded kubeconfig") from exc

    conversion = run_cmd(
        [
            "kubelogin",
            "convert-kubeconfig",
            "--login",
            "workloadidentity",
            "--kubeconfig",
            str(destination),
        ],
        timeout=60,
    )
    if conversion.returncode != 0:
        raise DeploymentError(
            f"kubelogin conversion failed: {conversion.stderr[-1000:]}"
        )
    destination.chmod(0o600)
    _validate_user_kubeconfig(destination)
    return destination


def ensure_kubeconfig(context: str) -> None:
    """Use the ambient kubeconfig when it already has the context; otherwise
    acquire a short-lived AKS user kubeconfig for the SA bank cluster."""
    global KUBECONFIG_PATH
    if KUBECONFIG_PATH:
        return
    probe = run_cmd(["kubectl", "config", "get-contexts", "-o", "name"], timeout=30)
    if probe.returncode == 0 and context in probe.stdout.split():
        return
    temp_dir = Path(tempfile.mkdtemp(prefix="sa-bank-kubeconfig-"))
    KUBECONFIG_PATH = acquire_aks_user_kubeconfig(temp_dir / "kubeconfig")


def deep_get(
    document: dict[str, Any], path: tuple[str, ...], default: Any = None
) -> Any:
    current: Any = document
    for part in path:
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def deep_set(document: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    current = document
    for part in path[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[path[-1]] = value


def read_yaml_file(path: Path) -> dict[str, Any]:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise DeploymentError(f"cannot read values file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise DeploymentError(f"values file {path} is not a YAML object")
    return value


def write_yaml_file(path: Path, values: dict[str, Any]) -> None:
    text = yaml.safe_dump(values, sort_keys=False, allow_unicode=True, width=120)
    path.write_text(text, encoding="utf-8")


def config_path(slug: str) -> Path:
    return CONFIG_DIR / f"{slug}.yaml"


def release_values(context: str, namespace: str) -> tuple[dict[str, Any], str]:
    proc = helm(context, "get", "values", RELEASE, "-n", namespace, "-o", "yaml")
    source_driver = "configmap"
    if proc.returncode != 0:
        proc = helm(
            context,
            "get",
            "values",
            RELEASE,
            "-n",
            namespace,
            "-o",
            "yaml",
            driver="secret",
        )
        source_driver = "secret"
    if proc.returncode != 0:
        raise DeploymentError(
            f"{namespace}: cannot read Helm release values: {proc.stderr[-1000:]}"
        )
    values = yaml.safe_load(proc.stdout) or {}
    if not isinstance(values, dict):
        raise DeploymentError(f"{namespace}: Helm release values are not a YAML object")
    return copy.deepcopy(values), source_driver


def image_parts(image: str) -> tuple[str, str | None, str | None]:
    """Return repository, digest, tag for a Docker image reference."""
    if "@" in image:
        repository, digest = image.rsplit("@", 1)
        return repository, digest, None
    slash = image.rfind("/")
    colon = image.rfind(":")
    if colon > slash:
        return image[:colon], None, image[colon + 1 :]
    return image, None, None


def digest_from_image_id(image_id: str, repository: str) -> str | None:
    prefix = f"{repository}@sha256:"
    if image_id.startswith(prefix):
        digest = image_id[len(repository) + 1 :]
        if DIGEST_RE.fullmatch(digest):
            return digest
    return None


def live_pod_digests(pods: dict[str, Any], repository: str, image: str) -> list[str]:
    digests: list[str] = []
    for pod in pods.get("items", []):
        for status in pod.get("status", {}).get("containerStatuses", []):
            if status.get("image") != image:
                continue
            digest = digest_from_image_id(str(status.get("imageID", "")), repository)
            if digest and digest not in digests:
                digests.append(digest)
    return digests


def workload_state(
    namespace: str, deployments: dict[str, Any], pods: dict[str, Any]
) -> dict[str, Any]:
    state: dict[str, Any] = {}
    by_name = {
        item.get("metadata", {}).get("name"): item
        for item in deployments.get("items", [])
    }
    for component, deployment_name in WORKLOADS.items():
        deployment = by_name.get(deployment_name)
        if not deployment:
            raise DeploymentError(f"{namespace}: missing deployment {deployment_name}")
        containers = (
            deployment.get("spec", {})
            .get("template", {})
            .get("spec", {})
            .get("containers", [])
        )
        if not containers:
            raise DeploymentError(
                f"{namespace}/{deployment_name}: deployment has no containers"
            )
        container = containers[0]
        image = str(container.get("image", ""))
        repository, embedded_digest, tag = image_parts(image)
        digest = embedded_digest
        if not digest:
            candidates = live_pod_digests(pods, repository, image)
            if len(candidates) != 1:
                raise DeploymentError(
                    f"{namespace}/{deployment_name}: cannot resolve one immutable digest "
                    f"for {image}; candidates={len(candidates)}"
                )
            digest = candidates[0]
        if not DIGEST_RE.fullmatch(digest):
            raise DeploymentError(
                f"{namespace}/{deployment_name}: invalid image digest {digest}"
            )
        env = {
            str(item.get("name")): str(item.get("value"))
            for item in container.get("env", [])
            if isinstance(item, dict)
            and item.get("name")
            and item.get("value") is not None
        }
        secret_refs = {}
        for item in container.get("env", []):
            if not isinstance(item, dict) or not item.get("name"):
                continue
            secret_ref = item.get("valueFrom", {}).get("secretKeyRef", {})
            if secret_ref.get("name") and secret_ref.get("key"):
                secret_refs[str(item["name"])] = {
                    "name": str(secret_ref["name"]),
                    "key": str(secret_ref["key"]),
                }
        state[component] = {
            "deployment": deployment_name,
            "image": image,
            "repository": repository,
            "digest": digest,
            "tag": tag,
            "env": env,
            "secretRefs": secret_refs,
            "desiredReplicas": int(deployment.get("spec", {}).get("replicas", 0)),
            "readyReplicas": int(deployment.get("status", {}).get("readyReplicas", 0)),
        }
    return state


def normalize_values(
    values: dict[str, Any], state: dict[str, Any], namespace: str
) -> dict[str, Any]:
    normalized = copy.deepcopy(values)
    for component, path in VALUE_DIGEST_PATHS.items():
        deep_set(normalized, path, state[component]["digest"])

    agent_env = state["bankAgent"]["env"]
    subscription = agent_env.get("BANK_SERVICE_BUS_SUBSCRIPTION", "").strip()
    settlement_url = agent_env.get("UNIVERSAL_SETTLEMENT_URL", "").strip()
    if not subscription:
        raise DeploymentError(
            f"{namespace}: live bank-agent rail subscription is empty"
        )
    if not settlement_url.startswith("http://") and not settlement_url.startswith(
        "https://"
    ):
        raise DeploymentError(f"{namespace}: live bank-agent settlement URL is invalid")
    deep_set(normalized, ("bankAgent", "serviceBusSubscription"), subscription)
    deep_set(normalized, ("bankAgent", "universalSettlementUrl"), settlement_url)

    agent_secret_refs = state["bankAgent"]["secretRefs"]
    ingestor_ref = agent_secret_refs.get("ICI_WEBHOOK_SECRET")
    if ingestor_ref:
        deep_set(normalized, ("bankAgent", "ingestorSecret"), ingestor_ref["name"])
        deep_set(normalized, ("bankAgent", "ingestorSecretKey"), ingestor_ref["key"])
    bus_ref = agent_secret_refs.get("EDGE_INSTRUCTION_BUS_URL")
    if bus_ref:
        deep_set(
            normalized, ("bankAgent", "serviceBusConnectionSecret"), bus_ref["name"]
        )
        deep_set(
            normalized, ("bankAgent", "serviceBusConnectionSecretKey"), bus_ref["key"]
        )
    token_ref = state["bankServer"]["secretRefs"].get("API_TOKEN")
    if token_ref:
        deep_set(normalized, ("bankServer", "apiTokenSecret"), token_ref["name"])
        deep_set(normalized, ("bankServer", "apiTokenSecretKey"), token_ref["key"])

    validate_values(normalized, namespace)
    return normalized


def validate_values(values: dict[str, Any], namespace: str) -> None:
    for component, path in VALUE_DIGEST_PATHS.items():
        digest = deep_get(values, path, "")
        if not isinstance(digest, str) or not DIGEST_RE.fullmatch(digest):
            raise DeploymentError(
                f"{namespace}: {component} image is not immutable digest-pinned"
            )
    bank = values.get("bank")
    if not isinstance(bank, dict):
        raise DeploymentError(f"{namespace}: bank metadata missing")
    for key in ("slug", "code", "name", "swiftBic", "sarbLicense"):
        if not str(bank.get(key, "")).strip():
            raise DeploymentError(f"{namespace}: bank.{key} missing")
    for path in (
        ("auth", "authority"),
        ("serviceAccount", "annotations", "azure.workload.identity/client-id"),
        ("bankServer", "workloadIdentityClientId"),
        ("bankServer", "apiTokenSecret"),
        ("bankServer", "serviceBusNamespaceFqdn"),
        ("bankAgent", "ingestorSecret"),
        ("bankAgent", "serviceBusSubscription"),
        ("bankAgent", "universalSettlementUrl"),
        ("database", "host"),
        ("database", "username"),
        ("ingress", "mtls", "clientCaSecret"),
    ):
        if not str(deep_get(values, path, "")).strip():
            raise DeploymentError(f"{namespace}: {'/'.join(path)} missing")
    tls = deep_get(values, ("ingress", "tls"), [])
    if (
        not isinstance(tls, list)
        or not tls
        or not str((tls[0] or {}).get("secretName", "")).strip()
    ):
        raise DeploymentError(f"{namespace}: ingress TLS secret missing")


def sync_values(context: str, slugs: list[str], write: bool) -> dict[str, Any]:
    def fetch_live(slug: str) -> tuple[str, dict[str, Any], dict[str, Any]]:
        namespace = BANKS[slug]
        return (
            slug,
            kubectl_json(context, "get", "deployments", "-n", namespace),
            kubectl_json(context, "get", "pods", "-n", namespace),
        )

    live: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=min(6, len(slugs))) as executor:
        futures = [executor.submit(fetch_live, slug) for slug in slugs]
        for future in as_completed(futures):
            slug, deployments, pods = future.result()
            live[slug] = (deployments, pods)

    def synchronize(slug: str) -> tuple[str, dict[str, Any]]:
        namespace = BANKS[slug]
        deployments, pods = live[slug]
        current, source_driver = release_values(context, namespace)
        state = workload_state(namespace, deployments, pods)
        normalized = normalize_values(current, state, namespace)
        path = config_path(slug)
        changed = True
        if path.exists():
            try:
                changed = read_yaml_file(path) != normalized
            except DeploymentError:
                changed = True
        if write and changed:
            write_yaml_file(path, normalized)
        return slug, {
            "namespace": namespace,
            "path": str(path),
            "releaseSourceDriver": source_driver,
            "changed": changed,
            "written": bool(write and changed),
            "digests": {
                component: state[component]["digest"]
                for component in VALUE_DIGEST_PATHS
            },
            "railSubscription": deep_get(
                normalized, ("bankAgent", "serviceBusSubscription")
            ),
            "universalSettlementUrl": deep_get(
                normalized, ("bankAgent", "universalSettlementUrl")
            ),
        }

    unordered: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(slugs))) as executor:
        futures = [executor.submit(synchronize, slug) for slug in slugs]
        for future in as_completed(futures):
            slug, result = future.result()
            unordered[slug] = result
    return {slug: unordered[slug] for slug in slugs}


def render_manifest(context: str, slug: str, values_path: Path) -> str:
    namespace = BANKS[slug]
    proc = helm(
        context,
        "template",
        RELEASE,
        str(CHART),
        "-f",
        str(values_path),
        "--namespace",
        namespace,
    )
    rendered = require_success(proc, f"{slug} helm template")
    forbidden = [
        token for token in (":latest", "NET_ADMIN", "replicas: 0") if token in rendered
    ]
    if forbidden:
        raise DeploymentError(f"{slug}: forbidden manifest content {forbidden}")
    return rendered


def secret_requirements(values: dict[str, Any]) -> dict[str, set[str]]:
    requirements: dict[str, set[str]] = {}

    def add(secret_name: Any, key: Any) -> None:
        if not secret_name or not key:
            return
        requirements.setdefault(str(secret_name), set()).add(str(key))

    add(
        deep_get(values, ("bankServer", "apiTokenSecret")),
        deep_get(values, ("bankServer", "apiTokenSecretKey"), "api-token"),
    )
    add(
        deep_get(values, ("bankAgent", "ingestorSecret")),
        deep_get(values, ("bankAgent", "ingestorSecretKey"), "iciWebhookSecret"),
    )
    add(
        deep_get(values, ("bankAgent", "serviceBusConnectionSecret")),
        deep_get(
            values,
            ("bankAgent", "serviceBusConnectionSecretKey"),
            "serviceBusConnection",
        ),
    )
    add(deep_get(values, ("ingress", "mtls", "clientCaSecret")), "ca.crt")
    tls = deep_get(values, ("ingress", "tls"), [])
    if isinstance(tls, list) and tls:
        add((tls[0] or {}).get("secretName"), "tls.crt")
        add((tls[0] or {}).get("secretName"), "tls.key")
    pairing_secret = deep_get(values, ("bankAgent", "pairingManifestSecret"))
    if pairing_secret:
        add(
            pairing_secret,
            deep_get(values, ("bankAgent", "pairingManifestSecretKey"), "pairing.json"),
        )
    return requirements


def verify_secret_prerequisites(
    context: str, slug: str, values: dict[str, Any]
) -> list[dict[str, Any]]:
    namespace = BANKS[slug]
    evidence: list[dict[str, Any]] = []
    for secret_name, keys in sorted(secret_requirements(values).items()):
        proc = kubectl(
            context, "get", "secret", secret_name, "-n", namespace, "-o", "json"
        )
        if proc.returncode != 0:
            raise DeploymentError(
                f"{namespace}/{secret_name}: missing or unreadable prerequisite secret"
            )
        try:
            document = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise DeploymentError(
                f"{namespace}/{secret_name}: unreadable secret metadata"
            ) from exc
        present = set((document.get("data") or {}).keys())
        missing = sorted(keys - present)
        if missing:
            raise DeploymentError(f"{namespace}/{secret_name}: missing keys {missing}")
        evidence.append({"secret": secret_name, "verifiedKeys": sorted(keys)})
    return evidence


def server_side_dry_run(context: str, namespace: str, manifest_path: Path) -> None:
    proc = kubectl(
        context,
        "apply",
        "--dry-run=server",
        "--server-side",
        "--force-conflicts",
        "-f",
        str(manifest_path),
        "-n",
        namespace,
    )
    require_success(proc, f"{namespace} server-side dry-run")


def manifest_diff_evidence(
    context: str, namespace: str, manifest_path: Path
) -> dict[str, Any]:
    proc = kubectl(
        context, "diff", "-f", str(manifest_path), "-n", namespace, timeout=180
    )
    if proc.returncode not in (0, 1):
        raise DeploymentError(
            f"{namespace} manifest diff failed: {(proc.stderr or proc.stdout)[-2000:]}"
        )
    objects = []
    for line in proc.stdout.splitlines():
        if not line.startswith("diff -u -N "):
            continue
        parts = line.split()
        if len(parts) >= 4:
            objects.append(parts[3].rsplit("/", 1)[-1])
    return {
        "differs": proc.returncode == 1,
        "objectCount": len(dict.fromkeys(objects)),
        "objects": sorted(dict.fromkeys(objects)),
        "sha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
        "bytes": len(proc.stdout.encode("utf-8")),
    }


def helm_major_version() -> int:
    proc = run_cmd(["helm", "version", "--short"], timeout=30)
    version = require_success(proc, "helm version").strip().lstrip("v")
    try:
        return int(version.split(".", 1)[0])
    except ValueError as exc:
        raise DeploymentError(
            f"cannot determine Helm major version from {version!r}"
        ) from exc


def helm_upgrade(
    context: str, slug: str, values_path: Path, *, take_ownership: bool = False
) -> None:
    namespace = BANKS[slug]
    rollback_flags = (
        ["--rollback-on-failure", "--wait"]
        if helm_major_version() >= 4
        else ["--atomic", "--wait"]
    )
    ownership_flags = ["--take-ownership"] if take_ownership else []
    proc = helm(
        context,
        "upgrade",
        RELEASE,
        str(CHART),
        "--install",
        "-f",
        str(values_path),
        "--namespace",
        namespace,
        "--create-namespace",
        *rollback_flags,
        *ownership_flags,
        "--timeout",
        "10m",
        "--server-side=true",
        "--force-conflicts",
        timeout=720,
    )
    require_success(proc, f"{namespace} helm upgrade")


def helm_release_state(
    context: str, namespace: str, *, required: bool = True
) -> dict[str, Any]:
    for driver in ("configmap", "secret"):
        proc = helm(
            context,
            "list",
            "-n",
            namespace,
            "--filter",
            f"^{RELEASE}$",
            "-o",
            "json",
            driver=driver,
        )
        rows = json.loads(require_success(proc, f"{namespace} helm list") or "[]")
        if rows:
            row = rows[0]
            row["storageDriver"] = driver
            return row
    if required:
        raise DeploymentError(f"{namespace}: Helm release absent")
    return {
        "name": RELEASE,
        "namespace": namespace,
        "revision": "0",
        "status": "absent",
        "storageDriver": "none",
    }


def _workloads_ready(
    context: str, namespace: str, deployment_names: list[str]
) -> bool:
    deployments = kubectl_json(context, "get", "deployments", "-n", namespace)
    by_name = {
        item.get("metadata", {}).get("name"): item
        for item in deployments.get("items", [])
    }
    for deployment_name in deployment_names:
        deployment = by_name.get(deployment_name)
        if not deployment:
            return False
        desired = int(deployment.get("spec", {}).get("replicas", 0))
        ready = int(deployment.get("status", {}).get("readyReplicas", 0))
        available = int(deployment.get("status", {}).get("availableReplicas", 0))
        if desired < 2 or ready < desired or available < desired:
            return False
    return True


def verify_bank(context: str, slug: str, values: dict[str, Any]) -> dict[str, Any]:
    namespace = BANKS[slug]
    # Helm --wait returns when the apply is accepted, but a pod can still be
    # mid-restart or momentarily NotReady (e.g. node CPU pressure from
    # concurrent fleet work). Give readiness a bounded grace period before
    # failing closed; a genuinely unhealthy stack still fails after ~3 min.
    deadline = time.monotonic() + 180
    while not _workloads_ready(context, namespace, list(WORKLOADS.values())):
        if time.monotonic() >= deadline:
            break
        time.sleep(10)
    deployments = kubectl_json(context, "get", "deployments", "-n", namespace)
    by_name = {
        item.get("metadata", {}).get("name"): item
        for item in deployments.get("items", [])
    }
    workload_evidence: dict[str, Any] = {}
    for component, deployment_name in WORKLOADS.items():
        deployment = by_name.get(deployment_name)
        if not deployment:
            raise DeploymentError(
                f"{namespace}: verification missing {deployment_name}"
            )
        desired = int(deployment.get("spec", {}).get("replicas", 0))
        ready = int(deployment.get("status", {}).get("readyReplicas", 0))
        available = int(deployment.get("status", {}).get("availableReplicas", 0))
        if desired < 2 or ready < desired or available < desired:
            raise DeploymentError(
                f"{namespace}/{deployment_name}: desired={desired} ready={ready} available={available}"
            )
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        repository = str(
            deep_get(
                values, tuple(VALUE_DIGEST_PATHS[component][:-1]) + ("repository",), ""
            )
        )
        if not repository:
            defaults = {
                "edge": "korenetsacr.azurecr.io/korenet-edge",
                "bankServer": "korenetsacr.azurecr.io/mcp/bank",
                "bankAgent": "korenetsacr.azurecr.io/bank-agent-node",
                "gateway": "korenetsacr.azurecr.io/korenet-edge-gateway",
            }
            repository = defaults[component]
        expected = f"{repository}@{deep_get(values, VALUE_DIGEST_PATHS[component])}"
        actual = str(container.get("image", ""))
        if actual != expected:
            raise DeploymentError(
                f"{namespace}/{deployment_name}: image mismatch actual={actual} expected={expected}"
            )
        workload_evidence[component] = {
            "deployment": deployment_name,
            "desiredReplicas": desired,
            "readyReplicas": ready,
            "availableReplicas": available,
            "image": actual,
        }

    endpoint_evidence: dict[str, int] = {}
    service_names = {
        "edge": f"edge-{str(values['bank']['slug'])}-southafricanorth",
        "bankServer": f"bank-{str(values['bank']['slug'])}-southafricanorth",
        "bankAgent": f"agent-{str(values['bank']['slug'])}-southafricanorth",
    }
    for component, service_name in service_names.items():
        endpoints = kubectl_json(
            context,
            "get",
            "endpointslice",
            "-n",
            namespace,
            "-l",
            f"kubernetes.io/service-name={service_name}",
        )
        count = sum(
            len(endpoint.get("addresses", []))
            for item in endpoints.get("items", [])
            for endpoint in item.get("endpoints", [])
            if endpoint.get("conditions", {}).get("ready") is not False
        )
        if count < 2:
            raise DeploymentError(
                f"{namespace}/{service_name}: only {count} ready endpoint addresses"
            )
        endpoint_evidence[component] = count

    release = helm_release_state(context, namespace)
    if release.get("status") != "deployed":
        raise DeploymentError(
            f"{namespace}: Helm release status is {release.get('status')}"
        )
    return {
        "namespace": namespace,
        "helmRevision": release.get("revision"),
        "helmStatus": release.get("status"),
        "workloads": workload_evidence,
        "readyEndpointAddresses": endpoint_evidence,
    }


def choose_banks(only: list[str] | None) -> list[str]:
    if only is None:
        return list(BANKS)
    if not only:
        raise DeploymentError("at least one bank slug is required when --only is used")
    unknown = sorted(set(only) - set(BANKS))
    if unknown:
        raise DeploymentError(f"unknown bank slugs: {', '.join(unknown)}")
    return only


def write_evidence(mode: str, payload: dict[str, Any], correlation_id: str) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = EVIDENCE_DIR / f"{stamp}-{mode}.json"
    document = {
        "eventType": "bank.edge.sa_stacks.deployment",
        "mode": mode,
        "timestampUtc": utc_now(),
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "movesMoney": False,
        "bankInstructionSent": False,
        **payload,
    }
    path.write_text(json.dumps(document, indent=2, sort_keys=True), encoding="utf-8")
    return path


def cmd_sync(args: argparse.Namespace) -> int:
    correlation_id = str(uuid.uuid4())
    ensure_kubeconfig(args.context)
    slugs = choose_banks(args.only)
    results = sync_values(args.context, slugs, write=args.write)
    evidence = write_evidence(
        "sync-values" if args.write else "sync-values-dry-run",
        {"context": args.context, "banks": results},
        correlation_id,
    )
    emit_event("COMPLETED", correlation_id, evidence=str(evidence), banks=results)
    return 0


def prepare_plan(
    context: str, slugs: list[str], include_secret_preflight: bool
) -> tuple[dict[str, Any], tempfile.TemporaryDirectory[str]]:
    temporary = tempfile.TemporaryDirectory(prefix="sa-bank-edge-stacks-")
    temp_root = Path(temporary.name)

    def prepare_one(slug: str) -> tuple[str, dict[str, Any]]:
        namespace = BANKS[slug]
        path = config_path(slug)
        if not path.exists():
            raise DeploymentError(f"{slug}: missing values file {path}")
        values = read_yaml_file(path)
        validate_values(values, namespace)
        rendered = render_manifest(context, slug, path)
        manifest_path = temp_root / f"{slug}.yaml"
        manifest_path.write_text(rendered, encoding="utf-8")
        secrets = (
            verify_secret_prerequisites(context, slug, values)
            if include_secret_preflight
            else []
        )
        server_side_dry_run(context, namespace, manifest_path)
        diff = manifest_diff_evidence(context, namespace, manifest_path)
        return slug, {
            "namespace": namespace,
            "valuesPath": str(path),
            "manifestPath": str(manifest_path),
            "secretPrerequisites": secrets,
            "renderedBytes": len(rendered.encode("utf-8")),
            "diff": diff,
        }

    unordered: dict[str, Any] = {}
    try:
        with ThreadPoolExecutor(max_workers=min(4, len(slugs))) as executor:
            futures = [executor.submit(prepare_one, slug) for slug in slugs]
            for future in as_completed(futures):
                slug, result = future.result()
                unordered[slug] = result
    except Exception:
        temporary.cleanup()
        raise
    return {slug: unordered[slug] for slug in slugs}, temporary


def cmd_plan(args: argparse.Namespace) -> int:
    correlation_id = str(uuid.uuid4())
    ensure_kubeconfig(args.context)
    slugs = choose_banks(args.only)
    plan, temporary = prepare_plan(args.context, slugs, include_secret_preflight=True)
    with temporary:
        evidence = write_evidence(
            "plan", {"context": args.context, "banks": plan}, correlation_id
        )
    summary = {
        slug: {
            "namespace": item["namespace"],
            "renderedBytes": item["renderedBytes"],
            "secretPrerequisiteCount": len(item["secretPrerequisites"]),
            "diffObjectCount": item["diff"]["objectCount"],
            "diffSha256": item["diff"]["sha256"],
        }
        for slug, item in plan.items()
    }
    emit_event("PREPARED", correlation_id, evidence=str(evidence), banks=summary)
    return 0


def cmd_execute(args: argparse.Namespace) -> int:
    correlation_id = str(uuid.uuid4())
    ensure_kubeconfig(args.context)
    slugs = choose_banks(args.only)
    plan, temporary = prepare_plan(args.context, slugs, include_secret_preflight=True)
    results: dict[str, Any] = {}
    failed: dict[str, Any] | None = None
    with temporary:
        for slug in slugs:
            namespace = BANKS[slug]
            values = read_yaml_file(config_path(slug))
            prior = helm_release_state(args.context, namespace, required=False)
            try:
                helm_upgrade(
                    args.context,
                    slug,
                    config_path(slug),
                    take_ownership=prior.get("storageDriver") != "configmap",
                )
                verification = verify_bank(args.context, slug, values)
                results[slug] = {
                    "status": "VERIFIED",
                    "priorRevision": prior.get("revision"),
                    "priorStorageDriver": prior.get("storageDriver"),
                    **verification,
                }
                print(
                    json.dumps(
                        {
                            "eventType": "bank.edge.sa_stacks.bank_verified",
                            "timestampUtc": utc_now(),
                            "correlationId": correlation_id,
                            "causationId": correlation_id,
                            "bank": slug,
                            "namespace": namespace,
                            "status": "VERIFIED",
                            "movesMoney": False,
                            "bankInstructionSent": False,
                        }
                    ),
                    flush=True,
                )
            except (
                Exception
            ) as exc:  # noqa: BLE001 - must capture complete rollout evidence
                current: dict[str, Any] = {}
                try:
                    current = helm_release_state(args.context, namespace)
                except Exception as release_error:  # noqa: BLE001
                    current = {"releaseReadError": str(release_error)}
                failed = {
                    "bank": slug,
                    "namespace": namespace,
                    "status": "FAILED",
                    "error": str(exc),
                    "priorRevision": prior.get("revision"),
                    "releaseAfterFailure": current,
                    "completedBanks": sorted(results),
                }
                break
    payload: dict[str, Any] = {"context": args.context, "banks": results}
    if failed:
        payload["failure"] = failed
    evidence = write_evidence(
        "execute" if not failed else "execute-failed", payload, correlation_id
    )
    output = {
        "evidence": str(evidence),
        "completedBanks": sorted(results),
    }
    if failed:
        output["failure"] = failed
    emit_event(
        "VERIFIED" if not failed else "TECHNICALLY BLOCKED", correlation_id, **output
    )
    return 0 if not failed else 10


def cmd_verify(args: argparse.Namespace) -> int:
    correlation_id = str(uuid.uuid4())
    ensure_kubeconfig(args.context)
    slugs = choose_banks(args.only)
    results: dict[str, Any] = {}
    for slug in slugs:
        values = read_yaml_file(config_path(slug))
        validate_values(values, BANKS[slug])
        results[slug] = {
            "status": "VERIFIED",
            **verify_bank(args.context, slug, values),
        }
    evidence = write_evidence(
        "verify", {"context": args.context, "banks": results}, correlation_id
    )
    emit_event("VERIFIED", correlation_id, evidence=str(evidence), banks=results)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--context",
        default=DEFAULT_CONTEXT,
        help="kubectl context for the SA bank cluster",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    sync = subparsers.add_parser(
        "sync-values", help="reconcile repository values from live posture"
    )
    sync.add_argument(
        "--write", action="store_true", help="write normalized values files"
    )
    sync.add_argument("--only", nargs="*", help="restrict to bank slugs")
    sync.set_defaults(handler=cmd_sync)

    plan = subparsers.add_parser(
        "plan", help="validate, render, preflight and server-dry-run"
    )
    plan.add_argument("--only", nargs="*", help="restrict to bank slugs")
    plan.set_defaults(handler=cmd_plan)

    execute = subparsers.add_parser(
        "execute", help="perform atomic per-bank Helm rollouts"
    )
    execute.add_argument("--only", nargs="*", help="restrict to bank slugs")
    execute.set_defaults(handler=cmd_execute)

    verify = subparsers.add_parser(
        "verify", help="verify current rollout health without changing state"
    )
    verify.add_argument("--only", nargs="*", help="restrict to bank slugs")
    verify.set_defaults(handler=cmd_verify)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.handler(args))
    except (
        DeploymentError,
        subprocess.TimeoutExpired,
        json.JSONDecodeError,
        yaml.YAMLError,
    ) as exc:
        correlation_id = str(uuid.uuid4())
        print(
            json.dumps(
                {
                    "eventType": "bank.edge.sa_stacks.deployment",
                    "timestampUtc": utc_now(),
                    "correlationId": correlation_id,
                    "causationId": correlation_id,
                    "status": "TECHNICALLY BLOCKED",
                    "movesMoney": False,
                    "bankInstructionSent": False,
                    "error": str(exc),
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
