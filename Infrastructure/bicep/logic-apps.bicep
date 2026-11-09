@description('KoreNet Logic Apps workflow orchestration. Subscribes to the Event Grid notification topic and fans out notifications/orchestration steps.')

param location string = resourceGroup().location

@description('Logic App (Consumption) workflow name.')
param logicAppName string = 'korenet-notify-workflow'

@description('Name of the existing Event Grid topic (provisioned by messaging.bicep) to subscribe to.')
param eventGridTopicName string = 'korenet-events'

@description('Event types from the Event Grid topic to route to this workflow. Empty = all event types.')
param includedEventTypes array = []

resource eventGridTopic 'Microsoft.EventGrid/topics@2024-06-01-preview' existing = {
  name: eventGridTopicName
}

// Consumption Logic App with an HTTP request trigger. Event Grid delivers events
// here as a webhook; Logic Apps natively answers the Event Grid validation handshake.
resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: logicAppName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    state: 'Enabled'
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      parameters: {}
      triggers: {
        When_an_Event_Grid_event_is_received: {
          type: 'Request'
          kind: 'Http'
          inputs: {
            schema: {
              type: 'array'
              items: {
                type: 'object'
                properties: {
                  id: { type: 'string' }
                  topic: { type: 'string' }
                  subject: { type: 'string' }
                  eventType: { type: 'string' }
                  eventTime: { type: 'string' }
                  data: { type: 'object' }
                }
              }
            }
          }
        }
      }
      actions: {
        For_each_event: {
          type: 'Foreach'
          foreach: '@triggerBody()'
          actions: {
            // Placeholder routing step. Replace/extend with connector actions
            // (Teams, Outlook, ServiceBus, HTTP) as notification needs are finalised.
            Compose_notification: {
              type: 'Compose'
              inputs: {
                subject: '@items(\'For_each_event\')?[\'subject\']'
                eventType: '@items(\'For_each_event\')?[\'eventType\']'
                eventTime: '@items(\'For_each_event\')?[\'eventTime\']'
                data: '@items(\'For_each_event\')?[\'data\']'
              }
            }
          }
        }
      }
      outputs: {}
    }
  }
}

// Route Event Grid topic events to the Logic App trigger URL.
resource eventSubscription 'Microsoft.EventGrid/topics/eventSubscriptions@2024-06-01-preview' = {
  parent: eventGridTopic
  name: '${logicAppName}-sub'
  properties: {
    destination: {
      endpointType: 'WebHook'
      properties: {
        endpointUrl: listCallbackUrl('${logicApp.id}/triggers/When_an_Event_Grid_event_is_received', '2019-05-01').value
        maxEventsPerBatch: 1
        preferredBatchSizeInKilobytes: 64
      }
    }
    filter: {
      includedEventTypes: empty(includedEventTypes) ? null : includedEventTypes
      enableAdvancedFilteringOnArrays: true
    }
    eventDeliverySchema: 'EventGridSchema'
    retryPolicy: {
      maxDeliveryAttempts: 30
      eventTimeToLiveInMinutes: 1440
    }
  }
}

output logicAppName string = logicApp.name
output logicAppCallbackUrl string = listCallbackUrl('${logicApp.id}/triggers/When_an_Event_Grid_event_is_received', '2019-05-01').value
output eventSubscriptionName string = eventSubscription.name
