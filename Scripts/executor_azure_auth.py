"""Azure sign-in for governed bootstrap scripts when they run inside the runbook executor.

In their approved GitHub workflow, azure/login has already signed the Azure CLI in, so
nothing here changes that path. Inside the executor pod there is no CLI session: the
pod's Workload Identity federated token signs the CLI in once per process (into a
private AZURE_CONFIG_DIR), and Microsoft Graph tokens come from azure-identity.
"""

from __future__ import annotations

import atexit
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

GRAPH_SCOPE = "https://graph.microsoft.com/.default"

_cli_signed_in = False


def in_github_workflow() -> bool:
    return os.getenv("GITHUB_ACTIONS") == "true"


def workload_identity() -> tuple[str, str, str] | None:
    client_id = os.getenv("AZURE_CLIENT_ID", "")
    tenant_id = os.getenv("AZURE_TENANT_ID", "")
    token_file = os.getenv("AZURE_FEDERATED_TOKEN_FILE", "")
    if in_github_workflow() or not (client_id and tenant_id and token_file):
        return None
    if not Path(token_file).is_file():
        return None
    return client_id, tenant_id, token_file


def ensure_cli_signed_in(cli: str) -> None:
    """Sign the Azure CLI in with the pod's Workload Identity; no-op elsewhere."""
    global _cli_signed_in
    identity = workload_identity()
    if _cli_signed_in or identity is None:
        return
    client_id, tenant_id, token_file = identity
    config_dir = tempfile.mkdtemp(prefix="korenet-az-")
    atexit.register(shutil.rmtree, config_dir, ignore_errors=True)
    os.environ["AZURE_CONFIG_DIR"] = config_dir
    result = subprocess.run(
        [
            cli,
            "login",
            "--service-principal",
            "--username",
            client_id,
            "--tenant",
            tenant_id,
            "--federated-token",
            Path(token_file).read_text(encoding="utf-8").strip(),
            "--allow-no-subscriptions",
            "--output",
            "none",
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-500:]
        raise RuntimeError(f"Azure CLI Workload Identity sign-in failed: {detail}")
    _cli_signed_in = True


def workload_identity_graph_token() -> str | None:
    """Graph token from the pod's Workload Identity, or None outside the executor."""
    if workload_identity() is None:
        return None
    from azure.identity import WorkloadIdentityCredential

    token = WorkloadIdentityCredential().get_token(GRAPH_SCOPE).token
    if not token:
        raise RuntimeError("Workload Identity returned an empty Microsoft Graph token")
    return token
