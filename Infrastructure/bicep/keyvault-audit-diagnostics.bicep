// Enables Key Vault AuditEvent logging across the KoreNet estate.
//
// Measured 2026-08-02: all 21 vaults in the subscription had ZERO diagnostic settings,
// including koreconfigsa (bank credentials) and the six per-bank edge vaults. Without
// AuditEvent there is no record of which principal read or wrote a secret, and the
// Activity Log does NOT cover data-plane secret access.
//
// workspaceResourceId is deliberately REQUIRED - bank-vault audit logs should be routed
// to a deliberately chosen workspace, not defaulted into an unrelated one. Log ingestion
// is billable; trim `vaults` if the non-production entries are not wanted.
targetScope = 'subscription'

@description('Resource ID of the Log Analytics workspace that will receive AuditEvent logs.')
param workspaceResourceId string

@description('Vaults to enable audit logging on, as resourceGroup/name pairs.')
param vaults array = [
  // Production - bank credentials and settlement material.
  { resourceGroup: 'korenetprod', name: 'koreconfigsa' }
  { resourceGroup: 'korenetprod', name: 'korenet-kv' }
  { resourceGroup: 'korenetprod', name: 'kip-vault-seal' }
  // Per-bank edge vaults.
  { resourceGroup: 'rg-korenet-edge-standard-bank-production', name: 'kv-edge-standard-bank' }
  { resourceGroup: 'rg-korenet-edge-nedbank-production', name: 'kv-edge-nedbank' }
  { resourceGroup: 'rg-korenet-edge-absa-production', name: 'kv-edge-absa' }
  { resourceGroup: 'rg-korenet-edge-fnb-production', name: 'kv-edge-fnb' }
  { resourceGroup: 'rg-korenet-edge-capitec-production', name: 'kv-edge-capitec' }
  { resourceGroup: 'rg-korenet-edge-investec-production', name: 'kv-edge-investec' }
  // Regional bank node vaults.
  { resourceGroup: 'rg-korenet-banks-uksouth', name: 'kv-uksouth-qeyi' }
  { resourceGroup: 'rg-korenet-banks-ukwest', name: 'kv-ukwest-43c2' }
  { resourceGroup: 'rg-korenet-banks-westeurope', name: 'kv-westeurope-o99e' }
  { resourceGroup: 'rg-korenet-banks-southafricanorth', name: 'kv-southafricanorth-r736' }
  { resourceGroup: 'korenet-southafricanorth', name: 'kv-korenet-bffkoudglinj2' }
  { resourceGroup: 'korenet-eastus2', name: 'kv-korenet-cjyr25pvnbxgm' }
  // Platform and non-production.
  { resourceGroup: 'rg-korenet-blockchain-prod', name: 'kvkore23t7y' }
  { resourceGroup: 'korenet-pg-migration', name: 'korenet-pgmig-kv2' }
  { resourceGroup: 'AI', name: 'korehubvault' }
  { resourceGroup: 'rg-kip-cbs-dev', name: 'kvkipbixd4clvjcoae' }
  { resourceGroup: 'korenet-staging', name: 'mhsm-staging' }
  { resourceGroup: 'CorneML', name: 'corneml8713129561' }
]

@description('Name of the diagnostic setting created on each vault.')
param settingName string = 'korenet-keyvault-audit'

module vaultAudit 'modules/keyvault-audit-diagnostic-setting.bicep' = [for vault in vaults: {
  name: 'kvaudit-${vault.name}'
  scope: resourceGroup(vault.resourceGroup)
  params: {
    vaultName: vault.name
    workspaceResourceId: workspaceResourceId
    settingName: settingName
  }
}]

output enabledVaultCount int = length(vaults)
