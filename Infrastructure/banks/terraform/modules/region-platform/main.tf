locals {
  rg_name = coalesce(var.resource_group_name, "rg-korenet-banks-${var.azure_region}")
  prefix  = "korenet-banks-${var.azure_region}"

  tags = merge(var.tags, {
    Region      = var.azure_region
    Environment = var.environment
  })
}

data "azurerm_client_config" "current" {}

# Resolve the Terraform deployer's public egress IP so we can whitelist it on
# the regional Key Vault's network ACL during bootstrap. Operators can override
# this by setting key_vault_deployer_ip_overrides.
data "http" "deployer_ip" {
  count = length(var.key_vault_deployer_ip_overrides) == 0 ? 1 : 0
  url   = "https://api.ipify.org"
}

locals {
  kv_ip_rules = length(var.key_vault_deployer_ip_overrides) > 0 ? var.key_vault_deployer_ip_overrides : [chomp(data.http.deployer_ip[0].response_body)]
}

# ---------------------------------------------------------------------------
# Resource Group
# ---------------------------------------------------------------------------

resource "azurerm_resource_group" "this" {
  name     = local.rg_name
  location = var.azure_region
  tags     = local.tags
}

# ---------------------------------------------------------------------------
# Virtual Network + subnets
# ---------------------------------------------------------------------------

resource "azurerm_virtual_network" "this" {
  name                = "vnet-${local.prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  address_space       = var.vnet_address_space
  tags                = local.tags
}

resource "azurerm_subnet" "aks" {
  name                 = "subnet-aks"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = var.subnet_prefixes.aks
}

resource "azurerm_subnet" "pg" {
  name                 = "subnet-pg-delegated"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = var.subnet_prefixes.pg_delegated

  service_endpoints = ["Microsoft.Storage"]

  delegation {
    name = "pg-flexible-server-delegation"
    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action",
      ]
    }
  }
}

resource "azurerm_subnet" "kv_pe" {
  name                              = "subnet-kv-pe"
  resource_group_name               = azurerm_resource_group.this.name
  virtual_network_name              = azurerm_virtual_network.this.name
  address_prefixes                  = var.subnet_prefixes.kv_pe
  private_endpoint_network_policies = "Disabled"
}

resource "azurerm_subnet" "acr_pe" {
  name                              = "subnet-acr-pe"
  resource_group_name               = azurerm_resource_group.this.name
  virtual_network_name              = azurerm_virtual_network.this.name
  address_prefixes                  = var.subnet_prefixes.acr_pe
  private_endpoint_network_policies = "Disabled"
}

# ---------------------------------------------------------------------------
# Private DNS Zones for PG + Key Vault
# ---------------------------------------------------------------------------

resource "azurerm_private_dns_zone" "pg" {
  name                = "${local.prefix}.private.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "pg" {
  name                  = "link-${local.prefix}-pg"
  resource_group_name   = azurerm_resource_group.this.name
  private_dns_zone_name = azurerm_private_dns_zone.pg.name
  virtual_network_id    = azurerm_virtual_network.this.id
  tags                  = local.tags
}

resource "azurerm_private_dns_zone" "kv" {
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "kv" {
  name                  = "link-${local.prefix}-kv"
  resource_group_name   = azurerm_resource_group.this.name
  private_dns_zone_name = azurerm_private_dns_zone.kv.name
  virtual_network_id    = azurerm_virtual_network.this.id
  tags                  = local.tags
}

# ---------------------------------------------------------------------------
# Key Vault Premium (HSM-backed)
# ---------------------------------------------------------------------------

resource "random_string" "kv_suffix" {
  length  = 4
  special = false
  upper   = false
}

resource "azurerm_key_vault" "this" {
  # Key Vault name max 24 chars, alphanumeric + hyphens, must start with letter.
  name                          = substr("kv-${replace(var.azure_region, "-", "")}-${random_string.kv_suffix.result}", 0, 24)
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = var.key_vault.sku
  soft_delete_retention_days    = var.key_vault.soft_delete_retention_days
  purge_protection_enabled      = var.key_vault.purge_protection_enabled
  # KV must permit data-plane access from the deployer's egress IP during the
  # bootstrap apply (terraform's azurerm provider hits the data plane to
  # create/read secrets). We restrict it via network_acls.ip_rules below, and
  # operators can flip this back to false once private-link workflows are in
  # play. If a caller explicitly overrides public_network_access_enabled in
  # var.key_vault we honour that (advanced/break-glass case).
  public_network_access_enabled = length(local.kv_ip_rules) > 0 ? true : var.key_vault.public_network_access_enabled
  enable_rbac_authorization     = true

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = local.kv_ip_rules
  }

  tags = local.tags
}

resource "azurerm_private_endpoint" "kv" {
  name                = "pe-${azurerm_key_vault.this.name}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  subnet_id           = azurerm_subnet.kv_pe.id

  private_service_connection {
    name                           = "psc-${azurerm_key_vault.this.name}"
    private_connection_resource_id = azurerm_key_vault.this.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "kv-dns"
    private_dns_zone_ids = [azurerm_private_dns_zone.kv.id]
  }

  tags = local.tags
}

# Grant the Terraform identity Key Vault Administrator so it can manage keys.
# In production the human operator's identity should be granted via separate
# policy — this is for the automation principal.
resource "azurerm_role_assignment" "kv_admin_self" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Administrator"
  principal_id         = data.azurerm_client_config.current.object_id
}

# ---------------------------------------------------------------------------
# PostgreSQL Flexible Server
# ---------------------------------------------------------------------------

resource "random_password" "pg_admin" {
  length           = 32
  special          = true
  min_special      = 4
  min_upper        = 4
  min_lower        = 4
  min_numeric      = 4
  override_special = "!@#$%^&*()-_=+"
}

resource "azurerm_postgresql_flexible_server" "this" {
  name                          = "psql-${local.prefix}"
  resource_group_name           = azurerm_resource_group.this.name
  location                      = azurerm_resource_group.this.location
  version                       = var.postgresql.version
  delegated_subnet_id           = azurerm_subnet.pg.id
  private_dns_zone_id           = azurerm_private_dns_zone.pg.id
  administrator_login           = var.postgresql.administrator_login
  administrator_password        = random_password.pg_admin.result
  # When var.postgresql.zone is "" we omit the zone entirely and let Azure
  # place the server in whichever AZ is currently available for the
  # subscription (works around Sponsorship-sub zone unavailability).
  zone                          = var.postgresql.zone == "" ? null : var.postgresql.zone
  storage_mb                    = var.postgresql.storage_mb
  storage_tier                  = var.postgresql.storage_tier
  sku_name                      = var.postgresql.sku_name
  backup_retention_days         = var.postgresql.backup_retention_days
  geo_redundant_backup_enabled  = var.postgresql.geo_redundant_backup_enabled
  # PG flex public access must be enabled during bootstrap so the
  # postgresql provider in bank-tenants-root can reach the server from the
  # operator's box. Restricted to the deployer's egress IP via the
  # firewall_rule resource below. Operators can flip
  # var.postgresql.public_network_access_enabled back once private-link is
  # operational.
  public_network_access_enabled = length(local.kv_ip_rules) > 0 ? true : var.postgresql.public_network_access_enabled

  dynamic "high_availability" {
    for_each = var.postgresql.high_availability_mode == "Disabled" ? [] : [1]
    content {
      mode                      = var.postgresql.high_availability_mode
      standby_availability_zone = var.postgresql.standby_zone == "" ? null : var.postgresql.standby_zone
    }
  }

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = true
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  tags = local.tags

  depends_on = [azurerm_private_dns_zone_virtual_network_link.pg]
}

# Open the PG Flexible Server's public-access path to the deployer's egress
# IP during the bootstrap apply. The PG provider in bank-tenants-root needs
# to reach the server to create per-bank roles/databases, and PG flex
# supports private (VNet-injected) + public + firewall coexisting since
# Aug 2024. Operators can flip pg.public_network_access_enabled back to
# false and remove this firewall rule once a private-link / jumpbox flow
# is in place.
resource "azurerm_postgresql_flexible_server_firewall_rule" "deployer_ip" {
  count            = length(local.kv_ip_rules) > 0 ? length(local.kv_ip_rules) : 0
  name             = "deployer-bootstrap-${count.index}"
  server_id        = azurerm_postgresql_flexible_server.this.id
  start_ip_address = element(local.kv_ip_rules, count.index)
  end_ip_address   = element(local.kv_ip_rules, count.index)
}

# Persist the PG admin password into Key Vault so operators can rotate or
# retrieve it without touching Terraform state.
resource "azurerm_key_vault_secret" "pg_admin_password" {
  name         = "psql-${local.prefix}-admin-password"
  value        = random_password.pg_admin.result
  key_vault_id = azurerm_key_vault.this.id

  depends_on = [azurerm_role_assignment.kv_admin_self]
}

# ---------------------------------------------------------------------------
# AKS
# ---------------------------------------------------------------------------

resource "azurerm_kubernetes_cluster" "this" {
  name                = "aks-${local.prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  # Pin the AKS-managed node RG so we don't inherit the auto-generated
  # MC_<rg>_<aks>_<region> name, which exceeds the 80-char limit for
  # long region names (e.g. southafricanorth, germanywestcentral).
  node_resource_group = "rg-${local.prefix}-aks-nodes"
  dns_prefix          = "korenet-${var.azure_region}"
  kubernetes_version  = var.aks.kubernetes_version
  sku_tier            = var.aks.sku_tier

  oidc_issuer_enabled       = var.aks.oidc_issuer
  workload_identity_enabled = var.aks.workload_identity
  azure_policy_enabled      = var.aks.azure_policy_enabled

  default_node_pool {
    name                         = "systempool"
    vm_size                      = var.aks.vm_size
    vnet_subnet_id               = azurerm_subnet.aks.id
    enable_auto_scaling          = true
    min_count                    = var.aks.min_nodes
    max_count                    = var.aks.max_nodes
    os_disk_size_gb              = var.aks.os_disk_size_gb
    zones                        = var.aks.availability_zones
    only_critical_addons_enabled = true

    node_labels = {
      "korenet.cloud/role"        = "system"
      "korenet.cloud/region"      = var.azure_region
      "korenet.cloud/environment" = var.environment
    }
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin    = var.aks.network_plugin
    network_policy    = var.aks.network_policy
    load_balancer_sku = "standard"
  }

  azure_active_directory_role_based_access_control {
    managed            = true
    azure_rbac_enabled = true
    tenant_id          = data.azurerm_client_config.current.tenant_id
  }

  dynamic "oms_agent" {
    for_each = var.log_analytics_workspace_id == null ? [] : [1]
    content {
      log_analytics_workspace_id = var.log_analytics_workspace_id
    }
  }

  tags = local.tags
}

# Dedicated workload nodepool — banks workloads land here, system pool stays
# reserved for kube-system + addons.
resource "azurerm_kubernetes_cluster_node_pool" "banks" {
  name                  = "banks"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.this.id
  vm_size               = var.aks.vm_size
  vnet_subnet_id        = azurerm_subnet.aks.id
  enable_auto_scaling   = true
  min_count             = var.aks.min_nodes
  max_count             = var.aks.max_nodes
  os_disk_size_gb       = var.aks.os_disk_size_gb
  zones                 = var.aks.availability_zones

  node_labels = {
    "korenet.cloud/role"        = "banks"
    "korenet.cloud/region"      = var.azure_region
    "korenet.cloud/environment" = var.environment
  }

  tags = local.tags
}
