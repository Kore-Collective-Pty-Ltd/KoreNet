environment = "prod"
location    = "eastus"

resource_group_name = "korenetprod"

aks_name      = "akskoreneet"
dns_zone_name = "korenet.cloud"

# API server authorized IP ranges (production security)
admin_authorized_ip_ranges = [
  "52.183.72.253/32",   # Devin automation
  "105.184.108.119/32", # Bryan
  "172.58.51.253/32",   # Vector Zulu
  "63.245.138.38/32"    # Vector Zulu
]

# Network configuration matching production
network_address_space     = ["10.224.0.0/12"]
aks_subnet_address_prefix = ["10.224.0.0/16"]

# Premium SKU for production SLA
aks_sku_tier = "Premium"

# Node pools configuration - uses defaults from variables.tf
# All 12 node pools with 80+ nodes total will be created
# See variables.tf for complete node pool configuration
