# KoreNet Treasury Namespace Infrastructure
# Version: 7.7.7
#
# This module provisions the korenet-treasury namespace infrastructure
# for the Ledger Assertion & Release Engine with Sentinel Enforcement
# and Treasury Override capabilities.

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~>3.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~>2.0"
    }
  }
}

variable "resource_group_name" {
  description = "Azure resource group name"
  type        = string
  default     = "korenetprod"
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "South Africa North"
}

variable "aks_cluster_name" {
  description = "AKS cluster name"
  type        = string
  default     = "akskoreneet"
}

variable "sql_server" {
  description = "Azure SQL server host (PostgreSQL retired). Credentials come from korenet-secrets key sql-connection-string, never this ConfigMap."
  type        = string
  default     = "korenet-sql-san-prod.database.windows.net"
}

variable "sql_database" {
  description = "Azure SQL database name"
  type        = string
  default     = "KoreNetProd"
}

variable "cosmos_account_name" {
  description = "Cosmos DB account name for event store"
  type        = string
  default     = "korenet-cosmos"
}

variable "key_vault_name" {
  description = "Azure Key Vault name for secrets"
  type        = string
  default     = "koreconfigsa"
}

variable "service_bus_namespace" {
  description = "Azure Service Bus namespace"
  type        = string
  default     = "korenet-servicebus"
}

variable "redis_host" {
  description = "Azure Redis Cache host"
  type        = string
  default     = "korenet-redis.redis.cache.windows.net"
}

# Data sources
data "azurerm_resource_group" "korenetprod" {
  name = var.resource_group_name
}

data "azurerm_kubernetes_cluster" "akskoreneet" {
  name                = var.aks_cluster_name
  resource_group_name = var.resource_group_name
}

data "azurerm_key_vault" "koreconfigsa" {
  name                = var.key_vault_name
  resource_group_name = var.resource_group_name
}

# Kubernetes namespace for treasury services
resource "kubernetes_namespace" "korenet_treasury" {
  metadata {
    name = "korenet-treasury"
    labels = {
      "app.kubernetes.io/name"       = "korenet-treasury"
      "app.kubernetes.io/version"    = "7.7.7"
      "app.kubernetes.io/component"  = "treasury"
      "app.kubernetes.io/part-of"    = "korenet"
      "app.kubernetes.io/managed-by" = "terraform"
      "korenet.io/tier"           = "omega-ultra-sovereign"
      "korenet.cloud/mode"           = "production"
    }
    annotations = {
      "korenet.cloud/description" = "KoreNet Treasury Namespace - Ledger Assertion & Release Engine"
      "korenet.cloud/owner"       = "bryan@korenet.cloud"
    }
  }
}

# Service accounts for treasury services
resource "kubernetes_service_account" "ledger_truth" {
  metadata {
    name      = "ledger-truth"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "ledger-truth"
      "app.kubernetes.io/component" = "ledger-assertion"
    }
  }
  automount_service_account_token = true
}

resource "kubernetes_service_account" "sentinel_enforce" {
  metadata {
    name      = "sentinel-enforce"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "sentinel-enforce"
      "app.kubernetes.io/component" = "enforcement"
    }
  }
  automount_service_account_token = true
}

resource "kubernetes_service_account" "treasury_assert" {
  metadata {
    name      = "treasury-assert"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "treasury-assert"
      "app.kubernetes.io/component" = "treasury-override"
    }
  }
  automount_service_account_token = true
}

resource "kubernetes_service_account" "forensic_pack" {
  metadata {
    name      = "forensic-pack"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "forensic-pack"
      "app.kubernetes.io/component" = "forensic-generator"
    }
  }
  automount_service_account_token = true
}

# ConfigMap for treasury services configuration
resource "kubernetes_config_map" "treasury_config" {
  metadata {
    name      = "treasury-config"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "treasury-config"
      "app.kubernetes.io/component" = "configuration"
    }
  }

  data = {
    "ASPNETCORE_ENVIRONMENT"     = "Production"
    "SQL_SERVER"                 = var.sql_server
    "SQL_DATABASE"               = var.sql_database
    "SQL_PORT"                   = "1433"
    "SQL_ENCRYPT"                = "True"
    "REDIS_HOST"                 = var.redis_host
    "REDIS_PORT"                 = "6380"
    "REDIS_SSL"                  = "true"
    "SERVICE_BUS_NAMESPACE"      = var.service_bus_namespace
    "KEY_VAULT_URI"              = "https://${var.key_vault_name}.vault.azure.net"
    "LICK_VARIANT"               = "sovereign"
    "SENTINEL_MODE"              = "LIVE"
    "ENFORCEMENT_MODE"           = "PASSIVE"
    "BLOCKCHAIN_MODE"            = "PRODUCTION"
    "AUDIT_RETENTION_DAYS"       = "2555"
    "SLA_T0_HOURS"               = "24"
    "SLA_T1_HOURS"               = "48"
    "HUMAN_GATE_ACTOR"           = "bryan@korenet.cloud"
    "TARGET_REGULATOR"           = "SARB"
  }
}

# Sentinel / KRPT escalation config ConfigMap
#
# Reads authoritative YAML from the repo's ./config/sentinel/ and
# ./config/krpt/ directories instead of hardcoding inline JSON. This
# matches the ConfigMap produced by
# Infrastructure/helm/sentinel-escalation-seed and keeps Terraform-managed
# and Helm-managed clusters in lock-step.
#
# The resource used to be named "sentinel-escalation-config" and emitted a
# single hardcoded "escalation-tiers.json" key. No consumer ever mounted
# that key; all real consumers read the YAML files by name (via the
# SentinelConfigLoader in CommonFabric). The rename to
# "sentinel-escalation-files" aligns with those consumers and prevents
# future drift. If your Terraform state still contains the old resource
# address it will be destroyed and replaced on the next apply; the old
# ConfigMap has no live readers.
#
# DO NOT reintroduce prefixed keys ("sentinel--*.yaml", "krpt--*.yaml") or
# items: mappings on consumer volumes. That combination double-nests files
# under /config/sentinel/sentinel/* and crashed ~702 pods in Jan 2026 — see
# Infrastructure/helm/sentinel-escalation-seed/README.md for the full
# post-mortem and PR #4518.
resource "kubernetes_config_map" "sentinel_escalation_files" {
  metadata {
    name      = "sentinel-escalation-files"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"       = "sentinel-escalation-files"
      "app.kubernetes.io/component"  = "sentinel-config"
      "app.kubernetes.io/managed-by" = "terraform"
      "korenet.cloud/authoritative-source" = "true"
      "korenet.cloud/replaces"          = "sentinel-escalation-config"
    }
    annotations = {
      "korenet.cloud/post-mortem" = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/4518"
    }
  }

  data = {
    "sentinel.core.yaml"     = file("${path.module}/../../../../config/sentinel/sentinel.core.yaml")
    "documents.yaml"         = file("${path.module}/../../../../config/sentinel/documents.yaml")
    "escalation_policy.yaml" = file("${path.module}/../../../../config/sentinel/escalation_policy.yaml")
    "sla_overrides.yaml"     = file("${path.module}/../../../../config/sentinel/sla_overrides.yaml")
    "templates.yaml"         = file("${path.module}/../../../../config/sentinel/templates.yaml")
    "dashboard.schema.json"  = file("${path.module}/../../../../config/sentinel/dashboard.schema.json")
    "krpt.triggers.yaml"     = file("${path.module}/../../../../config/krpt/triggers.yaml")
  }
}

# ConfigMap for regulator configurations
resource "kubernetes_config_map" "regulator_config" {
  metadata {
    name      = "regulator-config"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
    labels = {
      "app.kubernetes.io/name"      = "regulator-config"
      "app.kubernetes.io/component" = "forensic"
    }
  }

  data = {
    "regulators.json" = jsonencode({
      regulators = {
        SARB = {
          code         = "SARB"
          name         = "South African Reserve Bank"
          country      = "ZA"
          jurisdiction = "South Africa"
          framework    = "South African Banking Regulations, NPS Act"
        }
        FED = {
          code         = "FED"
          name         = "Federal Reserve System"
          country      = "US"
          jurisdiction = "United States"
          framework    = "Federal Reserve Regulations, Dodd-Frank Act"
        }
        ECB = {
          code         = "ECB"
          name         = "European Central Bank"
          country      = "EU"
          jurisdiction = "European Union"
          framework    = "EU Banking Directives, PSD2"
        }
        FCA = {
          code         = "FCA"
          name         = "Financial Conduct Authority"
          country      = "GB"
          jurisdiction = "United Kingdom"
          framework    = "UK Financial Services Act, FCA Handbook"
        }
        BIS = {
          code         = "BIS"
          name         = "Bank for International Settlements"
          country      = "CH"
          jurisdiction = "International"
          framework    = "Basel III/IV Framework"
        }
      }
    })
  }
}

# RBAC - ClusterRole for treasury services
resource "kubernetes_cluster_role" "treasury_services" {
  metadata {
    name = "korenet-treasury-services"
    labels = {
      "app.kubernetes.io/name"    = "korenet-treasury-services"
      "app.kubernetes.io/part-of" = "korenet"
    }
  }

  rule {
    api_groups = [""]
    resources  = ["configmaps", "secrets", "services", "endpoints"]
    verbs      = ["get", "list", "watch"]
  }

  rule {
    api_groups = [""]
    resources  = ["events"]
    verbs      = ["create", "patch"]
  }

  rule {
    api_groups = ["coordination.k8s.io"]
    resources  = ["leases"]
    verbs      = ["get", "list", "watch", "create", "update", "patch", "delete"]
  }
}

# RBAC - RoleBinding for treasury namespace
resource "kubernetes_role_binding" "treasury_services" {
  metadata {
    name      = "korenet-treasury-services"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "ClusterRole"
    name      = kubernetes_cluster_role.treasury_services.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account.ledger_truth.metadata[0].name
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account.sentinel_enforce.metadata[0].name
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account.treasury_assert.metadata[0].name
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account.forensic_pack.metadata[0].name
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }
}

# Network Policy - Allow internal communication
resource "kubernetes_network_policy" "treasury_internal" {
  metadata {
    name      = "treasury-internal"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  spec {
    pod_selector {}

    ingress {
      from {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = "korenet-treasury"
          }
        }
      }
      from {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = "default"
          }
        }
      }
      from {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = "korenet"
          }
        }
      }
    }

    egress {
      to {
        namespace_selector {}
      }
    }

    policy_types = ["Ingress", "Egress"]
  }
}

# Resource Quota for treasury namespace
resource "kubernetes_resource_quota" "treasury_quota" {
  metadata {
    name      = "treasury-quota"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  spec {
    hard = {
      "requests.cpu"    = "8"
      "requests.memory" = "16Gi"
      "limits.cpu"      = "16"
      "limits.memory"   = "32Gi"
      "pods"            = "50"
      "services"        = "20"
      "configmaps"      = "30"
      "secrets"         = "30"
    }
  }
}

# Limit Range for treasury namespace
resource "kubernetes_limit_range" "treasury_limits" {
  metadata {
    name      = "treasury-limits"
    namespace = kubernetes_namespace.korenet_treasury.metadata[0].name
  }

  spec {
    limit {
      type = "Container"
      default = {
        cpu    = "500m"
        memory = "512Mi"
      }
      default_request = {
        cpu    = "100m"
        memory = "128Mi"
      }
      max = {
        cpu    = "4"
        memory = "8Gi"
      }
      min = {
        cpu    = "50m"
        memory = "64Mi"
      }
    }
  }
}

# Outputs
output "namespace_name" {
  description = "Treasury namespace name"
  value       = kubernetes_namespace.korenet_treasury.metadata[0].name
}

output "service_accounts" {
  description = "Service account names"
  value = {
    ledger_truth     = kubernetes_service_account.ledger_truth.metadata[0].name
    sentinel_enforce = kubernetes_service_account.sentinel_enforce.metadata[0].name
    treasury_assert  = kubernetes_service_account.treasury_assert.metadata[0].name
    forensic_pack    = kubernetes_service_account.forensic_pack.metadata[0].name
  }
}

output "config_maps" {
  description = "ConfigMap names"
  value = {
    treasury_config    = kubernetes_config_map.treasury_config.metadata[0].name
    escalation_config  = kubernetes_config_map.sentinel_escalation_files.metadata[0].name
    regulator_config   = kubernetes_config_map.regulator_config.metadata[0].name
  }
}
