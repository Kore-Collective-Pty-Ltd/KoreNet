@description('LA-SA-Bankserv-Event-Ingest: Process Bankserv events from Service Bus')
param location string = resourceGroup().location
param apiBaseUrl string
param serviceBusConnectionId string
param serviceBusApiId string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'la-sa-bankserv-event-ingest'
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
        service_bus_trigger: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'get'
            path: '/subscriptions/{subscriptionName}/messages/head'
            queries: {
              queueType: 'Main'
              subscriptionName: 'sa-bankserv-events'
              topicName: 'sa.bankserv.events'
            }
          }
          recurrence: { frequency: 'Minute'; interval: 1 }
        }
      }
      actions: {
        parse_message: {
          type: 'ParseJson'
          inputs: {
            content: '@triggerBody()?["ContentData"]'
            schema: {
              type: 'object'
              properties: {
                eventType: { type: 'string' }
                transactionId: { type: 'string' }
                payload: { type: 'object' }
              }
            }
          }
          runAfter: {}
        }
        run_remediation: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '${apiBaseUrl}/sa/remediation/run'
            headers: { 'Content-Type': 'application/json' }
            body: {
              TransactionId: '@body('parse_message')?["transactionId"]'
              Actor: 'la-sa-bankserv-event-ingest'
              Reason: 'Bankserv event: @{body('parse_message')?["eventType"]}'
            }
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: managedIdentity.id
            }
          }
          runAfter: { parse_message: [ 'Succeeded' ] }
        }
        check_if_return: {
          type: 'If'
          expression: {
            and: [
              { equals: [ '@body('parse_message')?["eventType"]'; 'ReturnReceived' ] }
            ]
          }
          actions: {
            open_return_case: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '${apiBaseUrl}/cases/create'
                headers: { 'Content-Type': 'application/json' }
                body: {
                  CaseType: 'BankReturn'
                  Severity: 'High'
                  Owner: 'ops-team'
                  TransactionId: '@body('parse_message')?["transactionId"]'
                  EvidenceJson: '@{string(body('parse_message')?["payload"])}'
                }
              }
            }
          }
          runAfter: { run_remediation: [ 'Succeeded' ] }
        }
      }
      parameters: {
        '$connections': { type: 'Object'; defaultValue: {} }
      }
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
