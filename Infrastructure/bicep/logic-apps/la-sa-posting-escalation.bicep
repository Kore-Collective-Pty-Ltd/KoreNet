@description('LA-SA-Posting-Escalation: Escalate aged posting delay cases')
param location string = resourceGroup().location
param apiBaseUrl string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-posting-escalation'
  location: location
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
      triggers: {
        daily_recurrence: {
          type: 'Recurrence'
          recurrence: {
            frequency: 'Day'
            interval: 1
            timeZone: 'South Africa Standard Time'
            schedule: { hours: [ 8 ]; minutes: [ 0 ] }
          }
        }
      }
      actions: {
        query_aged_cases: {
          type: 'Http'
          inputs: {
            method: 'GET'
            uri: '${apiBaseUrl}/cases/search?caseType=PostingDelayBank&status=Open&limit=50'
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
          }
          runAfter: {}
        }
        for_each_case: {
          type: 'Foreach'
          foreach: '@body('query_aged_cases').items'
          actions: {
            generate_evidence_pack: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '${apiBaseUrl}/cases/@{items('for_each_case').id}/evidence-pack'
                authentication: {
                  type: 'ManagedServiceIdentity'
                  identity: managedIdentity.id
                }
              }
            }
            escalate_bank_posting: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '${apiBaseUrl}/cases/@{items('for_each_case').id}/escalate/bank-posting'
                authentication: {
                  type: 'ManagedServiceIdentity'
                  identity: managedIdentity.id
                }
              }
              runAfter: { generate_evidence_pack: [ 'Succeeded' ] }
            }
          }
          runAfter: { query_aged_cases: [ 'Succeeded' ] }
        }
      }
    }
  }
}

output logicAppId string = logicApp.id
