@description('LA-SA-Daily-Sweep: Daily remediation sweep for SA payments')
param location string = resourceGroup().location
param apiBaseUrl string
param keyVaultName string = 'koreconfigsa'
param appInsightsName string = 'korenet-ai'

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-daily-sweep'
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
            schedule: {
              hours: [ 6 ]
              minutes: [ 0 ]
            }
          }
        }
      }
      actions: {
        run_sweep: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '${apiBaseUrl}/sa/remediation/sweep'
            headers: {
              'Content-Type': 'application/json'
            }
            body: {
              Scope: 'last_7_days'
              Mode: 'standard'
              BatchSize: 100
              MaxParallelism: 4
            }
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
            retryPolicy: {
              type: 'exponential'
              count: 3
              interval: 'PT30S'
              maximumInterval: 'PT5M'
            }
          }
          runAfter: {}
        }
        get_portfolio_snapshot: {
          type: 'Http'
          inputs: {
            method: 'GET'
            uri: '${apiBaseUrl}/sa/portfolio/snapshot'
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
          }
          runAfter: {
            run_sweep: [ 'Succeeded' ]
          }
        }
        post_teams_summary: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@{parameters("teamsWebhookUrl")}'
            headers: {
              'Content-Type': 'application/json'
            }
            body: {
              '@type': 'MessageCard'
              summary: 'SA Daily Sweep Complete'
              sections: [
                {
                  activityTitle: 'SA Daily Remediation Sweep'
                  facts: [
                    { name: 'Status'; value: 'Completed' }
                    { name: 'Processed'; value: '@{body('run_sweep').totalProcessed}' }
                    { name: 'Made Spendable'; value: '@{body('run_sweep').madeSpendable}' }
                    { name: 'Blockers Found'; value: '@{body('run_sweep').blockersFound}' }
                    { name: 'Cases Opened'; value: '@{body('run_sweep').casesOpened}' }
                  ]
                }
              ]
            }
          }
          runAfter: {
            get_portfolio_snapshot: [ 'Succeeded' ]
          }
        }
      }
      parameters: {
        teamsWebhookUrl: {
          type: 'String'
          defaultValue: ''
        }
      }
    }
  }
}

output logicAppId string = logicApp.id
output logicAppName string = logicApp.name
