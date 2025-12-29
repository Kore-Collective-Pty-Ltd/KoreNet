// Treasury Genesis Enforcer Logic App - Bicep Template
// Version: 7.7.7
// Deploys Azure Logic App for Treasury Genesis operational enablement

@description('Name of the Logic App')
param logicAppName string = 'treasury-genesis-enforcer'

@description('Location for all resources')
param location string = resourceGroup().location

@description('LICK validation endpoint URL')
param lickValidationEndpoint string = 'https://lick.korenet.cloud'

@description('Service Bus namespace name')
param serviceBusNamespace string = 'korenet'

@description('Key Vault name for secrets')
param keyVaultName string = 'koreconfigsa'

@description('Tags for all resources')
param tags object = {
  environment: 'production'
  application: 'korenet'
  module: 'treasury-genesis'
  version: '7.7.7'
}

// Existing Key Vault reference
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// Existing Service Bus namespace reference
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespace
}

// Service Bus queues for treasury operations
resource treasuryJournalsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'treasury-journals'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource treasurySettlementTestsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'treasury-settlement-tests'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource treasuryConfirmationsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'treasury-confirmations'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

// User-assigned managed identity for Logic App
resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${logicAppName}-identity'
  location: location
  tags: tags
}

// Key Vault access policy for managed identity
resource keyVaultAccessPolicy 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = {
  parent: keyVault
  name: 'add'
  properties: {
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: managedIdentity.properties.principalId
        permissions: {
          secrets: [
            'get'
            'list'
          ]
        }
      }
    ]
  }
}

// Service Bus role assignment for managed identity
resource serviceBusRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, managedIdentity.id, 'Azure Service Bus Data Sender')
  scope: serviceBus
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39') // Azure Service Bus Data Sender
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Logic App Standard (Consumption plan)
resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: logicAppName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    state: 'Enabled'
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      parameters: {
        '$connections': {
          defaultValue: {}
          type: 'Object'
        }
        lickValidationEndpoint: {
          defaultValue: lickValidationEndpoint
          type: 'String'
        }
        serviceBusNamespace: {
          defaultValue: serviceBusNamespace
          type: 'String'
        }
        keyVaultName: {
          defaultValue: keyVaultName
          type: 'String'
        }
      }
      triggers: {
        manual: {
          type: 'Request'
          kind: 'Http'
          inputs: {
            method: 'POST'
            relativePath: '/treasury/genesis/enforce'
            schema: {
              type: 'object'
              properties: {
                bank: { type: 'string' }
                treasuryRef: { type: 'string' }
                operatingRef: { type: 'string' }
                settlementRef: { type: 'string' }
                courtesyDepositRef: { type: 'string' }
                currency: { type: 'string' }
                jurisdiction: { type: 'string' }
                mode: { type: 'string' }
                ledger_classification_confirmed: { type: 'boolean' }
                callable: { type: 'boolean' }
                internal_journal_enabled: { type: 'boolean' }
                ops_contact: { type: 'string' }
                escalation_contact: { type: 'string' }
                testAmount: { type: 'number' }
                signature: { type: 'string' }
                timestamp: { type: 'string' }
              }
              required: ['bank', 'treasuryRef', 'operatingRef', 'settlementRef', 'currency', 'jurisdiction', 'mode']
            }
          }
        }
      }
      actions: {
        Initialize_Response: {
          type: 'InitializeVariable'
          inputs: {
            variables: [
              {
                name: 'responseStatus'
                type: 'string'
                value: 'PENDING'
              }
            ]
          }
          runAfter: {}
        }
        Initialize_ReasonCodes: {
          type: 'InitializeVariable'
          inputs: {
            variables: [
              {
                name: 'reasonCodes'
                type: 'array'
                value: []
              }
            ]
          }
          runAfter: {
            Initialize_Response: ['Succeeded']
          }
        }
        Response: {
          type: 'Response'
          kind: 'Http'
          inputs: {
            statusCode: 200
            headers: {
              'Content-Type': 'application/json'
            }
            body: {
              status: '@{variables(\'responseStatus\')}'
              bank: '@{triggerBody()?[\'bank\']}'
              mode: '@{triggerBody()?[\'mode\']}'
              reasonCodes: '@{variables(\'reasonCodes\')}'
              timestamp: '@{utcNow()}'
            }
          }
          runAfter: {
            Initialize_ReasonCodes: ['Succeeded']
          }
        }
      }
      outputs: {}
    }
  }
}

// Diagnostic settings for Logic App
resource logicAppDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: '${logicAppName}-diagnostics'
  scope: logicApp
  properties: {
    logs: [
      {
        category: 'WorkflowRuntime'
        enabled: true
        retentionPolicy: {
          enabled: true
          days: 30
        }
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
        retentionPolicy: {
          enabled: true
          days: 30
        }
      }
    ]
  }
}

// Outputs
output logicAppId string = logicApp.id
output logicAppName string = logicApp.name
output logicAppCallbackUrl string = listCallbackUrl(resourceId('Microsoft.Logic/workflows/triggers', logicApp.name, 'manual'), '2019-05-01').value
output managedIdentityId string = managedIdentity.id
output managedIdentityPrincipalId string = managedIdentity.properties.principalId
