// =============================================================================
// keyvault-diagnostics.bicep
// -----------------------------------------------------------------------------
// AuditEvent diagnostic settings for EVERY Azure Key Vault (and Managed HSM)
// in the subscription, streaming to a single Log Analytics workspace.
//
// WHY THIS EXISTS
//   Omega gap G-P0-012: Key Vault audit logging was absent — diagnostic
//   settings enumeration returned [] for the fleet. Remediated live on
//   2026-12-03 by creating the `korenet-keyvault-audit` diagnostic setting on
//   all 25 vaults + 2 Managed HSMs, targeting the existing `korenet-kv`
//   Log Analytics workspace (korenetprod, eastus2) — the same workspace the
//   majority of vaults already used. This module makes that posture
//   reproducible so it does not regress on the next infra reconcile.
//
// LIVE POSTURE (verified 2026-12-03)
//   - 25 Microsoft.KeyVault/vaults + 2 Microsoft.KeyVault/managedHSMs.
//   - Setting name: korenet-keyvault-audit on all of them.
//   - AuditEvent -> workspaceId = korenet-kv workspace.
//   - AzurePolicyEvaluationDetails enabled on vaults ONLY — Managed HSMs
//     reject that category (BadRequest, verified live).
//   - AllMetrics disabled everywhere (audit-only posture; metrics stay off).
//
// STRUCTURE
//   Subscription scope. Bicep cannot declare child resources (diagnostic
//   settings) on vaults in other resource groups directly (BCP139), so this
//   file fans out to two resourceGroup-scoped modules:
//     - keyvault-diagnostic-setting.module.bicep  (vaults)
//     - managedhsm-diagnostic-setting.module.bicep (Managed HSMs)
//
// APPLY (subscription scope — vaults span many resource groups)
//   az deployment sub create \
//     --location eastus2 \
//     --template-file infra/bicep/keyvault-diagnostics.bicep
//
//   Defaults below carry the full live inventory; pass the arrays explicitly
//   to extend coverage to new vaults.
// =============================================================================

targetScope = 'subscription'

@description('Log Analytics workspace resource ID that receives AuditEvent logs.')
param workspaceResourceId string = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.OperationalInsights/workspaces/korenet-kv'

@description('Name of the diagnostic setting created on each vault/HSM.')
param diagnosticSettingName string = 'korenet-keyvault-audit'

@description('Full resource IDs of all Microsoft.KeyVault/vaults to cover.')
param keyVaultResourceIds array = [
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/AI/providers/Microsoft.KeyVault/vaults/korehubvault'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-blockchain-prod/providers/Microsoft.KeyVault/vaults/kvkore23t7y'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenet-eastus2/providers/Microsoft.KeyVault/vaults/kv-korenet-cjyr25pvnbxgm'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-blockchain-prod/providers/Microsoft.KeyVault/vaults/korenet-genesis-hsm'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-uksouth/providers/Microsoft.KeyVault/vaults/kv-uksouth-qeyi'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-ukwest/providers/Microsoft.KeyVault/vaults/kv-ukwest-43c2'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneML/providers/Microsoft.KeyVault/vaults/corneml8713129561'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenet-southafricanorth/providers/Microsoft.KeyVault/vaults/kv-korenet-bffkoudglinj2'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-nedbank-production/providers/Microsoft.KeyVault/vaults/kv-edge-nedbank'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-standard-bank-production/providers/Microsoft.KeyVault/vaults/kv-edge-standard-bank'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-investec-production/providers/Microsoft.KeyVault/vaults/kv-edge-investec'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-capitec-production/providers/Microsoft.KeyVault/vaults/kv-edge-capitec'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-fnb-production/providers/Microsoft.KeyVault/vaults/kv-edge-fnb'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-edge-absa-production/providers/Microsoft.KeyVault/vaults/kv-edge-absa'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-southafricanorth/providers/Microsoft.KeyVault/vaults/kv-southafricanorth-r736'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-cattle-prod/providers/Microsoft.KeyVault/vaults/kv-cattle-prod'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-nomfc-production/providers/Microsoft.KeyVault/vaults/kv-nomfc-sdsbszmb'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-nomfc-production/providers/Microsoft.KeyVault/vaults/kv-nomfc-sbswszmb'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenet-pg-migration/providers/Microsoft.KeyVault/vaults/korenet-pgmig-kv2'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-westeurope/providers/Microsoft.KeyVault/vaults/kv-westeurope-o99e'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.KeyVault/vaults/korenet-kv'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.KeyVault/vaults/koreconfigsa'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-kip-cbs-dev/providers/Microsoft.KeyVault/vaults/kvkipbixd4clvjcoae'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.KeyVault/vaults/kip-vault-seal'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.KeyVault/vaults/kore-sovereign-seal'
]

@description('Full resource IDs of all Microsoft.KeyVault/managedHSMs to cover.')
param managedHsmResourceIds array = [
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.KeyVault/managedHSMs/mhsm-korenet-prod'
  '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenet-staging/providers/Microsoft.KeyVault/managedHSMs/mhsm-staging'
]

// -----------------------------------------------------------------------------
// Fan-out: one module deployment per vault, scoped to the vault's resource group.
// Resource ID positions: [4] = resourceGroups/<rg>, [8] = resource name.
// -----------------------------------------------------------------------------
module vaultDiagnostics 'keyvault-diagnostic-setting.module.bicep' = [for id in keyVaultResourceIds: {
  name: 'kvdiag-${replace(replace(split(id, '/')[8], '(', ''), ')', '')}'
  scope: resourceGroup(split(id, '/')[4])
  params: {
    vaultName: split(id, '/')[8]
    workspaceResourceId: workspaceResourceId
    diagnosticSettingName: diagnosticSettingName
    includePolicyEvaluationDetails: true
  }
}]

module hsmDiagnostics 'managedhsm-diagnostic-setting.module.bicep' = [for id in managedHsmResourceIds: {
  name: 'hsmdiag-${split(id, '/')[8]}'
  scope: resourceGroup(split(id, '/')[4])
  params: {
    managedHsmName: split(id, '/')[8]
    workspaceResourceId: workspaceResourceId
    diagnosticSettingName: diagnosticSettingName
  }
}]

output coveredVaultCount int = length(keyVaultResourceIds)
output coveredHsmCount int = length(managedHsmResourceIds)
output workspaceResourceId string = workspaceResourceId
