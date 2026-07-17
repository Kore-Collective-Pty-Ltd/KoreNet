@description('LA-SA-Backlog-Sweep: Weekly all-time backlog sweep')
param location string = resourceGroup().location
param apiBaseUrl string
param keyVaultName string = 'koreconfigsa'

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-backlog-sweep'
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
        weekly_recurrence: {
          type: 'Recurrence'
          recurrence: {
            frequency: 'Week'
            interval: 1
            timeZone: 'South Africa Standard Time'
            schedule: {
              hours: [ 2 ]
              minutes: [ 0 ]
              weekDays: [ 'Saturday' ]
            }
          }
        }
      }
      actions: {
        run_backlog_sweep: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '${apiBaseUrl}/sa/remediation/sweep'
            headers: { 'Content-Type': 'application/json' }
            body: {
              Scope: 'all_time'
              Mode: 'backlog_prioritized'
              BatchSize: 200
              MaxParallelism: 8
            }
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
            retryPolicy: { type: 'exponential'; count: 3; interval: 'PT1M' }
          }
          runAfter: {}
        }
        post_backlog_report: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@{parameters("teamsWebhookUrl")}'
            headers: { 'Content-Type': 'application/json' }
            body: {
              '@type': 'MessageCard'
              summary: 'SA Weekly Backlog Sweep'
              sections: [
                {
                  activityTitle: 'SA Weekly Backlog Sweep Complete'
                  facts: [
                    { name: 'Total Processed'; value: '@{body('run_backlog_sweep').totalProcessed}' }
                    { name: 'Blockers'; value: '@{body('run_backlog_sweep').blockersFound}' }
                  ]
                }
              ]
            }
          }
          runAfter: { run_backlog_sweep: [ 'Succeeded' ] }
        }
      }
      parameters: { teamsWebhookUrl: { type: 'String'; defaultValue: '' } }
    }
  }
}

output logicAppId string = logicApp.id
