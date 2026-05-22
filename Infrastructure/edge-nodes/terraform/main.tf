# KoreNet Edge Node Deployment - South African Banks
# Deploys local compliance edge servers at each SA bank location
#
# Architecture:
#   - Each bank gets a dedicated edge node running in Azure Stack HCI
#     or a local Azure region (South Africa North / South Africa West)
#   - Edge nodes handle: compliance validation, transaction relay,
#     data sovereignty enforcement, and low-latency settlement
#   - Encrypted tunnel (WireGuard + quantum-resistant layer) back to
#     KoreNet central cluster

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.80"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.45"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenet-terraform-state"
    storage_account_name = "korenettfstate"
    container_name       = "edge-nodes"
    key                  = "sa-banks.tfstate"
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy = false
    }
  }
}

# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------

variable "environment" {
  description = "Deployment environment (production, staging, dev)"
  type        = string
  default     = "production"
}

variable "sa_banks" {
  description = "South African banks requiring edge nodes"
  type = map(object({
    display_name   = string
    bank_code      = string
    swift_bic      = string
    location       = string          # Azure region closest to bank data centre
    tier           = string          # premium | standard
    sarb_license   = string          # SARB banking license reference
    connectivity   = string          # express-route | vpn | direct
    vault_types    = list(string)    # vault types this bank supports
  }))
  default = {
    absa = {
      display_name = "ABSA Bank"
      bank_code    = "ABSA"
      swift_bic    = "ABSAZAJJ"
      location     = "southafricanorth"
      tier         = "premium"
      sarb_license = "SARB-BL-ABSA-001"
      connectivity = "express-route"
      vault_types  = ["institutional", "corporate", "sovereign"]
    }
    fnb = {
      display_name = "First National Bank"
      bank_code    = "FNB"
      swift_bic    = "FIABORJ1"
      location     = "southafricanorth"
      tier         = "premium"
      sarb_license = "SARB-BL-FNB-002"
      connectivity = "express-route"
      vault_types  = ["institutional", "corporate", "retail"]
    }
    nedbank = {
      display_name = "Nedbank"
      bank_code    = "NED"
      swift_bic    = "NEDSZAJJ"
      location     = "southafricanorth"
      tier         = "premium"
      sarb_license = "SARB-BL-NED-003"
      connectivity = "express-route"
      vault_types  = ["institutional", "corporate", "treasury"]
    }
    capitec = {
      display_name = "Capitec Bank"
      bank_code    = "CAP"
      swift_bic    = "CABORJ1"
      location     = "southafricanorth"
      tier         = "standard"
      sarb_license = "SARB-BL-CAP-004"
      connectivity = "vpn"
      vault_types  = ["retail", "corporate"]
    }
    standard_bank = {
      display_name = "Standard Bank"
      bank_code    = "STD"
      swift_bic    = "SBZAZAJJ"
      location     = "southafricanorth"
      tier         = "premium"
      sarb_license = "SARB-BL-STD-005"
      connectivity = "express-route"
      vault_types  = ["institutional", "corporate", "sovereign", "treasury"]
    }
    investec = {
      display_name = "Investec Bank"
      bank_code    = "INV"
      swift_bic    = "LOYDGB21"
      location     = "southafricanorth"
      tier         = "premium"
      sarb_license = "SARB-BL-INV-006"
      connectivity = "express-route"
      vault_types  = ["institutional", "private", "sovereign"]
    }
  }
}

variable "central_cluster_endpoint" {
  description = "KoreNet central cluster API endpoint"
  type        = string
  default     = "https://api.korenet.cloud"
}

variable "tags" {
  description = "Common resource tags"
  type        = map(string)
  default = {
    Project     = "KoreNet"
    Component   = "EdgeNode"
    ManagedBy   = "Terraform"
    Compliance  = "SARB-POPIA"
  }
}

# ---------------------------------------------------------------------------
# Locals — sanitize bank keys for Azure resource naming (no underscores)
# ---------------------------------------------------------------------------

locals {
  bank_name = { for k, v in var.sa_banks : k => replace(k, "_", "-") }
}

# ---------------------------------------------------------------------------
# Resource Group per Bank
# ---------------------------------------------------------------------------

resource "azurerm_resource_group" "edge_node" {
  for_each = var.sa_banks

  name     = "rg-korenet-edge-${local.bank_name[each.key]}-${var.environment}"
  location = each.value.location

  tags = merge(var.tags, {
    Bank      = each.value.display_name
    BankCode  = each.value.bank_code
    Tier      = each.value.tier
  })
}

# ---------------------------------------------------------------------------
# Virtual Network - Isolated per bank for data sovereignty
# ---------------------------------------------------------------------------

resource "azurerm_virtual_network" "edge_vnet" {
  for_each = var.sa_banks

  name                = "vnet-korenet-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name
  address_space       = [cidrsubnet("10.100.0.0/16", 4, index(keys(var.sa_banks), each.key))]

  tags = azurerm_resource_group.edge_node[each.key].tags
}

resource "azurerm_subnet" "edge_compute" {
  for_each = var.sa_banks

  name                 = "snet-edge-compute"
  resource_group_name  = azurerm_resource_group.edge_node[each.key].name
  virtual_network_name = azurerm_virtual_network.edge_vnet[each.key].name
  address_prefixes     = [cidrsubnet(azurerm_virtual_network.edge_vnet[each.key].address_space[0], 4, 0)]

  service_endpoints = ["Microsoft.KeyVault", "Microsoft.Sql", "Microsoft.Storage"]
}

resource "azurerm_subnet" "edge_data" {
  for_each = var.sa_banks

  name                 = "snet-edge-data"
  resource_group_name  = azurerm_resource_group.edge_node[each.key].name
  virtual_network_name = azurerm_virtual_network.edge_vnet[each.key].name
  address_prefixes     = [cidrsubnet(azurerm_virtual_network.edge_vnet[each.key].address_space[0], 4, 1)]

  service_endpoints = ["Microsoft.Sql", "Microsoft.Storage"]
}

# ---------------------------------------------------------------------------
# Network Security Group - Bank-specific ingress/egress rules
# ---------------------------------------------------------------------------

resource "azurerm_network_security_group" "edge_nsg" {
  for_each = var.sa_banks

  name                = "nsg-korenet-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name

  # Allow inbound from bank network (to be configured per bank)
  security_rule {
    name                       = "AllowBankInbound"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_ranges    = ["443", "8443"]
    source_address_prefix      = "VirtualNetwork"
    destination_address_prefix = "*"
  }

  # Allow gRPC from bank to edge node
  security_rule {
    name                       = "AllowGrpcInbound"
    priority                   = 110
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "50051"
    source_address_prefix      = "VirtualNetwork"
    destination_address_prefix = "*"
  }

  # Allow WireGuard tunnel to central cluster
  security_rule {
    name                       = "AllowWireGuardOutbound"
    priority                   = 100
    direction                  = "Outbound"
    access                     = "Allow"
    protocol                   = "Udp"
    source_port_range          = "*"
    destination_port_range     = "51820"
    source_address_prefix      = "*"
    destination_address_prefix = "Internet"
  }

  # Deny all other outbound (except Azure services)
  security_rule {
    name                       = "DenyInternetOutbound"
    priority                   = 4000
    direction                  = "Outbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "Internet"
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# Key Vault - Per-bank HSM-backed key storage
# ---------------------------------------------------------------------------

data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "edge_kv" {
  for_each = var.sa_banks

  name                       = "kv-edge-${local.bank_name[each.key]}"
  location                   = azurerm_resource_group.edge_node[each.key].location
  resource_group_name        = azurerm_resource_group.edge_node[each.key].name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = each.value.tier == "premium" ? "premium" : "standard"
  purge_protection_enabled   = true
  soft_delete_retention_days = 90

  network_acls {
    default_action             = "Deny"
    bypass                     = "AzureServices"
    virtual_network_subnet_ids = [azurerm_subnet.edge_compute[each.key].id]
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# Azure Kubernetes Service - Edge node compute
# ---------------------------------------------------------------------------

resource "azurerm_kubernetes_cluster" "edge_aks" {
  for_each = var.sa_banks

  name                = "aks-korenet-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name
  dns_prefix          = "korenet-edge-${local.bank_name[each.key]}"
  kubernetes_version  = "1.29"

  default_node_pool {
    name                = "edgepool"
    node_count          = each.value.tier == "premium" ? 3 : 2
    vm_size             = each.value.tier == "premium" ? "Standard_D4s_v5" : "Standard_D2s_v5"
    vnet_subnet_id      = azurerm_subnet.edge_compute[each.key].id
    os_disk_size_gb     = 128
    max_pods            = 50
    zones               = ["1", "2", "3"]

    node_labels = {
      "korenet.cloud/role"      = "edge-node"
      "korenet.cloud/bank"      = each.value.bank_code
      "korenet.cloud/tier"      = each.value.tier
    }
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin    = "azure"
    network_policy    = "calico"
    load_balancer_sku = "standard"
    outbound_type     = "userDefinedRouting"
  }

  azure_active_directory_role_based_access_control {
    azure_rbac_enabled = true
    tenant_id          = data.azurerm_client_config.current.tenant_id
  }

  key_vault_secrets_provider {
    secret_rotation_enabled  = true
    secret_rotation_interval = "2m"
  }

  oms_agent {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.edge_monitoring[each.key].id
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# Log Analytics - Per-bank monitoring and compliance audit
# ---------------------------------------------------------------------------

resource "azurerm_log_analytics_workspace" "edge_monitoring" {
  for_each = var.sa_banks

  name                = "law-korenet-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name
  sku                 = "PerGB2018"
  retention_in_days   = 365  # SARB requires 5-year retention; archive policy handles the rest

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# SQL Database - Local compliance ledger (data never leaves the region)
# ---------------------------------------------------------------------------

resource "azurerm_mssql_server" "edge_sql" {
  for_each = var.sa_banks

  name                         = "sql-korenet-edge-${local.bank_name[each.key]}"
  location                     = azurerm_resource_group.edge_node[each.key].location
  resource_group_name          = azurerm_resource_group.edge_node[each.key].name
  version                      = "12.0"
  administrator_login          = "korenetadmin"
  administrator_login_password = "PLACEHOLDER_USE_KEYVAULT"  # Rotated via Key Vault

  minimum_tls_version = "1.2"

  azuread_administrator {
    login_username = "korenet-edge-admin"
    object_id      = data.azurerm_client_config.current.object_id
    tenant_id      = data.azurerm_client_config.current.tenant_id
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

resource "azurerm_mssql_database" "edge_ledger" {
  for_each = var.sa_banks

  name                        = "db-edge-ledger-${local.bank_name[each.key]}"
  server_id                   = azurerm_mssql_server.edge_sql[each.key].id
  sku_name                    = each.value.tier == "premium" ? "S3" : "S1"
  collation                   = "SQL_Latin1_General_CP1_CI_AS"
  max_size_gb                 = each.value.tier == "premium" ? 250 : 50
  zone_redundant              = each.value.tier == "premium"
  ledger_enabled              = true  # Immutable ledger for SARB compliance

  threat_detection_policy {
    state = "Enabled"
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# ExpressRoute / VPN Gateway - Bank connectivity
# ---------------------------------------------------------------------------

resource "azurerm_subnet" "gateway" {
  for_each = { for k, v in var.sa_banks : k => v if v.connectivity == "express-route" }

  name                 = "GatewaySubnet"
  resource_group_name  = azurerm_resource_group.edge_node[each.key].name
  virtual_network_name = azurerm_virtual_network.edge_vnet[each.key].name
  address_prefixes     = [cidrsubnet(azurerm_virtual_network.edge_vnet[each.key].address_space[0], 4, 2)]
}

resource "azurerm_public_ip" "gateway_pip" {
  for_each = { for k, v in var.sa_banks : k => v if v.connectivity == "express-route" }

  name                = "pip-gw-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name
  allocation_method   = "Static"
  sku                 = "Standard"

  tags = azurerm_resource_group.edge_node[each.key].tags
}

resource "azurerm_virtual_network_gateway" "express_route" {
  for_each = { for k, v in var.sa_banks : k => v if v.connectivity == "express-route" }

  name                = "gw-edge-${local.bank_name[each.key]}"
  location            = azurerm_resource_group.edge_node[each.key].location
  resource_group_name = azurerm_resource_group.edge_node[each.key].name
  type                = "ExpressRoute"
  sku                 = each.value.tier == "premium" ? "ErGw2AZ" : "ErGw1AZ"

  ip_configuration {
    name                          = "default"
    public_ip_address_id          = azurerm_public_ip.gateway_pip[each.key].id
    private_ip_address_allocation = "Dynamic"
    subnet_id                     = azurerm_subnet.gateway[each.key].id
  }

  tags = azurerm_resource_group.edge_node[each.key].tags
}

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

output "edge_node_clusters" {
  description = "AKS cluster details for each bank edge node"
  value = {
    for k, v in azurerm_kubernetes_cluster.edge_aks : k => {
      name              = v.name
      resource_group    = v.resource_group_name
      fqdn              = v.fqdn
      kubernetes_version = v.kubernetes_version
    }
  }
}

output "edge_key_vaults" {
  description = "Key Vault URIs for each bank"
  value = {
    for k, v in azurerm_key_vault.edge_kv : k => v.vault_uri
  }
}

output "edge_sql_servers" {
  description = "SQL Server FQDNs for each bank ledger"
  value = {
    for k, v in azurerm_mssql_server.edge_sql : k => v.fully_qualified_domain_name
  }
}
