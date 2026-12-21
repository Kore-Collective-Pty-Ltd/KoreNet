// =============================================================================
// KoreNet MCP Infrastructure — prod.bicepparam
// Production parameter overrides for mcp-infra.bicep
// Deploy to: korenetprod resource group
// AKS cluster: akskoreneet (korenetprod, eastus) — OIDC+WI already enabled
// ACR: korenetsacr (KoreNet RG) — existing, not recreated
// =============================================================================

using '../mcp-infra.bicep'

param location = 'eastus'
param environment = 'prod'

// Existing AKS cluster details
param aksClusterName = 'akskoreneet'
param existingAksResourceGroup = 'korenetprod'

// Use existing korenetsacr — do NOT create a new ACR
param createAcr = false
param acrName = 'korenetsacr'

// Dedicated Service Bus for MCP error routing topics
param serviceBusNamespaceName = 'sb-korenet-mcp'
param serviceBusSku = 'Standard'

param enableKeyVault = false

param tags = {
  environment: 'prod'
  project: 'korenet-mcp'
  managedBy: 'bicep'
  cluster: 'akskoreneet'
}
