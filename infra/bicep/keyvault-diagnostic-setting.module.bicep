// =============================================================================
// keyvault-diagnostic-setting.module.bicep
// -----------------------------------------------------------------------------
// Resource-group-scoped module: attaches the `korenet-keyvault-audit`
// diagnostic setting (AuditEvent -> Log Analytics) to ONE existing Key Vault.
// Invoked by keyvault-diagnostics.bicep (subscription scope) once per vault,
// because Bicep forbids declaring child resources across scopes directly
// (BCP139).
// =============================================================================

targetScope = 'resourceGroup'

@description('Name of the existing Key Vault in this resource group.')
param vaultName string

@description('Log Analytics workspace resource ID that receives AuditEvent logs.')
param workspaceResourceId string

@description('Name of the diagnostic setting.')
param diagnosticSettingName string = 'korenet-keyvault-audit'

@description('Enable AzurePolicyEvaluationDetails alongside AuditEvent. True for vaults; Managed HSMs reject this category and use the HSM module instead.')
param includePolicyEvaluationDetails bool = true

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: vaultName
}

var logCategories = concat(
  [
    {
      category: 'AuditEvent'
      enabled: true
      retentionPolicy: { enabled: false, days: 0 }
    }
  ],
  includePolicyEvaluationDetails ? [
    {
      category: 'AzurePolicyEvaluationDetails'
      enabled: true
      retentionPolicy: { enabled: false, days: 0 }
    }
  ] : []
)

resource auditDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: diagnosticSettingName
  scope: vault
  properties: {
    workspaceId: workspaceResourceId
    logs: logCategories
    metrics: [
      {
        category: 'AllMetrics'
        enabled: false
        retentionPolicy: { enabled: false, days: 0 }
      }
    ]
  }
}

output diagnosticSettingId string = auditDiagnostics.id
