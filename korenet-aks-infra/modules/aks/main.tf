resource "azurerm_kubernetes_cluster" "aks" {
  name                = var.aks_name
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = "korenet-${var.environment}"
  kubernetes_version  = "1.32"
  sku_tier            = var.aks_sku_tier

  default_node_pool {
    name               = "systempool"
    vm_size            = var.node_pools.systempool.vm_size
    node_count         = var.node_pools.systempool.node_count
    zones              = var.node_pools.systempool.zones
    vnet_subnet_id     = var.aks_subnet_id
    os_disk_size_gb    = 50
    type               = "VirtualMachineScaleSets"
    node_labels        = var.node_pools.systempool.labels
  }

  identity {
    type = "SystemAssigned"
  }

  azure_active_directory_role_based_access_control {
    managed                = true
    admin_group_object_ids = ["555cfef1-9469-4c5a-87b2-d50fa89f876a"]
    azure_rbac_enabled     = true
  }

  azure_policy_enabled = true

  oms_agent {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.aks.id
  }

  microsoft_defender {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.aks.id
  }

  api_server_access_profile {
    authorized_ip_ranges = var.admin_authorized_ip_ranges
  }

  network_profile {
    network_plugin    = "azure"
    load_balancer_sku = "standard"
    outbound_type     = "loadBalancer"
    service_cidr      = "10.0.0.0/16"
    dns_service_ip    = "10.0.0.10"
  }

  auto_scaler_profile {
    balance_similar_node_groups      = true
    max_graceful_termination_sec     = 600
    scale_down_delay_after_add       = "10m"
    scale_down_unneeded              = "10m"
    scale_down_unready               = "20m"
    scale_down_utilization_threshold = "0.5"
  }

  depends_on = [azurerm_log_analytics_workspace.aks]
}

resource "azurerm_kubernetes_cluster_node_pool" "node_pools" {
  for_each = { for k, v in var.node_pools : k => v if k != "systempool" }

  name                  = each.key
  kubernetes_cluster_id = azurerm_kubernetes_cluster.aks.id
  vm_size               = each.value.vm_size
  node_count            = each.value.enable_auto_scaling ? null : each.value.node_count
  min_count             = each.value.enable_auto_scaling ? each.value.min_count : null
  max_count             = each.value.enable_auto_scaling ? each.value.max_count : null
  enable_auto_scaling   = each.value.enable_auto_scaling
  zones                 = each.value.zones
  vnet_subnet_id        = var.aks_subnet_id
  os_disk_size_gb       = 128
  mode                  = "User"
  node_labels           = each.value.labels
  node_taints           = each.value.taints

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "azurerm_log_analytics_workspace" "aks" {
  name                = "logs-${var.aks_name}"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

resource "azurerm_role_assignment" "aks_dns_contributor" {
  scope                = var.dns_zone_id
  role_definition_name = "DNS Zone Contributor"
  principal_id         = azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
}
