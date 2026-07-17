@description('LA-Ledger-Event-Trigger: Process ledger events and invoke sentinel enforcement, treasury assertion, and forensic pack generation on SLA breaches and posting anomalies')
param location string = resourceGroup().location
param sentinelEnforceEndpoint string = 'https://sentinel-enforce.korenet.cloud/api/enforce'
param forensicPackEndpoint string = 'https://forensic.korenet.cloud/api/generate'
param treasuryAssertEndpoint string = 'https://treasury-assert.korenet.cloud/api/assert'
param serviceBusConnectionId string
param serviceBusApiId string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'korenet-ledger-event-trigger'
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
      parameters: {
        sentinelEnforceEndpoint: { type: 'String'; defaultValue: sentinelEnforceEndpoint }
        forensicPackEndpoint: { type: 'String'; defaultValue: forensicPackEndpoint }
        treasuryAssertEndpoint: { type: 'String'; defaultValue: treasuryAssertEndpoint }
        '$connections': { type: 'Object'; defaultValue: {} }
      }
      triggers: {
        when_ledger_event_received: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'get'
            path: '/subscriptions/{subscriptionName}/messages/head'
            queries: {
              queueType: 'Main'
              subscriptionName: 'ledger-truth-subscription'
              topicName: 'korenet-events'
            }
          }
          recurrence: { frequency: 'Minute'; interval: 1 }
        }
      }
      actions: {
        parse_ledger_event: {
          type: 'ParseJson'
          inputs: {
            content: '@triggerBody()?[\'ContentData\']'
            schema: {
              type: 'object'
              properties: {
                eventType: { type: 'string' }
                koreId: { type: 'string' }
                correlationId: { type: 'string' }
                messageType: { type: 'string' }
                bankAckReceived: { type: 'boolean' }
                postingCompleted: { type: 'boolean' }
                slaBreached: { type: 'boolean' }
                slaDurationHours: { type: 'number' }
                ledgerImpairmentType: { type: 'string' }
                amount: { type: 'number' }
                currency: { type: 'string' }
                sourceBank: { type: 'string' }
                destinationBank: { type: 'string' }
                timestamp: { type: 'string' }
              }
            }
          }
          runAfter: {}
        }
        check_ack_without_posting: {
          type: 'If'
          expression: {
            and: [
              { equals: [ '@body(\'parse_ledger_event\')?[\'bankAckReceived\']'; true ] }
              { equals: [ '@body(\'parse_ledger_event\')?[\'postingCompleted\']'; false ] }
            ]
          }
          actions: {
            invoke_sentinel_enforcement: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@parameters(\'sentinelEnforceEndpoint\')'
                headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                body: {
                  koreId: '@body(\'parse_ledger_event\')?[\'koreId\']'
                  correlationId: '@body(\'parse_ledger_event\')?[\'correlationId\']'
                  eventType: 'ACK_WITHOUT_POSTING'
                  messageType: '@body(\'parse_ledger_event\')?[\'messageType\']'
                  sourceBank: '@body(\'parse_ledger_event\')?[\'sourceBank\']'
                  amount: '@body(\'parse_ledger_event\')?[\'amount\']'
                  currency: '@body(\'parse_ledger_event\')?[\'currency\']'
                  slaDurationHours: '@body(\'parse_ledger_event\')?[\'slaDurationHours\']'
                  enforcementMode: 'PASSIVE'
                  timestamp: '@utcNow()'
                }
                authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
              }
            }
          }
          runAfter: { parse_ledger_event: [ 'Succeeded' ] }
        }
        check_sla_breach: {
          type: 'If'
          expression: {
            equals: [ '@body(\'parse_ledger_event\')?[\'slaBreached\']'; true ]
          }
          actions: {
            escalate_to_treasury_ops: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@parameters(\'treasuryAssertEndpoint\')'
                headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                body: {
                  koreId: '@body(\'parse_ledger_event\')?[\'koreId\']'
                  correlationId: '@body(\'parse_ledger_event\')?[\'correlationId\']'
                  eventType: 'SLA_BREACH_ESCALATION'
                  slaDurationHours: '@body(\'parse_ledger_event\')?[\'slaDurationHours\']'
                  amount: '@body(\'parse_ledger_event\')?[\'amount\']'
                  currency: '@body(\'parse_ledger_event\')?[\'currency\']'
                  sourceBank: '@body(\'parse_ledger_event\')?[\'sourceBank\']'
                  assertCreditPosting: true
                  timestamp: '@utcNow()'
                }
                authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
              }
            }
            generate_sla_forensic_pack: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@parameters(\'forensicPackEndpoint\')'
                headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                body: {
                  koreId: '@body(\'parse_ledger_event\')?[\'koreId\']'
                  correlationId: '@body(\'parse_ledger_event\')?[\'correlationId\']'
                  packType: 'SLA_BREACH'
                  sourceBank: '@body(\'parse_ledger_event\')?[\'sourceBank\']'
                  amount: '@body(\'parse_ledger_event\')?[\'amount\']'
                  currency: '@body(\'parse_ledger_event\')?[\'currency\']'
                  slaDurationHours: '@body(\'parse_ledger_event\')?[\'slaDurationHours\']'
                  includeRegulatorAnnex: true
                  timestamp: '@utcNow()'
                }
                authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
              }
              runAfter: { escalate_to_treasury_ops: [ 'Succeeded' ] }
            }
          }
          runAfter: { check_ack_without_posting: [ 'Succeeded'; 'Skipped' ] }
        }
        check_ledger_impairment: {
          type: 'If'
          expression: {
            not: {
              equals: [ '@body(\'parse_ledger_event\')?[\'ledgerImpairmentType\']'; null ]
            }
          }
          actions: {
            generate_impairment_forensic_pack: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@parameters(\'forensicPackEndpoint\')'
                headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                body: {
                  koreId: '@body(\'parse_ledger_event\')?[\'koreId\']'
                  correlationId: '@body(\'parse_ledger_event\')?[\'correlationId\']'
                  packType: 'LEDGER_IMPAIRMENT'
                  impairmentType: '@body(\'parse_ledger_event\')?[\'ledgerImpairmentType\']'
                  sourceBank: '@body(\'parse_ledger_event\')?[\'sourceBank\']'
                  amount: '@body(\'parse_ledger_event\')?[\'amount\']'
                  currency: '@body(\'parse_ledger_event\')?[\'currency\']'
                  includeRegulatorAnnex: true
                  timestamp: '@utcNow()'
                }
                authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
              }
            }
          }
          runAfter: { check_sla_breach: [ 'Succeeded'; 'Skipped' ] }
        }
        log_event_processing: {
          type: 'Compose'
          inputs: {
            status: 'processed'
            koreId: '@body(\'parse_ledger_event\')?[\'koreId\']'
            correlationId: '@body(\'parse_ledger_event\')?[\'correlationId\']'
            eventType: '@body(\'parse_ledger_event\')?[\'eventType\']'
            processedAt: '@utcNow()'
          }
          runAfter: { check_ledger_impairment: [ 'Succeeded'; 'Skipped' ] }
        }
        complete_message: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'delete'
            path: '/subscriptions/{subscriptionName}/messages/complete'
            queries: {
              lockToken: '@triggerBody()?[\'LockToken\']'
              subscriptionName: 'ledger-truth-subscription'
              topicName: 'korenet-events'
            }
          }
          runAfter: { log_event_processing: [ 'Succeeded' ] }
        }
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
output logicAppName string = logicApp.name
