// Key Vault AuditEvent diagnostics for a single vault. RG-scoped so the caller can
// fan out across the resource groups the vaults actually live in.
targetScope = 'resourceGroup'

@description('Name of the existing Key Vault to enable audit logging on.')
param vaultName string

@description('Resource ID of the Log Analytics workspace to stream audit logs to.')
param workspaceResourceId string

@description('Name of the diagnostic setting created on the vault.')
param settingName string = 'korenet-keyvault-audit'

@description('Also stream vault metrics. Off by default; AuditEvent is the compliance signal.')
param includeMetrics bool = false

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: vaultName
}

resource diagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: settingName
  scope: vault
  properties: {
    workspaceId: workspaceResourceId
    logs: [
      {
        category: 'AuditEvent'
        enabled: true
      }
      {
        category: 'AzurePolicyEvaluationDetails'
        enabled: true
      }
    ]
    // Retention is governed by the destination workspace; per-setting retentionPolicy is
    // retired and rejected on newer API versions.
    metrics: includeMetrics ? [
      {
        category: 'AllMetrics'
        enabled: true
      }
    ] : []
  }
}

output diagnosticSettingId string = diagnostics.id
