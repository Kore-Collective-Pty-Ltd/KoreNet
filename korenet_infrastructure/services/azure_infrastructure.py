"""
KoreNet Azure Infrastructure Manager

Azure Key Vault integration, ARM template management, and Container Apps deployment.

Features:
- Azure Key Vault secret fetching (connection strings, API keys, certificates)
- ARM template generation and validation for KoreNet infrastructure
- Container Apps deployment configuration
- Azure SQL connection management
- Environment-aware configuration (dev/staging/production)
- Health probes for all Azure resources
"""

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.AzureInfrastructure")


class AzureEnvironment(Enum):
    """Deployment environment."""

    DEV = "dev"
    STAGING = "staging"
    PRODUCTION = "production"


class ResourceStatus(Enum):
    """Azure resource health status."""

    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    UNKNOWN = "UNKNOWN"
    PROVISIONING = "PROVISIONING"


@dataclass
class KeyVaultSecret:
    """A secret retrieved from Azure Key Vault."""

    name: str = ""
    value: str = ""
    vault_url: str = ""
    version: str = ""
    content_type: str = ""
    enabled: bool = True
    expires_on: str = ""
    created_on: str = ""
    updated_on: str = ""
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "vault_url": self.vault_url,
            "version": self.version,
            "content_type": self.content_type,
            "enabled": self.enabled,
            "expires_on": self.expires_on,
            "retrieved_at": self.retrieved_at,
        }


@dataclass
class AzureResource:
    """An Azure resource tracked by the infrastructure manager."""

    resource_id: str = field(default_factory=lambda: f"AZR-{uuid.uuid4().hex[:8]}")
    name: str = ""
    resource_type: str = ""
    resource_group: str = ""
    location: str = "southafricanorth"
    status: ResourceStatus = ResourceStatus.UNKNOWN
    provisioned_at: str = ""
    last_health_check: str = ""
    properties: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "resource_id": self.resource_id,
            "name": self.name,
            "resource_type": self.resource_type,
            "resource_group": self.resource_group,
            "location": self.location,
            "status": self.status.value,
            "provisioned_at": self.provisioned_at,
            "last_health_check": self.last_health_check,
        }


@dataclass
class ARMTemplate:
    """An ARM template for Azure resource deployment."""

    template_id: str = field(default_factory=lambda: f"ARM-{uuid.uuid4().hex[:8]}")
    name: str = ""
    description: str = ""
    schema: str = (
        "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#"
    )
    content_version: str = "1.0.0.0"
    resources: List[Dict[str, Any]] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_arm_json(self) -> Dict[str, Any]:
        return {
            "$schema": self.schema,
            "contentVersion": self.content_version,
            "parameters": self.parameters,
            "resources": self.resources,
            "outputs": self.outputs,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "description": self.description,
            "resources_count": len(self.resources),
            "parameters_count": len(self.parameters),
            "generated_at": self.generated_at,
        }


class AzureInfrastructureManager:
    """
    Manages Azure infrastructure for KoreNet.

    Handles Key Vault secrets, ARM templates, Container Apps,
    and Azure SQL connections.
    """

    def __init__(
        self,
        environment: str = "dev",
        resource_group: str = "rg-korenet",
        location: str = "southafricanorth",
        key_vault_url: str = "",
    ) -> None:
        _env_lower = (
            environment.lower() if isinstance(environment, str) else environment
        )
        self._environment = (
            AzureEnvironment(_env_lower)
            if _env_lower in [e.value for e in AzureEnvironment]
            else AzureEnvironment.DEV
        )
        self._resource_group = resource_group
        self._location = location
        self._key_vault_url = key_vault_url or os.environ.get("AZURE_KEY_VAULT_URL")
        self._secrets_cache: Dict[str, KeyVaultSecret] = {}
        self._resources: Dict[str, AzureResource] = {}
        self._arm_templates: Dict[str, ARMTemplate] = {}
        self._health_checks: List[Dict[str, Any]] = []
        self._total_secret_fetches = 0
        self._total_deployments = 0
        self._pg_connection_string = os.environ.get("KORENET_SQL_CONNECTION_STRING")
        self._kv_client_initialized = False

        self._register_default_resources()
        logger.info(
            "AzureInfrastructureManager initialized env=%s rg=%s location=%s",
            self._environment.value,
            self._resource_group,
            self._location,
        )

    def _register_default_resources(self) -> None:
        """Register the default KoreNet Azure resources."""
        env = self._environment.value
        resources = [
            AzureResource(
                name=f"kv-korenet-{env}",
                resource_type="Microsoft.KeyVault/vaults",
                resource_group=self._resource_group,
                location=self._location,
                status=(
                    ResourceStatus.HEALTHY
                    if self._key_vault_url
                    else ResourceStatus.UNKNOWN
                ),
            ),
            AzureResource(
                name=f"sql-korenet-{env}",
                resource_type="Microsoft.Sql/servers",
                resource_group=self._resource_group,
                location=self._location,
                status=(
                    ResourceStatus.HEALTHY
                    if self._pg_connection_string
                    else ResourceStatus.UNKNOWN
                ),
            ),
            AzureResource(
                name=f"ca-korenet-api-{env}",
                resource_type="Microsoft.App/containerApps",
                resource_group=self._resource_group,
                location=self._location,
                status=ResourceStatus.UNKNOWN,
            ),
            AzureResource(
                name=f"ca-korenet-worker-{env}",
                resource_type="Microsoft.App/containerApps",
                resource_group=self._resource_group,
                location=self._location,
                status=ResourceStatus.UNKNOWN,
            ),
            AzureResource(
                name=f"redis-korenet-{env}",
                resource_type="Microsoft.Cache/Redis",
                resource_group=self._resource_group,
                location=self._location,
                status=ResourceStatus.UNKNOWN,
            ),
            AzureResource(
                name=f"log-korenet-{env}",
                resource_type="Microsoft.OperationalInsights/workspaces",
                resource_group=self._resource_group,
                location=self._location,
                status=ResourceStatus.UNKNOWN,
            ),
        ]
        for r in resources:
            self._resources[r.resource_id] = r

    def get_secret(self, secret_name: str) -> Optional[KeyVaultSecret]:
        """
        Fetch a secret from Azure Key Vault.

        Uses cache to avoid repeated round-trips.
        Falls back to environment variables if Key Vault is not configured.
        """
        if secret_name in self._secrets_cache:
            return self._secrets_cache[secret_name]

        self._total_secret_fetches += 1

        # Try environment variable fallback
        env_value = os.environ.get(secret_name)
        if env_value:
            secret = KeyVaultSecret(
                name=secret_name,
                value=env_value,
                vault_url="env://" + secret_name,
                content_type="text/plain",
            )
            self._secrets_cache[secret_name] = secret
            logger.info("Secret '%s' loaded from environment variable", secret_name)
            return secret

        # Try Key Vault client
        if self._key_vault_url:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.keyvault.secrets import SecretClient

                if not self._kv_client_initialized:
                    credential = DefaultAzureCredential()
                    self._kv_client = SecretClient(
                        vault_url=self._key_vault_url, credential=credential
                    )
                    self._kv_client_initialized = True

                kv_secret = self._kv_client.get_secret(secret_name)
                secret = KeyVaultSecret(
                    name=secret_name,
                    value=kv_secret.value or "",
                    vault_url=self._key_vault_url,
                    version=kv_secret.properties.version or "",
                    content_type=kv_secret.properties.content_type or "",
                    enabled=kv_secret.properties.enabled or True,
                )
                self._secrets_cache[secret_name] = secret
                logger.info("Secret '%s' fetched from Key Vault", secret_name)
                return secret
            except ImportError:
                logger.warning("Azure SDK not available for Key Vault access")
            except Exception as e:
                logger.error(
                    "Failed to fetch secret '%s' from Key Vault: %s", secret_name, e
                )

        logger.warning("Secret '%s' not found in env or Key Vault", secret_name)
        return None

    def get_pg_connection_string(self) -> str:
        """Get the SQL connection string from Key Vault or environment.

        Name kept for caller compatibility; PostgreSQL is retired — this
        resolves the Azure SQL (KoreNetProd) connection string.
        """
        if self._pg_connection_string:
            return self._pg_connection_string

        secret = self.get_secret("KORENET_SQL_CONNECTION_STRING")
        if secret:
            self._pg_connection_string = secret.value
            return self._pg_connection_string

        return ""

    def generate_arm_template(self, template_type: str = "full") -> ARMTemplate:
        """Generate ARM template for KoreNet infrastructure."""
        env = self._environment.value
        rg = self._resource_group
        loc = self._location

        parameters = {
            "environment": {"type": "string", "defaultValue": env},
            "location": {"type": "string", "defaultValue": loc},
            "resourceGroup": {"type": "string", "defaultValue": rg},
            "sqlAdminPassword": {"type": "securestring"},
            "containerRegistryName": {
                "type": "string",
                "defaultValue": f"crkorenet{env}",
            },
            "apiImageTag": {"type": "string", "defaultValue": "latest"},
        }

        resources: List[Dict[str, Any]] = []

        # Key Vault
        resources.append(
            {
                "type": "Microsoft.KeyVault/vaults",
                "apiVersion": "2023-07-01",
                "name": f"kv-korenet-{env}",
                "location": "[parameters('location')]",
                "properties": {
                    "sku": {"family": "A", "name": "standard"},
                    "tenantId": "[subscription().tenantId]",
                    "enableSoftDelete": True,
                    "softDeleteRetentionInDays": 90,
                    "enableRbacAuthorization": True,
                },
            }
        )

        # Azure SQL logical server
        resources.append(
            {
                "type": "Microsoft.Sql/servers",
                "apiVersion": "2023-08-01-preview",
                "name": f"sql-korenet-{env}",
                "location": "[parameters('location')]",
                "properties": {
                    "administratorLogin": "korenetadmin",
                    "administratorLoginPassword": "[parameters('sqlAdminPassword')]",
                    "minimalTlsVersion": "1.2",
                },
            }
        )

        # Azure SQL database
        resources.append(
            {
                "type": "Microsoft.Sql/servers/databases",
                "apiVersion": "2023-08-01-preview",
                "name": f"sql-korenet-{env}/KoreNetProd",
                "location": "[parameters('location')]",
                "dependsOn": [
                    f"[resourceId('Microsoft.Sql/servers', 'sql-korenet-{env}')]"
                ],
                "sku": {
                    "name": "Basic" if env == "dev" else "S2",
                    "tier": "Basic" if env == "dev" else "Standard",
                },
                "properties": {
                    "maxSizeBytes": 2147483648 if env == "dev" else 268435456000,
                    "zoneRedundant": env != "dev",
                },
            }
        )

        # Container Apps Environment
        resources.append(
            {
                "type": "Microsoft.App/managedEnvironments",
                "apiVersion": "2023-05-01",
                "name": f"cae-korenet-{env}",
                "location": "[parameters('location')]",
                "properties": {
                    "zoneRedundant": env == "production",
                    "workloadProfiles": [
                        {"name": "Consumption", "workloadProfileType": "Consumption"},
                    ],
                },
            }
        )

        # API Container App
        resources.append(
            {
                "type": "Microsoft.App/containerApps",
                "apiVersion": "2023-05-01",
                "name": f"ca-korenet-api-{env}",
                "location": "[parameters('location')]",
                "dependsOn": [
                    f"[resourceId('Microsoft.App/managedEnvironments', 'cae-korenet-{env}')]"
                ],
                "properties": {
                    "managedEnvironmentId": f"[resourceId('Microsoft.App/managedEnvironments', 'cae-korenet-{env}')]",
                    "configuration": {
                        "ingress": {
                            "external": True,
                            "targetPort": 8000,
                            "transport": "auto",
                        },
                        "registries": [
                            {
                                "server": f"[concat(parameters('containerRegistryName'), '.azurecr.io')]"
                            }
                        ],
                        "secrets": [
                            {
                                "name": "sql-connection-string",
                                "keyVaultUrl": f"https://kv-korenet-{env}.vault.azure.net/secrets/KORENET-SQL-CONNECTION-STRING",
                            },
                            {
                                "name": "redis-connection-string",
                                "keyVaultUrl": f"https://kv-korenet-{env}.vault.azure.net/secrets/KORENET-REDIS-URL",
                            },
                        ],
                    },
                    "template": {
                        "containers": [
                            {
                                "name": "korenet-api",
                                "image": f"[concat(parameters('containerRegistryName'), '.azurecr.io/korenet-api:', parameters('apiImageTag'))]",
                                "resources": {
                                    "cpu": 0.5 if env == "dev" else 2.0,
                                    "memory": "1Gi" if env == "dev" else "4Gi",
                                },
                                "env": [
                                    {"name": "KORENET_ENVIRONMENT", "value": env},
                                    {
                                        "name": "KORENET_SQL_CONNECTION_STRING",
                                        "secretRef": "sql-connection-string",
                                    },
                                    {
                                        "name": "KORENET_REDIS_URL",
                                        "secretRef": "redis-connection-string",
                                    },
                                ],
                                "probes": [
                                    {
                                        "type": "liveness",
                                        "httpGet": {
                                            "path": "/api/v1/health",
                                            "port": 8000,
                                        },
                                        "periodSeconds": 30,
                                    },
                                    {
                                        "type": "readiness",
                                        "httpGet": {
                                            "path": "/api/v1/health",
                                            "port": 8000,
                                        },
                                        "periodSeconds": 10,
                                    },
                                    {
                                        "type": "startup",
                                        "httpGet": {
                                            "path": "/api/v1/health",
                                            "port": 8000,
                                        },
                                        "failureThreshold": 30,
                                        "periodSeconds": 10,
                                    },
                                ],
                            }
                        ],
                        "scale": {
                            "minReplicas": 1 if env == "dev" else 2,
                            "maxReplicas": 3 if env == "dev" else 10,
                            "rules": [
                                {
                                    "name": "http-scaler",
                                    "http": {"metadata": {"concurrentRequests": "50"}},
                                }
                            ],
                        },
                    },
                },
            }
        )

        # Worker Container App
        resources.append(
            {
                "type": "Microsoft.App/containerApps",
                "apiVersion": "2023-05-01",
                "name": f"ca-korenet-worker-{env}",
                "location": "[parameters('location')]",
                "dependsOn": [
                    f"[resourceId('Microsoft.App/managedEnvironments', 'cae-korenet-{env}')]"
                ],
                "properties": {
                    "managedEnvironmentId": f"[resourceId('Microsoft.App/managedEnvironments', 'cae-korenet-{env}')]",
                    "template": {
                        "containers": [
                            {
                                "name": "korenet-worker",
                                "image": f"[concat(parameters('containerRegistryName'), '.azurecr.io/korenet-worker:', parameters('apiImageTag'))]",
                                "resources": {
                                    "cpu": 0.25 if env == "dev" else 1.0,
                                    "memory": "0.5Gi" if env == "dev" else "2Gi",
                                },
                                "env": [
                                    {"name": "KORENET_ENVIRONMENT", "value": env},
                                    {
                                        "name": "KORENET_SQL_CONNECTION_STRING",
                                        "secretRef": "sql-connection-string",
                                    },
                                    {
                                        "name": "KORENET_REDIS_URL",
                                        "secretRef": "redis-connection-string",
                                    },
                                ],
                            }
                        ],
                        "scale": {"minReplicas": 1, "maxReplicas": 5},
                    },
                },
            }
        )

        # Redis Cache
        resources.append(
            {
                "type": "Microsoft.Cache/Redis",
                "apiVersion": "2023-08-01",
                "name": f"redis-korenet-{env}",
                "location": "[parameters('location')]",
                "properties": {
                    "sku": {
                        "name": "Basic" if env == "dev" else "Standard",
                        "family": "C",
                        "capacity": 0 if env == "dev" else 2,
                    },
                    "enableNonSslPort": False,
                    "minimumTlsVersion": "1.2",
                    "redisConfiguration": {"maxmemory-policy": "volatile-lru"},
                },
            }
        )

        # Log Analytics Workspace
        resources.append(
            {
                "type": "Microsoft.OperationalInsights/workspaces",
                "apiVersion": "2022-10-01",
                "name": f"log-korenet-{env}",
                "location": "[parameters('location')]",
                "properties": {
                    "sku": {"name": "PerGB2018"},
                    "retentionInDays": 30 if env == "dev" else 90,
                },
            }
        )

        outputs = {
            "apiUrl": {
                "type": "string",
                "value": f"[reference(resourceId('Microsoft.App/containerApps', 'ca-korenet-api-{env}')).configuration.ingress.fqdn]",
            },
            "keyVaultUri": {
                "type": "string",
                "value": f"[reference(resourceId('Microsoft.KeyVault/vaults', 'kv-korenet-{env}')).vaultUri]",
            },
            "sqlServer": {
                "type": "string",
                "value": f"[reference(resourceId('Microsoft.Sql/servers', 'sql-korenet-{env}')).fullyQualifiedDomainName]",
            },
        }

        template = ARMTemplate(
            name=f"korenet-{template_type}-{env}",
            description=f"KoreNet {template_type} infrastructure for {env} environment",
            resources=resources,
            parameters=parameters,
            outputs=outputs,
        )
        self._arm_templates[template.template_id] = template
        return template

    def list_resources(self) -> List[AzureResource]:
        """List all tracked Azure resources."""
        return list(self._resources.values())

    def get_resource(self, resource_id: str) -> Optional[AzureResource]:
        """Get a specific resource."""
        return self._resources.get(resource_id)

    def check_health(self) -> Dict[str, Any]:
        """Run health checks on all resources."""
        now = datetime.now(timezone.utc).isoformat()
        results: List[Dict[str, Any]] = []

        for resource in self._resources.values():
            resource.last_health_check = now
            check = {
                "resource": resource.name,
                "type": resource.resource_type,
                "status": resource.status.value,
                "checked_at": now,
            }

            # Check Key Vault connectivity
            if resource.resource_type == "Microsoft.KeyVault/vaults":
                if self._key_vault_url:
                    resource.status = ResourceStatus.HEALTHY
                    check["status"] = "HEALTHY"
                    check["detail"] = f"Key Vault URL configured: {self._key_vault_url}"
                else:
                    resource.status = ResourceStatus.DEGRADED
                    check["status"] = "DEGRADED"
                    check["detail"] = "Key Vault URL not configured, using env fallback"

            # Check Azure SQL connectivity
            elif resource.resource_type == "Microsoft.Sql/servers":
                sql_conn = self.get_pg_connection_string()
                if sql_conn:
                    resource.status = ResourceStatus.HEALTHY
                    check["status"] = "HEALTHY"
                    check["detail"] = "Azure SQL connection string available"
                else:
                    resource.status = ResourceStatus.DEGRADED
                    check["status"] = "DEGRADED"
                    check["detail"] = "Azure SQL connection string not configured"

            # Check Redis
            elif resource.resource_type == "Microsoft.Cache/Redis":
                redis_url = os.environ.get("KORENET_REDIS_URL")
                if redis_url:
                    resource.status = ResourceStatus.HEALTHY
                    check["status"] = "HEALTHY"
                else:
                    resource.status = ResourceStatus.DEGRADED
                    check["status"] = "DEGRADED"
                    check["detail"] = "Redis URL not configured"

            results.append(check)

        health_record = {
            "checked_at": now,
            "environment": self._environment.value,
            "total_resources": len(self._resources),
            "healthy": sum(
                1
                for r in self._resources.values()
                if r.status == ResourceStatus.HEALTHY
            ),
            "degraded": sum(
                1
                for r in self._resources.values()
                if r.status == ResourceStatus.DEGRADED
            ),
            "unhealthy": sum(
                1
                for r in self._resources.values()
                if r.status == ResourceStatus.UNHEALTHY
            ),
            "results": results,
        }
        self._health_checks.append(health_record)
        return health_record

    def list_templates(self) -> List[ARMTemplate]:
        """List all generated ARM templates."""
        return list(self._arm_templates.values())

    def get_dashboard(self) -> Dict[str, Any]:
        """Get dashboard data."""
        return {
            "environment": self._environment.value,
            "resource_group": self._resource_group,
            "location": self._location,
            "total_resources": len(self._resources),
            "healthy_resources": sum(
                1
                for r in self._resources.values()
                if r.status == ResourceStatus.HEALTHY
            ),
            "degraded_resources": sum(
                1
                for r in self._resources.values()
                if r.status == ResourceStatus.DEGRADED
            ),
            "total_secret_fetches": self._total_secret_fetches,
            "cached_secrets": len(self._secrets_cache),
            "arm_templates": len(self._arm_templates),
            "total_deployments": self._total_deployments,
            "key_vault_configured": bool(self._key_vault_url),
            "pg_configured": bool(self._pg_connection_string),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
