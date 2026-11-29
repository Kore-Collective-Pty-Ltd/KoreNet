# adhoc-clusters/eastus — codifies the manually-provisioned aks-korenet-banks-eastus
# cluster's `desks` user node pool in Terraform.
#
# BACKGROUND: aks-korenet-banks-eastus was provisioned outside the
# region-platform module (live pool names are nodepool1/desks, not the module's
# systempool/banks). On 2026-11-25 nodepool1 (1x Standard_D4s_v3) hit
# max-pods=30 during the RTN global-desks wave-3 deploy and DSv3 quota was
# exhausted in eastus, so a `desks` user pool (1x Standard_D2s_v6) was added
# ad-hoc. Owner decision 2026-11-28: formalize the pool in Terraform.
#
# IMPORT (one-time):
#   terraform import azurerm_kubernetes_cluster_node_pool.desks \
#     /subscriptions/<sub>/resourceGroups/rg-korenet-banks-eastus/providers/Microsoft.ContainerService/managedClusters/aks-korenet-banks-eastus/agentPools/desks
#
# The cluster itself is referenced read-only; importing the whole cluster into
# Terraform is a separate decision (it carries no tags and diverges from the
# region-platform module layout).

data "azurerm_kubernetes_cluster" "this" {
  name                = "aks-korenet-banks-eastus"
  resource_group_name = "rg-korenet-banks-eastus"
}

resource "azurerm_kubernetes_cluster_node_pool" "desks" {
  name                  = "desks"
  kubernetes_cluster_id = data.azurerm_kubernetes_cluster.this.id
  vm_size               = "Standard_D2s_v6"
  mode                  = "User"
  node_count            = 1
  max_pods              = 30

  node_labels = {
    "korenet.io/pool" = "desks"
  }

  # DSv3 quota is exhausted in eastus — do NOT attempt to move this pool onto
  # a DSv3-family SKU without a quota increase.
  lifecycle {
    ignore_changes = [node_count]
  }
}
