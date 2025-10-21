environment = "prod"
location    = "eastus"

resource_group_name = "korenetprod"

aks_name      = "akskoreneet"
dns_zone_name = "korenet.cloud"

# Leave empty to allow all IPs (not recommended for production)
# Add specific IP ranges for production security
admin_authorized_ip_ranges = []

network_address_space     = ["10.10.0.0/16"]
aks_subnet_address_prefix = ["10.10.1.0/24"]

aks_sku_tier = "Standard"

node_pools = {
  systempool = {
    vm_size    = "Standard_D4s_v3"
    node_count = 3
    zones      = ["1", "2", "3"]
    labels     = { "role" = "system" }
    taints     = []
  }
  core = {
    vm_size    = "Standard_E8s_v3"
    node_count = 5
    zones      = ["1", "2", "3"]
    labels     = { "role" = "core" }
    taints     = []
  }
  validators = {
    vm_size    = "Standard_E16s_v3"
    node_count = 7
    zones      = ["1", "2", "3"]
    labels     = { "role" = "validator" }
    taints     = []
  }
  signers = {
    vm_size    = "Standard_D2s_v3"
    node_count = 2
    zones      = ["1", "2", "3"]
    labels     = { "role" = "signer" }
    taints     = ["signer=true:NoSchedule"]
  }
}
