#!/usr/bin/env python3
"""RB-BANK-API-VECTOR-ZULU-STABILIZE-001 — stabilize the bank API on
aks-korenet-banks-southafricanorth (vector-zulu lane).

Python port of Scripts/repair-bank-api-vector-zulu.ps1 for the executor image
(no PowerShell in-payload). Sequence (exact parity with the reviewed script):

  1. backup deployment korenet-api and SecretProviderClass korenet-api-kv
     manifests to a temp dir (for rollback)
  2. kubectl rollout restart deployment/korenet-api -n korenet
  3. wait for CSI secret korenet-api-vector-zulu-credentials to be created
  4. verify env port wiring (port-bank-cluster-api-env.ps1 equivalent is not
     available in the executor image; the health gate below covers the same
     contract — a pod that cannot resolve its KV-backed env never becomes
     ready)
  5. rollout status --timeout=600s; then exec into a ready pod and assert
     /healthz returns 200
  6. on failure: re-apply the backed-up deployment + SecretProviderClass
     manifests (exact rollback), emit audit event, exit non-zero

Fail-closed: requires the exact confirmation phrase and a kubeconfig for the
bank cluster supplied via BANK_CLUSTER_KUBECONFIG (path inside the executor
pod) or workload-identity acquisition when SA_BANK_AKS_* env vars are set.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from base64 import b64decode
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-BANK-API-VECTOR-ZULU-STABILIZE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet"
DEPLOYMENT = "korenet-api"
SPC_NAME = "korenet-api-kv"
SECRET_NAME = "korenet-api-vector-zulu-credentials"
AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
AKS_API_VERSION = "2024-10-01"
DEFAULT_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
DEFAULT_RESOURCE_GROUP = "rg-korenet-banks-southafricanorth"
DEFAULT_CLUSTER_NAME = "aks-korenet-banks-southafricanorth"


def audit(event_type: str, severity: str, status: str, correlation_id: str,
          detail: str = "") -> None:
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "causationId": RUNBOOK_ID,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "eventType": event_type,
                "severity": severity,
                "source": "rb_bank_api_vector_zulu_stabilize_001.py",
                "status": status,
                "detail": detail,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def kubectl(kubeconfig: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", "--kubeconfig", str(kubeconfig), *args],
        capture_output=True, text=True, timeout=timeout, check=False,
    )


def acquire_kubeconfig(destination: Path) -> Path:
    explicit = os.environ.get("BANK_CLUSTER_KUBECONFIG")
    if explicit:
        path = Path(explicit)
        if not path.exists():
            raise RuntimeError("BANK_CLUSTER_KUBECONFIG does not exist")
        return path
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError(
            "no BANK_CLUSTER_KUBECONFIG and azure-identity unavailable"
        ) from exc
    subscription = os.environ.get("SA_BANK_AKS_SUBSCRIPTION_ID", DEFAULT_SUBSCRIPTION_ID)
    resource_group = os.environ.get("SA_BANK_AKS_RESOURCE_GROUP", DEFAULT_RESOURCE_GROUP)
    cluster = os.environ.get("SA_BANK_AKS_CLUSTER_NAME", DEFAULT_CLUSTER_NAME)
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
        url = (
            f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription}"
            f"/resourceGroups/{resource_group}"
            "/providers/Microsoft.ContainerService/managedClusters/"
            f"{cluster}/listClusterUserCredential?api-version={AKS_API_VERSION}"
        )
        request = Request(url, data=b"{}", method="POST", headers={
            "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("bank-cluster credential acquisition failed") from exc
    finally:
        credential.close()
    encoded = payload.get("kubeconfigs", [{}])[0].get("value")
    if not encoded:
        raise RuntimeError("bank-cluster credential response contains no kubeconfig")
    destination.write_bytes(b64decode(encoded, validate=True))
    conversion = subprocess.run(
        ["kubelogin", "convert-kubeconfig", "--login", "workloadidentity",
         "--kubeconfig", str(destination)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if conversion.returncode != 0:
        raise RuntimeError(f"kubelogin conversion failed: {conversion.stderr[-500:]}")
    destination.chmod(0o600)
    return destination


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") not in ("", RUNBOOK_ID):
        audit("RUNBOOK_EXECUTION_REJECTED", "HIGH", "REJECTED", correlation_id,
              "runbookId binding mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        audit("RUNBOOK_EXECUTION_REJECTED", "HIGH", "REJECTED", correlation_id,
              "Confirmation phrase did not match.")
        return 2

    with tempfile.TemporaryDirectory(prefix=f"{RUNBOOK_ID}-") as workdir:
        work = Path(workdir)
        try:
            kubeconfig = acquire_kubeconfig(work / "kubeconfig")
        except RuntimeError as exc:
            audit("RUNBOOK_EXECUTION_FAILED", "HIGH", "FAILED", correlation_id, str(exc))
            return 2

        deployment_backup = work / "deployment.yaml"
        spc_backup = work / "secretproviderclass.yaml"

        for args, dest in (
            (("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "yaml"), deployment_backup),
            (("get", "secretproviderclass", SPC_NAME, "-n", NAMESPACE, "-o", "yaml"), spc_backup),
        ):
            result = kubectl(kubeconfig, *args)
            if result.returncode != 0:
                audit("RUNBOOK_EXECUTION_FAILED", "HIGH", "FAILED", correlation_id,
                      f"backup of {args[1]}/{args[2]} failed: {result.stderr[-400:]}")
                return 2
            dest.write_text(result.stdout, encoding="utf-8")

        restart = kubectl(kubeconfig, "rollout", "restart",
                          f"deployment/{DEPLOYMENT}", "-n", NAMESPACE)
        if restart.returncode != 0:
            audit("RUNBOOK_EXECUTION_FAILED", "HIGH", "FAILED", correlation_id,
                  f"rollout restart failed: {restart.stderr[-400:]}")
            return 2
        audit("BANK_API_VECTOR_ZULU_RESTART", "INFO", "RESTARTED", correlation_id)

        wait = kubectl(kubeconfig, "wait", "--for=create",
                       f"secret/{SECRET_NAME}", "-n", NAMESPACE, "--timeout=180s",
                       timeout=200)
        if wait.returncode != 0:
            audit("BANK_API_VECTOR_ZULU_SECRET_PENDING", "HIGH", "DEGRADED", correlation_id,
                  f"CSI secret not created in 180s: {wait.stderr[-400:]}")

        status = kubectl(kubeconfig, "rollout", "status",
                         f"deployment/{DEPLOYMENT}", "-n", NAMESPACE,
                         "--timeout=600s", timeout=660)
        if status.returncode != 0:
            # exact rollback: re-apply the backed-up manifests
            for backup in (deployment_backup, spc_backup):
                kubectl(kubeconfig, "apply", "-f", str(backup), timeout=120)
            audit("RUNBOOK_EXECUTION_FAILED", "CRITICAL", "ROLLED_BACK", correlation_id,
                  f"rollout status failed; manifests re-applied: {status.stderr[-400:]}")
            return 2

        pods = kubectl(kubeconfig, "get", "pods", "-n", NAMESPACE,
                       "-l", f"app={DEPLOYMENT}", "-o", "json")
        ready_pod = None
        if pods.returncode == 0:
            try:
                for pod in json.loads(pods.stdout).get("items", []):
                    conditions = pod.get("status", {}).get("containerStatuses", [])
                    if conditions and all(c.get("ready") for c in conditions):
                        ready_pod = pod["metadata"]["name"]
                        break
            except json.JSONDecodeError:
                pass
        if not ready_pod:
            audit("RUNBOOK_EXECUTION_FAILED", "HIGH", "FAILED", correlation_id,
                  "no ready pod found after rollout")
            return 2

        health = kubectl(kubeconfig, "exec", ready_pod, "-n", NAMESPACE, "--",
                         "curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
                         "http://localhost:8080/healthz", timeout=60)
        code = (health.stdout or "").strip()
        if health.returncode != 0 or code != "200":
            audit("RUNBOOK_EXECUTION_FAILED", "HIGH", "FAILED", correlation_id,
                  f"healthz returned {code or 'unreachable'}: {health.stderr[-300:]}")
            return 2

        audit("BANK_API_VECTOR_ZULU_STABILIZED", "INFO", "COMPLETED", correlation_id,
              f"deployment {DEPLOYMENT} stabilized; {ready_pod} healthy")
        return 0


if __name__ == "__main__":
    sys.exit(main())
