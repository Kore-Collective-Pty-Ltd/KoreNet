#!/usr/bin/env python3
"""Governed, shadow-only rollout for the seven South African bank observers."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from base64 import b64decode
from datetime import datetime, timezone
from ipaddress import IPv4Address
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import yaml

RUNBOOK_ID = "RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
AKS_API_VERSION = "2024-10-01"
AZURE_DNS_API_VERSION = "2018-05-01"
DEFAULT_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
DEFAULT_RESOURCE_GROUP = "rg-korenet-banks-southafricanorth"
DEFAULT_CLUSTER_NAME = "aks-korenet-banks-southafricanorth"
CHART = Path("Infrastructure/edge-nodes/helm/korenet-edge")
RELEASE = "korenet-edge"
DEPLOYMENT = "korenet-edge"
BANK_SERVER_DEPLOYMENT = "korenet-edge-bank-server"
BANK_AGENT_DEPLOYMENT = "korenet-edge-bank-agent"
GATEWAY_DEPLOYMENT = "korenet-edge-gateway"
IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/korenet-edge@sha256:[a-f0-9]{64}$")
BANK_SERVER_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/mcp/bank@sha256:[a-f0-9]{64}$"
)
BANK_AGENT_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/bank-agent-node@sha256:[a-f0-9]{64}$"
)
GATEWAY_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet-edge-gateway@sha256:[a-f0-9]{64}$"
)
SERVICE_BUS_RE = re.compile(r"^[a-z0-9-]+\.servicebus\.windows\.net$")
DNS_ZONE_ID_RE = re.compile(
    r"^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/"
    r"providers/Microsoft\.Network/dnsZones/korenet\.cloud$",
    re.I,
)
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
BANKS = {
    "absa": ("bank-absazajj", "ABSAZAJJ"),
    "standard_bank": ("bank-sbzazajj", "SBZAZAJJ"),
    "fnb": ("bank-firnzajj", "FIRNZAJJ"),
    "capitec": ("bank-cablzajj", "CABLZAJJ"),
    "investec": ("bank-iveszajj", "IVESZAJJ"),
    "nedbank": ("bank-nedszajj", "NEDSZAJJ"),
    "bidvest": ("bank-bidbzajj", "BIDBZAJJ"),
}
BANK_HOSTS = {
    "absa": "absa.edge.korenet.cloud",
    "standard_bank": "standardbank.edge.korenet.cloud",
    "fnb": "fnb.edge.korenet.cloud",
    "capitec": "capitec.edge.korenet.cloud",
    "investec": "investec.edge.korenet.cloud",
    "nedbank": "nedbank.edge.korenet.cloud",
    "bidvest": "bidvest.edge.korenet.cloud",
}
PLACEHOLDER_RE = re.compile(
    r"placeholder|replace|changeme|example|pending|thisisatestvalue",
    re.I,
)


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.observers.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "bankInstructionSent": False,
                **extra,
            },
            indent=2,
        )
    )


def run(
    args: list[str],
    *,
    input_text: str | None = None,
    timeout: int = 600,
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


def run_helm(
    args: list[str], *, timeout: int = 600
) -> subprocess.CompletedProcess[str]:
    return run(
        args,
        timeout=timeout,
        env={**os.environ, "HELM_DRIVER": "configmap"},
    )


def kubectl_arguments(kubeconfig: Path, *args: str) -> list[str]:
    return ["kubectl", "--kubeconfig", str(kubeconfig), *args]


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
            raise RuntimeError(f"{name} contains invalid characters")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}"
        "/providers/Microsoft.ContainerService/managedClusters/"
        f"{cluster_name}/listClusterUserCredential?api-version={AKS_API_VERSION}"
    )


def validate_user_kubeconfig(kubeconfig: Path) -> None:
    try:
        document = yaml.safe_load(kubeconfig.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise RuntimeError("AKS returned an unreadable kubeconfig") from exc
    if not isinstance(document, dict):
        raise RuntimeError("AKS returned an invalid kubeconfig document")
    users = document.get("users")
    if not isinstance(users, list) or not users:
        raise RuntimeError("AKS user kubeconfig contains no users")
    for entry in users:
        user = entry.get("user", {}) if isinstance(entry, dict) else {}
        if not isinstance(user, dict):
            raise RuntimeError("AKS user kubeconfig contains an invalid user")
        forbidden = {"client-certificate-data", "client-key-data", "token"} & set(user)
        if forbidden:
            raise RuntimeError(
                "AKS user kubeconfig contains embedded privileged credentials"
            )
        exec_config = user.get("exec")
        if not isinstance(exec_config, dict):
            raise RuntimeError(
                "AKS user kubeconfig has no executable authentication configuration"
            )
        command = exec_config.get("command")
        if command != "kubelogin":
            raise RuntimeError(
                "AKS user kubeconfig is not configured for kubelogin authentication"
            )


def acquire_aks_user_kubeconfig(destination: Path) -> Path:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError(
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
        raise RuntimeError("AKS user credential acquisition failed") from exc
    finally:
        credential.close()

    kubeconfigs = payload.get("kubeconfigs") if isinstance(payload, dict) else None
    if not isinstance(kubeconfigs, list) or len(kubeconfigs) != 1:
        raise RuntimeError("AKS returned an unexpected user credential response")
    encoded = kubeconfigs[0].get("value")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("AKS user credential response contains no kubeconfig")
    try:
        destination.write_bytes(b64decode(encoded, validate=True))
    except (OSError, ValueError) as exc:
        raise RuntimeError("AKS returned an invalid encoded kubeconfig") from exc

    conversion = run(
        [
            "kubelogin",
            "convert-kubeconfig",
            "--login",
            "workloadidentity",
            "--kubeconfig",
            str(destination),
        ],
        timeout=30,
    )
    if conversion.returncode != 0:
        raise RuntimeError(f"kubelogin conversion failed: {conversion.stderr[-1000:]}")
    destination.chmod(0o600)
    validate_user_kubeconfig(destination)
    return destination


def get_azure_management_token() -> str:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError(
            "azure-identity is required for Azure DNS publication"
        ) from exc
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        return credential.get_token(AZURE_MANAGEMENT_SCOPE).token
    finally:
        credential.close()


def verify_secret_prerequisites(
    kubeconfig: Path,
    bindings: dict[str, dict[str, str]],
) -> list[dict[str, object]]:
    evidence: list[dict[str, object]] = []
    for bank, (namespace, _) in BANKS.items():
        binding = bindings[bank]
        requirements = {
            binding["bankApiTokenSecret"]: {"api-token"},
            binding["tlsSecret"]: {"tls.crt", "tls.key"},
            binding["mtlsClientCaSecret"]: {"ca.crt"},
            binding["bankAgentIngestorSecret"]: {"webhook-secret"},
        }
        for secret_name, required_keys in requirements.items():
            result = run(
                kubectl_arguments(
                    kubeconfig,
                    "get",
                    "secret",
                    secret_name,
                    "-n",
                    namespace,
                    "-o",
                    "json",
                ),
                timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"{namespace}/{secret_name} is missing or unreadable"
                )
            try:
                secret = json.loads(result.stdout)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"{namespace}/{secret_name} returned invalid JSON"
                ) from exc
            present_keys = set((secret.get("data") or {}).keys())
            missing_keys = sorted(required_keys - present_keys)
            if missing_keys:
                raise RuntimeError(
                    f"{namespace}/{secret_name} is missing keys {missing_keys}"
                )
            evidence.append(
                {
                    "bank": bank,
                    "namespace": namespace,
                    "secretName": secret_name,
                    "verifiedKeys": sorted(required_keys),
                }
            )
    return evidence


def _dns_record_url(dns_zone_resource_id: str, host: str) -> str:
    suffix = ".korenet.cloud"
    if not host.endswith(suffix):
        raise RuntimeError(f"Bank gateway host is outside korenet.cloud: {host}")
    record_name = host[: -len(suffix)]
    if not re.fullmatch(r"[a-z0-9.-]+", record_name):
        raise RuntimeError(f"Bank gateway host has an invalid record name: {host}")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}{dns_zone_resource_id}/A/{record_name}"
        f"?api-version={AZURE_DNS_API_VERSION}"
    )


def read_dns_a_record(
    token: str, dns_zone_resource_id: str, host: str
) -> dict[str, Any] | None:
    request = Request(
        _dns_record_url(dns_zone_resource_id, host),
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise RuntimeError(
            f"Azure DNS read failed for {host}: HTTP {exc.code}"
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Azure DNS read failed for {host}") from exc


def write_dns_a_record(
    token: str,
    dns_zone_resource_id: str,
    host: str,
    properties: dict[str, Any],
    *,
    etag: str | None,
) -> None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "If-Match" if etag else "If-None-Match": etag or "*",
    }
    request = Request(
        _dns_record_url(dns_zone_resource_id, host),
        data=json.dumps({"properties": properties}).encode("utf-8"),
        headers=headers,
        method="PUT",
    )
    try:
        with urlopen(request, timeout=30) as response:
            response.read()
    except HTTPError as exc:
        raise RuntimeError(
            f"Azure DNS write failed for {host}: HTTP {exc.code}"
        ) from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Azure DNS write failed for {host}") from exc


def delete_dns_a_record(token: str, dns_zone_resource_id: str, host: str) -> None:
    request = Request(
        _dns_record_url(dns_zone_resource_id, host),
        headers={"Authorization": f"Bearer {token}", "If-Match": "*"},
        method="DELETE",
    )
    try:
        with urlopen(request, timeout=30) as response:
            response.read()
    except HTTPError as exc:
        if exc.code != 404:
            raise RuntimeError(
                f"Azure DNS rollback delete failed for {host}: HTTP {exc.code}"
            ) from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Azure DNS rollback delete failed for {host}") from exc


def rollback_dns_records(
    token: str,
    dns_zone_resource_id: str,
    changes: list[tuple[str, dict[str, Any] | None]],
) -> tuple[list[str], bool]:
    outcomes: list[str] = []
    complete = True
    for host, previous in reversed(changes):
        try:
            if previous is None:
                delete_dns_a_record(token, dns_zone_resource_id, host)
                outcomes.append(f"deleted newly-created {host}")
            else:
                write_dns_a_record(
                    token,
                    dns_zone_resource_id,
                    host,
                    previous["properties"],
                    etag="*",
                )
                outcomes.append(f"restored {host}")
        except Exception as exc:
            complete = False
            outcomes.append(f"FAILED to restore {host}: {exc}")
    return outcomes, complete


def validate_parameters(
    params: object,
) -> tuple[str, str, str, str, str, str, dict[str, dict[str, str]], bool, bool]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")
    image = params.get("image")
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        raise ValidationError("image must be the immutable korenet-edge ACR digest")
    bank_server_image = params.get("bankServerImage")
    if not isinstance(bank_server_image, str) or not BANK_SERVER_IMAGE_RE.fullmatch(
        bank_server_image
    ):
        raise ValidationError(
            "bankServerImage must be the immutable mcp/bank ACR digest"
        )
    bank_agent_image = params.get("bankAgentImage")
    if not isinstance(bank_agent_image, str) or not BANK_AGENT_IMAGE_RE.fullmatch(
        bank_agent_image
    ):
        raise ValidationError(
            "bankAgentImage must be the immutable bank-agent-node ACR digest"
        )
    gateway_image = params.get("gatewayImage")
    if not isinstance(gateway_image, str) or not GATEWAY_IMAGE_RE.fullmatch(
        gateway_image
    ):
        raise ValidationError(
            "gatewayImage must be the immutable korenet-edge-gateway ACR digest"
        )
    service_bus_fqdn = params.get("serviceBusNamespaceFqdn")
    if not isinstance(service_bus_fqdn, str) or not SERVICE_BUS_RE.fullmatch(
        service_bus_fqdn
    ):
        raise ValidationError("serviceBusNamespaceFqdn is invalid")
    # The public surface is post-grant: dnsZoneResourceId is only required —
    # and DNS is only published — when publishExternal is set, i.e. once the
    # bank has granted access on its side. Pre-grant the gateway stays
    # ClusterIP and no bank-named DNS exists.
    publish_external = params.get("publishExternal") is True
    dns_zone_resource_id = params.get("dnsZoneResourceId")
    if publish_external:
        if not isinstance(dns_zone_resource_id, str) or not DNS_ZONE_ID_RE.fullmatch(
            dns_zone_resource_id
        ):
            raise ValidationError(
                "dnsZoneResourceId must identify the korenet.cloud zone "
                "when publishExternal is set"
            )
    else:
        dns_zone_resource_id = ""
    bindings = params.get("bindings")
    if not isinstance(bindings, dict) or set(bindings) != set(BANKS):
        raise ValidationError(
            "bindings must contain exactly the seven approved bank slugs"
        )

    required = {
        "workloadIdentityClientId",
        "bankServerWorkloadIdentityClientId",
        "sarbLicenseReference",
        "sqlServerFqdn",
        "sqlUsername",
        "mtlsClientCaSecret",
        "tlsSecret",
        "bankApiTokenSecret",
        "bankAgentIngestorSecret",
    }
    validated: dict[str, dict[str, str]] = {}
    for bank, binding in bindings.items():
        if not isinstance(binding, dict) or set(binding) != required:
            raise ValidationError(
                f"{bank} binding must contain exactly {sorted(required)}"
            )
        values = {
            key: value for key, value in binding.items() if isinstance(value, str)
        }
        if set(values) != required or any(
            not value.strip() for value in values.values()
        ):
            raise ValidationError(f"{bank} binding values must be non-empty strings")
        if not GUID_RE.fullmatch(values["workloadIdentityClientId"]):
            raise ValidationError(f"{bank} workloadIdentityClientId is not a GUID")
        if not GUID_RE.fullmatch(values["bankServerWorkloadIdentityClientId"]):
            raise ValidationError(
                f"{bank} bankServerWorkloadIdentityClientId is not a GUID"
            )
        if PLACEHOLDER_RE.search(values["sarbLicenseReference"]):
            raise ValidationError(f"{bank} SARB reference is not verified input")
        if not values["sqlServerFqdn"].endswith(".database.windows.net"):
            raise ValidationError(f"{bank} sqlServerFqdn is not an Azure SQL FQDN")
        if PLACEHOLDER_RE.search(values["sqlUsername"]):
            raise ValidationError(f"{bank} sqlUsername is not verified input")
        validated[bank] = values
    return (
        image,
        bank_server_image,
        bank_agent_image,
        gateway_image,
        service_bus_fqdn,
        dns_zone_resource_id,
        validated,
        params.get("execute") is True,
        publish_external,
    )


def helm_arguments(
    repo_root: Path,
    bank: str,
    image: str,
    bank_server_image: str,
    bank_agent_image: str,
    gateway_image: str,
    service_bus_fqdn: str,
    binding: dict[str, str],
    *,
    template: bool,
    publish_external: bool = False,
    kubeconfig: Path | None = None,
) -> list[str]:
    namespace, _ = BANKS[bank]
    digest = image.split("@", 1)[1]
    bank_server_digest = bank_server_image.split("@", 1)[1]
    bank_agent_digest = bank_agent_image.split("@", 1)[1]
    gateway_digest = gateway_image.split("@", 1)[1]
    command = ["helm"]
    if kubeconfig is not None:
        command.extend(["--kubeconfig", str(kubeconfig)])
    command.append("template" if template else "upgrade")
    command.append(RELEASE)
    if not template:
        command.append("--install")
    command.extend(
        [
            str(repo_root / CHART),
            "-f",
            str(repo_root / "Infrastructure/edge-nodes/configs" / f"{bank}.yaml"),
            "--namespace",
            namespace,
            "--set-string",
            f"image.digest={digest}",
            "--set-string",
            f"bankServer.image.digest={bank_server_digest}",
            "--set-string",
            f"bankAgent.image.digest={bank_agent_digest}",
            "--set-string",
            f"bankAgent.ingestorSecret={binding['bankAgentIngestorSecret']}",
            "--set-string",
            f"gateway.image.digest={gateway_digest}",
            "--set-string",
            "gateway.serviceType="
            + ("LoadBalancer" if publish_external else "ClusterIP"),
            "--set-string",
            "bankServer.workloadIdentityClientId="
            + binding["bankServerWorkloadIdentityClientId"],
            "--set-string",
            f"bankServer.apiTokenSecret={binding['bankApiTokenSecret']}",
            "--set-string",
            f"bankServer.serviceBusNamespaceFqdn={service_bus_fqdn}",
            "--set-string",
            "serviceAccount.annotations.azure\\.workload\\.identity/client-id="
            + binding["workloadIdentityClientId"],
            "--set-string",
            f"bank.sarbLicense={binding['sarbLicenseReference']}",
            "--set-string",
            f"database.host={binding['sqlServerFqdn']}",
            "--set-string",
            f"database.username={binding['sqlUsername']}",
            "--set-string",
            "auth.authority=https://login.microsoftonline.com/"
            "c44685be-fd01-4433-a3b6-c46d3e11b82c/v2.0",
            "--set-string",
            f"ingress.mtls.clientCaSecret={binding['mtlsClientCaSecret']}",
            "--set-string",
            f"ingress.tls[0].secretName={binding['tlsSecret']}",
        ]
    )
    if not template:
        command.extend(["--atomic", "--wait", "--timeout", "10m"])
    return command


def last_revision(namespace: str, kubeconfig: Path) -> int | None:
    result = run_helm(
        [
            "helm",
            "--kubeconfig",
            str(kubeconfig),
            "history",
            RELEASE,
            "--namespace",
            namespace,
            "--output",
            "json",
        ]
    )
    if result.returncode != 0:
        return None
    rows = json.loads(result.stdout)
    return int(rows[-1]["revision"]) if rows else None


def rollback(updated: list[tuple[str, int | None]], kubeconfig: Path) -> list[str]:
    outcomes: list[str] = []
    for namespace, revision in reversed(updated):
        if revision is None:
            result = run_helm(
                [
                    "helm",
                    "--kubeconfig",
                    str(kubeconfig),
                    "uninstall",
                    RELEASE,
                    "--namespace",
                    namespace,
                ]
            )
            outcomes.append(f"uninstall {namespace}: {result.returncode}")
        else:
            result = run_helm(
                [
                    "helm",
                    "--kubeconfig",
                    str(kubeconfig),
                    "rollback",
                    RELEASE,
                    str(revision),
                    "--namespace",
                    namespace,
                    "--wait",
                    "--timeout",
                    "10m",
                ]
            )
            outcomes.append(f"rollback {namespace} to {revision}: {result.returncode}")
    return outcomes


def verify_workload(
    kubeconfig: Path,
    namespace: str,
    deployment_name: str,
    service_name: str,
    service_port: int,
    readiness_path: str,
    expected_image: str,
    self_probe: bool = False,
) -> dict[str, Any]:
    deployment_result = run(
        kubectl_arguments(
            kubeconfig,
            "get",
            "deployment",
            deployment_name,
            "-n",
            namespace,
            "-o",
            "json",
        )
    )
    if deployment_result.returncode != 0:
        raise RuntimeError(deployment_result.stderr[-2000:])
    deployment = json.loads(deployment_result.stdout)
    desired = int(deployment["spec"].get("replicas", 0))
    ready = int(deployment.get("status", {}).get("readyReplicas", 0))
    actual_image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
    # Freshly upgraded pods can flap readiness transiently after helm --wait
    # returns; poll instead of trusting a single sample before declaring failure.
    for _attempt in range(12):
        if desired >= 2 and ready >= desired:
            break
        time.sleep(15)
        refresh = run(
            kubectl_arguments(
                kubeconfig,
                "get",
                "deployment",
                deployment_name,
                "-n",
                namespace,
                "-o",
                "json",
            )
        )
        if refresh.returncode != 0:
            continue
        deployment = json.loads(refresh.stdout)
        ready = int(deployment.get("status", {}).get("readyReplicas", 0))
    if desired < 2 or ready < desired:
        raise RuntimeError(
            f"{namespace}/{deployment_name} has desired={desired}, ready={ready}"
        )
    if actual_image != expected_image:
        raise RuntimeError(
            f"{namespace}/{deployment_name} image mismatch: {actual_image}"
        )

    endpoints_result = run(
        kubectl_arguments(
            kubeconfig,
            "get",
            "endpointslice",
            "-n",
            namespace,
            "-l",
            f"kubernetes.io/service-name={service_name}",
            "-o",
            "json",
        )
    )
    if endpoints_result.returncode != 0:
        raise RuntimeError(endpoints_result.stderr[-2000:])
    endpoint_slices = json.loads(endpoints_result.stdout)
    addresses = sum(
        len(endpoint.get("addresses", []))
        for item in endpoint_slices.get("items", [])
        for endpoint in item.get("endpoints", [])
        if endpoint.get("conditions", {}).get("ready") is not False
    )
    if addresses < 2:
        raise RuntimeError(
            f"{namespace}/{service_name} has only {addresses} ready endpoint addresses"
        )

    if readiness_path and self_probe:
        # The bank-agent egress policy does not admit gateway pods, so probe
        # readiness from inside the workload's own pod over loopback — the
        # same endpoint its readiness probe already exercises.
        selector = deployment["spec"]["selector"]["matchLabels"]
        label_selector = ",".join(
            f"{key}={value}" for key, value in selector.items()
        )
        pod_result = run(
            kubectl_arguments(
                kubeconfig,
                "get",
                "pods",
                "-n",
                namespace,
                "-l",
                label_selector,
                "--field-selector=status.phase=Running",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            )
        )
        probe_pod = pod_result.stdout.strip() if pod_result.returncode == 0 else ""
        if not probe_pod:
            raise RuntimeError(
                f"{namespace}/{deployment_name}: no running pod for readiness probe"
            )
        health_result = None
        for _attempt in range(6):
            try:
                health_result = run(
                    kubectl_arguments(
                        kubeconfig,
                        "exec",
                        probe_pod,
                        "-n",
                        namespace,
                        "--",
                        "python3",
                        "-c",
                        "import sys,urllib.request;"
                        "r=urllib.request.urlopen("
                        f"'http://localhost:8080{readiness_path}',timeout=10);"
                        "sys.exit(0 if r.status==200 else 1)",
                    ),
                    timeout=60,
                )
            except subprocess.TimeoutExpired:
                health_result = None
            if health_result is not None and health_result.returncode == 0:
                break
            time.sleep(10)
        if health_result is None or health_result.returncode != 0:
            raise RuntimeError(
                f"{namespace}/{service_name} readiness probe failed: "
                f"{(health_result.stderr if health_result else '')[-1000:]}"
            )
    elif readiness_path:
        # The edge/bank-server NetworkPolicies admit only gateway pods (and
        # same-namespace workloads) on the data port, so the Kubernetes API
        # service-proxy path is firewalled by design. Probe readiness from
        # inside the cluster through the gateway pod instead — it is the
        # sanctioned in-cluster client for these services.
        gateway_pod_result = run(
            kubectl_arguments(
                kubeconfig,
                "get",
                "pods",
                "-n",
                namespace,
                "-l",
                "app.kubernetes.io/name=korenet-edge-gateway",
                "--field-selector=status.phase=Running",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            )
        )
        gateway_pod = gateway_pod_result.stdout.strip() if gateway_pod_result.returncode == 0 else ""
        if not gateway_pod:
            raise RuntimeError(
                f"{namespace}: no running gateway pod available for readiness probe"
            )
        # Retry inside a single exec session: per-attempt kubectl exec setup on
        # this cluster is slow enough to consume the entire probe budget by
        # itself, so one in-pod loop is materially more reliable.
        probe_url = f"http://{service_name}:{service_port}{readiness_path}"
        inpod_loop = (
            "i=0; "
            "while [ $i -lt 40 ]; do "
            f"wget -q -O /dev/null --timeout=8 '{probe_url}' && exit 0; "
            "i=$((i+1)); sleep 5; "
            "done; exit 1"
        )
        health_result = None
        for _attempt in range(3):
            try:
                health_result = run(
                    kubectl_arguments(
                        kubeconfig,
                        "exec",
                        gateway_pod,
                        "-n",
                        namespace,
                        "--",
                        "sh",
                        "-c",
                        inpod_loop,
                    ),
                    timeout=280,
                )
            except subprocess.TimeoutExpired:
                health_result = None
            if health_result is not None and health_result.returncode == 0:
                break
            time.sleep(10)
        if health_result is None or health_result.returncode != 0:
            raise RuntimeError(
                f"{namespace}/{service_name} readiness probe failed: "
                f"{(health_result.stderr if health_result else '')[-1000:]}"
            )
    return {
        "deployment": deployment_name,
        "service": service_name,
        "namespace": namespace,
        "desiredReplicas": desired,
        "readyReplicas": ready,
        "readyEndpointAddresses": addresses,
        "image": actual_image,
    }


def verify_bank(
    kubeconfig: Path,
    bank: str,
    namespace: str,
    image: str,
    bank_server_image: str,
    bank_agent_image: str,
    gateway_image: str,
    publish_external: bool,
) -> dict[str, Any]:
    slug = bank.replace("_", "-")
    edge = verify_workload(
        kubeconfig,
        namespace,
        DEPLOYMENT,
        f"edge-{slug}-southafricanorth",
        8443,
        "/health/ready",
        image,
    )
    bank_server = verify_workload(
        kubeconfig,
        namespace,
        BANK_SERVER_DEPLOYMENT,
        f"bank-{slug}-southafricanorth",
        8080,
        "/readyz",
        bank_server_image,
    )
    bank_agent = verify_workload(
        kubeconfig,
        namespace,
        BANK_AGENT_DEPLOYMENT,
        f"agent-{slug}-southafricanorth",
        8080,
        "/health/ready",
        bank_agent_image,
        self_probe=True,
    )
    gateway_service = f"{RELEASE}-gateway"
    gateway = verify_workload(
        kubeconfig,
        namespace,
        GATEWAY_DEPLOYMENT,
        gateway_service,
        443,
        "",
        gateway_image,
    )
    service_result = run(
        kubectl_arguments(
            kubeconfig,
            "get",
            "service",
            gateway_service,
            "-n",
            namespace,
            "-o",
            "json",
        )
    )
    if service_result.returncode != 0:
        raise RuntimeError(service_result.stderr[-2000:])
    service = json.loads(service_result.stdout)
    service_type = service.get("spec", {}).get("type")
    if publish_external:
        ingress = service.get("status", {}).get("loadBalancer", {}).get("ingress", [])
        addresses = [item.get("ip") or item.get("hostname") for item in ingress]
        external_address = next((address for address in addresses if address), None)
        if service_type != "LoadBalancer" or not external_address:
            raise RuntimeError(
                f"{namespace}/{gateway_service} expected published LoadBalancer "
                f"address, got type={service_type}"
            )
        gateway["externalAddress"] = external_address
    else:
        # Pre-grant: the public surface must NOT exist. A LoadBalancer here is
        # a finding, not a convenience — it means bank-named exposure went up
        # without a grant.
        if service_type != "ClusterIP":
            raise RuntimeError(
                f"{namespace}/{gateway_service} must be ClusterIP pre-grant, "
                f"got {service_type}"
            )
        gateway["externalAddress"] = None
    return {
        "bank": bank,
        "edge": edge,
        "bankServer": bank_server,
        "bankAgent": bank_agent,
        "gateway": gateway,
    }


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        (
            image,
            bank_server_image,
            bank_agent_image,
            gateway_image,
            service_bus_fqdn,
            dns_zone_resource_id,
            bindings,
            execute,
            publish_external,
        ) = validate_parameters(params)
    except (json.JSONDecodeError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd())).resolve()
    plans: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix="sa-bank-edge-observers-") as temporary:
        temp_root = Path(temporary)
        for bank, (namespace, bic) in BANKS.items():
            rendered = run_helm(
                helm_arguments(
                    repo_root,
                    bank,
                    image,
                    bank_server_image,
                    bank_agent_image,
                    gateway_image,
                    service_bus_fqdn,
                    bindings[bank],
                    template=True,
                    publish_external=publish_external,
                )
            )
            if rendered.returncode != 0:
                emit(
                    "REJECTED",
                    correlation_id,
                    f"Helm render failed for {bank}",
                    stderr=rendered.stderr[-3000:],
                )
                return 5
            forbidden = [
                token
                for token in ("nginx:", "NET_ADMIN", "replicas: 0", ":latest")
                if token in rendered.stdout
            ]
            if forbidden:
                emit(
                    "REJECTED",
                    correlation_id,
                    f"Forbidden manifest content for {bank}",
                    forbidden=forbidden,
                )
                return 6
            manifest = temp_root / f"{bank}.yaml"
            manifest.write_text(rendered.stdout, encoding="utf-8")
            slug = bank.replace("_", "-")
            plans.append(
                {
                    "bank": bank,
                    "bic": bic,
                    "namespace": namespace,
                    "edgeService": f"edge-{slug}-southafricanorth",
                    "bankService": f"bank-{slug}-southafricanorth",
                    "gatewayHost": BANK_HOSTS[bank],
                    "manifest": str(manifest),
                }
            )

        if not execute:
            emit(
                "COMPLETED",
                correlation_id,
                "Seven-bank observer rollout dry-run completed",
                mode="DRY_RUN",
                plan=plans,
            )
            return 0

        kubeconfig = temp_root / "sa-bank-aks.kubeconfig"
        try:
            acquire_aks_user_kubeconfig(kubeconfig)
        except RuntimeError as exc:
            emit("REJECTED", correlation_id, str(exc))
            return 9

        try:
            secret_evidence = verify_secret_prerequisites(kubeconfig, bindings)
        except RuntimeError as exc:
            emit("REJECTED", correlation_id, str(exc))
            return 11

        for bank in BANKS:
            dry_run = run(
                kubectl_arguments(
                    kubeconfig,
                    "apply",
                    "--dry-run=server",
                    "-f",
                    str(temp_root / f"{bank}.yaml"),
                ),
                timeout=120,
            )
            if dry_run.returncode != 0:
                emit(
                    "REJECTED",
                    correlation_id,
                    f"Server dry-run failed for {bank}",
                    stderr=dry_run.stderr[-3000:],
                )
                return 8

        updated: list[tuple[str, int | None]] = []
        evidence: list[dict[str, Any]] = []
        dns_changes: list[tuple[str, dict[str, Any] | None]] = []
        dns_token = ""
        try:
            for bank, (namespace, _) in BANKS.items():
                previous_revision = last_revision(namespace, kubeconfig)
                result = run_helm(
                    helm_arguments(
                        repo_root,
                        bank,
                        image,
                        bank_server_image,
                        bank_agent_image,
                        gateway_image,
                        service_bus_fqdn,
                        bindings[bank],
                        template=False,
                        publish_external=publish_external,
                        kubeconfig=kubeconfig,
                    )
                )
                if result.returncode != 0:
                    raise RuntimeError(
                        f"{bank} Helm rollout failed: {result.stderr[-3000:]}"
                    )
                updated.append((namespace, previous_revision))
                evidence.append(
                    verify_bank(
                        kubeconfig,
                        bank,
                        namespace,
                        image,
                        bank_server_image,
                        bank_agent_image,
                        gateway_image,
                        publish_external,
                    )
                )
            if publish_external:
                dns_token = get_azure_management_token()
            for item in evidence if publish_external else []:
                bank = str(item["bank"])
                host = BANK_HOSTS[bank]
                address = str(item["gateway"]["externalAddress"])
                IPv4Address(address)
                previous = read_dns_a_record(dns_token, dns_zone_resource_id, host)
                dns_changes.append((host, previous))
                write_dns_a_record(
                    dns_token,
                    dns_zone_resource_id,
                    host,
                    {
                        "TTL": 300,
                        "ARecords": [{"ipv4Address": address}],
                        "metadata": {
                            "korenet-managed-by": RUNBOOK_ID,
                            "korenet-bank": bank,
                        },
                    },
                    etag=previous.get("etag") if previous else None,
                )
                item["gateway"]["dnsHost"] = host
                item["gateway"]["dnsPublished"] = True
        except Exception as exc:
            dns_rollback, dns_rollback_complete = (
                rollback_dns_records(dns_token, dns_zone_resource_id, dns_changes)
                if dns_token and dns_changes
                else ([], True)
            )
            outcomes = rollback(updated, kubeconfig)
            emit(
                "FAILED",
                correlation_id,
                "Seven-bank rollout failed; DNS and updated banks rolled back",
                error=str(exc),
                dnsRollback=dns_rollback,
                dnsRollbackComplete=dns_rollback_complete,
                rollback=outcomes,
            )
            return 10

    emit(
        "COMPLETED",
        correlation_id,
        "Seven edge observers, seven bank servers and seven bank agents are "
        "nonzero and Ready"
        + (
            "; public surface published (post-grant)"
            if publish_external
            else "; pre-grant internal surface only (no public DNS/LB)"
        ),
        mode="EXECUTE",
        secretPrerequisites=secret_evidence,
        evidence=evidence,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
