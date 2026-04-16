#!/usr/bin/env python3
"""
Live ingestion script for KoreNet production environment.

Pulls real inventory data from Azure Container Registry, Key Vault,
infrastructure resources, and AKS clusters via the Azure SDK.

Requires:
  - azure-identity
  - azure-mgmt-containerregistry
  - azure-keyvault-secrets
  - azure-mgmt-containerservice
  - azure-mgmt-resource

Authentication uses DefaultAzureCredential (Managed Identity in AKS,
or Service Principal via AZURE_CLIENT_ID / AZURE_CLIENT_SECRET /
AZURE_TENANT_ID environment variables).
"""

import json
import logging
import os
import sys
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

SUBSCRIPTION_ID = os.getenv("AZURE_SUBSCRIPTION_ID", "")
RESOURCE_GROUP = os.getenv("AZURE_RESOURCE_GROUP", "korenet-prod")
ACR_NAME = os.getenv("ACR_NAME", "korenetsacr")
VAULT_NAME = os.getenv("KEY_VAULT_NAME", "koreconfigsa")
AKS_CLUSTER_NAME = os.getenv("AKS_CLUSTER_NAME", "korenet-aks")

INVENTORY_DIR = Path("inventories")


def _ensure_inventory_dir() -> None:
    INVENTORY_DIR.mkdir(parents=True, exist_ok=True)


def ingest_acr_repositories() -> dict:
    """Fetch repository list from Azure Container Registry."""
    from azure.containerregistry import ContainerRegistryClient
    from azure.identity import DefaultAzureCredential

    credential = DefaultAzureCredential()
    endpoint = f"https://{ACR_NAME}.azurecr.io"
    client = ContainerRegistryClient(endpoint=endpoint, credential=credential)

    repositories: dict = {}
    for repo_name in client.list_repository_names():
        tags = []
        for tag_props in client.list_tag_properties(repo_name):
            tags.append(tag_props.name)
        repositories[repo_name] = {"tags": tags}

    logger.info("ACR: fetched %d repositories from %s", len(repositories), ACR_NAME)
    return {"repositories": repositories}


def ingest_key_vault_secrets() -> dict:
    """Fetch secret metadata (names only) from Azure Key Vault."""
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    credential = DefaultAzureCredential()
    vault_url = f"https://{VAULT_NAME}.vault.azure.net"
    client = SecretClient(vault_url=vault_url, credential=credential)

    secrets: dict = {}
    for secret_properties in client.list_properties_of_secrets():
        secrets[secret_properties.name] = {
            "enabled": secret_properties.enabled,
            "content_type": secret_properties.content_type,
            "updated_on": (
                secret_properties.updated_on.isoformat()
                if secret_properties.updated_on
                else None
            ),
        }

    logger.info("KeyVault: fetched %d secret names from %s", len(secrets), VAULT_NAME)
    return {"secrets": secrets}


def ingest_infrastructure() -> dict:
    """Fetch resource list from the Azure Resource Group."""
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.resource import ResourceManagementClient

    credential = DefaultAzureCredential()
    client = ResourceManagementClient(credential, SUBSCRIPTION_ID)

    resources = {}
    for resource in client.resources.list_by_resource_group(RESOURCE_GROUP):
        resources[resource.name] = {
            "type": resource.type,
            "location": resource.location,
            "provisioning_state": resource.provisioning_state,
        }

    logger.info(
        "Infra: fetched %d resources from resource group %s",
        len(resources),
        RESOURCE_GROUP,
    )
    return {"resources": resources}


def ingest_aks_clusters() -> dict:
    """Fetch AKS cluster metadata."""
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.containerservice import ContainerServiceClient

    credential = DefaultAzureCredential()
    client = ContainerServiceClient(credential, SUBSCRIPTION_ID)

    clusters = []
    for cluster in client.managed_clusters.list_by_resource_group(RESOURCE_GROUP):
        node_pools = []
        for pool in cluster.agent_pool_profiles or []:
            node_pools.append(
                {
                    "name": pool.name,
                    "vm_size": pool.vm_size,
                    "count": pool.count,
                    "mode": pool.mode,
                }
            )
        clusters.append(
            {
                "name": cluster.name,
                "location": cluster.location,
                "kubernetes_version": cluster.kubernetes_version,
                "provisioning_state": cluster.provisioning_state,
                "node_pools": node_pools,
            }
        )

    logger.info("AKS: fetched %d clusters from %s", len(clusters), RESOURCE_GROUP)
    return {"clusters": clusters}


def main() -> None:
    if not SUBSCRIPTION_ID:
        logger.error(
            "AZURE_SUBSCRIPTION_ID is not set. "
            "Cannot ingest live data without a subscription ID."
        )
        sys.exit(1)

    _ensure_inventory_dir()

    acr_data = ingest_acr_repositories()
    with open(INVENTORY_DIR / "acr_inventory.json", "w") as f:
        json.dump(acr_data, f, indent=2)

    secrets_data = ingest_key_vault_secrets()
    with open(INVENTORY_DIR / "secret_inventory.json", "w") as f:
        json.dump(secrets_data, f, indent=2)

    infra_data = ingest_infrastructure()
    with open(INVENTORY_DIR / "infra_inventory.json", "w") as f:
        json.dump(infra_data, f, indent=2)

    cluster_data = ingest_aks_clusters()
    with open(INVENTORY_DIR / "cluster_inventory.live.json", "w") as f:
        json.dump(cluster_data, f, indent=2)

    logger.info(
        "Live ingestion complete — all inventories written to %s/", INVENTORY_DIR
    )


if __name__ == "__main__":
    main()
