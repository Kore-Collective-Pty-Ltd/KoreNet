@description('LA-SA-Compliance-SLA-Watch: Hourly compliance SLA monitoring')
param location string = resourceGroup().location
param apiBaseUrl string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-compliance-sla-watch'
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
        hourly_recurrence: {
          type: 'Recurrence'
          recurrence: { frequency: 'Hour'; interval: 1 }
        }
      }
      actions: {
        query_breached_holds: {
          type: 'Http'
          inputs: {
            method: 'GET'
            uri: '${apiBaseUrl}/compliance/holds/search?status=Active&limit=100'
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
          }
          runAfter: {}
        }
        notify_compliance_team: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@{parameters("teamsWebhookUrl")}'
            headers: { 'Content-Type': 'application/json' }
            body: {
              '@type': 'MessageCard'
              summary: 'Compliance SLA Watch'
              sections: [
                {
                  activityTitle: 'Active Compliance Holds'
                  facts: [
                    { name: 'Active Holds'; value: '@{body('query_breached_holds').total}' }
                  ]
                }
              ]
            }
          }
          runAfter: { query_breached_holds: [ 'Succeeded' ] }
        }
      }
      parameters: { teamsWebhookUrl: { type: 'String'; defaultValue: '' } }
    }
  }
}

output logicAppId string = logicApp.id
