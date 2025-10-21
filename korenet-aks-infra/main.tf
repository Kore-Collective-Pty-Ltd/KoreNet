resource "azurerm_resource_group" "main" {
  name     = "${var.resource_group_name}-${var.environment}"
  location = var.location

  tags = {
    environment = var.environment
    project     = "korenet"
  }
}

module "network" {
  source = "./modules/network"

  resource_group_name = azurerm_resource_group.main.name
  location           = var.location
  environment        = var.environment
  address_space      = var.network_address_space
  subnet_prefixes    = var.aks_subnet_address_prefix
}

module "dns" {
  source = "./modules/dns"

  resource_group_name = azurerm_resource_group.main.name
  location           = var.location
  dns_zone_name      = var.dns_zone_name
  environment        = var.environment
}

module "aks" {
  source = "./modules/aks"

  resource_group_name          = azurerm_resource_group.main.name
  location                     = var.location
  environment                  = var.environment
  aks_name                     = var.aks_name
  aks_subnet_id                = module.network.aks_subnet_id
  admin_authorized_ip_ranges   = var.admin_authorized_ip_ranges
  aks_sku_tier                 = var.aks_sku_tier
  node_pools                   = var.node_pools
  dns_zone_id                  = module.dns.dns_zone_id
}

module "managed_hsm" {
  source = "./modules/managed-hsm"

  resource_group_name = azurerm_resource_group.main.name
  location           = var.location
  environment        = var.environment
  hsm_subnet_id      = module.network.aks_subnet_id # Using same subnet for simplicity
  tenant_id          = data.azurerm_client_config.current.tenant_id
}
