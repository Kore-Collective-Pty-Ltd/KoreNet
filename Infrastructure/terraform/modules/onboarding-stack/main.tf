terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~>3.0"
    }
  }
}

variable "location" {
  description = "Azure region for onboarding resources"
  type        = string
  default     = "australiaeast"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "production"
}

variable "resource_group_name" {
  description = "Parent resource group"
  type        = string
  default     = "korenet"
}

variable "vnet_address_space" {
  description = "Address space for onboarding VPC"
  type        = list(string)
  default     = ["10.200.0.0/16"]
}

variable "aks_subnet_prefix" {
  description = "Subnet prefix for onboarding AKS cluster"
  type        = string
  default     = "10.200.1.0/24"
}

variable "db_subnet_prefix" {
  description = "Subnet prefix for onboarding database"
  type        = string
  default     = "10.200.2.0/24"
}

variable "app_subnet_prefix" {
  description = "Subnet prefix for application gateway"
  type        = string
  default     = "10.200.3.0/24"
}

resource "azurerm_virtual_network" "onboarding" {
  name                = "vnet-korenet-onboarding-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  address_space       = var.vnet_address_space

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
    isolation   = "true"
    managed_by  = "terraform"
  }
}

resource "azurerm_subnet" "aks" {
  name                 = "snet-onboarding-aks"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.onboarding.name
  address_prefixes     = [var.aks_subnet_prefix]

  service_endpoints = [
    "Microsoft.Sql",
    "Microsoft.Storage",
    "Microsoft.KeyVault",
    "Microsoft.ServiceBus"
  ]
}

resource "azurerm_subnet" "database" {
  name                 = "snet-onboarding-db"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.onboarding.name
  address_prefixes     = [var.db_subnet_prefix]

  service_endpoints = ["Microsoft.Sql"]
}

resource "azurerm_subnet" "appgateway" {
  name                 = "snet-onboarding-appgw"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.onboarding.name
  address_prefixes     = [var.app_subnet_prefix]
}

resource "azurerm_network_security_group" "onboarding_aks" {
  name                = "nsg-onboarding-aks"
  location            = var.location
  resource_group_name = var.resource_group_name

  security_rule {
    name                       = "AllowHTTPS"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "443"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
  }

  security_rule {
    name                       = "DenyLedgerAccess"
    priority                   = 200
    direction                  = "Outbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = var.aks_subnet_prefix
    destination_address_prefix = "10.100.0.0/16"
    description                = "Block access to production ledger systems"
  }

  security_rule {
    name                       = "DenyProductionRails"
    priority                   = 210
    direction                  = "Outbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = var.aks_subnet_prefix
    destination_address_prefix = "10.101.0.0/16"
    description                = "Block access to production rails network"
  }

  security_rule {
    name                       = "DenyInternalTenants"
    priority                   = 220
    direction                  = "Outbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = var.aks_subnet_prefix
    destination_address_prefix = "10.102.0.0/16"
    description                = "Block access to internal tenant network"
  }

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
    isolation   = "true"
  }
}

resource "azurerm_subnet_network_security_group_association" "aks" {
  subnet_id                 = azurerm_subnet.aks.id
  network_security_group_id = azurerm_network_security_group.onboarding_aks.id
}

resource "azurerm_network_security_group" "onboarding_db" {
  name                = "nsg-onboarding-db"
  location            = var.location
  resource_group_name = var.resource_group_name

  security_rule {
    name                       = "AllowPostgreSQLFromAKS"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "5432"
    source_address_prefix      = var.aks_subnet_prefix
    destination_address_prefix = var.db_subnet_prefix
  }

  security_rule {
    name                       = "DenyAllOtherInbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
  }

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
    isolation   = "true"
  }
}

resource "azurerm_subnet_network_security_group_association" "db" {
  subnet_id                 = azurerm_subnet.database.id
  network_security_group_id = azurerm_network_security_group.onboarding_db.id
}

resource "azurerm_private_dns_zone" "sql" {
  name                = "privatelink.database.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone_virtual_network_link" "sql" {
  name                  = "onboarding-sql-vnet-link"
  private_dns_zone_name = azurerm_private_dns_zone.sql.name
  resource_group_name   = var.resource_group_name
  virtual_network_id    = azurerm_virtual_network.onboarding.id
}

resource "azurerm_mssql_server" "onboarding" {
  name                          = "korenet-onboarding-sql"
  resource_group_name           = var.resource_group_name
  location                      = var.location
  version                       = "12.0"
  administrator_login           = "onboarding_admin"
  administrator_password        = var.db_admin_password
  minimum_tls_version           = "1.2"
  public_network_access_enabled = false

  azuread_administrator {
    login_username = "onboarding-sql-admin"
    object_id      = data.azurerm_client_config.current.object_id
  }

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
    isolation   = "true"
  }
}

variable "db_admin_password" {
  description = "Administrator password for onboarding SQL Server"
  type        = string
  sensitive   = true
}

resource "azurerm_mssql_database" "onboarding" {
  name           = "korenet_onboarding"
  server_id      = azurerm_mssql_server.onboarding.id
  sku_name       = "GP_S_Gen5_2"
  collation      = "SQL_Latin1_General_CP1_CI_AS"
  zone_redundant = true
}

resource "azurerm_private_endpoint" "sql" {
  name                = "pe-onboarding-sql"
  location            = var.location
  resource_group_name = var.resource_group_name
  subnet_id           = azurerm_subnet.database.id

  private_service_connection {
    name                           = "psc-onboarding-sql"
    private_connection_resource_id = azurerm_mssql_server.onboarding.id
    subresource_names              = ["sqlServer"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "sql-dns-zone-group"
    private_dns_zone_ids = [azurerm_private_dns_zone.sql.id]
  }

  depends_on = [azurerm_private_dns_zone_virtual_network_link.sql]
}

resource "azurerm_user_assigned_identity" "onboarding_api" {
  name                = "id-onboarding-api"
  location            = var.location
  resource_group_name = var.resource_group_name
}

resource "azurerm_user_assigned_identity" "onboarding_worker" {
  name                = "id-onboarding-worker"
  location            = var.location
  resource_group_name = var.resource_group_name
}

resource "azurerm_role_definition" "onboarding_restricted" {
  name        = "KoreNet Onboarding Restricted"
  scope       = "/subscriptions/${data.azurerm_client_config.current.subscription_id}"
  description = "Restricted role for onboarding services - no access to ledger, production rails, or internal tenants"

  permissions {
    actions = [
      "Microsoft.Storage/storageAccounts/blobServices/containers/read",
      "Microsoft.Storage/storageAccounts/blobServices/containers/write",
      "Microsoft.ServiceBus/namespaces/queues/send",
      "Microsoft.ServiceBus/namespaces/queues/listen",
      "Microsoft.KeyVault/vaults/secrets/read",
      "Microsoft.DBforPostgreSQL/flexibleServers/databases/read",
      "Microsoft.DBforPostgreSQL/flexibleServers/databases/write"
    ]
    not_actions = [
      "Microsoft.Sql/servers/*",
      "Microsoft.ContainerService/managedClusters/delete",
      "Microsoft.Network/virtualNetworks/delete"
    ]
    data_actions = [
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read",
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write",
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/delete"
    ]
  }

  assignable_scopes = [
    "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.resource_group_name}"
  ]
}

data "azurerm_client_config" "current" {}

resource "azurerm_storage_account" "onboarding_uploads" {
  name                     = "stonboardinguploads"
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "GRS"
  min_tls_version          = "TLS1_2"

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 365
    }

    container_delete_retention_policy {
      days = 90
    }
  }

  network_rules {
    default_action             = "Deny"
    virtual_network_subnet_ids = [azurerm_subnet.aks.id]
    bypass                     = ["AzureServices"]
  }

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
    isolation   = "true"
  }
}

resource "azurerm_storage_container" "applications" {
  name                  = "bank-applications"
  storage_account_name  = azurerm_storage_account.onboarding_uploads.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "documents" {
  name                  = "bank-documents"
  storage_account_name  = azurerm_storage_account.onboarding_uploads.name
  container_access_type = "private"
}

resource "azurerm_storage_management_policy" "retention" {
  storage_account_id = azurerm_storage_account.onboarding_uploads.id

  rule {
    name    = "document-retention"
    enabled = true
    filters {
      prefix_match = ["bank-documents/"]
      blob_types   = ["blockBlob"]
    }
    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than    = 90
        tier_to_archive_after_days_since_modification_greater_than = 365
        delete_after_days_since_modification_greater_than          = 2555
      }
    }
  }
}

resource "azurerm_servicebus_namespace" "onboarding" {
  name                = "sb-korenet-onboarding"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "Standard"

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
  }
}

resource "azurerm_servicebus_topic" "onboarding_events" {
  name                = "onboarding-events"
  namespace_id        = azurerm_servicebus_namespace.onboarding.id
  max_size_in_megabytes = 1024
}

resource "azurerm_servicebus_subscription" "validation_worker" {
  name               = "validation-worker"
  topic_id           = azurerm_servicebus_topic.onboarding_events.id
  max_delivery_count = 5
}

resource "azurerm_servicebus_subscription" "ops_alerts" {
  name               = "ops-alerts"
  topic_id           = azurerm_servicebus_topic.onboarding_events.id
  max_delivery_count = 3
}

resource "azurerm_application_insights" "onboarding" {
  name                = "ai-korenet-onboarding"
  location            = var.location
  resource_group_name = var.resource_group_name
  application_type    = "web"

  tags = {
    environment = var.environment
    service     = "bank-onboarding"
  }
}

output "vnet_id" {
  value = azurerm_virtual_network.onboarding.id
}

output "aks_subnet_id" {
  value = azurerm_subnet.aks.id
}

output "db_server_fqdn" {
  value = azurerm_mssql_server.onboarding.fully_qualified_domain_name
}

output "storage_account_name" {
  value = azurerm_storage_account.onboarding_uploads.name
}

output "servicebus_connection_string" {
  value     = azurerm_servicebus_namespace.onboarding.default_primary_connection_string
  sensitive = true
}

output "app_insights_connection_string" {
  value     = azurerm_application_insights.onboarding.connection_string
  sensitive = true
}

output "api_identity_id" {
  value = azurerm_user_assigned_identity.onboarding_api.id
}

output "worker_identity_id" {
  value = azurerm_user_assigned_identity.onboarding_worker.id
}
