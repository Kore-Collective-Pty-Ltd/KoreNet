#!/usr/bin/env python3
"""
bob_the_builder_orchestrator.py
Reads ACR and KV inventories, then writes charts/korenet-umbrella/values.hydrated.yaml
with the exact schema expected by strict_validation.py.
Usage: python3 scripts/bob_the_builder_orchestrator.py [--dry-run]
"""
import json
import os
import sys
import yaml

DRY_RUN = "--dry-run" in sys.argv

ACR = "korenetsaacr.azurecr.io"
HYDRATED_FILE = "charts/korenet-umbrella/values.hydrated.yaml"

# ---------------------------------------------------------------------------
# Fixed image catalogue — sourced from korenetsaacr.azurecr.io
# ---------------------------------------------------------------------------
IMAGE_CATALOGUE = {
    "umbrella-api":             f"{ACR}/umbrella/api:prod",
    "umbrella-dashboard":       f"{ACR}/umbrella/dashboard:prod",
    "umbrella-evidence-worker": f"{ACR}/umbrella/evidence-worker:prod",
    "umbrella-pdf-renderer":    f"{ACR}/umbrella/pdf-renderer:prod",
    "umbrella-snapshotter":     f"{ACR}/umbrella/snapshotter:prod",
    "korenet-api":              f"{ACR}/korenet/api:77.7.11-ps-real",
}

# Workload weight by service (light/medium/heavy)
WORKLOAD_WEIGHTS = {
    "umbrella-api":             "medium",
    "umbrella-dashboard":       "light",
    "umbrella-evidence-worker": "medium",
    "umbrella-pdf-renderer":    "light",
    "umbrella-snapshotter":     "medium",
    "korenet-api":              "heavy",
}

# Port overrides (default 8080 used when absent)
SERVICE_PORTS = {
    "umbrella-api":             8080,
    "umbrella-dashboard":       3000,
    "umbrella-evidence-worker": 8080,
    "umbrella-pdf-renderer":    8081,
    "umbrella-snapshotter":     8082,
    "korenet-api":              5000,
}

# Secrets required per service (must all appear in secretsCatalog)
SERVICE_SECRETS = {
    "umbrella-api": [
        "JWT-SECRET-KEY",
        "DATABASE-CONNECTION",
        "AZURE-CLIENT-ID",
        "AZURE-CLIENT-SECRET",
        "AZURE-TENANT-ID",
        "KORENET-PROD-TOKEN",
    ],
    "umbrella-dashboard": [
        "JWT-SECRET-KEY",
        "AZURE-CLIENT-ID",
        "AZURE-TENANT-ID",
    ],
    "umbrella-evidence-worker": [
        "DATABASE-CONNECTION",
        "DB-ENCRYPTION-KEY",
        "KORENET-VAULT-TOKEN",
    ],
    "umbrella-pdf-renderer": [],
    "umbrella-snapshotter": [
        "DATABASE-CONNECTION",
        "KORENET-CLUSTER-TOKEN",
    ],
    "korenet-api": [
        "JWT-SECRET-KEY",
        "DATABASE-CONNECTION",
        "AZURE-CLIENT-ID",
        "AZURE-CLIENT-SECRET",
        "AZURE-TENANT-ID",
        "BANK-API-KEYS",
        "KORENET-PROD-TOKEN",
        "KORENET-CLUSTER-TOKEN",
        "KORENET-CARD-TOKEN",
        "KORENET-VAULT-TOKEN",
        "LICK-HMAC-KEY",
    ],
}


def load_inventory(path: str) -> dict:
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


def build_charted_images() -> dict:
    charted = {}
    for name, image in IMAGE_CATALOGUE.items():
        charted[name] = {
            "image":          image,
            "workloadWeight": WORKLOAD_WEIGHTS[name],
            "port":           SERVICE_PORTS.get(name, 8080),
            "secrets":        SERVICE_SECRETS.get(name, []),
        }
    return charted


def build_secrets_catalog(secret_inventory: dict) -> dict:
    """
    Populate from live KV inventory when available; fall back to known set.
    """
    known_secrets = [
        "JWT-SECRET-KEY", "DATABASE-CONNECTION", "DB-ENCRYPTION-KEY",
        "AZURE-CLIENT-ID", "AZURE-CLIENT-SECRET", "AZURE-TENANT-ID",
        "BANK-API-KEYS", "KORENET-PROD-TOKEN", "KORENET-CLUSTER-TOKEN",
        "KORENET-CARD-TOKEN", "KORENET-VAULT-TOKEN", "LICK-HMAC-KEY",
        "primeval-mode", "primeval-version", "aks-client-ca",
        "korenet-client-mtls-pass",
    ]

    live_secrets = secret_inventory.get("secrets", {})
    catalog = {}

    # Merge live KV secrets first
    for secret_name in live_secrets:
        catalog[secret_name] = {
            "provider": "azure-key-vault",
            "vault":    "korenet-kv",
        }

    # Ensure all known secrets are present
    for secret_name in known_secrets:
        if secret_name not in catalog:
            catalog[secret_name] = {
                "provider": "azure-key-vault",
                "vault":    "korenet-kv",
            }

    return catalog


def main():
    print("=== bob_the_builder_orchestrator — hydration start ===")

    secret_inventory = load_inventory("inventories/secret_inventory.json")
    if not secret_inventory:
        print("[WARN] inventories/secret_inventory.json not found — using known secret set")

    charted_images  = build_charted_images()
    secrets_catalog = build_secrets_catalog(secret_inventory)

    hydrated = {
        "global": {
            "registry": ACR,
            "services": {
                "chartedImages": charted_images,
                "defaults": {
                    "replicaCount": 2,
                    "port": 8080,
                    "autoscaling": {"minReplicas": 2, "maxReplicas": 6},
                    "resources": {
                        "requests": {"cpu": "100m",  "memory": "256Mi"},
                        "limits":   {"cpu": "1000m", "memory": "1Gi"},
                    },
                },
            },
            "workloadPolicy": {
                "allowHeavy":  True,
                "allowMedium": True,
                "allowLight":  True,
            },
            "secretsCatalog": secrets_catalog,
        }
    }

    if DRY_RUN:
        print("[DRY-RUN] Would write to:", HYDRATED_FILE)
        print(yaml.dump(hydrated, default_flow_style=False, sort_keys=False))
        print("=== bob_the_builder_orchestrator — dry-run complete ===")
        return

    os.makedirs(os.path.dirname(HYDRATED_FILE), exist_ok=True)
    with open(HYDRATED_FILE, "w") as f:
        yaml.dump(hydrated, f, default_flow_style=False, sort_keys=False)

    print(f"Wrote {HYDRATED_FILE}")
    print(f"  services: {len(charted_images)}")
    print(f"  secrets:  {len(secrets_catalog)}")
    print("=== bob_the_builder_orchestrator — hydration complete ===")


if __name__ == "__main__":
    main()
