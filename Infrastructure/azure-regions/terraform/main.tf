# KoreNet Global Multi-Region Minimum Node Deployment
# Ensures minimum required KoreNet nodes in every Azure region
#
# Architecture:
#   - Each Azure region gets a minimum viable node (lightweight relay)
#   - Premium regions (financial hubs) get enhanced capacity
#   - All nodes mesh via WireGuard to the central cluster
#   - Nodes auto-scale based on regional demand

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.80"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenet-terraform-state"
    storage_account_name = "korenettfstate"
    container_name       = "azure-regions"
    key                  = "global-nodes.tfstate"
  }
}

provider "azurerm" {
  features {}
}

# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------

variable "environment" {
  type    = string
  default = "production"
}

variable "central_cluster_endpoint" {
  type    = string
  default = "https://api.korenet.cloud"
}

variable "edge_node_image" {
  type    = string
  default = "korecollective.azurecr.io/korenet-region-node:latest"
}

variable "tags" {
  type = map(string)
  default = {
    Project   = "KoreNet"
    Component = "RegionNode"
    ManagedBy = "Terraform"
  }
}

# Complete list of Azure regions with tier classification
variable "azure_regions" {
  description = "All Azure regions with minimum node configuration"
  type = map(object({
    display_name    = string
    tier            = string  # premium | standard | minimum
    min_nodes       = number
    max_nodes       = number
    vm_size         = string
    geo_group       = string  # africa | europe | americas | asia-pacific | middle-east
    compliance_zone = string  # SARB | ECB | FED | PBoC | GENERIC
    jurisdiction    = string  # ISO country/region code for routing
    supported_rails = list(string)  # payment rails this node can process
  }))
  default = {
    # =========================================================================
    # AFRICA (Premium - Primary Operations)
    # =========================================================================
    southafricanorth = {
      display_name    = "South Africa North (Johannesburg)"
      tier            = "premium"
      min_nodes       = 3
      max_nodes       = 20
      vm_size         = "Standard_D4s_v5"
      geo_group       = "africa"
      compliance_zone = "SARB"
      jurisdiction    = "ZA"
      supported_rails = ["SAMOS", "SIRESS", "EFT_ZA", "RTC_ZA", "SWIFT_GPI"]
    }
    southafricawest = {
      display_name    = "South Africa West (Cape Town)"
      tier            = "premium"
      min_nodes       = 2
      max_nodes       = 10
      vm_size         = "Standard_D4s_v5"
      geo_group       = "africa"
      compliance_zone = "SARB"
      jurisdiction    = "ZA"
      supported_rails = ["SAMOS", "SIRESS", "EFT_ZA", "RTC_ZA", "SWIFT_GPI"]
    }

    # =========================================================================
    # EUROPE (Premium - SEPA/TARGET2/SWIFT Hub)
    # =========================================================================
    westeurope = {
      display_name    = "West Europe (Netherlands)"
      tier            = "premium"
      min_nodes       = 3
      max_nodes       = 15
      vm_size         = "Standard_D4s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"]
    }
    northeurope = {
      display_name    = "North Europe (Ireland)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 10
      vm_size         = "Standard_D2s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"]
    }
    uksouth = {
      display_name    = "UK South (London)"
      tier            = "premium"
      min_nodes       = 3
      max_nodes       = 15
      vm_size         = "Standard_D4s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "GB"
      supported_rails = ["CHAPS", "FASTER_PAYMENTS", "BACS", "SWIFT_GPI"]
    }
    ukwest = {
      display_name    = "UK West (Cardiff)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 5
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "GB"
      supported_rails = ["CHAPS", "FASTER_PAYMENTS", "BACS", "SWIFT_GPI"]
    }
    francecentral = {
      display_name    = "France Central (Paris)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"]
    }
    francesouth = {
      display_name    = "France South (Marseille)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    germanywestcentral = {
      display_name    = "Germany West Central (Frankfurt)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 10
      vm_size         = "Standard_D2s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"]
    }
    germanynorth = {
      display_name    = "Germany North (Berlin)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    switzerlandnorth = {
      display_name    = "Switzerland North (Zurich)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "CH"
      supported_rails = ["SIC", "SEPA_CT", "SWIFT_GPI"]
    }
    switzerlandwest = {
      display_name    = "Switzerland West (Geneva)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "CH"
      supported_rails = ["SIC", "SEPA_CT", "SWIFT_GPI"]
    }
    norwayeast = {
      display_name    = "Norway East (Oslo)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    norwaywest = {
      display_name    = "Norway West (Stavanger)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    swedencentral = {
      display_name    = "Sweden Central (Gävle)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    polandcentral = {
      display_name    = "Poland Central (Warsaw)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }
    italynorth = {
      display_name    = "Italy North (Milan)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"]
    }
    spaincentral = {
      display_name    = "Spain Central (Madrid)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "europe"
      compliance_zone = "ECB"
      jurisdiction    = "EU"
      supported_rails = ["TARGET2", "SEPA_CT", "SWIFT_GPI"]
    }

    # =========================================================================
    # AMERICAS (Standard - Cross-border corridors)
    # =========================================================================
    eastus = {
      display_name    = "East US (Virginia)"
      tier            = "premium"
      min_nodes       = 3
      max_nodes       = 15
      vm_size         = "Standard_D4s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "CHIPS", "ACH_US", "FEDNOW", "SWIFT_GPI"]
    }
    eastus2 = {
      display_name    = "East US 2 (Virginia)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "CHIPS", "ACH_US", "FEDNOW", "SWIFT_GPI"]
    }
    westus = {
      display_name    = "West US (California)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 5
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "SWIFT_GPI"]
    }
    westus2 = {
      display_name    = "West US 2 (Washington)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "FEDNOW", "SWIFT_GPI"]
    }
    westus3 = {
      display_name    = "West US 3 (Arizona)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "SWIFT_GPI"]
    }
    centralus = {
      display_name    = "Central US (Iowa)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "FEDNOW", "SWIFT_GPI"]
    }
    northcentralus = {
      display_name    = "North Central US (Illinois)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 5
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "SWIFT_GPI"]
    }
    southcentralus = {
      display_name    = "South Central US (Texas)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "FEDNOW", "SWIFT_GPI"]
    }
    westcentralus = {
      display_name    = "West Central US (Wyoming)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "US"
      supported_rails = ["FEDWIRE", "ACH_US", "SWIFT_GPI"]
    }
    canadacentral = {
      display_name    = "Canada Central (Toronto)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "CA"
      supported_rails = ["LVTS", "ACSS", "SWIFT_GPI"]
    }
    canadaeast = {
      display_name    = "Canada East (Quebec)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "FED"
      jurisdiction    = "CA"
      supported_rails = ["LVTS", "ACSS", "SWIFT_GPI"]
    }
    brazilsouth = {
      display_name    = "Brazil South (São Paulo)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "americas"
      compliance_zone = "GENERIC"
      jurisdiction    = "BR"
      supported_rails = ["STR", "SWIFT_GPI"]
    }
    brazilsoutheast = {
      display_name    = "Brazil Southeast (Rio)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "GENERIC"
      jurisdiction    = "BR"
      supported_rails = ["STR", "SWIFT_GPI"]
    }
    mexicocentral = {
      display_name    = "Mexico Central (Querétaro)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "americas"
      compliance_zone = "GENERIC"
      jurisdiction    = "MX"
      supported_rails = ["SPEI", "SWIFT_GPI"]
    }

    # =========================================================================
    # ASIA-PACIFIC
    # =========================================================================
    eastasia = {
      display_name    = "East Asia (Hong Kong)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 10
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "CN"
      supported_rails = ["CNAPS", "CIPS", "SWIFT_GPI"]
    }
    southeastasia = {
      display_name    = "Southeast Asia (Singapore)"
      tier            = "premium"
      min_nodes       = 3
      max_nodes       = 12
      vm_size         = "Standard_D4s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "SG"
      supported_rails = ["MEPS_PLUS", "SWIFT_GPI"]
    }
    japaneast = {
      display_name    = "Japan East (Tokyo)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "JP"
      supported_rails = ["BOJ_NET", "SWIFT_GPI"]
    }
    japanwest = {
      display_name    = "Japan West (Osaka)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "JP"
      supported_rails = ["BOJ_NET", "SWIFT_GPI"]
    }
    australiaeast = {
      display_name    = "Australia East (Sydney)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "AU"
      supported_rails = ["RITS", "NPP_AU", "SWIFT_GPI"]
    }
    australiasoutheast = {
      display_name    = "Australia Southeast (Melbourne)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "AU"
      supported_rails = ["RITS", "NPP_AU", "SWIFT_GPI"]
    }
    australiacentral = {
      display_name    = "Australia Central (Canberra)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "AU"
      supported_rails = ["RITS", "SWIFT_GPI"]
    }
    koreacentral = {
      display_name    = "Korea Central (Seoul)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "KR"
      supported_rails = ["BOK_WIRE", "SWIFT_GPI"]
    }
    koreasouth = {
      display_name    = "Korea South (Busan)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "KR"
      supported_rails = ["BOK_WIRE", "SWIFT_GPI"]
    }
    centralindia = {
      display_name    = "Central India (Pune)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "IN"
      supported_rails = ["RTGS_IN", "NEFT", "SWIFT_GPI"]
    }
    southindia = {
      display_name    = "South India (Chennai)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "IN"
      supported_rails = ["RTGS_IN", "NEFT", "SWIFT_GPI"]
    }
    westindia = {
      display_name    = "West India (Mumbai)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "GENERIC"
      jurisdiction    = "IN"
      supported_rails = ["RTGS_IN", "NEFT", "SWIFT_GPI"]
    }
    chinaeast2 = {
      display_name    = "China East 2 (Shanghai)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "asia-pacific"
      compliance_zone = "PBoC"
      jurisdiction    = "CN"
      supported_rails = ["CNAPS", "CIPS", "SWIFT_GPI"]
    }
    chinanorth2 = {
      display_name    = "China North 2 (Beijing)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 5
      vm_size         = "Standard_B2s"
      geo_group       = "asia-pacific"
      compliance_zone = "PBoC"
      jurisdiction    = "CN"
      supported_rails = ["CNAPS", "CIPS", "SWIFT_GPI"]
    }

    # =========================================================================
    # MIDDLE EAST
    # =========================================================================
    uaenorth = {
      display_name    = "UAE North (Dubai)"
      tier            = "standard"
      min_nodes       = 2
      max_nodes       = 8
      vm_size         = "Standard_D2s_v5"
      geo_group       = "middle-east"
      compliance_zone = "GENERIC"
      jurisdiction    = "AE"
      supported_rails = ["UAEFTS", "SWIFT_GPI"]
    }
    uaecentral = {
      display_name    = "UAE Central (Abu Dhabi)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "middle-east"
      compliance_zone = "GENERIC"
      jurisdiction    = "AE"
      supported_rails = ["UAEFTS", "SWIFT_GPI"]
    }
    qatarcentral = {
      display_name    = "Qatar Central (Doha)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "middle-east"
      compliance_zone = "GENERIC"
      jurisdiction    = "QA"
      supported_rails = ["QATCH", "SWIFT_GPI"]
    }
    israelcentral = {
      display_name    = "Israel Central (Tel Aviv)"
      tier            = "minimum"
      min_nodes       = 1
      max_nodes       = 3
      vm_size         = "Standard_B2s"
      geo_group       = "middle-east"
      compliance_zone = "GENERIC"
      jurisdiction    = "IL"
      supported_rails = ["ZAHAV", "SWIFT_GPI"]
    }
  }
}

# ---------------------------------------------------------------------------
# Module: Deploy minimum node in each region
# ---------------------------------------------------------------------------

module "region_node" {
  source   = "./modules/minimum-node"
  for_each = var.azure_regions

  region_key      = each.key
  region_config   = each.value
  environment     = var.environment
  central_endpoint = var.central_cluster_endpoint
  node_image      = var.edge_node_image
  tags            = var.tags
}

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

output "global_deployment_summary" {
  description = "Summary of all deployed regional nodes"
  value = {
    total_regions  = length(var.azure_regions)
    total_nodes    = sum([for r in var.azure_regions : r.min_nodes])
    by_geo_group = {
      for geo in distinct([for r in var.azure_regions : r.geo_group]) :
      geo => {
        regions = length([for r in var.azure_regions : r if r.geo_group == geo])
        nodes   = sum([for r in var.azure_regions : r.min_nodes if r.geo_group == geo])
      }
    }
    by_tier = {
      for tier in ["premium", "standard", "minimum"] :
      tier => {
        regions = length([for r in var.azure_regions : r if r.tier == tier])
        nodes   = sum([for r in var.azure_regions : r.min_nodes if r.tier == tier])
      }
    }
    by_compliance_zone = {
      for zone in distinct([for r in var.azure_regions : r.compliance_zone]) :
      zone => length([for r in var.azure_regions : r if r.compliance_zone == zone])
    }
  }
}

output "region_endpoints" {
  description = "Endpoints for each regional node"
  value = {
    for k, v in module.region_node : k => v.node_endpoint
  }
}
