// =============================================================================
// managedhsm-diagnostic-setting.module.bicep
// -----------------------------------------------------------------------------
// Resource-group-scoped module: attaches the `korenet-keyvault-audit`
// diagnostic setting (AuditEvent -> Log Analytics) to ONE existing
// Microsoft.KeyVault/managedHSMs. Managed HSMs do NOT support the
// AzurePolicyEvaluationDetails category (rejected live with BadRequest), so
// this module emits AuditEvent only.
// =============================================================================

targetScope = 'resourceGroup'

@description('Name of the existing Managed HSM in this resource group.')
param managedHsmName string

@description('Log Analytics workspace resource ID that receives AuditEvent logs.')
param workspaceResourceId string

@description('Name of the diagnostic setting.')
param diagnosticSettingName string = 'korenet-keyvault-audit'

resource hsm 'Microsoft.KeyVault/managedHSMs@2023-07-01' existing = {
  name: managedHsmName
}

resource auditDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: diagnosticSettingName
  scope: hsm
  properties: {
    workspaceId: workspaceResourceId
    logs: [
      {
        category: 'AuditEvent'
        enabled: true
        retentionPolicy: { enabled: false, days: 0 }
      }
    ]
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
