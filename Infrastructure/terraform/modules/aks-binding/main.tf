# KoreNet AKS Binding Module
# Version: 7.7.7
# Purpose: Bind to existing Azure infrastructure resources for KoreNet deployment
# This module uses data sources to reference existing resources - NO new resources created

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.0"
    }
  }
}

# Variables with defaults and env var support
variable "aks_resource_group" {
  description = "Resource group containing the AKS cluster"
  type        = string
  default     = "korenetprod"
}

variable "shared_resource_group" {
  description = "Resource group containing shared resources (ACR, Key Vault, etc.)"
  type        = string
  default     = "korenetprod"
}

variable "aks_cluster_name" {
  description = "Name of the existing AKS cluster"
  type        = string
  default     = "akskoreneet"
}

variable "acr_name" {
  description = "Name of the existing Azure Container Registry"
  type        = string
  default     = "korenetsacr"
}

variable "key_vault_name" {
  description = "Name of the existing Azure Key Vault for secrets"
  type        = string
  default     = "korenet-kv"
}

variable "config_key_vault_name" {
  description = "Name of the existing Azure Key Vault for configuration secrets"
  type        = string
  default     = "koreconfigsa"
}

variable "app_insights_name" {
  description = "Name of the existing Application Insights instance"
  type        = string
  default     = "korenetai"
}

variable "service_bus_namespace" {
  description = "Name of the existing Service Bus namespace"
  type        = string
  default     = "korenet"
}

variable "cosmos_account_name" {
  description = "Name of the existing Cosmos DB account"
  type        = string
  default     = "korenetcosmos"
}

variable "postgresql_server_name" {
  description = "Name of the existing Azure Database for PostgreSQL Flexible Server"
  type        = string
  default     = "korenetprog"
}

variable "subscription_id" {
  description = "Azure subscription ID"
  type        = string
  default     = ""
}

# Data source: Existing AKS Cluster
data "azurerm_kubernetes_cluster" "akskoreneet" {
  name                = var.aks_cluster_name
  resource_group_name = var.aks_resource_group
}

# Data source: Existing Azure Container Registry
data "azurerm_container_registry" "korenetsacr" {
  name                = var.acr_name
  resource_group_name = var.shared_resource_group
}

# Data source: Existing Key Vault for TLS certificates
data "azurerm_key_vault" "korenet_kv" {
  name                = var.key_vault_name
  resource_group_name = var.shared_resource_group
}

# Data source: Existing Key Vault for configuration secrets
data "azurerm_key_vault" "koreconfigsa" {
  name                = var.config_key_vault_name
  resource_group_name = var.shared_resource_group
}

# Data source: Existing Application Insights
data "azurerm_application_insights" "korenetai" {
  name                = var.app_insights_name
  resource_group_name = var.shared_resource_group
}

# Data source: Existing Service Bus Namespace
data "azurerm_servicebus_namespace" "korenet" {
  name                = var.service_bus_namespace
  resource_group_name = var.shared_resource_group
}

# Data source: Existing Azure Database for PostgreSQL Flexible Server
data "azurerm_postgresql_flexible_server" "korenetprog" {
  name                = var.postgresql_server_name
  resource_group_name = var.shared_resource_group
}

# Outputs for use by other modules and Helm deployments
output "aks_cluster_id" {
  description = "ID of the AKS cluster"
  value       = data.azurerm_kubernetes_cluster.akskoreneet.id
}

output "aks_cluster_name" {
  description = "Name of the AKS cluster"
  value       = data.azurerm_kubernetes_cluster.akskoreneet.name
}

output "aks_kube_config" {
  description = "Kubernetes configuration for the AKS cluster"
  value       = data.azurerm_kubernetes_cluster.akskoreneet.kube_config_raw
  sensitive   = true
}

output "aks_host" {
  description = "Kubernetes API server host"
  value       = data.azurerm_kubernetes_cluster.akskoreneet.kube_config[0].host
}

output "acr_login_server" {
  description = "Login server URL for the container registry"
  value       = data.azurerm_container_registry.korenetsacr.login_server
}

output "acr_admin_username" {
  description = "Admin username for the container registry"
  value       = data.azurerm_container_registry.korenetsacr.admin_username
}

output "key_vault_uri" {
  description = "URI of the Key Vault for TLS certificates"
  value       = data.azurerm_key_vault.korenet_kv.vault_uri
}

output "config_key_vault_uri" {
  description = "URI of the Key Vault for configuration secrets"
  value       = data.azurerm_key_vault.koreconfigsa.vault_uri
}

output "app_insights_connection_string" {
  description = "Connection string for Application Insights"
  value       = data.azurerm_application_insights.korenetai.connection_string
  sensitive   = true
}

output "app_insights_instrumentation_key" {
  description = "Instrumentation key for Application Insights"
  value       = data.azurerm_application_insights.korenetai.instrumentation_key
  sensitive   = true
}

output "service_bus_connection_string" {
  description = "Primary connection string for Service Bus"
  value       = data.azurerm_servicebus_namespace.korenet.default_primary_connection_string
  sensitive   = true
}

output "service_bus_endpoint" {
  description = "Service Bus endpoint"
  value       = data.azurerm_servicebus_namespace.korenet.endpoint
}

output "postgresql_server_fqdn" {
  description = "Fully qualified domain name of the PostgreSQL server"
  value       = data.azurerm_postgresql_flexible_server.korenetprog.fqdn
}

output "postgresql_server_id" {
  description = "ID of the PostgreSQL server"
  value       = data.azurerm_postgresql_flexible_server.korenetprog.id
}

# Local values for Helm deployment
locals {
  helm_values = {
    global = {
      image = {
        registry = data.azurerm_container_registry.korenetsacr.login_server
        tag      = "7.7.7"
      }
      keyVault = {
        name = var.key_vault_name
        uri  = data.azurerm_key_vault.korenet_kv.vault_uri
      }
      appInsights = {
        connectionString = data.azurerm_application_insights.korenetai.connection_string
      }
      serviceBus = {
        endpoint = data.azurerm_servicebus_namespace.korenet.endpoint
      }
      postgresql = {
        server = data.azurerm_postgresql_flexible_server.korenetprog.fqdn
      }
    }
  }
}

output "helm_values" {
  description = "Values to pass to Helm charts"
  value       = local.helm_values
  sensitive   = true
}
