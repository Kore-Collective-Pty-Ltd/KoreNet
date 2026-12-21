environment = "staging"
location    = "eastus"

resource_group_name = "korenet-staging"

aks_name      = "akskoreneet-staging"
dns_zone_name = "korenet-staging.cloud"

# API server authorized IP ranges (staging security)
admin_authorized_ip_ranges = [
  "52.183.72.253/32",   # Devin automation
  "105.184.108.119/32", # Bryan
  "172.58.51.253/32",   # Vector Zulu
  "63.245.138.38/32"    # Vector Zulu
]

# Network configuration for staging (different CIDR to avoid conflicts)
network_address_space     = ["10.240.0.0/12"]
aks_subnet_address_prefix = ["10.240.0.0/16"]

# Premium SKU for staging (matching production)
aks_sku_tier = "Premium"

# Node pools configuration - reduced scale for cost optimization
# Staging uses smaller node counts while maintaining same pool structure
node_pools = {
  systempool = {
    vm_size             = "Standard_DS2_v2"
    node_count          = 2
    min_count           = 2
    max_count           = 4
    zones               = ["1", "2"]
    labels              = { "role" = "system" }
    taints              = []
    enable_auto_scaling = false
  }
  newnodepool1 = {
    vm_size             = "Standard_D4s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 4
    zones               = ["1", "2"]
    labels              = { "role" = "general" }
    taints              = []
    enable_auto_scaling = false
  }
  nodepool5 = {
    vm_size             = "Standard_D4s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 4
    zones               = ["1", "2"]
    labels              = { "role" = "general" }
    taints              = []
    enable_auto_scaling = false
  }
  mainpool = {
    vm_size             = "Standard_D8s_v3"
    node_count          = 3
    min_count           = 3
    max_count           = 6
    zones               = ["1", "2"]
    labels              = { "role" = "main" }
    taints              = []
    enable_auto_scaling = false
  }
  newpool = {
    vm_size             = "Standard_D8s_v3"
    node_count          = 3
    min_count           = 3
    max_count           = 6
    zones               = ["1", "2"]
    labels              = { "role" = "general" }
    taints              = []
    enable_auto_scaling = false
  }
  addpool1 = {
    vm_size             = "Standard_D8s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 5
    zones               = ["1", "2"]
    labels              = { "role" = "additional" }
    taints              = []
    enable_auto_scaling = false
  }
  addpool2 = {
    vm_size             = "Standard_D8s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 5
    zones               = ["1", "2"]
    labels              = { "role" = "additional" }
    taints              = []
    enable_auto_scaling = false
  }
  bytescache = {
    vm_size             = "Standard_E8s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 5
    zones               = ["1", "2"]
    labels              = { "role" = "cache", "workload" = "memory-intensive" }
    taints              = []
    enable_auto_scaling = false
  }
  newpoolv2 = {
    vm_size             = "Standard_E16s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 5
    zones               = ["1", "2"]
    labels              = { "role" = "compute", "workload" = "high-memory" }
    taints              = []
    enable_auto_scaling = false
  }
  scalepool1 = {
    vm_size             = "Standard_D4s_v3"
    node_count          = 2
    min_count           = 2
    max_count           = 10
    zones               = ["1", "2"]
    labels              = { "role" = "scale" }
    taints              = []
    enable_auto_scaling = false
  }
  dsv2pool = {
    vm_size             = "Standard_DS2_v2"
    node_count          = 2
    min_count           = 2
    max_count           = 5
    zones               = ["1", "2"]
    labels              = { "role" = "general-purpose" }
    taints              = []
    enable_auto_scaling = false
  }
  bitcoincore = {
    vm_size             = "Standard_D2s_v3"
    node_count          = 1
    min_count           = 1
    max_count           = 3
    zones               = ["1"]
    labels              = { "role" = "bitcoin", "dedicated" = "bitcoin-core" }
    taints              = ["dedicated=bitcoin-core:NoSchedule"]
    enable_auto_scaling = false
  }
  btccore2 = {
    vm_size             = "Standard_D2s_v3"
    node_count          = 1
    min_count           = 1
    max_count           = 3
    zones               = ["1"]
    labels              = { "role" = "bitcoin", "dedicated" = "bitcoin-core" }
    taints              = ["dedicated=bitcoin-core:NoSchedule"]
    enable_auto_scaling = false
  }
}

# Staging total: 26 nodes (vs production 81 nodes)
# Cost optimization: ~70% reduction while maintaining all pool types
