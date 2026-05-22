# Minimum Node Module
# Deploys a lightweight KoreNet relay node in a single Azure region

variable "region_key" {
  type = string
}

variable "region_config" {
  type = object({
    display_name    = string
    tier            = string
    min_nodes       = number
    max_nodes       = number
    vm_size         = string
    geo_group       = string
    compliance_zone = string
    jurisdiction    = string
    supported_rails = list(string)
  })
}

variable "environment" {
  type = string
}

variable "central_endpoint" {
  type = string
}

variable "node_image" {
  type = string
}

variable "tags" {
  type = map(string)
}

# ---------------------------------------------------------------------------
# Resource Group
# ---------------------------------------------------------------------------

resource "azurerm_resource_group" "region" {
  name     = "rg-korenet-node-${var.region_key}-${var.environment}"
  location = var.region_key

  tags = merge(var.tags, {
    Region         = var.region_config.display_name
    Tier           = var.region_config.tier
    GeoGroup       = var.region_config.geo_group
    ComplianceZone = var.region_config.compliance_zone
    Jurisdiction   = var.region_config.jurisdiction
    SupportedRails = join(",", var.region_config.supported_rails)
  })
}

# ---------------------------------------------------------------------------
# Virtual Network
# ---------------------------------------------------------------------------

resource "azurerm_virtual_network" "node_vnet" {
  name                = "vnet-korenet-${var.region_key}"
  location            = azurerm_resource_group.region.location
  resource_group_name = azurerm_resource_group.region.name
  address_space       = ["10.200.0.0/24"]

  tags = azurerm_resource_group.region.tags
}

resource "azurerm_subnet" "node_subnet" {
  name                 = "snet-korenet-node"
  resource_group_name  = azurerm_resource_group.region.name
  virtual_network_name = azurerm_virtual_network.node_vnet.name
  address_prefixes     = ["10.200.0.0/26"]

  delegation {
    name = "aci-delegation"
    service_delegation {
      name    = "Microsoft.ContainerInstance/containerGroups"
      actions = ["Microsoft.Network/virtualNetworks/subnets/action"]
    }
  }
}

# ---------------------------------------------------------------------------
# Container Instance Group (minimum tier) or AKS (standard/premium)
# ---------------------------------------------------------------------------

# For minimum tier: use Azure Container Instances for cost efficiency
resource "azurerm_container_group" "minimum_node" {
  count = var.region_config.tier == "minimum" ? 1 : 0

  name                = "ci-korenet-${var.region_key}"
  location            = azurerm_resource_group.region.location
  resource_group_name = azurerm_resource_group.region.name
  os_type             = "Linux"
  restart_policy      = "Always"
  ip_address_type     = "Private"
  subnet_ids          = [azurerm_subnet.node_subnet.id]

  container {
    name   = "korenet-node"
    image  = var.node_image
    cpu    = 1
    memory = 2

    ports {
      port     = 8443
      protocol = "TCP"
    }

    ports {
      port     = 9090
      protocol = "TCP"
    }

    environment_variables = {
      ASPNETCORE_ENVIRONMENT     = "Production"
      CENTRAL_CLUSTER_ENDPOINT   = var.central_endpoint
      REGION                     = var.region_key
      NODE_TIER                  = var.region_config.tier
      COMPLIANCE_ZONE            = var.region_config.compliance_zone
      GEO_GROUP                  = var.region_config.geo_group
    }
  }

  tags = azurerm_resource_group.region.tags
}

# For standard/premium: use AKS for scalability
resource "azurerm_kubernetes_cluster" "node_aks" {
  count = var.region_config.tier != "minimum" ? 1 : 0

  name                = "aks-korenet-${var.region_key}"
  location            = azurerm_resource_group.region.location
  resource_group_name = azurerm_resource_group.region.name
  dns_prefix          = "korenet-${var.region_key}"
  kubernetes_version  = "1.29"

  default_node_pool {
    name       = "nodepool"
    node_count = var.region_config.min_nodes
    vm_size    = var.region_config.vm_size
    os_disk_size_gb = var.region_config.tier == "premium" ? 128 : 64

    enable_auto_scaling = true
    min_count    = var.region_config.min_nodes
    max_count    = var.region_config.max_nodes

    node_labels = {
      "korenet.cloud/role"            = "region-node"
      "korenet.cloud/tier"            = var.region_config.tier
      "korenet.cloud/geo-group"       = var.region_config.geo_group
      "korenet.cloud/compliance-zone" = var.region_config.compliance_zone
      "korenet.cloud/jurisdiction"    = var.region_config.jurisdiction
      "korenet.cloud/supported-rails" = join("_", var.region_config.supported_rails)
    }
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin = "azure"
    network_policy = "calico"
  }

  tags = azurerm_resource_group.region.tags
}

# ---------------------------------------------------------------------------
# Log Analytics (all tiers)
# ---------------------------------------------------------------------------

resource "azurerm_log_analytics_workspace" "node_logs" {
  name                = "law-korenet-${var.region_key}"
  location            = azurerm_resource_group.region.location
  resource_group_name = azurerm_resource_group.region.name
  sku                 = "PerGB2018"
  retention_in_days   = var.region_config.tier == "premium" ? 365 : 90

  tags = azurerm_resource_group.region.tags
}

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

output "node_endpoint" {
  value = var.region_config.tier == "minimum" ? (
    length(azurerm_container_group.minimum_node) > 0
      ? "https://${azurerm_container_group.minimum_node[0].ip_address}:8443"
      : "pending"
  ) : (
    length(azurerm_kubernetes_cluster.node_aks) > 0
      ? "https://${azurerm_kubernetes_cluster.node_aks[0].fqdn}"
      : "pending"
  )
}

output "resource_group" {
  value = azurerm_resource_group.region.name
}
