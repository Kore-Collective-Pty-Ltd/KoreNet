@description('LA-SA-EvidencePack-Auto: Auto-generate evidence packs on case events')
param location string = resourceGroup().location
param apiBaseUrl string
param serviceBusConnectionId string
param serviceBusApiId string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-evidencepack-auto'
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
        case_event_trigger: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'get'
            path: '/subscriptions/{subscriptionName}/messages/head'
            queries: {
              queueType: 'Main'
              subscriptionName: 'sa-case-events'
              topicName: 'sa.case.events'
            }
          }
          recurrence: { frequency: 'Minute'; interval: 5 }
        }
      }
      actions: {
        parse_event: {
          type: 'ParseJson'
          inputs: {
            content: '@triggerBody()?["ContentData"]'
            schema: {
              type: 'object'
              properties: {
                caseId: { type: 'string' }
                eventType: { type: 'string' }
              }
            }
          }
          runAfter: {}
        }
        generate_evidence_pack: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '${apiBaseUrl}/cases/@{body('parse_event')?["caseId"]}/evidence-pack'
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
          }
          runAfter: { parse_event: [ 'Succeeded' ] }
        }
      }
      parameters: { '$connections': { type: 'Object'; defaultValue: {} } }
    }
    parameters: {
      '$connections': {
        value: {
          servicebus: {
            connectionId: serviceBusConnectionId
            connectionName: 'korenet-servicebus-connection'
            id: serviceBusApiId
          }
        }
      }
    }
  }
}

output logicAppId string = logicApp.id
