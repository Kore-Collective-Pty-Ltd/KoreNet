#!/usr/bin/env python3
"""Prepare/apply the existing Entra app's AKS federation. Never reads a secret.

Default is read-only planning. --apply creates only the named federated
credential and merges explicitly supplied web redirect URIs; no API/RBAC grants.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

TENANT = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
CLIENT = "b145aae8-d696-45db-b2f3-edb06cf75c32"
SUBJECT = "system:serviceaccount:korenet-copilot:mcp-korenet-sa"
NAME = "korenet-sovereign-gateway-aks"


def az(*args):
    # No token/secret commands; do not print CLI stderr, which can carry diagnostics.
    result = subprocess.run(
        ["az", *args, "--output", "json", "--only-show-errors"],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            "Azure command failed; inspect authorized operator diagnostics"
        )
    return json.loads(result.stdout or "null")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subscription", required=True)
    parser.add_argument("--aks-resource-group", required=True)
    parser.add_argument("--aks-name", required=True)
    parser.add_argument(
        "--redirect-uri",
        action="append",
        required=True,
        help="Exact ChatGPT callback from connection setup; repeat as needed",
    )
    parser.add_argument("--output-config", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    for uri in args.redirect_uri:
        url = urlsplit(uri)
        if (
            url.scheme != "https"
            or not url.netloc
            or url.username
            or url.password
            or url.fragment
        ):
            parser.error(
                "Each redirect URI must be exact HTTPS without credentials or fragment"
            )
    account = az("account", "show", "--subscription", args.subscription)
    if account["tenantId"].lower() != TENANT:
        raise RuntimeError("Subscription tenant does not match the gateway tenant")
    if az("account", "show")["tenantId"].lower() != TENANT:
        raise RuntimeError("Active Azure CLI tenant must match the gateway tenant")
    cluster = az(
        "aks",
        "show",
        "--subscription",
        args.subscription,
        "--resource-group",
        args.aks_resource_group,
        "--name",
        args.aks_name,
    )
    issuer = cluster.get("oidcIssuerProfile", {}).get("issuerUrl")
    enabled = (
        cluster.get("securityProfile", {}).get("workloadIdentity", {}).get("enabled")
    )
    if not issuer or not enabled:
        raise RuntimeError(
            "AKS OIDC issuer and workload identity must already be enabled"
        )
    app = az("ad", "app", "show", "--id", CLIENT)
    credential = {
        "name": NAME,
        "issuer": issuer,
        "subject": SUBJECT,
        "audiences": ["api://AzureADTokenExchange"],
    }
    credentials = az("ad", "app", "federated-credential", "list", "--id", app["id"])
    existing = next((item for item in credentials if item.get("name") == NAME), None)
    if existing and any(
        existing.get(key) != credential[key]
        for key in ("issuer", "subject", "audiences")
    ):
        raise RuntimeError(
            "Existing named credential differs; reconcile it explicitly before applying"
        )
    redirects = list(
        dict.fromkeys(
            [
                *(app.get("web") or {}).get("redirectUris", []),
                *args.redirect_uri,
                "https://mcp-sovereign.korenet.cloud/auth/callback",
            ]
        )
    )
    print(
        json.dumps(
            {
                "status": "APPLYING" if args.apply else "PREPARED",
                "clientId": CLIENT,
                "federation": credential,
                "redirectUris": redirects,
                "permissionsChanged": False,
            },
            indent=2,
        )
    )
    if args.apply:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "federation.json"
            path.write_text(json.dumps(credential))
            if not existing:
                az(
                    "ad",
                    "app",
                    "federated-credential",
                    "create",
                    "--id",
                    app["id"],
                    "--parameters",
                    "@" + str(path),
                )
            az(
                "ad",
                "app",
                "update",
                "--id",
                app["id"],
                "--web-redirect-uris",
                *redirects,
            )
            readback = az(
                "ad", "app", "federated-credential", "list", "--id", app["id"]
            )
            if not any(
                all(item.get(key) == credential[key] for key in credential)
                for item in readback
            ):
                raise RuntimeError("Federated credential readback mismatch")
            web = az("ad", "app", "show", "--id", CLIENT).get("web") or {}
            if not set(redirects).issubset(web.get("redirectUris", [])):
                raise RuntimeError("Redirect readback mismatch")
    config = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": "mcp-sovereign-oauth", "namespace": "korenet-copilot"},
        "data": {"redirect-uris": json.dumps(list(dict.fromkeys(args.redirect_uri)))},
    }
    args.output_config.write_text(json.dumps(config, indent=2) + "\n")
    print(
        "Configuration prepared. Apply through the existing deployment workflow after reviewing federation and callback readback."
    )


if __name__ == "__main__":
    main()
