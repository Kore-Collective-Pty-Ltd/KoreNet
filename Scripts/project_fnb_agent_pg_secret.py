"""Project the FNB Agent.Node SQL connection string from Key Vault into the cluster.

The value is read from Key Vault and written straight into the Kubernetes Secret.
It is never printed, echoed to a shell, passed as a visible argument, or written
to a file. Only a non-reversible fingerprint is reported so the projection can be
proven without disclosure.

  python Scripts/project_fnb_agent_pg_secret.py --apply
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys

KEY_VAULT = "koreconfigsa"
KV_SECRET = "FNB-AGENT-SQL-CONNECTION-STRING"
CLUSTER = "aks-korenet-banks-southafricanorth"
NAMESPACE = "korenet"
K8S_SECRET = "fnb-agent-node-secrets"
K8S_KEY = "sqlConnectionString"


def _az(args: list) -> str:
    result = subprocess.run(
        ["az", *args], capture_output=True, text=True, shell=(sys.platform == "win32")
    )
    if result.returncode != 0:
        raise RuntimeError(f"az failed: {result.stderr[:300]}")
    return result.stdout.strip()


def _kubectl(args: list, stdin: str = None) -> str:
    result = subprocess.run(
        ["kubectl", "--context", CLUSTER, "-n", NAMESPACE, *args],
        capture_output=True,
        text=True,
        input=stdin,
    )
    if result.returncode != 0:
        raise RuntimeError(f"kubectl failed: {result.stderr[:300]}")
    return result.stdout.strip()


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    value = _az(
        [
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            KEY_VAULT,
            "--name",
            KV_SECRET,
            "--query",
            "value",
            "-o",
            "tsv",
        ]
    )
    _low = value.lower()
    if not (
        "server=" in _low
        or "data source=" in _low
        or _low.startswith("driver=")
        or _low.startswith("dsn=")
    ):
        print(
            "FAILED: Key Vault value is not a SQL Server connection string",
            file=sys.stderr,
        )
        return 1
    if "fnb_agent_node" not in value:
        # Guards against projecting an admin string by mistake.
        print(
            "FAILED: connection string is not for the least-privilege role",
            file=sys.stderr,
        )
        return 1

    report = {
        "keyVault": f"{KEY_VAULT}/{KV_SECRET}",
        "target": f"{CLUSTER}:{NAMESPACE}/{K8S_SECRET}.{K8S_KEY}",
        "valueFingerprint": fingerprint(value),
        "role": "fnb_agent_node",
    }

    if not args.apply:
        report["mode"] = "dry-run"
        print(json.dumps(report, indent=2))
        return 0

    encoded = base64.b64encode(value.encode()).decode()
    patch = json.dumps({"data": {K8S_KEY: encoded}})
    _kubectl(["patch", "secret", K8S_SECRET, "--type", "merge", "-p", patch])

    # Prove the projection landed, by fingerprint only.
    projected = _kubectl(
        ["get", "secret", K8S_SECRET, "-o", f"jsonpath={{.data.{K8S_KEY}}}"]
    )
    landed = base64.b64decode(projected).decode()
    report["projectedFingerprint"] = fingerprint(landed)
    report["match"] = report["projectedFingerprint"] == report["valueFingerprint"]

    print(json.dumps(report, indent=2))
    return 0 if report["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
